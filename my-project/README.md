# My Capstone Project — Production AI Agents for Generative Media (2026 Cohort)

This directory contains the active **Research Track** capstone plan and engineering workspace, plus a frozen fixture retained for Homework 2 reproducibility.

## Active Project (Research Track — 24 pts)

**Topic:** *Mask-Locked Vehicle Background Replacement & Studio Lighting Synthesis*  
**Goal:** Controlled A/B/C experiment on 40 diverse public vehicle photographs comparing (A) CV cutout + static backdrop paste, (B) unconstrained prompt-driven background replacement on Nebius Serverless AI, and (C) mask-locked hybrid foreground preservation + generative studio background & ground-shadow synthesis on Nebius Serverless AI, evaluated with Module 4 Golden Set human labels, calibrated VLM Judge, MLflow traces, and an explicit SLO.

### Technical Planning Documents
- [01 — Course Concepts & Technical Architecture](plans/01-course-concepts-and-architecture.md) — Synthesis of Modules 1–4, reference pipeline architecture, and Standard vs. Research Track comparison.
- [02 — Research Experiment Design](plans/02-research-experiment-design.md) — Hypotheses (H1/H2), frozen 40-image dataset stratification, A/B/C arms, Roboflow + Nebius Serverless AI + Hugging Face stack, evaluation rubric, MLflow metrics, and execution schedule.
- [03 — Technical PRD & Provider Architecture (ADR-001)](plans/03-prd-and-provider-architecture-adr.md) — Dual-mode Exterior + Interior specification and verified 4-track compute audit (Nebius Serverless AI / Token Factory, OpenRouter image-to-image API, Hugging Face ZeroGPU / Inference, and Roboflow segmentation).
- [04 — Prompt Lab Architecture](plans/04-prompt-lab-architecture.md) — Standalone versioned prompt engineering module (`prompt_lab/`), model/run traceability, and structured human + VLM evaluation leaderboard.

## Directory Layout

| Path | Status | Purpose |
|---|---|---|
| [`plans/`](plans/) | **Active** | Technical architecture, PRD/ADR, Research experiment design, and Prompt Lab spec |
| `vehicle_bg_benchmark/prompt_lab/` *(upcoming)* | **Next milestone** | Versioned Exterior/Interior prompts (`v1.yaml`, `v2.yaml`), multi-model runs, human + VLM evaluation, and comparison leaderboard |
| `vehicle_bg_benchmark/` *(upcoming)* | **Next milestone** | Reproducible experiment code, frozen dataset manifest, Nebius Spot Job workers, Golden Set evals, MLflow traces, and SLO report |
| [`cosmetics_ad/`](cosmetics_ad/) | **Frozen (HW2 fixture)** | Synthetic 100-record dataset and config kept intact so [`hw2/05-cosmetics-ad-agent.ipynb`](../hw2/05-cosmetics-ad-agent.ipynb) and [`hw2/openrouter_backend.py`](../hw2/openrouter_backend.py) remain reproducible |
