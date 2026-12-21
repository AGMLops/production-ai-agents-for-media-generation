# Homework 3 · Winter gifts

Run `hw3-dec21b` on 21 December 2026, eu-north1. Sana generated 200 PNGs for the course orders on one preemptible H100 at a time. The first Job stopped after five complete files. The replacement received 45 IDs and drew exactly k06 through k50 according to its worker timings. All five original fingerprints stayed unchanged. Three more groups of 50 completed the batch.

## Submission

| Question | Result |
|---|---|
| Q1 · First submission through last cloud review | 46.785 min |
| Q2 · Peak simultaneous Jobs | 1 |
| Q3 · Estimated cost including recovery and reviews | $1.41 |
| Q4 · Completed illustrations regenerated | 0 |

[Summary](summary.json) · [Timings](timings.json) · [Verdicts](reviews.json) · [Hashes](fingerprints.json)

The estimate uses the observed $1.90/h Spot quote times each Job's creation-to-finish duration, including the cancellation wait. It excludes storage, disk and taxes. The console showed $1.40 at 15:00 UTC in account consumption. Billing can lag. The $5 planning budget included a $0.50 reserve. A $2/h server-side price policy replaced the lesson's uncapped Spot flag. Generation Jobs used 12-minute timeouts and the judge used 15 minutes.

The live judge was Qwen3-VL-4B-Instruct on a sixth Nebius H100 Job. This differs from the lesson's Token Factory review_picture path, which requires separate credentials. The judge checked each original gift list and rejected missing items, people, readable lettering and logos. 172 PASS and 28 RETRY give 86% against a 70% target. No failed image was redrawn. These are automated verdicts.

## Reproduction

Run `uv sync --frozen` in the repository root. From this folder use `../.venv/bin/python prepare.py` and `../.venv/bin/python test_offline.py` to rebuild the inputs and check recovery without paid Jobs. Open homework.ipynb for results and the optional live procedure. A new run requires a configured Nebius CLI profile, S3 credentials, a writable Job bucket and a matching H100 Spot policy. Use a fresh run ID. Keep credentials outside the repository. After copying and checking all results, remove temporary resources.

## Learning in Public draft

I generated 200 personalized winter illustrations on Nebius Serverless AI. I interrupted the first Spot Job after five pictures, resumed with only the 45 missing orders, and verified that none of the five originals changed. The cloud judge passed 172 of 200. With one H100 at a time, the full run took 46.8 minutes and cost an estimated $1.41 including recovery and review.

@DataTalksClub @Nebius
