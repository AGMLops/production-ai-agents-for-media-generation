# Research Project Technical Design: Mask-Locked Vehicle Background Replacement & Studio Lighting Synthesis

> **Track:** Research Track (max 24 points) — *Production AI Agents for Generative Media (2026 Cohort)*  
> **Target Deadlines:** Attempt 0 — **Mon 11 Jan 2027, 23:00 UTC** (Fallback: Attempt 1 — **Mon 18 Jan 2027, 23:00 UTC**)  
> **Scope:** Pure technical evaluation comparing CV mask-locked generative background synthesis against naive compositing and unconstrained image-to-image editing.

---

## 1. Technical Problem, Question & Hypothesis

Replacing cluttered outdoor backgrounds in vehicle photographs with a consistent studio environment exposes a fundamental trade-off between **subject fidelity** and **photometric realism**:

1. **Naive segmentation + static compositing** preserves 100% of foreground vehicle pixels, but yields unrealistic lighting, mismatched reflections, harsh edges around mirrors/glass, and missing tire contact shadows.
2. **Unconstrained generative image editing** produces cohesive studio lighting and ground shadows, but frequently hallucinates fine vehicle geometry (altering alloy wheels, headlights, grille patterns, body creases, or paint hue).

### Research Question
> **On a controlled benchmark of 40 diverse vehicle photographs, does a hybrid CV + Generative pipeline — locking foreground vehicle pixels with instance segmentation and conditioning Nebius Serverless AI GPU synthesis on the inverted + ground-shadow mask — improve human-validated visual acceptance while keeping compute cost per accepted image below $0.03?**

### Testable Hypotheses
* **H1 (Fidelity + Realism):** Mask-locked hybrid synthesis (Treatment C) increases overall human-labeled acceptance rate by **≥ 25 percentage points** compared to both Baseline A (cutout + static backdrop paste) and Baseline B (unmasked prompt-driven background replacement), specifically achieving **≥ 95% foreground geometry/identity preservation**.
* **H2 (Compute Efficiency):** Running Treatment C as batched Spot GPU Jobs on Nebius Serverless AI (`gpu-l40s-a`) keeps **compute cost per accepted image ≤ $0.03** and **p95 generation latency ≤ 15 s/image**, with measured fixed-vs-marginal cost breakdown ($F + c \cdot N$).

### Engineering Decision Informed by This Experiment
The measured quality–latency–VRAM–cost frontier determines whether foreground pixel locking + mask-guided shadow synthesis is strictly superior to end-to-end generative editing for fidelity-critical image pipelines, and whether adding a Module 4.2 LoRA style adapter clears a strict regression gate.

---

## 2. Controlled Experimental Matrix (Same 40 Frozen Inputs)

All arms execute over the exact same frozen dataset of **40 public/CC0 vehicle photographs** stratified across:
* **4 viewpoints:** front-3/4, side profile, rear-3/4, front straight
* **Lighting/backgrounds:** bright outdoor sun, overcast parking lot, cluttered street, indoor garage
* **Paint & surface types:** dark metallic, white/silver, bright saturated colors, reflective glass

| Arm | Technical Pipeline | Variable Isolated | Known Trade-off |
|---|---|---|---|
| **Baseline A (CPU Cutout + Paste)** | Instance segmentation mask (Roboflow / OSS `inference`) → alpha cutout → paste onto static neutral studio backdrop + soft Gaussian ground shadow | Zero generative GPU cost; 100% foreground pixel fidelity floor | Flat lighting, weak contact shadow, cutout halo artifacts |
| **Baseline B (Unmasked GenAI)** | Direct image-to-image / prompt-driven studio background replacement on **Nebius Serverless AI** without foreground pixel lock | Full generative lighting & shadow coherence | Risk of hallucinated rims, badges, headlights, or paint shift |
| **Treatment C (Mask-Locked Hybrid — Primary Hypothesis)** | 1. Instance segmentation mask (vehicle polygon + wheel ground band)<br>2. Lock foreground vehicle pixels; dilate outer boundary + tire-contact shadow zone<br>3. **Nebius Serverless AI** Spot GPU Job: mask-guided studio background + realistic floor shadow & ambient reflection synthesis<br>4. Deterministic edge check + calibrated **VLM Judge** (max 1 retry) | Isolates effect of explicit foreground pixel lock + targeted shadow zone on fidelity vs. realism | Slightly higher orchestration complexity; boundary blending at glass/antennas |
| **Optional Treatment D (+ Style LoRA Gate)** | Treatment C + Studio Style LoRA trained via Lesson 4.2 workflow | Tests whether LoRA improves cross-image studio consistency without violating a `< +20%` latency regression gate | Potential overfitting or render-time overhead |

---

## 3. Technical Stack & Reproducibility

| Component | Tool / Platform | Technical Purpose |
|---|---|---|
| **Core GPU Compute (Mandatory)** | **Nebius Serverless AI** (Spot `gpu-l40s-a` / `gpu-h100-sxm` Jobs) | Executes Baseline B, Treatment C, and optional LoRA runs; records `t_startup`, `t_load`, `t_gen`, peak VRAM, and Spot cost |
| **Object Storage** | S3-compatible Bucket | Stores frozen inputs, binary masks, Arm A/B/C outputs, `timings.json`, and SHA-256 fingerprints |
| **CV Segmentation** | **Roboflow** (Workflow API / open-source `inference` Docker container) | Produces reproducible vehicle instance segmentation polygons and wheel-contact bounding masks |
| **Model Hub, Judge & Demo** | **Hugging Face Hub / Inference Providers / ZeroGPU Spaces** | Pinned open-weights revisions, VLM Judge evaluation calls, public reproducible dataset mirror, and interactive A/B/C visual comparison Space |
| **Observability & Evals** | **MLflow** + Module 4 evaluation scripts | Logs per-image traces, success rate, p95 latency, human–judge agreement (`evals.json`), and SLO checks |

---

## 4. Evaluation Rubric & Metrics (Module 4)

### A. Human-Labeled Golden Set & VLM Judge Calibration (Lesson 4.1)
Every output image is evaluated on **4 binary criteria** (image is **Accepted** only when all 4 pass):
1. **`identity_preserved`:** Vehicle geometry, rims, grille, headlights, badges, and paint color match the input image with zero hallucinations.
2. **`clean_edges`:** Windows, side mirrors, antennas, and wheel arches show no background bleed or harsh cutout halos.
3. **`realistic_shadows`:** Ground contact shadows under all visible tires and floor reflections match the studio lighting direction.
4. **`consistent_studio_style`:** Clean, neutral studio floor and backdrop without visual artifacts or extraneous objects.

We manually label the Golden Set (30–40 outputs across arms), run the VLM Judge on the same images, and report:
* Overall **Human–Judge Agreement (%)**
* **False-Pass Rate (%)** (judge marks `pass` when human marks `fail`)
* Per-arm **Acceptance Rate (%)**

### B. Resource & Performance Metrics (Lessons 1.5, 3.3, 4.3)
Logged to MLflow (`trace_metrics.json`) for every arm:
* Median and **p95 latency per image** (segmentation + GPU synthesis + judge)
* **Peak GPU VRAM (GB)**
* **Fixed overhead ($F$) vs. marginal compute cost ($c_{\text{gen}}$)**
* **Compute cost per raw image** vs. **compute cost per accepted image** (including retries)

### C. Technical SLO & Go / No-Go Criteria (Lesson 4.4)
* Foreground Identity Preservation: **≥ 95%**
* Overall Human/Calibrated Judge Acceptance Rate: **≥ 85%**
* p95 End-to-End Image Latency: **≤ 15 s**
* Compute Cost per Accepted Image (Nebius Spot): **≤ $0.03**

---

## 5. Technical Execution Schedule

| Phase | Target Dates | Engineering Deliverables |
|---|---|---|
| **Phase 1: Benchmark Dataset & Masks** | Dec 29 – Dec 31 | Curate 40 CC0 vehicle photos with attribution manifest; run segmentation worker; persist masks + SHA-256 hashes to S3 |
| **Phase 2: Controlled A/B/C Runs on Nebius** | Jan 1 – Jan 4 | Build reproducible Docker worker; run Arm A (CPU), Arm B (unmasked GPU), and Arm C (mask-locked GPU) on Nebius Serverless AI Spot Jobs; collect timings & peak VRAM |
| **Phase 3: Golden Set, Judge & MLflow** | Jan 5 – Jan 7 | Complete human labeling (`labels.csv`), calibrate VLM Judge (`evals.json`), log MLflow traces (`trace_metrics.json`), generate SLO & cost report |
| **Phase 4: Reproducibility & Submission** | Jan 8 – Jan 11 | Deploy interactive visual comparison Space, verify clean rerun instructions, publish technical write-up, submit **Research Attempt 0** (by **Mon 11 Jan 23:00 UTC**) |
| **Phase 5: Optional LoRA Gate & Peer Reviews** | Jan 12 – Jan 18 | Optional Lesson 4.2 LoRA ablation; complete 3 assigned peer reviews by **Mon 18 Jan 23:00 UTC** |
