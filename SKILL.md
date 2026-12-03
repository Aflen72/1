---
name: rigorous-literature-review
description: >-
  Conduct rigorous, domain-agnostic academic literature retrieval, citation snowballing,
  reference verification, multi-gate screening, full-text mechanism extraction, and
  bidirectional bias-resistant novelty analysis across any research field. Use whenever
  the user asks to search for related work, build search queries, trace citations
  (backward/forward snowballing), verify references/DOIs, identify baselines or
  competitors, dissect paper PDFs or full-text methodologies, compare multiple papers,
  evaluate novelty or research gaps, run a Reviewer #2 novelty stress-test, or structure
  a Related Work section (包括文献检索、相关工作调研、找竞品或基线、引文滚雪球、文献真伪核验、
  论文精读拆解、跨文献方法对比、创新性评估、审稿人反驳压力测试、提炼研究空白及撰写 Related Work 框架).
---

# Rigorous Literature Review & Novelty Positioning

A structured, evidence-grounded five-stage workflow for academic literature discovery, full-text mechanism dissection, multi-dimensional comparison, and bias-resistant novelty judgment across any research domain.

## Language & Interaction Policy

- Match the user's language in all outputs (e.g., respond in Chinese when the user writes in Chinese while preserving standard English academic terms such as *ablation*, *domain shift*, *inductive bias*, *zero-shot*).
- **Start at the user's current stage**: Identify which stage matches the user's request and begin directly there rather than forcing all five stages at once.
  - Idea / research framing without clear boundaries → **Step 1**
  - Search strategy, finding baselines/competitors, citation snowballing → **Step 2** (verify Step 1 constraints briefly first if missing)
  - Filtering a candidate paper list or rapid `L1` abstract scouting → **Step 3** (+ **Exploratory Hypothesis Brief** when the user wants early directional feedback before full-text reading)
  - Reading / dissecting one paper or local PDF → **Step 4**
  - Comparing multiple papers, assessing novelty, Reviewer #2 stress-test, drafting Related Work → **Step 5**
  - Checking whether a bibliography or paper list contains fabricated/mismatched citations → Run **`scripts/verify_citations.py`** directly.
- **Balance Divergent Thinking & Rigorous Analysis**: Research requires both creative hypothesis generation and disciplined falsification. Never withhold useful directional insights simply because full-text PDFs are not yet loaded — instead, **mark the epistemic boundary explicitly**:
  - At **`L1` (Abstract-Only / Early Ideation)**, you may provide an **Exploratory Hypothesis Brief** clearly tagged `[L1 初步假说 · 待全文证伪]` / `[L1 Exploratory Hypothesis — Pending Full-Text Falsification]` covering: (1) tentative scoop/collision-risk radar, (2) 1–3 promising differentiation angles or Track B cross-domain sparks, and (3) the Top 2–3 must-read PDFs with exact verification questions to check in their Methods/Ablations.
  - At **`L3` (Verified Full Text)**, switch to full **Rigorous Audit Mode** (Step 5) for definitive Q1–Q4 positioning and Reviewer #2 stress-testing.

## Six Bidirectional Anti-Bias Guardrails

Enforce all six guardrails across every stage — balancing **anti-false-negative** (never unfairly killing valid novelty) with **anti-false-positive** (never sycophantically over-validating weak novelty):

1. **Decouple retrieval from judgment**: Never declare a paper "the strongest competitor" or claim it "invalidates novelty" during search (Step 2) or abstract screening (Step 3).
2. **Prevent abstract-only hallucination & enforce Evidence Tiers**: Base methodological claims strictly on provided Methods, Experiments/Ablations, and Limitations. Whenever full text is absent, explicitly mark `[缺少正文细节，无法判定]` / `[Missing full-text detail — cannot determine]`. Label every paper with its Evidence Tier (`L0` Metadata, `L1` Abstract, `L2` Partial Full-Text, `L3` Verified Full-Text + Ablations).
3. **Reject modular reductionism**: Never dismiss a method as "lacking novelty" merely because it combines known components ("A + B"). Analyze what mathematical, physical, optimization, statistical, or engineering barrier prevented prior work from combining them effectively.
4. **Enforce time and domain anchors**: Evaluate each paper against contemporary baselines from its publication period, and never use unconstrained general-domain SOTA methods to dismiss constrained vertical-domain research.
5. **No unverified citations**: Never fabricate titles, authors, venues, years, DOIs, or ablation metrics from memory. Ground literature discovery via bundled retrieval/verification scripts (`scripts/search_papers.py`, `scripts/snowball_citations.py`, `scripts/verify_citations.py`) or live web search, and explicitly distinguish arXiv preprints from peer-reviewed published versions.
6. **Counter sycophancy via Reviewer #2 Stress-Test & Confidence Ceilings**: Never conclude an idea has "strong novelty" without attempting a steelman falsification against the closest Q1 competitors, hidden equivalences, and recent preprints. If **any** Q1 competitor remains below Evidence Tier `L3`, the novelty verdict MUST remain `PROVISIONAL` until full-text inspection is completed.

## Persistent Review Workspace

For multi-paper or multi-turn reviews, maintain a structured workspace so cards and verification status survive across sessions. Initialize or inspect progress with:

```bash
python scripts/init_review_workspace.py init --dir ./lit-review/<topic-slug> --topic "<Research Topic>"
python scripts/init_review_workspace.py status --dir ./lit-review/<topic-slug>
```

Workspace layout:
- `anchor.md` — Step 1 Domain Constraint Anchor Card
- `candidates.json` & `candidates.md` — Step 2 verified Track A/B & snowballed candidate pool
- `screening.md` — Step 3 Three-Gate screening log & reading priority queue
- `cards/<citation-key>.md` — Step 4 per-paper 7-section Full-Text Mechanism Cards
- `synthesis.md` — Step 5 Comparison Matrix, Q1–Q4 Map, Novelty Audit, Reviewer #2 Stress-Test & Related Work Blueprint

> For quick single-turn tasks (e.g., dissecting one paper pasted in chat), respond directly without forcing workspace creation unless the user asks to save artifacts.

---

## Five-Stage Workflow

### Step 1: Build a Domain Constraint Anchor Card

Lock down research boundaries before searching or judging to prevent keyword drift into unconstrained general domains. Gather concisely if missing:

1. **Domain & Specific Task**: Exact discipline, task formulation, input/output modality, and target operating scale.
2. **Domain Hard Constraints**: Physical, data, label, privacy, compute/latency, distribution-shift, or safety constraints under which generic SOTA methods break.
3. **Existing Domain Bottlenecks**: Concrete failure modes of current mainstream baselines in this domain.
4. **Core Proposed Angle**: Which assumption, constraint, or mechanism the user aims to change (and **Explicit Out-of-Scope** boundaries).

Use the Anchor Card template in [references/templates.md](./references/templates.md#1-domain-constraint-anchor-card) and save to `anchor.md` when using a workspace.

### Step 2: Dual-Track Layered Retrieval, Snowballing & Verification

Read [references/search-playbook.md](./references/search-playbook.md) when formulating discipline-specific queries or venue filters.

Split discovery into two strictly labeled tracks so cross-domain work is never confused with direct competitors:

- **Track A (In-Domain Precision Retrieval)**: Constrain queries to domain terminology, target venues, datasets/benchmarks, and hard constraints to locate true baselines solving the same problem class.
- **Track B (Cross-Domain Mechanism Retrieval)**: Relax domain words and query the abstract methodological mechanism to find transferable ideas or counterexamples. Always label as `Track B (Cross-Domain)`.

**Real Retrieval & Citation Snowballing**:
1. Run `scripts/search_papers.py` across free academic APIs (OpenAlex, arXiv, CrossRef, and optional Semantic Scholar) for Track A and Track B queries, automatically deduplicating preprints against peer-reviewed versions:
   ```bash
   python scripts/search_papers.py --query "<query>" --track A --year-from 2021 --limit 25 --merge-into ./lit-review/<slug>/candidates.json --out-md ./lit-review/<slug>/candidates.md
   ```
   *(If sandbox network access is unavailable, inform the user or run with web search / user-provided search exports, and clearly tag any unverified metadata.)*
2. Pick 2–4 key seed papers (1–2 classic baselines + 1–2 recent high-relevance papers) and run **backward + forward citation snowballing** to catch missed foundational assumptions and recent scoops:
   ```bash
   python scripts/snowball_citations.py --doi "<seed-doi>" --direction both --year-from 2020 --limit 30 --merge-into ./lit-review/<slug>/candidates.json --out-md ./lit-review/<slug>/candidates.md
   ```
3. Before presenting any manually added or remembered paper list, verify metadata against live registries:
   ```bash
   python scripts/verify_citations.py --input ./lit-review/<slug>/candidates.json
   ```

Output grouped queries, recommended venues/databases, and purely **factual candidate metadata** (title, year/venue, publication status, DOI/arXiv ID, Track A/B, provenance, problem tackled, surface overlap, domain-transfer barriers) — **zero novelty verdicts**.

### Step 3: Apply Three Screening Gates

Filter candidates before investing in full-text reading using three explicit gates (template in [references/templates.md](./references/templates.md#3-three-gate-screening-log)):

1. **Setting Compatibility Gate**: Do modality, task formulation, supervision regime, and hard constraints match `anchor.md`? Downgrade mismatches out of direct competitors.
2. **Transfer Failure Gate**: For any generic or Track B paper, explicitly state *which concrete step breaks or degrades* if applied verbatim under the Anchor Card's hard constraints.
3. **Evaluation Alignment Gate**: Do the paper's datasets, splits, and metrics reflect real deployment/evaluation requirements in the user's domain?

Assign every screened paper a disposition:
- `Must-Read Full-Text (Candidate Q1/Q2)` → Advance to Step 4
- `Reference-Only (Candidate Q3/Q4)` → Keep for inspiration / motivation counterexample
- `Excluded` → Record explicit gate failure reason

> **Early Scouting Shortcut (`L1` Exploratory Hypothesis Brief)**: If the user wants early directional feedback before downloading PDFs, append the optional `3B. Exploratory Hypothesis Brief` from [references/templates.md](./references/templates.md#3b-exploratory-hypothesis-brief-optional-l1-fast-scouting-output) tagged `[L1 初步假说 · 待全文证伪]`.

### Step 4: Single-Paper Full-Text Mechanism Card

Extract an objective factual card for **one paper at a time**. Do **not** make cross-paper rankings or final novelty verdicts in this step.

- **When given a local PDF**: First inspect its structure and extract Methods, Experiments/Ablations, and Limitations with page citations via:
  ```bash
  python scripts/extract_pdf_sections.py "<path/to/paper.pdf>" --toc-only
  python scripts/extract_pdf_sections.py "<path/to/paper.pdf>" --sections abstract,method,experiments,limitations,conclusion
  ```
- **When full text is missing**: Never infer equations, ablations, or failure modes from the abstract. Set `evidence_tier: L1` and fill missing items with `[缺少正文细节，无法判定]`.

Populate all **seven fixed sections** using [references/templates.md](./references/templates.md#4-single-paper-full-text-mechanism-card):
1. **Basic Info, Time Anchor & Evidence Tier** (`L0`–`L3`, verification status, preprint vs. published venue)
2. **Core Assumptions & Domain Constraints** (implicit prerequisites; relaxed vs. tightened vs. prior art)
3. **Bottleneck Attribution** (root technical cause the authors blame for contemporary failures)
4. **Core Mechanism** (exact math/algorithm/loss/architecture change; **mandatory degeneration test**: *if this core change is removed, which prior method does it degenerate into?*)
5. **Key Domain-Specific Failure Modes** (handling of the hardest confounders/edge cases from `anchor.md`)
6. **Empirical Evidence & Limitations** (what truly drives ablation gains, metric blind spots, compute/engineering cost, generalization tests, explicit failure boundaries)
7. **Anti-Marketing Audit (Claim vs. Mechanism)** (compare abstract/intro promises against actual mechanism changes and flag overclaiming)

Save to `cards/<citation-key>.md` when using a workspace.

### Step 5: Multi-Paper Comparison, Bidirectional Novelty Audit & Related Work Blueprint

Read [references/novelty-rubric.md](./references/novelty-rubric.md) and [references/templates.md](./references/templates.md#5-multi-paper-synthesis--novelty-audit-report) before generating Step 5 outputs.

- **Batching Guardrail**: Compare **5–15 cards per batch**. If more than 15 papers exist, cluster by methodological school first and synthesize per cluster before cross-cluster rollup.
- **Evidence Ceiling Check**: Run `python scripts/init_review_workspace.py status --dir <workspace>` (or audit cards manually). If any Q1 Direct Competitor is below `L3`, label the Novelty Audit `PROVISIONAL` and list the exact full-text reads required.

Produce **five structured sections** strictly grounded in extracted cards:

1. **Multi-Dimensional Comparison Matrix**: `[Paper & Year | Evidence Tier | Problem & Setting | Core Assumptions | Bottleneck Attribution | Core Mechanism Difference | Ablation & Failure Boundaries]`.
2. **Four-Quadrant Classification (Q1–Q4)**:
   - **Q1 (Direct Competitors)**: Same domain problem + similar mechanism/angle → Head-to-head mechanism & assumption differentiation.
   - **Q2 (Same-Domain Alternatives)**: Same domain problem + different mechanism/assumptions → Mainline baselines proving why our angle fits domain bottlenecks better.
   - **Q3 (Cross-Domain References)**: Different domain problem + similar mechanism → Transferable inspiration with explicit domain adaptation barriers.
   - **Q4 (Generic Background)**: Generic SOTA ignoring domain constraints → Motivation counterexamples showing why off-the-shelf methods fail.
3. **Structured Novelty Audit**: Classify contributions into concrete types (*Problem/Paradigm Shift*, *Mechanism/Counter-Intuitive Discovery*, *Method/Architecture Breakthrough*, *Empirical/Boundary Expansion*), evaluate combination barriers solved (rejecting modular reductionism), and state the explicit Evidence Confidence Ceiling.
4. **Reviewer #2 Steelman Stress-Test & Defense Plan**: Construct the 3–5 sharpest, evidence-backed rejection attacks a harsh top-venue reviewer would raise (hidden equivalence, strawman baseline, confounded gain, constraint irrelevance, recent scoop risk), cite the exact Q1/Q2 papers behind each attack, and specify the exact theoretical proof, ablation, or framing change needed to neutralize it.
5. **Research Gaps & Pain-Point-Driven Related Work Outline**: Surface shared unbroken assumptions and metric blind spots across the literature, then organize Related Work around progressive technical pain points (never a chronological laundry list).

---

## References & Scripts Index

- [references/search-playbook.md](./references/search-playbook.md) — Discipline database routing, Track A/B Boolean & API query patterns, snowballing protocol, preprint/published deduplication.
- [references/templates.md](./references/templates.md) — Exact Markdown templates for Steps 1–5.
- [references/novelty-rubric.md](./references/novelty-rubric.md) — Evidence Tiers (L0–L3), Combination Barrier test, 4 Novelty Types, Reviewer #2 Stress-Test protocol, Anti-Marketing red flags.
- `scripts/init_review_workspace.py` — Create and audit persistent review workspaces (`init` / `status`).
- `scripts/search_papers.py` — Multi-API academic search (OpenAlex, arXiv, CrossRef, optional Semantic Scholar) with deduplication & BibTeX/Markdown export.
- `scripts/snowball_citations.py` — Backward (references) & forward (cited-by) citation snowballing via OpenAlex.
- `scripts/verify_citations.py` — Anti-hallucination DOI/arXiv/title/retraction verifier against CrossRef, OpenAlex & arXiv.
- `scripts/extract_pdf_sections.py` — Academic PDF section parser (`--toc-only` & targeted Methods/Experiments/Limitations extraction with page numbers).

## Critical Gotchas

- **Mixing retrieval with verdict**: Declaring a paper "covers novelty" from an abstract causes severe false negatives. Defer final novelty verdicts to Step 5 (use clearly tagged `[L1 初步假说 · 待全文证伪]` briefs for early ideation and reading prioritization).
- **Unchallenged validation (sycophancy)**: Declaring an idea "novel" without Q1 full-text reading (`L3`) and a Reviewer #2 stress-test causes catastrophic false positives during peer review.
- **Abstract-driven hallucination**: Never invent equations, ablation numbers, or domain experiments. Flag `[缺少正文细节，无法判定]` so the user knows which PDFs to supply.
- **Keyword equivalence fallacy**: Identical buzzwords (e.g., "diffusion", "graph attention", "anomaly detection") rarely imply identical assumptions or failure boundaries.
- **Preprint-vs-published blind spot**: Always check whether an arXiv paper was later published at a peer-reviewed venue (with revised experiments/claims) or whether a 2024–2026 preprint recently closed the gap.
