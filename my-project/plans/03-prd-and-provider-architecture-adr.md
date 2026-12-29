# Technical PRD & Architecture Decision Record (ADR-001): Dual-Mode Vehicle Background Synthesis (Exterior + Interior) Across 4 Compute Tracks

> **Scope:** Pure technical Product Requirements Document (PRD) and Architecture Decision Record (ADR) for `my-project/vehicle_bg_benchmark/` (Research Track, 24 pts).

---

## 1. Technical PRD — Problem Scope & Dual-Mode Requirements

Vehicle photo standardization requires handling **two fundamentally different visual geometries** under one unified pipeline:

| Mode | Visual Challenge | What MUST Stay Locked (100% Fidelity) | What MUST Be Replaced / Synthesized |
|---|---|---|---|
| **Mode 1: Exterior** | Vehicle photographed outdoors (parking lot, street, garage, clutter) | Paint hue, body creases, alloy wheels/rims, headlights, grille, mirrors, badges | Cluttered surroundings → clean studio floor & backdrop + realistic **tire contact shadows** and **subtle floor/body reflections** |
| **Mode 2: Interior** | Cabin photo where **windshield, side windows, and open doors** expose outdoor trees, buildings, and parked cars | Dashboard, steering wheel, seats, upholstery texture, infotainment screen, trim, pillars | **Through-glass & open-door exterior bleed** → soft, neutral studio backdrop / diffused showroom daylight matching interior lighting |

### Functional Requirements
1. **Automatic Mode Classification (`exterior` vs. `interior`):** A lightweight VLM classifier (Nebius Token Factory) inspects each input image and routes it to the corresponding prompt template and mask strategy.
2. **Provider-Agnostic Ports (`vehicle_bg_core`):**
   * `SegmenterPort` — produces foreground vehicle mask (Exterior) or glass/window-opening mask (Interior).
   * `SynthesizerPort` — executes mask-locked or instruction-guided background replacement.
   * `JudgePort` — evaluates output against the 4-criterion rubric (`identity_preserved`, `clean_edges`, `realistic_shadows_or_window_lighting`, `consistent_studio_style`).
   * `StoragePort` — S3-compatible artifact & fingerprint persistence.
3. **Controlled Multi-Provider Benchmark:** The exact same frozen 40-image dataset (e.g., **28 Exterior + 12 Interior** public CC0 vehicle photos) and pinned prompts execute across comparable arms to measure quality, latency, VRAM, and compute cost per accepted image.

---

## 2. ADR-001: Verified 4-Track Model & Infrastructure Audit (Dec 2026)

### Track 1 — Nebius Serverless AI + Nebius Token Factory *(Mandatory Course Compute)*
* **Verified platform split:**
  * **Nebius Token Factory (`api.tokenfactory.nebius.com/v1`):** Hosts high-throughput **LLM + Vision-Language (VLM)** models (e.g., Qwen-VL) — standalone text-to-image endpoints were retired from Token Factory. Use Token Factory for the **Exterior/Interior Router**, prompt planner, and **VLM Judge**.
  * **Nebius Serverless AI (Spot GPU Jobs — `gpu-l40s-a` 48 GB / `gpu-h100-sxm` 80 GB):** Runs our **self-hosted open-weights image editing & inpainting** workers directly on Nebius course credits!
* **Recommended open-weights models on Nebius Serverless AI:**
  1. **`Qwen/Qwen-Image-Edit`** (20B, **Apache-2.0 license**) — state-of-the-art instruction-based image editing with strong semantic fidelity (uses Qwen2.5-VL + VAE); ideal for both **Exterior** background replacement and **Interior** through-window cleanup.
  2. **`black-forest-labs/FLUX.1-Kontext-dev`** (12B, non-commercial dev license) — strong iterative editing benchmark arm for research comparison.
  3. **`FLUX.1-Fill-dev` / SDXL Inpainting + BiRefNet** — strict pixel-locked inpainting baseline where masked foreground pixels are mathematically preserved.

### Track 2 — OpenRouter Image-to-Image API *(Rapid Prompt Prototyping & API Baseline)*
* **Verified live `image → image` editing models on OpenRouter API (`openrouter.ai/api/v1/models`):**
  * **Fast / Low-Cost Tier:** `google/gemini-3.1-flash-lite-image` (`$0.25/M` in, `$1.50/M` out; `:batch` 50% off), `google/gemini-2.5-flash-image` (`$0.30/M` in, `$2.50/M` out), `google/gemini-3.1-flash-image` (`$0.50/M` in, `$3.00/M` out).
  * **High-Fidelity Reference Tier:** `google/gemini-3-pro-image` (`$2.00/M` in, `$12.00/M` out), `google/gemini-nano-banana-3` (`$1.50/M` in, `$7.50/M` out), `openai/gpt-5.4-image-2` (`$8.00/M` in, `$15.00/M` out).
* **Role in Stage 1 & Benchmark:**
  * Rapidly iterate and validate **Exterior** and **Interior** prompts in minutes using existing `hw2/openrouter_backend.py` patterns before building Docker containers.
  * Serve as the **managed API baseline** in the Module 1.5 / 4.4 break-even analysis (comparing per-call API cost vs. self-hosted Nebius Spot GPU Jobs).

### Track 3 — Hugging Face Hub, ZeroGPU Spaces & Inference Providers *(Dataset Prep, Prompt Lab & Demo)*
* **Verified capabilities:**
  * **ZeroGPU Accelerated Spaces:** Run AOTI-accelerated `Qwen-Image-Edit` and `FLUX.1-Kontext-dev` interactively to test Exterior/Interior prompts and generate **50–100 synthetic/augmented paired examples** (e.g., for Golden Set testing or optional Module 4.2 LoRA style fine-tuning) with zero hourly GPU idle cost.
  * **HF Inference Providers:** Unified API access to open-weights image-editing and VLM models for quick cross-checks.
  * **Hub Hosting:** Pinned model revisions, open evaluation dataset mirror, and public interactive A/B/C comparison Space.

### Track 4 — Roboflow *(Precision Segmentation & Mask-Locking Layer)*
* **Verified capabilities:**
  * **Exterior segmentation:** Instance segmentation (`car` polygon + `wheels` + `license-plate`) via YOLO-seg / RF-DETR / SAM2 blocks in Roboflow Workflows.
  * **Interior segmentation:** Granular cabin vs. glass/window segmentation (`windshield`, `side-window`, `dashboard`, `seats`) to isolate *only* the exterior scenery visible through windows/doors.
  * **Execution mode:** Roboflow Workflows handles masking/compositing natively (not native diffusion generation). Run via **Roboflow Cloud API** for quick prototyping or **open-source `inference` Docker container** ($0 cloud credits) for batch runs inside our pipeline.

---

## 3. Experimental Arm Matrix (Updated for Exterior + Interior)

| Arm | Provider Track | Exterior Handling | Interior Handling | Purpose in Research Benchmark |
|---|---|---|---|---|
| **Arm A (CPU Cutout Baseline)** | Roboflow OSS `inference` + Python | Car polygon cutout → static studio paste | Window mask → flat blur/white fill | Minimum cost floor; 100% foreground lock, low lighting realism |
| **Arm B (Managed API Baseline)** | **OpenRouter** (`gemini-3.1-flash-image` / `gpt-5.4-image-2`) | Single-prompt instruction edit | Single-prompt through-window studio edit | Managed API quality & per-call cost reference |
| **Arm C (Self-Hosted GPU — Unmasked)** | **Nebius Serverless AI** Spot GPU (`Qwen-Image-Edit`) | Instruction edit on Nebius Spot L40S/H100 | Instruction edit on Nebius Spot L40S/H100 | Open-weights self-hosted quality & Spot cost baseline |
| **Arm D (Hybrid Mask-Locked — Core Hypothesis)** | **Roboflow mask + Nebius Serverless AI** Spot GPU (`Qwen-Image-Edit` / mask-locked composite) | Foreground vehicle pixels locked; generative studio + tire shadow band | Cabin pixels locked; generative neutral studio light only inside window/door masks | Tests whether explicit CV pixel-locking eliminates hallucinations while keeping Spot cost ≤ $0.03/accepted image |

---

## 4. Immediate Stage 1 Engineering Steps

1. **Prompt & Mode Calibration (Day 1 — OpenRouter + HF ZeroGPU):** Test Exterior & Interior prompts on 6–8 sample car photos (4 Exterior + 4 Interior) via OpenRouter (`gemini-3.1-flash-image`) and HF ZeroGPU (`Qwen-Image-Edit`) to lock down exact prompt templates and failure modes.
2. **Dataset & Manifest (`N = 40`):** Curate 28 Exterior + 12 Interior CC0 vehicle photos with `manifest.csv` (`id`, `mode`, `angle`, `lighting`, `source_url`, `sha256`).
3. **Package Skeleton (`vehicle_bg_core`):** Scaffold `my-project/vehicle_bg_benchmark/` with `SegmenterPort`, `SynthesizerPort`, `JudgePort`, and `StoragePort`, plus Nebius Spot Job worker + MLflow logger.
