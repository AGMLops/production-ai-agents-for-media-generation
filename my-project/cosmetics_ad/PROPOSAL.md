# Capstone Proposal: Cosmetics Ad Studio (application `cosmetics_ad`)

Built on `examples/mediafactory` as a new application folder copied from `_template` and `product_ad`. The engine is unchanged.

## 1. Problem and User
- **User:** the owner of a small cosmetics shop or personal cosmetics brand, with 10 to 30 products and no budget for a photographer or video editor.
- **Each run produces, per product brief:** a vertical `480×832` (9:16) keyframe image, a voice-over (MP3) and, for a sampled subset, a 5-second vertical `480×832` (9:16) video clip tailored for Instagram Reels / TikTok and product pages.
- **Why it matters:** small shops need fresh vertical ad assets for every product and season. The system compares measured **OpenRouter per-call API** costs (used for rapid dev/prototyping) against **self-hosted Nebius Serverless GPU Jobs** (used for the 100-record capstone batch) to show the exact break-even catalog size.
- **Safety rule built into the agent:** copy describes look, texture and mood only. No treatment, skin-result or health claims, no real brand names, no readable text on packaging.

## 2. Input Records
- **Dataset:** `records.csv`, synthetic and fictional (no real brand, no real customers). 20 unbranded products x 5 scene briefs = 100 records.
- **Schema:** `id`, `product`, `audience`, `format`, `shot`, `must_show`, `must_not`, `style` (`soft_morning` or `botanical`).
- **Batch:** 100 records for image + speech; deterministic 10-record sample (`seed=42`) escalated to video.

## 3. GPU Media Models
| Role | Exact Model ID & Revision | Modality | Target GPU & Preset | Licence |
|---|---|---|---|---|
| image | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` (`ac0da2ff55fbe434795be0dce883042e4d49e2fc`) | Text-to-image `480×832` (9:16) | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | Apache-2.0 (check model card) |
| speech | `hexgrad/Kokoro-82M` (`f3ff3571791e39611d31c381e3a41a3af07b4987`) | Text-to-speech MP3 | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | Apache-2.0 (check model card) |
| video | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | Image-to-video `480×832` (9:16), 5 s | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | Apache-2.0 (check model card) |

Revisions are copied from the course `config/models.yaml`. Pin the video revision before the final run.

## 4. Pipeline and Quality Checks
Brief -> Planner (LLM, Token Factory) -> GPU tools -> Judge -> Object Storage.
1. **Plan (llm):** JSON with `copy`, `image_prompt`, `speech_text`, `motion_prompt`, validated against `copy_schema`.
2. **Keyframe (image) + vision judge (PASS | RETRY | WEAK):** retries up to the course cap, stops before video on WEAK.
3. **Speech (Kokoro):** only after the keyframe passes.
4. **Video (async Job, sampled 10 records):** only for records whose keyframe passed. Tickets persist job state so a killed run resumes.
- **Acceptance criteria enforced by the judge (see `rubric.yaml`):**
  1. The product type and every `must_show` item are clearly visible, with the product as the main subject.
  2. No readable text, letters, logos, watermarks or real brand names, and nothing from `must_not`.
- **Extra deterministic check (course `worker/checks.py`):** PNG, MP3 and MP4 validity at $0.
- **Golden set:** 30 to 40 generated keyframes labelled accept/reject by the shop owner; compare judge verdicts with her labels (Module 4.1).
- **SLO draft (set final numbers after Module 1 measurements):** success rate >= 90% accepted keyframes after retries; p95 time per asset and cost per accepted asset set from measured baselines; go/no-go in the final report.

## 5. Initial Budget Estimate
Same model stack and GPU as the course's holiday storybook example, so the course's measured baseline is used as a placeholder until we measure our own in Homework 1 (`[course baseline: gpu-l40s-a, $1.5484/h]`):
- 100 images (+20% retries) over 2 shard Jobs: ~$0.2280 fixed + ~$0.2281 marginal.
- 100 voice clips, 1 shard Job: ~$0.1042 fixed + ~$0.0809 marginal.
- 10 videos over 2 shard Jobs: ~$0.6212 fixed + ~$0.6774 marginal.
- **Total:** about $1.94, inside the $15 `run_budget_usd` set in `application.yaml`. Replace with own measurements.

## Run it
```bash
uv sync --extra dev
uv run mediafactory doctor --app examples/mediafactory/applications/cosmetics_ad
uv run mediafactory run   --app examples/mediafactory/applications/cosmetics_ad --run-id demo --fake   # offline walkthrough
uv run mediafactory batch --app examples/mediafactory/applications/cosmetics_ad --jobs 10              # dry-run plan and cost ceiling
```
Live runs need `TOKEN_FACTORY_API_KEY`, `NEBIUS_BUCKET_NAME` and the three endpoint URLs and tokens, plus `--confirm-create`.

## Known limits and open items
- Kokoro voices are English; the public capstone is in English.
- Diffusion models garble packaging text, so the application uses unbranded packaging and bans readable text.
- Verify `480×832` (9:16) output stability on `Wan-AI/Wan2.2-TI2V-5B-Diffusers` on L40S before the 10-video batch (keep `832×480` 16:9 as fallback if aspect distortion occurs).
- The `--fake` run uses deterministic fixtures, so it proves the control plane, not media quality.
- Add a mutation test for resume (kill a run, restart, no finished work redone) before submission.
