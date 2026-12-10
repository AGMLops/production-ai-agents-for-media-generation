"""Drop-in OpenRouter Endpoint/Job adapter & cost tracker for Module 2 (2.3 & Cosmetics Ad prototype).

Preserves the exact agent lifecycle state machine from lesson 2.3 (start_endpoint -> generate_image
-> stop_endpoint, ModelRetry guards, batch Jobs with metrics.json) while executing image generation
against OpenRouter API instead of provisioning Nebius Serverless GPUs.

Also provides optional runtime hook loading (`COSMETICS_PRE_MEDIA_HOOK`) without ever hardcoding
imports to private modules.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from gen import OpenRouterImageGenerator, save_image

_registry: dict[str, "OpenRouterEndpoint"] = {}
api_costs: list[dict] = []


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_api_cost(item: str, seconds: float, usd: float, images: int = 1, model: str = "") -> None:
    """Record one OpenRouter media call or batch for cost reporting."""
    api_costs.append(
        {
            "item": item,
            "seconds": round(seconds, 2),
            "images": images,
            "usd": round(usd, 5),
            "usd_per_image": round(usd / max(images, 1), 5),
            "model": model,
        }
    )


def print_api_costs() -> None:
    """Print OpenRouter API cost breakdown and Nebius H100/L40S break-even reference."""
    if not api_costs:
        print("No OpenRouter API costs recorded yet.")
        return
    w = max([24] + [len(c["item"]) for c in api_costs])
    print(f"{'Run':<{w}}  {'time, s':>8}  {'imgs':>4}  {'USD':>8}  {'USD/img':>8}")
    for c in api_costs:
        print(
            f"{c['item']:<{w}}  {c['seconds']:>8.1f}  {c['images']:>4d}  "
            f"{c['usd']:>8.4f}  {c['usd_per_image']:>8.4f}"
        )
    total_usd = sum(c["usd"] for c in api_costs)
    total_imgs = sum(c["images"] for c in api_costs)
    avg = total_usd / max(total_imgs, 1)
    print(f"{'total':<{w}}  {'':>8}  {total_imgs:>4d}  {total_usd:>8.4f}  {avg:>8.4f}")


def break_even_images(
    api_usd_per_image: float,
    gpu_fixed_usd: float = 0.1140,
    gpu_marginal_usd: float = 0.0019,
) -> float:
    """Minimum number of images in one batch where self-hosted GPU beats per-call API.

    Defaults use the course Module 1 L40S baseline (F=$0.1140, c=$0.0019/image).
    """
    if api_usd_per_image <= gpu_marginal_usd:
        return float("inf")
    return gpu_fixed_usd / (api_usd_per_image - gpu_marginal_usd)


@dataclass
class OpenRouterEndpoint:
    """Local state-machine mirror of nebius_serverless.Endpoint for OpenRouter Dev mode."""

    name: str
    model: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b")
    )
    id: str = field(default_factory=lambda: f"or-ep-{datetime.now():%H%M%S}")
    status: str = "NEW"
    url: str = "https://openrouter.ai/api/v1"
    token: str | None = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY"))

    def create(self) -> "OpenRouterEndpoint":
        self.status = "RUNNING"
        _registry[self.id] = self
        return self

    def start(self) -> "OpenRouterEndpoint":
        self.status = "RUNNING"
        return self

    def stop(self) -> "OpenRouterEndpoint":
        self.status = "STOPPED"
        return self

    def wait(self, timeout: str = "30m", probe: str | None = None, until: str | None = None) -> None:
        if until == "stopped":
            self.status = "STOPPED"
        else:
            self.status = "RUNNING"

    def delete(self) -> None:
        self.status = "DELETED"
        _registry.pop(self.id, None)


def agent_endpoints() -> list[tuple[str, str]]:
    """List active/stopped OpenRouter adapter endpoints in this session."""
    return [(ep.id, ep.name) for ep in _registry.values() if ep.status != "DELETED"]


def delete_agent_endpoints() -> None:
    """Delete every adapter endpoint tracked in this session."""
    for ep in list(_registry.values()):
        ep.delete()
    print("no agent-... Endpoint left")


def run_openrouter_image_batch(
    prompts: list[str],
    local_dir: Path,
    size: tuple[int, int] = (832, 480),
    model: str | None = None,
    seed_start: int = 7,
    max_workers: int = 4,
) -> tuple[list[str], dict]:
    """Generate one image per prompt via OpenRouter, saving image-i.png and metrics.json."""
    local_dir.mkdir(parents=True, exist_ok=True)
    size_str = f"{size[0]}x{size[1]}"
    image_model = model or os.getenv("OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b")

    started_at = _utc_now()
    t0 = time.monotonic()

    def _one(idx_prompt: tuple[int, str]) -> tuple[int, str, float, float]:
        idx, prompt = idx_prompt
        gen = OpenRouterImageGenerator(model=image_model, size=size_str, seed=seed_start + idx)
        img = gen.generate_image(prompt, seed=seed_start + idx)
        out_path = save_image(img, str(local_dir / f"image-{idx}.png"))
        return idx, out_path, gen.last_latency_s, gen.last_cost_usd

    workers = max(1, min(max_workers, len(prompts)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_one, enumerate(prompts)))
    results.sort(key=lambda r: r[0])

    total_s = time.monotonic() - t0
    paths = [r[1] for r in results]
    latencies = [round(r[2], 2) for r in results]
    total_cost = round(sum(r[3] for r in results), 5)

    metrics = {
        "kind": "images",
        "backend": "openrouter",
        "model": image_model,
        "size": size_str,
        "started_at": started_at,
        "finished_at": _utc_now(),
        "load_s": 0.0,
        "latency_s": latencies,
        "total_s": round(total_s, 2),
        "cost_usd": total_cost,
        "cost_per_image_usd": round(total_cost / max(len(paths), 1), 5),
    }
    (local_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    add_api_cost(local_dir.name, total_s, total_cost, images=len(paths), model=image_model)
    return paths, metrics


def resolve_cosmetics_app_dir(repo_root: Path) -> Path:
    """Resolve app dir via COSMETICS_APP_DIR env var, defaulting to public synthetic cosmetics_ad."""
    raw = os.getenv("COSMETICS_APP_DIR", "").strip()
    if raw:
        candidate = Path(raw)
        return candidate if candidate.is_absolute() else (repo_root / candidate)
    return repo_root / "my-project" / "cosmetics_ad"


def load_pre_media_hook(repo_root: Path) -> Callable[[dict], list[str]] | None:
    """Optionally load `COSMETICS_PRE_MEDIA_HOOK` (`module.path:func_name`) if configured.

    Returns a callable `(plan_dict) -> list[str]` returning violation messages (empty list = pass),
    or None when no hook is configured. Keeps public code completely decoupled from private layers.
    """
    spec = os.getenv("COSMETICS_PRE_MEDIA_HOOK", "").strip()
    if not spec:
        return None
    if ":" not in spec:
        raise ValueError("COSMETICS_PRE_MEDIA_HOOK must use 'module.path:function_name' format")
    mod_name, func_name = spec.split(":", 1)
    root_str = str(repo_root.resolve())
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    module = importlib.import_module(mod_name)
    func = getattr(module, func_name)
    if not callable(func):
        raise TypeError(f"{spec} is not callable")
    return func
