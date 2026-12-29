# Prompt Lab Architecture (`prompt_lab/`) — Versioned Prompts, Multi-Model Runs & Human/VLM Evaluation

> **Role:** Standalone first-class module inside `my-project/vehicle_bg_benchmark/prompt_lab/` dedicated to systematic prompt engineering, cross-model comparison, and human + VLM evaluation before locking prompts for full 40-image Nebius batch runs.

---

## 1. Why Prompt Lab Is a Separate First-Class Component

Prompt iteration across multiple image-editing models (Nebius `Qwen-Image-Edit`, OpenRouter `gemini-3.1-flash-image` / `gpt-5.4-image-2`, HF ZeroGPU, external studio APIs) quickly turns into an unrepeatable mess if prompts live hardcoded inside scripts or notebooks.

**Prompt Lab** enforces three strict engineering guarantees:
1. **Immutable Prompt Versioning:** Every Exterior and Interior prompt is stored as a versioned YAML spec (`v1`, `v2`, `v3`...) with an auto-computed `prompt_sha256`.
2. **Model & Run Traceability:** Every generated image is tied to an exact `(prompt_id, prompt_version, prompt_sha256, provider, model_id, params, seed, input_image_id)` record.
3. **Structured Evaluation (Human + VLM Judge):** Side-by-side scoring on the exact same test images so prompt/model promotion is data-driven, never guesswork.

---

## 2. Directory Structure

```text
my-project/vehicle_bg_benchmark/prompt_lab/
├── prompts/
│   ├── exterior/
│   │   ├── v1.yaml                   # Baseline exterior studio background + shadow prompt
│   │   └── v2.yaml                   # Refined reflections / wheel-lock constraints
│   └── interior/
│       ├── v1.yaml                   # Baseline through-window / open-door studio replacement
│       └── v2.yaml                   # Refined glass tint & dashboard-lock constraints
├── runs/
│   └── <YYYYMMDD-HHMMSS>_<tag>/
│       ├── manifest.json             # Exact prompt version, sha256, provider, model_id, params
│       ├── outputs/                  # Generated PNGs (<image_id>__<model_slug>__<prompt_v>.png)
│       ├── eval_human.csv            # Owner manual review (4 binary checks + 1-5 score + notes)
│       └── eval_vlm.json             # Automated VLM Judge verdicts & reasoning
├── runner.py                         # CLI to run prompt version(s) x model(s) on sample images
├── evaluate.py                       # Merges human + VLM scores, computes agreement & pass rates
└── leaderboard.md                    # Auto-generated comparison table (Prompt x Model x Mode)
```

---

## 3. Versioned Prompt YAML Schema

```yaml
id: exterior_studio_neutral
mode: exterior                        # exterior | interior
version: "1.0.0"
parent_version: null
created_at: "2026-12-29"
author_notes: "Initial studio showroom prompt preserving exact vehicle geometry and adding contact shadow."
prompt: |
  Place the exact same vehicle from the input image into a clean, minimalist neutral-gray indoor studio...
negative_constraints:
  - "Do not alter alloy wheel design, tire tread, headlights, grille, badges, or paint color."
  - "Do not add text, watermarks, people, or extra vehicles."
recommended_models:
  - "Qwen/Qwen-Image-Edit"
  - "google/gemini-3.1-flash-image"
  - "openai/gpt-5.4-image-2"
```

---

## 4. Structured Evaluation Schema (`eval_human.csv` + `eval_vlm.json`)

Every Prompt Lab output is scored on **4 binary gates** (matching Module 4.1 Golden Set) plus a **1–5 subjective quality rating** and free-text failure notes:

| Field | Type | Meaning |
|---|---|---|
| `run_id` | string | Unique run folder ID |
| `input_id` | string | Frozen input photo ID (`ext_01`, `int_03`, etc.) |
| `mode` | enum | `exterior` or `interior` |
| `prompt_version` | string | e.g. `exterior_studio_neutral@1.0.0` (`sha256[:8]`) |
| `provider` | string | `nebius` / `openrouter` / `huggingface` / `external_api` |
| `model_id` | string | Exact model slug used |
| `identity_ok` | bool | Vehicle body/wheels/paint (Ext) or dashboard/seats/steering (Int) unchanged |
| `edges_ok` | bool | Clean glass, mirrors, antennas, or window-frame boundaries |
| `lighting_shadow_ok` | bool | Realistic tire contact shadow (Ext) or natural diffused light through glass (Int) |
| `style_ok` | bool | Clean, consistent studio backdrop with zero artifacts |
| `human_score` | int (1–5) | Overall visual quality rating |
| `vlm_pass` | bool | Automated VLM Judge verdict (for agreement tracking) |
| `notes` | string | Concrete defect notes feeding the next prompt version (`v1 -> v2`) |

---

## 5. Promotion Rule (Prompt Lab → Full 40-Image Benchmark)

A prompt version is promoted from `prompt_lab/` to the main 40-image Nebius Serverless AI benchmark only when:
1. Tested on at least **4 Exterior + 4 Interior** diverse sample images across ≥ 2 models.
2. Human evaluation achieves **≥ 85% `identity_ok`** and clear improvement over the previous version.
3. Logged to MLflow with its exact `prompt_sha256` and `leaderboard.md` entry.
