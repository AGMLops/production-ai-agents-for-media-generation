"""HW1: generate the 10 daily news stickers on a Sana Endpoint and measure the cost.

Usage (from the repo root), the simple way:
    1. Click Create on the Sana template, copy the URL and token.
    2. Right away run:  uv run python hw1/generate.py --price-per-hour 1.55
       The script polls until the model answers, so the measured wait covers
       startup + model load together (the fixed time F needs both).

--price-per-hour  the price your GPU paid: preemptible L40S in your region, https://nebius.com/prices
--startup-s       optional: extra seconds that passed before you started the script
                  (e.g. 30 if you started it 30 s after clicking Create). Default 0.

URL and token come from 01-consistent-media-generation-on-serverless-gpus/code/.env
(the course notebook saves them there; asked once with a hidden prompt otherwise).
"""

import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "01-consistent-media-generation-on-serverless-gpus" / "code"))

import common  # noqa: E402
from image import ImageGenerator  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"  # ignored by git: raw PNGs stay local


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--startup-s", type=float, default=0.0)
    ap.add_argument("--price-per-hour", type=float, required=True)
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--size", default="1024x1024")
    args = ap.parse_args()

    cfg = json.loads((HERE / "stickers.json").read_text())
    base, token = common.setup_endpoint()

    t0 = time.perf_counter()
    common.wait_ready(base, token)
    load_s = time.perf_counter() - t0  # startup + model load, if started right after Create
    print(f"Endpoint ready after {load_s:.1f} s (startup + model load)")

    gen = ImageGenerator(base, token)
    times = []
    for s in cfg["stickers"]:
        prompt = f"{cfg['style']}, {s['scene']}"
        gen.generate_image(prompt, out=OUT / f"{s['id']}.png", seed=cfg["seed"], size=args.size)
        times.append(round(gen.last_s, 3))
        print(f"  {s['caption']}  {s['id']}  {gen.last_s:.2f} s")

    rate_s = args.price_per_hour / 3600
    median_s = statistics.median(times)
    fixed_usd = rate_s * (args.startup_s + load_s)
    per_asset_usd = rate_s * median_s
    cost_at_n = fixed_usd / args.n + per_asset_usd

    metrics = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": gen.model,
        "size": args.size,
        "startup_before_script_s": args.startup_s,
        "startup_plus_load_s": round(load_s, 1),
        "gen_times_s": times,
        "median_gen_s": round(median_s, 3),
        "price_per_hour_usd": args.price_per_hour,
        "fixed_cost_per_run_usd": round(fixed_usd, 4),
        "cost_per_asset_marginal_usd": round(per_asset_usd, 6),
        f"cost_per_asset_at_n{args.n}_usd": round(cost_at_n, 6),
    }
    (HERE / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")

    print("\nQuestion 6, median generation time:", f"{median_s:.2f} s")
    print(f"Question 7, cost per asset at N={args.n}:", f"${cost_at_n:.5f}")
    print("Saved hw1/metrics.json. Now STOP the Endpoint in the console.")


if __name__ == "__main__":
    main()
