# Bidirectional Anti-Bias Novelty Rubric

Use this rubric during **Step 4 (Anti-Marketing Audit)** and **Step 5 (Structured Novelty Audit & Reviewer #2 Stress-Test)** to prevent both **false negatives** (unfairly rejecting valid novelty) and **false positives** (sycophantically validating weak or already-scooped ideas).

---

## 1. Evidence Confidence Tiers (L0–L3) & Verdict Ceilings

Every paper entering Step 4 or Step 5 MUST be labeled with an Evidence Tier based strictly on what text was actually inspected:

| Tier | Text Actually Inspected | Allowed Conclusions | Strictly Forbidden |
| :---: | :--- | :--- | :--- |
| **L0** | Title, authors, venue, citation count only | Metadata indexing & initial search log (Step 2) | Any screening exclusion on mechanism, any novelty judgment |
| **L1** | Title + Abstract (+ optional Intro snippet) | Setting/modality screening (Step 3), preliminary Track/Quadrant guess, and **Exploratory Hypothesis Brief** (explicitly tagged `[L1 初步假说 · 待全文证伪]`) | Issuing a final novelty verdict, claiming a paper "definitively invalidates novelty", asserting mathematical equivalence, or inventing ablations |
| **L2** | Partial full text (e.g., Methods only, missing Experiments/Ablations or Limitations) | Preliminary mechanism comparison; must flag `[缺少正文细节，无法判定]` for empirical sections | Final claim of empirical superiority or claiming baseline fails without verifying its ablations |
| **L3** | Verified Full Text (Methods + Experiments/Ablations + Limitations inspected directly or via `extract_pdf_sections.py`) | Definitive Q1–Q4 assignment, degeneration test, full Novelty Audit, Reviewer #2 stress-test | Extrapolating beyond tested datasets/scales without stating the boundary |

### Verdict Confidence Ceiling Rule
- **CONFIRMED-EVIDENCE**: Every identified **Q1 Direct Competitor** (and top-priority Q2 baselines) has been inspected at **`L3`**, and a recent-preprint check (last 18–24 months) was completed.
- **PROVISIONAL**: One or more Q1 Direct Competitors are at **`L1` or `L2`**, OR no recent preprint/forward-snowballing pass was executed. You MUST explicitly list which Q1 PDFs must be read before the novelty conclusion can be finalized.
- **EXPLORATORY (`L1` Hypothesis Mode)**: Only abstract-level screening (`L1`) was performed. Never issue a final novelty verdict, **but do not stall the user** — deliver a clearly tagged **`[L1 初步假说 · 待全文证伪]`** Exploratory Hypothesis Brief containing:
  1. **Tentative Collision-Risk Radar** (`High / Medium / Low` overlap signals + concrete surface reason).
  2. **Divergent Differentiation Hypotheses** (1–3 high-upside angles, assumption relaxations, or Track B cross-domain sparks worth testing).
  3. **Targeted Full-Text Falsification Queue** (Top 2–3 PDFs to read next + the exact 3–5 questions to check in their Methods, Ablations, and Limitations to settle the uncertainty).

---

## 2. Four Concrete Novelty Types (Replace Vague Scores)

Never reduce novelty to an ungrounded number like "7.5/10" or "medium-high". Classify candidate contributions into concrete, falsifiable dimensions:

1. **Problem / Paradigm Shift**
   - Reformulates the task I/O, uncovers a previously unrecognized or misdiagnosed domain bottleneck, or relaxes a field-wide rigid assumption (e.g., removing paired supervision, ground-truth calibration, or i.i.d. stationarity).
   - *Verification Question*: Does prior literature explicitly assume the constraint we relax, and does relaxing it unlock a practically meaningful regime?
2. **Mechanism / Counter-Intuitive Discovery**
   - Reveals a non-obvious mathematical, physical, statistical, or empirical phenomenon that overturns conventional wisdom (e.g., proving why a standard regularizer actually worsens tail failure under domain shift).
   - *Verification Question*: Would an experienced domain researcher be surprised by the finding, and is it backed by controlled falsification experiments rather than post-hoc storytelling?
3. **Method / Architecture / Optimization Breakthrough**
   - Introduces a new formulation, optimization procedure, constraint-enforcement mechanism, or architectural inductive bias that resolves a concrete failure barrier.
   - *Verification Question*: Under the **Degeneration Test**, removing the core mechanism causes a clear, measurable collapse back to an existing baseline under the target constraint.
4. **Empirical / Boundary Expansion**
   - Establishes systematic failure boundaries, uncovers evaluation metric blind spots, provides rigorous scaling/generalization laws, or achieves reliable transfer under harsh real-world constraints where prior methods silently fail.
   - *Verification Question*: Does this change how practitioners evaluate or deploy models in the field, beyond a +0.3% leaderboard bump on one saturated benchmark?

---

## 3. Anti-Modular-Reductionism Protocol ("Combination Barrier Test")

LLMs routinely suffer from **modular reductionism** — dismissing a contribution as "merely combining A + B (缝合)" because individual sub-components have familiar names. Conversely, naive combinations truly *can* lack novelty if no barrier existed.

Distinguish genuine synthesis from trivial stacking by answering four diagnostic questions:

1. **Interface / Representation Mismatch**: Do component A and component B operate on incompatible spaces, scales, topologies, or statistical distributions that break naive piping?
2. **Optimization / Convergence Barrier**: Does naive joint training/coupling cause gradient conflict, mode collapse, numerical instability, non-convex traps, or prohibitive compute/memory blow-up?
3. **Theoretical Assumption Conflict**: Does component A's correctness proof or inductive bias violate a prerequisite of component B (e.g., A requires smoothness/stationarity while B induces discontinuity/non-stationarity)?
4. **Domain-Constraint Breakdown**: Does the naive A + B combination still fail under the Anchor Card's hard constraints (e.g., low-data regime, physical conservation, real-time latency), requiring a specific redesign to survive?

- **Verdict Guidance**:
  - If **at least one concrete barrier** is proven (via theory or failed-naive-baseline ablation) and specifically solved → **Legitimate Methodological Contribution** (reject modular reductionism).
  - If naive A + B already works out-of-the-box with no documented conflict and gains simply add up linearly → **Incremental Integration Risk** (flag honestly in Reviewer #2 Stress-Test!).

---

## 4. Reviewer #2 Steelman Stress-Test (Anti-Sycophancy Protocol)

To counter LLM confirmation bias (telling the user what they want to hear), Step 5 MUST include an adversarial **Steelman Critique** written from the perspective of a rigorous, skeptical top-venue reviewer. Do NOT write vague strawman critiques ("needs more experiments"); ground every attack in **specific Q1/Q2/Q3 papers and concrete mechanisms**.

Check all five standard rejection vectors:

1. **Hidden Mathematical / Mechanistic Equivalence**
   - *Test*: Up to reparameterization, special-case hyperparameters, or dual formulation, does the proposed method reduce to an existing Q1 or Q3 paper?
   - *Required Defense*: Explicit algebraic/algorithmic comparison table + controlled experiment showing where the two diverge.
2. **Strawman or Outdated Baseline Trap (Time/Domain Anchor Violation in Reverse)**
   - *Test*: Are we only beating weak Q4 general-domain models or older Q2 baselines while ignoring the strongest contemporary Q1 competitor?
   - *Required Defense*: Head-to-head comparison against the strongest contemporary Q1/Q2 baselines under identical data/compute budgets.
3. **Confounded Gain Attack**
   - *Test*: Could the observed gain come from extra parameters, stronger pretraining backbone, additional training epochs, data augmentation, or hyperparameter tuning rather than the claimed mechanism?
   - *Required Defense*: Isolating ablation where the core mechanism is toggled on/off with backbone, compute, and tuning strictly matched.
4. **Constraint Irrelevance / Simple-Baseline Collapse**
   - *Test*: Does a well-tuned, simpler Q2 baseline (or minor tweak to an existing method) already resolve 90%+ of the stated domain bottleneck?
   - *Required Defense*: Stress-test sweeps showing clear divergence precisely as the domain constraint intensifies (e.g., label scarcity, shift severity, physical violation rate).
5. **Recent Scoop / Concurrent Work Risk**
   - *Test*: Has an arXiv/bioRxiv preprint or conference paper from the last 18–24 months already proposed this exact angle?
   - *Required Defense*: Explicitly cite concurrent work discovered in forward snowballing, verify its full text (`L3`), and articulate the sharpest remaining assumption or failure-boundary gap.

---

## 5. Anti-Marketing Audit Red Flags (For Step 4)

When auditing a paper's **Claim vs. Mechanism** in Step 4, watch for these recurring overclaiming patterns:

- **Scope Inflation**: Abstract claims "universal / general / zero-shot", while Experiments only test 1–2 narrow, clean, or synthetic benchmarks.
- **Ablation Misattribution**: Main narrative celebrates Module X, while the ablation table shows Module X contributes +0.2% and an unmentioned data augmentation or pretraining recipe drives +4.5%.
- **Metric Cherry-Picking**: Reports favorable aggregate metrics (e.g., average accuracy, PSNR) while omitting domain-critical failure metrics (worst-group recall, tail calibration, physical constraint violation, inference latency).
- **Hidden Prerequisite**: Claims "unsupervised / training-free", while relying on a heavily supervised foundation model, oracle validation split for threshold tuning, or undisclosed domain-specific preprocessing.
- **Unfair Baseline Implementation**: Reports new numbers for own method with tuned hyperparameters while copying outdated numbers from old papers with weaker backbones or different splits.

---

## 6. Divergent-to-Convergent Bridge (Exploratory Hypothesis Protocol)

Good research alternates between **divergent hypothesis generation** (spotting non-obvious angles, cross-domain analogies, and unbroken assumptions) and **convergent falsification** (trying hard to break those angles against full-text Q1 evidence).

When operating at `L1` (abstracts only) or early ideation:
1. **Generate high-leverage angles via three disciplined moves**:
   - *Assumption Inversion*: Which prerequisite do almost all Track A abstracts take for granted (e.g., dense labels, stationary noise, unconstrained compute) that fails in real deployment?
   - *Track B Mechanism Transfer*: Which Q3 cross-domain mechanism solves an analogous mathematical/structural bottleneck, and what specific adaptation barrier would make transferring it non-trivial?
   - *Metric Blind-Spot Flip*: What real-world failure mode is invisible to the dominant benchmark metric?
2. **Pair every divergent hypothesis with a concrete falsification test**:
   - State clearly: *"This hypothesis survives ONLY IF full-text inspection of `[Paper A]` and `[Paper B]` confirms they do not already solve `[X]` in Section 3 / Ablations."*
3. **Preserve the Epistemic Boundary**:
   - Tag every `L1` inference as `[L1 初步假说 · 待全文证伪]` so exploratory creativity is never confused with verified `L3` proof.
