# Capstone Proposal: Daily Political News Sticker Factory

One cartoon Telegram sticker per day, generated from that day's political headline.
HW1 is the first measured run: 10 days generated in one run, prompts in [`../hw1/stickers.json`](../hw1/stickers.json).

## 1. Problem and User
- **Who is the user or audience?** Telegram users who send political meme stickers in group chats. They want a fresh sticker that reacts to *today's* news, not last year's memes.
- **What personalized media asset set does each run produce, and why does it matter?** For each day (record): a static cartoon caricature sticker (512×512 PNG/WEBP, transparent background) and a short voiced one-liner (OGG voice message). For a 10-day sample: an animated video sticker (WEBM, ≤3 s). Making a timely, on-style sticker by hand takes an illustrator hours; the factory does it every day in minutes, at a known cost per accepted sticker.

## 2. Input Records (`JSONL`)
- **Dataset source:** my own records: one political headline per day, collected from public news outlets, with the source URL. No private personal data.
- **Schema:** `id` (date, `YYYY-MM-DD`), `headline`, `source_url`, optional `scene` (filled in by the planner when empty).
- **Target batch size for the capstone:** 100 days for image + voice, 10 sampled days (`seed=42`) for video.

## 3. GPU Media Models (At Least Two Modalities)
| Role | Exact Model ID & Revision | Modality | Target GPU & Preset | Licence Link |
|---|---|---|---|---|
| Model 1: sticker | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` (revision: TODO pin) | Text-to-image | `gpu-l40s-a` (`1gpu-8vcpu-32gb`), preemptible | [Apache-2.0](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/blob/main/LICENSE) |
| Model 2: voice line | `hexgrad/Kokoro-82M` (revision: TODO pin) | Text-to-speech | `gpu-l40s-a` (`1gpu-8vcpu-32gb`), preemptible | [Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M) |
| Optional Model 3: animated sticker | `Wan-AI/Wan2.2-I2V-A14B` (revision: TODO pin) | Image-to-video | TODO: check GPU in Module 2/3 | [Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B) |

The voice uses a stock Kokoro narrator voice. It does not imitate any real person's voice.

## 4. Pipeline & Quality Checks
- **Brief → Planner (LLM) → GPU Tools → Judge/Checks → Object Storage:** daily headline → LLM writes a one-line cartoon scene + a short voice line (satire, no fake quotes) → Sana draws the sticker from a fixed style prefix + scene → judge checks it → background removed, resized to 512×512, date caption added → Kokoro voices the line → assets + metadata saved to Object Storage → (later) posted to the Telegram pack.
- **Which step runs asynchronously?** The video step: Wan2.2 I2V runs as a GPU Job per 10-day sample, tracked by job ID with resume. The 100-day backfill runs as sharded Jobs.
- **Two observable acceptance criteria the judge/check will enforce before accepting an asset:**
  1. The scene's key object from the headline (e.g. golden shovel, giant scissors, flooded golf green) is clearly visible, and the image is a cartoon caricature, not photorealistic.
  2. The sticker has a plain background that cuts out cleanly (≥ 90% of border pixels near-white) and no garbled readable text or watermark.

## 5. Initial Budget Estimate (Using the Lesson 1.5 Cost Model)
Numbers below use the course's Module 1 L40S baseline from the proposal template; replace them with my own HW1 measurements once the run is done.

- **GPU hourly rate:** `gpu-l40s-a` at `$1.5484/h` (`$0.0004301/s`), course baseline. TODO: my preemptible rate and date from https://nebius.com/prices
- **Marginal cost per asset (`c = rate × t_gen`):**
  - sticker: `$0.0004301 × 4.42 s ≈ $0.0019` (baseline; TODO: my HW1 median)
  - voice: `$0.0004301 × 1.88 s ≈ $0.0008`
  - video: `$0.0004301 × 157.49 s ≈ $0.0677`
- **Fixed startup + load overhead per worker run (`F`):** image `$0.1140`, speech `$0.1042`, video `$0.3106` (baseline)
- **Estimated total for the capstone batch (100 stickers + 100 voice + 10 videos, +20% retries):** about `$2`, well within a `$5` run budget.

## Notes
- Satire only: cartoon caricature style, no realistic fake photos, no fabricated quotes, and no sexual or violent content.
- Every sticker keeps its `source_url`, so each joke can be traced back to a real headline.
