"""Score generated PNGs on another price-capped Nebius worker."""
import json
import os
import sys
import time
from pathlib import Path
import run
from run import jobs, resume, HERE, save


def score(bucket, run_id):
    report = HERE / "runs" / run_id
    summary = json.loads((report / "summary.json").read_text())
    policy = os.environ["SPOT_POLICY_ID"]
    batch = jobs.SpotBatch(bucket, run_id=run_id, spot_policy_id=policy)
    spec = json.loads(jobs.cli("billing", "pricing-policy", "get", policy, "--format", "json"))
    cap = float(spec["spec"]["pricing"]["max_price_v1"]["max_price"])
    if not 0 < cap <= 2 or summary["gpu_reserved_usd"] + cap * 17/60 + 0.5 > 5:
        raise ValueError("Check price and reserved funds")
    images = {}
    for label in ("first","resume","b2","b3","b4"):
        path = report / f"{label}.json"
        if not path.exists():
            continue
        for key, info in json.loads(path.read_text()).items():
            images[key] = dict(attempt=label, digest=info["sha256"])
    rows = [{"id":row["id"],"wishlist":row["wishlist"],**images[row["id"]]} for group in run.groups() for row in group if row["id"] in images]
    if not rows or len(rows) != summary["completed_records"]:
        raise ValueError("Missing images")
    jobs.JOB_TIMEOUT = "15m"
    t = time.monotonic()
    jid = batch.submit("review", rows, worker_command=f"/app/cloud_judge.py /data/{batch.prefix}",
                       extra_files=((HERE/"cloud_judge.py","/app/cloud_judge.py"),))
    try:
        jobs.wait_for_jobs({"judge":jid})
    finally:
        resume.cancel_and_wait(jid, "judge")
    timing = report / "judge-time.json"
    if not timing.exists():
        save(timing,dict(id=jid,seconds=time.monotonic()-t))
    reviews = []
    for row in rows:
        data = jobs.read_object(batch.s3,bucket,f"{batch.prefix}/verdicts/{row['id']}.json")
        if data is None:
            continue
        rec = json.loads(data)
        if rec["sha256"] != row["digest"] or rec["id"] != row["id"]:
            raise ValueError(row["id"])
        reviews.append(rec)
    save(report / "reviews.json", reviews)
    print(len(reviews), "judged", sum(r["verdict"]=="PASS" for r in reviews), "passed")


if __name__ == "__main__":
    score(os.environ["BUCKET"],sys.argv[1])
