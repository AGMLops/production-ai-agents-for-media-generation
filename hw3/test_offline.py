"""Simulate the five jobs without network, GPU or writing submission results."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import run


def test_run():
    seen = {}

    class Batch:
        def __init__(self, *args, **kwargs):
            pass

        def submit(self, name, rows):
            seen[name] = {r["id"]: "fixture" for r in rows}
            return name

    checked = set()
    async def review(batch, label, jid, row, judge, **kwargs):
        assert row["id"] in seen[label] and row["id"] not in checked
        checked.add(row["id"])
        return dict(verdict="PASS" if len(checked)%2 else "RETRY", tokens_in=10, tokens_out=2)

    with TemporaryDirectory() as tmp:
        parts = run.groups()
        with (patch.object(run, "HERE", Path(tmp)),
              patch.dict(run.os.environ, SPOT_POLICY_ID="demo"),
              patch.object(run, "check_judge_account"),
              patch.object(run.jobs, "cli", return_value='{"metadata":{"id":"demo"},"spec":{"pricing":{"max_price_v1":{"max_price":"3.000"}}}}'),
              patch.object(run, "groups", return_value=parts),
              patch.object(run, "live_judge", return_value=None),
              patch.object(run, "review_picture", review),
              patch.multiple(run.jobs, SpotBatch=Batch, wait_for_jobs=lambda _: None),
              patch.multiple(run.resume,
                  submit_pausing_worker=lambda b,n,r,k: b.submit(n,r[:k]),
                  wait_for_pictures=lambda *args: None,
                  cancel_and_wait=lambda *args: "COMPLETED",
                  fingerprints=lambda b,n: seen[n],
                  drawn_order_ids=lambda b,n: set(seen[n]))):
            for ceiling, price in [(3.01, 0.1), (3, 10), (2.5, 0.1)]:
                try:
                    asyncio.run(run.run("fake", "blocked", 2, ceiling,
                                run.LLMPrice(input_per_m=price, output_per_m=0.3)))
                except ValueError:
                    assert not seen
                else:
                    raise AssertionError("Unsafe run allowed")
            s = asyncio.run(run.run("fake", "demo", 2, 3,
                            run.LLMPrice(input_per_m=0.1, output_per_m=0.3)))
        assert s["completed_records"] == 200 and s["regenerated_count"] == 0
        assert len(s["generated_on_resume"]) == 45 and s["accepted_illustrations"] == 100
        assert s["outcome"] == "completed below 70%"
        assert len(checked) == s["reviewed_illustrations"] == 200
        assert s["gpu_reserved_usd"] + s["judge_usd"] + 0.5 < 5
        assert run.audit({"a":"1"}, {"a":"2"}, ["a"])["changed_or_missing"] == ["a"]
        assert run.audit({"a":"1"}, {}, ["a"])["regenerated_count"] == 1


if __name__ == "__main__":
    test_run()
    print("Offline simulation passed")
