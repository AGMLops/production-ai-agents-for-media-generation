# Homework 2: Media Agent (OpenRouter Dev + Nebius Prod)

Working folder for [Homework 2](../cohorts/2026/homework/02-multi-agent-media-workflows/homework.md) (Module 2: lessons 2.3 & 2.4 + Cosmetics Ad Studio Learning in Public).

## Files

- `03-gpu-tools.ipynb` — Q1–Q3 (Endpoint & Job tool lifecycle; runs on OpenRouter API by default, or Nebius with `MEDIA_BACKEND=nebius`)
- `04-judge-loop.ipynb` — Q4–Q6 (VLM Image Judge with exact course models `z-ai/glm-5.3-flash`, `minimax/minimax-m3.1-flash`, `nvidia/nemotron-3.5-super-vl`)
- `05-cosmetics-ad-agent.ipynb` — Learning in Public: live vertical `480×832` (9:16) Cosmetics Ad Studio agent + VLM judge on `my-project/cosmetics_ad`
- `agent_utils.py`, `gen.py`, `openrouter_backend.py` — dual-mode OpenRouter / Nebius helpers and cost tracking
- `gpu_utils.py`, `job_gen.py` — original Module 2.3 Nebius GPU helpers
- `judge-fixtures/` — test images and clip for 2.4
- `.env` — local secrets (gitignored; copied from `.env.example`)

## Quickstart (OpenRouter)

1. Put your `OPENROUTER_API_KEY` into `hw2/.env` (default image model: `black-forest-labs/flux.2-klein-4b`, ~$0.014/image).
2. Start JupyterLab from the repo root:
   ```bash
   uv run jupyter lab hw2
   ```
3. Run `03-gpu-tools.ipynb` (Q1–Q3), `04-judge-loop.ipynb` (Q4–Q6), and `05-cosmetics-ad-agent.ipynb` (Learning in Public).

## Switching to Nebius Serverless AI

Set `LLM_PROVIDER=nebius`, `MEDIA_BACKEND=nebius`, `NEBIUS_API_KEY`, and `BUCKET` in `hw2/.env`, then run the **Clean up** cell after Q1–Q3 and verify:
```bash
nebius ai endpoint list
nebius ai job list
```
