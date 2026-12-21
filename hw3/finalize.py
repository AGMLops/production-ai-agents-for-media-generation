"""Combine the generation checkpoint and cloud verdicts. No paid actions."""
import json
import hashlib
import sys
from datetime import datetime
from pathlib import Path
from run import HERE, save, jobs, MIN_PASS


def finalize(folder):
    load = lambda p: json.loads((folder / p).read_text())
    summary = load("summary.json")
    reviews = load("reviews.json")
    records = {r["id"]: r for r in reviews}
    assert len(records) == len(reviews) == summary["completed_records"] == 200
    hashes = {}
    for label in ["first","resume","b2","b3","b4"]:
        for key, info in load(label+".json").items():
            path = folder/"archive"/label/"cards"/key/"illustration.png"
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == records[key]["sha256"] == info["sha256"]
            hashes[key] = digest
    assert len(hashes) == 200
    timings = []
    for jid in summary["job_ids"] + [load("judge-time.json")["id"]]:
        data = json.loads(jobs.cli("ai","job","get",jid,"--format","json"))
        status = data["status"]
        start = data["metadata"]["created_at"]
        end = status.get("finished_at")
        if not end:
            ops = json.loads(jobs.cli("ai","job","operation","list","--resource-id",jid,"--format","json"))
            end = next(op["finished_at"] for op in ops["operations"] if op["description"].lower()=="cancel job")
        seconds = (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()
        timings.append(dict(id=jid, name=data["metadata"]["name"],state=status["state"],
                            created=start,finished=end,seconds=seconds))
    assert all(a["finished"] <= b["created"] for a,b in zip(timings,timings[1:]))
    elapsed = datetime.fromisoformat(timings[-1]["finished"])-datetime.fromisoformat(timings[0]["created"])
    passed = sum(r["verdict"]=="PASS" for r in reviews)
    rate = 1.90
    summary.update(job_ids=[t["id"] for t in timings],reviewed_illustrations=len(reviews),
        accepted_illustrations=passed,pass_rate=passed/len(reviews),
        outcome="completed" if passed/len(reviews)>=MIN_PASS else "completed below 70% acceptance target",
        actual_wall_min=round(elapsed.total_seconds()/60,3),
        total_cost_usd=round(sum(t["seconds"] for t in timings)*rate/3600,6),
        judge_usd=round(timings[-1]["seconds"]*rate/3600,6),
        judge_model=reviews[0]["model"],estimated_spot_usd_h=rate,
        cost_basis="Creation through termination for each job including judge. Excludes storage, disk and taxes.",
        gpu_reserved_usd=round(summary["gpu_reserved_usd"]+17*2/60,4))
    save(HERE/"summary.json",summary)
    save(HERE/"timings.json",timings)
    save(HERE/"reviews.json",reviews)
    save(HERE/"fingerprints.json",hashes)


if __name__ == "__main__":
    finalize(HERE/"runs"/sys.argv[1])
