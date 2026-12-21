"""Offline estimate using lesson 3.3. Optional argument: regional Spot USD/h."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
data = json.loads((root / "03-batch-media-generation-at-scale/assets/batch-costs/recording.json").read_text())
ref = data["summary"]["all"]
minutes = 5 * (ref["wall_min"] - ref["drawing_min"]) + 8 * ref["drawing_min"]
print(f"5 jobs, 200 orders: {minutes:.1f} min before cancellation and review delays")
for rate in ([float(sys.argv[1])] if len(sys.argv)>1 else [data["spot_usd_per_hour"],2,3,4.5]):
    print(f"${rate:.2f}/h: GPU ${minutes*rate/60:.2f}, 60 min ${rate:.2f}")
for n in (4,200):
    print(f"{n} reviews: ${n*ref['judge_usd']/ref['reviewed']:.4f}")
