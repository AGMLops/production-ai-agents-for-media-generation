"""Sequential HW3 run. Requires verified credit balance and regional prices."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "03-batch-media-generation-at-scale/code"))
import batch_jobs as jobs
import spot_resume as resume
from batch_costs import review_picture
from module2 import live_judge, LLMPrice, check_judge_account
from recovery import remaining, audit
from pydantic_ai import UsageLimits

TIMEOUT = 12
DEADLINE = 120
MIN_PASS = 0.70
BUDGET = 5.0
jobs.JOB_TIMEOUT = f"{TIMEOUT}m"


class SingleReview:
    """Allow one model request per image, with bounded output."""
    def __init__(self):
        self.agent = live_judge()

    async def run(self, *args, **kwargs):
        return await self.agent.run(*args, **kwargs, usage_limits=UsageLimits(request_limit=1),
                                    model_settings={"max_tokens": 512})


def groups():
    rows = jobs.read_rows(HERE / "orders.csv")
    if len(rows) != 200 or len({r["id"] for r in rows}) != 200:
        raise ValueError("Expected 200 unique orders")
    return [rows[i:i+50] for i in range(0, 200, 50)]


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(path)


async def run(bucket, run_id, spot, hourly_ceiling, token_price, *, defer_reviews=False):
    # Five 12-minute attempts plus two minutes of margin each.
    gpu_reserve = hourly_ceiling * (TIMEOUT + 2) / 60
    review_reserve = token_price.cost(8192, 512)
    if not (0 < spot <= hourly_ceiling <= 3 and token_price.input_per_m > 0
            and token_price.output_per_m > 0
            and 5 * gpu_reserve + 200 * review_reserve + 0.5 <= BUDGET):
        raise ValueError("Invalid rates or insufficient budget for all attempts and reviews")
    parts = groups()
    policy = os.environ["SPOT_POLICY_ID"].strip()
    if not policy:
        raise ValueError("Missing Spot policy")
    batch = jobs.SpotBatch(bucket, run_id=run_id, spot_policy_id=policy)
    if not defer_reviews:
        await check_judge_account()
        judge = SingleReview()
    report = HERE / "runs" / run_id
    report.mkdir(parents=True, exist_ok=False)
    summary = dict(records=200, job_ids=[], peak_parallel_jobs=0, completed_records=0,
                   reviewed_illustrations=0, accepted_illustrations=0, outcome="incomplete")
    summary.update(budget_usd=BUDGET, spot_ceiling_usd_h=hourly_ceiling,
                   gpu_reserved_usd=0, judge_usd=0, storage_reserve_usd=0.5)
    saved = set()
    reviewed = set()
    cost = 0
    start = time.monotonic()

    def checkpoint():
        summary.update(actual_wall_min=(time.monotonic()-start)/60,
                       total_cost_usd=round(cost, 6), completed_records=len(saved))
        save(report / "summary.json", summary)

    try:
        for label in ["first", "resume", "b2", "b3", "b4"]:
            if time.monotonic()-start > (DEADLINE-TIMEOUT)*60:
                summary["outcome"] = "deadline reserve"
                break
            policy_data = json.loads(jobs.cli("billing", "pricing-policy", "get", policy, "--format", "json"))
            spec = policy_data["spec"]
            cap = float(spec["pricing"]["max_price_v1"]["max_price"])
            if not 0 < cap <= hourly_ceiling or policy_data["metadata"]["id"] != policy:
                raise ValueError("Unverified or excessive server-side price cap")
            if summary["gpu_reserved_usd"] + gpu_reserve + (200-len(reviewed))*review_reserve + summary["judge_usd"] > BUDGET - 0.5:
                summary["outcome"] = "budget reserve"
                break
            if label == "first":
                rows = parts[0]
            elif label == "resume":
                rows = remaining(parts[0], before)
            else:
                rows = parts[int(label[1])-1]
            summary["gpu_reserved_usd"] += gpu_reserve
            checkpoint()
            t = time.monotonic()
            jid = (resume.submit_pausing_worker(batch, label, rows, 5)
                   if label == "first" else batch.submit(label, rows))
            summary["job_ids"].append(jid)
            try:
                if label == "first":
                    resume.wait_for_pictures(batch, jid, label, 5)
                else:
                    jobs.wait_for_jobs({label: jid})
            finally:
                state = resume.cancel_and_wait(jid, label)
                # Conservative estimate includes queue, startup and cancellation wait.
                cost += (time.monotonic()-t)*spot/3600
            found = resume.fingerprints(batch, label)
            save(report / f"{label}.json", found)
            saved.update(found)
            if found:
                summary["peak_parallel_jobs"] = 1
            checkpoint()
            for row in ([] if defer_reviews else rows):
                key = row["id"]
                if key not in found or key in reviewed:
                    continue
                if (summary["gpu_reserved_usd"] + summary["judge_usd"] + review_reserve > BUDGET - 0.5
                        or time.monotonic()-start >= DEADLINE*60):
                    summary["outcome"] = "review budget or deadline"
                    return summary
                brief = (f"Winter watercolor. Must show: {row['wishlist']} as visible gifts. "
                         "Must not show: people, lettering or logos.")
                review = await review_picture(batch, label, jid, row, judge, brief=brief)
                save(report / f"{label}-{key}-review.json", review)
                fee = token_price.cost(review["tokens_in"], review["tokens_out"])
                cost += fee
                summary["judge_usd"] += fee
                reviewed.add(key)
                summary["reviewed_illustrations"] = len(reviewed)
                summary["accepted_illustrations"] += int(review["verdict"] == "PASS")
                summary["pass_rate"] = summary["accepted_illustrations"] / len(reviewed)
                checkpoint()
                if fee > review_reserve:
                    summary["outcome"] = "review exceeded cost allowance"
                    return summary
            if label == "first":
                before = found
                summary["completed_before_interruption"] = sorted(before)
                if not before:
                    summary["outcome"] = "no checkpoint"
                    break
                checkpoint()
                continue
            if label == "resume":
                result = audit(before, resume.fingerprints(batch, "first"),
                               resume.drawn_order_ids(batch, label))
                summary.update(result)
                if result["changed_or_missing"]:
                    summary["outcome"] = "original images changed"
                    break
            if state != "COMPLETED" or len(found) != len(rows):
                summary["outcome"] = f"{label}: {state}, {len(found)} images"
                break
        else:
            if defer_reviews:
                summary["outcome"] = "awaiting reviews"
            elif len(saved) == len(reviewed) == 200:
                summary["outcome"] = "completed" if summary["pass_rate"] >= MIN_PASS else "completed below 70%"
            else:
                summary["outcome"] = "partial"
    finally:
        checkpoint()
    return summary


if __name__ == "__main__":
    print("Orders per group:", list(map(len, groups())))
    if sys.argv[1:] == ["--live"]:
        env = os.environ
        prices = LLMPrice(input_per_m=float(env["INPUT_PER_M"]), output_per_m=float(env["OUTPUT_PER_M"]))
        print(asyncio.run(run(env["BUCKET"], env["RUN_ID"], float(env["SPOT_USD"]),
                              float(env["HOURLY_CEILING"]), prices)))
