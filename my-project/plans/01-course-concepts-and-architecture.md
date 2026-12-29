# Course Concepts & Production Media Agent Architecture (Modules 1–4)

> **Purpose:** Technical architectural synthesis of *Production AI Agents for Generative Media* (DataTalks.Club × Nebius, 2026 Cohort) and reference design for the Research / Capstone project.

---

## 1. Core Technical Concepts Learned (Modules 1–4)

### Module 1 — Consistent Media Generation on Serverless GPUs (*Make it work*)
* **Serving vs. Batch execution:**
  * **Endpoints (Serving):** Persistent HTTP workers billed while `RUNNING`; suitable for interactive single-request latency, requiring explicit teardown/autostop to avoid idle spend.
  * **Jobs (Batch):** Ephemeral containerized GPU runs that boot, mount S3-compatible Object Storage, process a shard of records, persist artifacts + timings, and terminate cleanly.
* **Compute cost model (Lesson 1.5):**
  $$\text{Total Cost}(N) = F_{\text{startup+load}} + c_{\text{gen}} \cdot N$$
  * $F = r_{\text{gpu}} \cdot (t_{\text{startup}} + t_{\text{load}})$ — fixed per-worker overhead (container start + model weights load into VRAM).
  * $c_{\text{gen}} = r_{\text{gpu}} \cdot t_{\text{gen}}$ — marginal generation cost per output asset.
  * Batching multiple records per Job amortizes $F$ and reveals the compute break-even volume vs. per-call inference APIs.
* **Reproducibility:** Pin exact model repository IDs, revisions, Docker base images, random seeds, and GPU presets (`gpu-l40s-a`, `gpu-h100-sxm`).

### Module 2 — Multi-Agent Media Workflows (*Make it intelligent*)
* **CPU Orchestrator, GPU Models as Typed Tools:** Keep planning and control flow (PydanticAI + OpenAI-compatible LLM) on CPU; invoke GPU models (segmentation, image generation, TTS, video) as typed tools.
* **Lifecycle safety:** Enforce GPU resource teardown in deterministic host code (`try/finally`, timeouts, cleanup checks) so failed agent runs never leak idle GPU billing.
* **Generate → Evaluate → Regenerate loop:**
  * Route generated artifacts through an independent **VLM Judge** returning a structured verdict (`pass`/`fail`, per-criterion booleans, revision notes).
  * Enforce quality gates and bounded retries (`max_retries <= 2`) in code before passing assets downstream.

### Module 3 — Batch Media Generation at Scale (*Make it scale*)
* **Parallel sharding:** Split large input sets into Job shards matching available Spot GPU quota.
* **Spot GPUs & Interruption Recovery:**
  * Submit Jobs with `--preemptible --follows-spot-price` and explicit `--timeout`.
  * Write each completed artifact immediately to S3 Object Storage.
  * On interruption/cancellation, compute the remaining unfinished IDs from existing valid outputs (and SHA-256 file fingerprints) and schedule a replacement Job for **missing IDs only** — verifying **0 redraws**.
* **Cost per *accepted* asset:**
  $$\text{Cost per Accepted Asset} = \frac{\text{Total GPU Cost (incl. interrupted runs + retries)} + \text{Judge Inference Cost}}{\text{Accepted Assets}}$$
* **Run Guardrails (Lesson 3.4):** Enforce pre-launch and mid-run checks on max budget, wall-clock deadline, and minimum judge pass rate.

### Module 4 — Evaluation, Observability & Production (*Make it production-ready*)
* **Golden Set & Judge Calibration (Lesson 4.1):**
  * Manually label a representative Golden Set (20–40 inputs) on explicit content and visual-consistency criteria.
  * Measure human–judge agreement and false-pass rate before relying on automated evaluation.
* **Optional Style Fine-Tuning + Regression Gate (Lesson 4.2):**
  * Train a lightweight LoRA style adapter on a curated reference set and accept it **only if it clears a multi-axis regression gate** (style gain without prompt/subject degradation and within a latency ceiling, e.g., `< +20%`).
* **Tracing with MLflow (Lesson 4.3):**
  * Record per-item latency, retry count, judge verdicts, VRAM, and compute cost to report **Success Rate**, **p95 Latency per Asset**, and **Cost per Accepted Asset**.
* **Production Readiness & Go/No-Go (Lesson 4.4):**
  * Evaluate the measured run against an explicit **SLO**, complete the technical readiness checklist (recovery, safety, licenses, AI-content marking), and document a clear **Go / No-Go** engineering decision.

---

## 2. Technical Reference Architecture

```mermaid
flowchart TB
    subgraph Inputs["1. Reproducible Input Layer"]
        DATA["Frozen Public Benchmark Dataset<br/>(N=40 diverse vehicle images + manifest.csv)"]
        CFG["Pinned Experiment Config<br/>(Model revisions, seeds, rubric v1, SLO)"]
    end

    subgraph Orchestrator["2. CPU Control & Evaluation Layer"]
        RUN["CLI / Notebook Experiment Runner<br/>(Deterministic A/B/C harness + resume)"]
        AGENT["PydanticAI Media Agent<br/>(Prompt planner + bounded retry loop)"]
        JUDGE["Calibrated VLM Judge + Deterministic Checks<br/>(Identity, Edges, Shadow, Style criteria)"]
    end

    subgraph Compute["3. Hybrid CV & Serverless GPU Layer"]
        CV["CV Segmentation Worker (Roboflow / OSS Inference)<br/>Foreground vehicle instance mask + ground-contact mask"]
        GPU["Nebius Serverless AI (Spot GPU Jobs)<br/>Mask-locked background synthesis, relighting & optional LoRA"]
        HUB["Hugging Face Hub & Spaces<br/>Model/dataset pinning, Inference API judge, interactive A/B demo"]
    end

    subgraph Observability["4. Storage & Module 4 Observability"]
        S3["S3 Object Storage<br/>Inputs, Masks, Arm A/B/C outputs, SHA-256 fingerprints"]
        MLF["MLflow Tracking & Traces<br/>Success rate, p95 latency, peak VRAM, $/accepted image"]
        GATE["Golden Set + SLO Gate<br/>Engineering Go / No-Go Report"]
    end

    DATA --> RUN
    CFG --> RUN
    RUN --> AGENT
    AGENT --> CV
    CV --> S3
    AGENT --> GPU
    GPU --> S3
    HUB -.->|Weights & VLM eval| GPU
    HUB -.->|VLM Judge API| JUDGE
    S3 --> JUDGE
    JUDGE -->|Fail + revision (<=1 retry)| AGENT
    JUDGE -->|Verdict + scores| MLF
    AGENT --> MLF
    MLF --> GATE
```

---

## 3. Capstone Track Comparison: Standard (22 pts) vs. Research (24 pts)

| Criterion | Standard Track (max 22 pts) | Research Track (max 24 pts) |
|---|---|---|
| **Primary objective** | Full end-to-end multimodal production pipeline | Controlled A/B experiment answering a focused media-generation question |
| **Modalities** | ≥ 2 of 3 (Image + Audio or Image + Video) | ≥ 1 modality (e.g., Image background & lighting synthesis) |
| **Dataset / Batch** | 100 image + audio records (or 10 video) | Diverse, justified sample (e.g., 40 images spanning angles, lighting, and backgrounds) |
| **Nebius Serverless AI** | Required for full batch | Required (**2 pts** criterion: media generation Jobs/Endpoints on Nebius) |
| **Scoring structure** | 11 criteria × 2 pts = 22 pts | 5 experiment criteria × 4 pts + Nebius (2 pts) + Sharing (2 pts) = 24 pts |
| **Fit for Vehicle Mask-Locked Synthesis** | Possible by adding TTS/video modalities | **Optimal fit:** directly isolates CV-masking + generative relighting effects with strict A/B controls and Module 4 evals |
