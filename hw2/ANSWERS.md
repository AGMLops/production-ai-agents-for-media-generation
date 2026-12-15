# HW2: answers

Run on 2026-12-14 via OpenRouter (`MEDIA_BACKEND=openrouter`, judge `z-ai/glm-5.3-flash`).
Results are saved in the notebook outputs.

## Homework form (Q1–Q6)

| Q | Answer | Where it comes from |
|---|---|---|
| Q1 | **3** | `03-gpu-tools.ipynb`, section 1: `start_endpoint` → `generate_image` → `stop_endpoint` |
| Q2 | **4** | section 2: the first call with 6 prompts is refused by `ModelRetry` (no Job starts); the agent retries with 4 → `len(options) = 4` |
| Q3 | **$0.03** | Job time from lesson 2.3 (210 s for 4 images on spot H100): 210 / 3600 × 2.07 / 4 = $0.030. OpenRouter cannot measure it (no H100: $0.015 per image) |
| Q4 | **2** | `04-judge-loop.ipynb`, Q4 cell: `02-first-image` PASS, `h100_k01_illustration` PASS (its signature is text, and text was removed from the brief), `2b_gift_under_stars` RETRY (a child's face) |
| Q5 | **15** | Q5 cell: all 15 verdicts match `CASES` |
| Q6 | **2** | Q6 cell: 2 reviews (both RETRY), the second batch is refused, `card.clips` is empty: no video |

Cleanup: on OpenRouter no GPU runs; the 03 cleanup cell printed `no agent-... Endpoint left`.

## Learning questions in the notebooks (🤔)

**03: section 1 (Endpoint)**
- In the ideal case, how many tool calls? 3: start, generate, stop.
- What if the agent forgets to start the Endpoint first? `generate_image` raises `ModelRetry`, the agent calls `start_endpoint` and then generates again, so there are more calls (4 or more).
- Why use `finally` instead of trusting the agent? The agent can forget to stop the Endpoint, or the run can crash. An Endpoint bills while it is RUNNING, so the code guarantees it gets stopped.

**03: section 2 (Job)**
- What happens to the first call with 6 prompts? It is refused with `ModelRetry` before any Job starts, so it costs nothing.
- What does the agent do after the `ModelRetry`? It cuts the list to at most 4 prompts and calls the tool again.
- How many images end up in `options`? 4.
- Q3: how many seconds does the Job take in the lesson? 210 s, and 202 s of that is the start and model load. That is why one Job with 4 images is much cheaper per image than 4 Endpoint runs (an Endpoint run is about $0.15 per image).

**04: section 2 (testing the judge)**
- What breaks the brief in each image?
  - `2b_gift_under_stars`: a child with a face, the telescope is held in the air, no tree, no presents.
  - `h100_k01_illustration`: a readable artist signature in the corner, which counts as text.
  - `02-first-image`: meets the brief.
- Which judge model is best? `glm-5.3-flash`: 3/3 right, 0 false acceptances, fewest tokens. `minimax` falsely accepted `h100_k01` (it missed the signature).
- Q5: what does each answer mean? 15/15 means the judge is stable on these images. 9 or 12 would mean it is not reliable enough to decide alone.
- Q6: how many images are in the first replay batch? 2. The judge reviews each of them once, so there are 2 reviews. Neither passes, `gate()` blocks the video, and no clip is made.

**04: section 4 (full loop, `Card()` with 2 batches)**
- The path:
  1. batch 1;
  2. 2 × RETRY;
  3. batch 2 with new prompts;
  4. `02-first-image` gets PASS;
  5. `generate_video`;
  6. clip `h100_k01_clip.mp4`.

**05: Cosmetics Ad Studio (Learning in Public)**
- What is in `c001`, `c006` and `c011`?
  - Must show:
    - c001: lip balm tin, marble shelf, folded towel;
    - c006: glass dropper bottle, marble shelf, folded towel;
    - c011: soft cream tube, marble shelf, folded towel.
  - Must not show: brand names, logos, readable text, faces, before/after skin, health claims.
- What is the ideal call sequence for one product? `generate_keyframe_options` → `review_image` × 2 → `approve_for_video`.
- What is the most images per product? 2 options × 2 batches = 4.
- What if both images in batch 1 get RETRY? The agent rewrites the prompts using the judge's `fix` and makes batch 2. If that also fails, it explains why there is no keyframe.
- What actually happened: all 6 images got PASS in the first batch, and 3 keyframes were approved. Cost: 6 images × $0.015 = $0.09.
- Caught or missed, for the post: the judge caught nothing, because everything passed. Check the gallery for tiny letters on the lids or reflections. A missed one like that is your "judge missed" example. Otherwise write "the judge passed all 6, and the prompts with 'blank unbranded packaging' worked".
- Break-even: about 8.7 images per batch. For 100 products, 100 × $0.015 = $1.50 on the API, against about $0.114 + 100 × $0.0019 ≈ $0.30 for one Nebius L40S Job, so the Job is cheaper at that scale.

## Still to do yourself

1. Commit and push the notebooks with outputs (to get the "My code" link).
2. Write and publish the post (template at the end of `05-cosmetics-ad-agent.ipynb`), with no keys in it.
3. Submit the form before **2026-12-14 23:59 UTC**: https://datatalks.club/courses/production-ai-agents-generative-media/2026/homework/module2
