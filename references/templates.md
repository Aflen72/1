# Standardized Output Templates (Steps 1–5)

Use these exact structures when writing workspace artifacts (`anchor.md`, `candidates.md`, `screening.md`, `cards/<citation-key>.md`, `synthesis.md`) or responding directly in chat. Translate headings/labels cleanly into the user's language while preserving all required fields and anti-bias markers.

---

## 1. Domain Constraint Anchor Card (`anchor.md`)

```markdown
# Domain Constraint Anchor Card

- **Topic / Working Title**: <Short descriptive title>
- **Date Anchored**: <YYYY-MM-DD>
- **Primary Discipline & Subfield**: <e.g., Medical Image Analysis / Solid-State Battery Modeling>

## 1. Domain & Specific Task Formulation
- **Task Definition**: <Exact problem solved>
- **Input Modality & Structure**: <e.g., 3D anisotropic MRI volumes, irregular time series>
- **Output / Prediction Target**: <Exact output form & granularity>
- **Operating Scale**: <Dataset size, dimensionality, latency/deployment environment>

## 2. Domain Hard Constraints (Why Generic SOTA Breaks)
- **Data / Supervision Constraints**: <e.g., <50 labeled samples, noisy annotations, privacy isolation>
- **Physical / Mathematical / Safety Constraints**: <e.g., conservation laws, monotonicity, strict false-negative ceiling>
- **Distribution Shift / Confounders**: <e.g., cross-hospital scanner shift, non-stationary regime change>
- **Compute / Latency / Engineering Limits**: <e.g., <20ms edge inference, single-GPU budget>

## 3. Existing Domain Bottlenecks
- <Concrete failure mode #1 of current mainstream baselines>
- <Concrete failure mode #2>

## 4. Core Proposed Angle (Hypothesis Under Evaluation)
- **Assumption / Mechanism Changed**: <Exact premise, inductive bias, or optimization step being modified>
- **Expected Effect**: <Which bottleneck this targets and why>
- **Explicit Out-of-Scope (Negative Scope)**: <Adjacent settings/tasks we explicitly do NOT claim to solve>
```

---

## 2. Search Strategy & Verified Candidate Registry (`candidates.md`)

> **Guardrail Reminder**: Factual metadata only. Do NOT assign novelty verdicts or declare "strongest competitor" here.

```markdown
# Candidate Paper Registry (Step 2)

## Search Queries Executed
| Query ID | Track | Sub-Direction | Sources / Venues | Query String | Date Run | Hits Merged |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Q-A1 | Track A | <In-domain core> | OpenAlex, arXiv | `...` | YYYY-MM-DD | N |
| Q-B1 | Track B | <Cross-domain mechanism> | OpenAlex, CrossRef | `...` | YYYY-MM-DD | N |
| Q-NEG | Track A/B | <Negative/Scoop check> | OpenAlex, arXiv | `...` | YYYY-MM-DD | N |

## Snowballing Seeds
- Seed 1: `<Citation Key>` (`DOI/arXiv`) — Backward + Forward (`year >= YYYY`)

## Candidate Pool (Factual Metadata Only)
| Key | Title | Year / Venue | Pub Status | Verification | Citations | Track & Provenance | Problem Tackled | Surface Overlap | Expected Domain-Transfer Barrier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `smith2024foo` | ... | 2024 / CVPR | Peer-Reviewed | Verified (`DOI`) | 42 | Track A (`Q-A1`) | ... | ... | None (in-domain) / ... |
| `lee2025bar` | ... | 2025 / arXiv | Preprint | Verified (`arXiv`) | 5 | Track B (`snowball_fwd`) | ... | ... | Assumes dense labels & i.i.d. data |
```

---

## 3. Three-Gate Screening Log (`screening.md`)

```markdown
# Three-Gate Screening Log (Step 3)

| Key | Track | Gate 1: Setting Compatibility | Gate 2: Transfer Failure Analysis (If Generic / Track B) | Gate 3: Evaluation Alignment | Disposition | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `smith2024foo` | A | Pass (same modality & low-label constraint) | N/A (in-domain) | Pass (uses target clinical benchmark + sensitivity@95% spec) | **Must-Read Full-Text (Cand. Q1/Q2)** | P0 |
| `lee2025bar` | B | Mismatch (assumes synthetic clean RGB) | Step 2 regularization assumes Gaussian noise; breaks under heavy-tailed sensor artifacts | Mismatch (PSNR only, ignores structural fidelity) | **Reference-Only (Cand. Q3/Q4)** | P2 |
| `doe2023baz` | A | Fail (different task: classification vs. inverse reconstruction) | N/A | Fail | **Excluded** | — |

## Full-Text Reading Queue (For Step 4)
1. `smith2024foo` — P0 (Potential Q1; must reach Evidence Tier `L3` before Step 5 novelty verdict)
2. ...
```

### 3B. Exploratory Hypothesis Brief (Optional `L1` Fast-Scouting Output)

Use when the user only has abstracts/titles (`L1`) and wants early directional feedback before downloading all PDFs.

```markdown
# Exploratory Hypothesis Brief (`[L1 初步假说 · 待全文证伪]`)

> **Epistemic Boundary**: Based strictly on abstracts/metadata (`L1`). Not a final novelty verdict — designed to guide divergent ideation and prioritize full-text verification.

## 1. Tentative Collision-Risk Radar
- **High Overlap Risk (Verify Full Text First)**: `key1`, `key2` — <Why surface overlap looks tight>
- **Moderate / Partial Overlap**: `key3` — <Different constraint or assumption likely>
- **Low Overlap / Distinct Angle**: <Directions that appear sparsely covered so far>

## 2. Divergent Differentiation Hypotheses (1–3 Worth-Testing Angles)
1. **Hypothesis H1 (Assumption Relaxation / Inversion)**: <Concrete angle>
   - *Falsification Condition*: Fails if `key1` already removes this assumption in its Methods/Appendix.
2. **Hypothesis H2 (Cross-Domain Mechanism Spark from Track B)**: <Transferable idea from Q3 + expected adaptation barrier that makes it non-trivial>
   - *Falsification Condition*: Fails if naive transfer already works or a recent 2024–2026 preprint closed this gap.

## 3. Targeted Full-Text Verification Queue (Top 2–3 PDFs)
1. **`key1`** — Check in Methods/Ablations:
   - Q1: <Exact assumption or constraint check>
   - Q2: <Exact ablation driver or failure-boundary check>
2. **`key2`** — Check in Methods/Limitations:
   - Q1: <...>
```

---

## 4. Single-Paper Full-Text Mechanism Card (`cards/<citation-key>.md`)

> **Guardrail Reminder**: Extract factual evidence for THIS paper only. No cross-paper novelty verdicts. Replace any detail not explicitly verified in the provided full text with `[缺少正文细节，无法判定]` / `[Missing full-text detail — cannot determine]`.

```markdown
---
citation_key: <authorYEARkeyword>
title: "<Exact Canonical Title>"
authors: "<First Author et al.>"
year: 2025
venue: "<Peer-reviewed Venue or arXiv>"
publication_status: peer-reviewed # peer-reviewed | preprint | retracted
identifier: "<DOI or arXiv ID>"
verification_status: VERIFIED # VERIFIED | VERIFIED_PREPRINT_ONLY | UNVERIFIED
track: A # A | B
preliminary_quadrant: Q1 # Q1 | Q2 | Q3 | Q4 (updated in Step 5)
evidence_tier: L3 # L0 | L1 | L2 | L3
sections_inspected: [abstract, intro, method, experiments, ablations, limitations]
---

# Mechanism Card: <Title> (`<citation_key>`)

## 1. Basic Info, Time Anchor & Evidence Scope
- **Citation**: <Authors> (<Year>), *<Venue>* | ID: `<DOI/arXiv>` | Status: `<Peer-Reviewed / Preprint>`
- **Time Anchor**: Contemporary baselines compared in the paper are from `<YYYY–YYYY>` (first preprint: `<YYYY-MM>` if applicable).
- **Input / Output Formulation**: <Exact tensors/modalities/targets, cite page/section>
- **Datasets & Task Scale**: <Datasets, sample sizes, splits, compute scale>
- **Evidence Tier**: **`<L0/L1/L2/L3>`** — <Note any missing sections, e.g., appendix/code not inspected>

## 2. Core Assumptions & Domain Constraints
- **Explicit & Implicit Prerequisites**:
  - Data / Supervision: <...>
  - Distribution / Statistical: <...>
  - Physical / Structural / Compute: <...>
- **Assumption Shift vs. Prior Art**: <Which prior assumption does this paper relax, and which new assumption or constraint does it tighten/introduce?>

## 3. Bottleneck Attribution
- **Root Technical Cause Diagnosed by Authors**: <Why do contemporary baselines fail according to this paper's analysis/motivation? Distinguish proven empirical/theoretical diagnosis from mere assertion.>

## 4. Core Mechanism
- **Exact Technical Modification**: <Concrete mathematical formulation, loss term, algorithmic step, or architectural change — cite equation/section/page numbers>
- **Degeneration Test (Mandatory)**: *If this core modification is removed, which exact prior method does the system degenerate into?*
  > Degenerates into: `<Prior Method (Year)>` because `<exact structural reason>`.

## 5. Key Domain-Specific Failure Modes (Against Anchor Card)
- <How does this method behave under each hard constraint/confounder in `anchor.md`? Mark `[缺少正文细节，无法判定]` if untested.>

## 6. Empirical Evidence & Limitations
- **Ablation Drivers**: <Which component actually produces the bulk of the gain? Report exact deltas + table/page citation, or flag missing ablations.>
- **Evaluation Metrics & Blind Spots**: <Metrics reported vs. critical domain metrics omitted; engineering/runtime/memory overhead.>
- **Generalization & Stress Tests**: <Out-of-distribution, cross-dataset, noise, or scaling tests performed.>
- **Explicit Failure Boundaries**: <Author-acknowledged limitations + unacknowledged failure regimes evident from experiments.>

## 7. Anti-Marketing Audit (Claim vs. Mechanism)
| Claim in Abstract / Intro | Actual Mechanism Change in Methods | Empirical Proof in Experiments | Audit Flag |
| :--- | :--- | :--- | :--- |
| <e.g., "Solves general domain shift"> | <Adds 1-step BN stat recalibration> | <Tested only on synthetic Gaussian blur> | **Overclaim** (narrow validation) |
| <e.g., "Zero extra inference cost"> | <Auxiliary head dropped at test time> | <Table 4 confirms identical FLOPs> | **Substantiated** |
```

---

## 5. Multi-Paper Synthesis & Novelty Audit Report (`synthesis.md`)

> **Batch Rule**: 5–15 papers per batch. If >15 papers, group by methodological school first.

```markdown
# Multi-Paper Comparison, Novelty Audit & Related Work Blueprint

- **Anchor Card**: `anchor.md`
- **Batch Scope**: `<N>` papers analyzed (`L3`: `x`, `L2`: `y`, `L1`: `z`)
- **Overall Verdict Status**: `CONFIRMED-EVIDENCE` *(all Q1 at L3)* **OR** `PROVISIONAL — Pending Full-Text Inspection of: [<Q1 keys below L3>]`

---

## 1. Multi-Dimensional Comparison Matrix

| Paper & Year | Evidence Tier | Problem & Setting | Core Assumptions | Bottleneck Attribution | Core Mechanism Difference | Ablation & Failure Boundaries |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| `smith2024` | L3 | ... | ... | ... | ... | ... |

---

## 2. Four-Quadrant Classification (Q1–Q4)

| Quadrant | Assigned Papers | Matching Rationale (vs. Anchor Card) | Narrative Role in Related Work |
| :--- | :--- | :--- | :--- |
| **Q1: Direct Competitors** | `...` | Same domain problem + similar mechanism/angle | Head-to-head mechanism & assumption differentiation |
| **Q2: Same-Domain Alternatives** | `...` | Same domain problem + different mechanism/assumptions | Mainline baselines showing why our angle fits domain bottlenecks better |
| **Q3: Cross-Domain References** | `...` | Different domain problem + similar mechanism | Transferable inspiration with explicit domain adaptation barriers |
| **Q4: Generic Background** | `...` | Generic SOTA ignoring domain constraints | Motivation counterexamples showing why off-the-shelf methods fail |

---

## 3. Structured Novelty Audit

### A. Contribution Classification (Concrete Types, Not Vague Scores)
- **Problem / Paradigm Shift**: <Supported / Partial / Not Claimed — grounded evidence>
- **Mechanism / Counter-Intuitive Discovery**: <...>
- **Method / Architecture / Optimization Breakthrough**: <...>
- **Empirical / Boundary Expansion**: <...>

### B. Combination Barrier Analysis (Anti-Modular-Reductionism)
- **Prior Components Reused**: <...>
- **Non-Trivial Barriers Solved** *(mathematical, physical, optimization, statistical, or engineering)*: <Why couldn't prior work naively combine these components? What breaks in the naive combination, and how does the proposed design resolve it?>

### C. Evidence Confidence Ceiling
- **Current Ceiling**: `<High (All Q1 at L3) / Provisional (Q1 gaps remain) / Exploratory>`
- **Remaining Blind Spots**: <Specific papers, missing ablations, or recent preprints requiring verification>

---

## 4. Reviewer #2 Steelman Stress-Test & Defense Plan

| # | Harsh Reviewer Attack (Steelman) | Cited Q1/Q2/Q3 Ammunition | Attack Severity | Required Evidence / Ablation / Reframing to Neutralize |
| :-: | :--- | :--- | :---: | :--- |
| 1 | **Hidden Equivalence**: <Exact mathematical/mechanistic overlap attack> | `smith2024`, `lee2025` | High / Med | <Exact theoretical distinction or head-to-head controlled ablation> |
| 2 | **Confounded Gain / Engineering Trick**: <...> | `...` | High / Med | <Matched-budget/matched-backbone ablation> |
| 3 | **Constraint Collapse / Tuned Q2 Baseline**: <...> | `...` | Med / Low | <Compare against tuned Q2 baseline under hard constraint> |

---

## 5. Research Gaps & Pain-Point-Driven Related Work Outline

### Unbroken Shared Assumptions Across Existing Literature
1. <Shared assumption #1 held by Q1 & Q2, and why it breaks under Anchor Card constraints>
2. <Shared assumption #2>

### Evaluation Metric & Benchmark Blind Spots
- <What current metrics hide or reward spuriously>

### Related Work Narrative Blueprint (Pain-Point Progressive, Non-Chronological)
- **Section 2.1 — Why Off-the-Shelf Generic Methods Fail Here (Q4)**:
  - Cite: `...` → Core message: <Exact domain constraint violation>
- **Section 2.2 — Mainstream Domain Solutions and Their Structural Bottleneck (Q2)**:
  - Cite: `...` → Core message: <Shared unbroken assumption & failure mode>
- **Section 2.3 — Cross-Domain Mechanism Precedents & Transfer Barriers (Q3)** *(optional if applicable)*:
  - Cite: `...` → Core message: <Inspiration + why verbatim transfer degrades>
- **Section 2.4 — Closest Concurrent/Direct Competitors & Key Distinctions (Q1)**:
  - Cite: `...` → Core message: <Exact assumption/mechanism/failure-boundary gap our work closes>
```
