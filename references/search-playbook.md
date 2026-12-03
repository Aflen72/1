# Academic Literature Search & Snowballing Playbook

Use this reference during **Step 2 (Dual-Track Layered Retrieval)** to design high-recall, low-drift queries across disciplines, run citation snowballing, and prevent preprint/published duplicates or citation hallucinations.

---

## 1. Dual-Track Query Construction Rules

Every literature search must separate **problem/domain specificity** from **methodological mechanism** so cross-domain techniques are never misclassified as direct Q1 competitors.

### Track A: In-Domain Precision Retrieval (Find True Q1/Q2 Baselines)
Build queries by intersecting three orthogonal facets from `anchor.md`:
1. **Domain & Modality Facet**: Exact discipline terms, sensor/data modality, or biological/physical target (e.g., `"fundus angiography"`, `"industrial CT"`, `"high-frequency limit order book"`, `"solid-state electrolyte"`).
2. **Task & Constraint Facet**: Exact task formulation + hard constraint (e.g., `"few-shot"`, `"real-time"`, `"non-stationary"`, `"physics-informed"`, `"label noise"`, `"under occlusion"`).
3. **Venue / Benchmark Anchor** (optional second pass): Target flagship venues or standard datasets in the field.

**Anti-Drift Rule**: Do NOT replace domain nouns with generic ML/math buzzwords during Track A. If a Track A query returns >50% general-domain papers (e.g., generic ImageNet/CIFAR or synthetic benchmarks), tighten the Domain Facet or add venue/category filters.

### Track B: Cross-Domain Mechanism Retrieval (Find Q3 Transferable Ideas & Q4 Counterexamples)
Strip domain-specific nouns and abstract the core mechanism into domain-neutral concepts:
- *Mechanism Form*: e.g., `"bilevel optimization"`, `"conformal prediction"`, `"causal invariance"`, `"spectral regularization"`, `"test-time adaptation"`.
- *Structural Failure Mode*: e.g., `"gradient conflict"`, `"catastrophic forgetting"`, `"distribution shift"`, `"ill-posed inverse problem"`.
- **Mandatory Labeling**: Tag every paper retrieved from Track B as `Track B (Cross-Domain)` in `candidates.json` / `candidates.md` and note at least one expected **domain-transfer barrier**.

### Negative / Counter-Evidence Query Pass (Anti-Sycophancy)
Always run at least one query designed to **falsify** the user's assumption or find negative results:
- Pair core mechanism + `"limitations"`, `"failure"`, `"rethinking"`, `"is ... all you need"`, `"pitfalls"`, `"benchmark"`, `"survey"`, or `"does not"`.
- Specifically check the **most recent 18–24 months** (arXiv / bioRxiv / medRxiv / SSRN + latest proceedings) to catch recent scoops before declaring a research gap.

---

## 2. Discipline-Specific Database & Venue Routing

| Research Field | Primary Automated APIs (Bundled Scripts) | Complementary Manual / Web Search Sources | Preprint Servers to Monitor |
| :--- | :--- | :--- | :--- |
| **CS / AI / ML / CV / NLP / Robotics** | OpenAlex, arXiv (`cs.*`, `stat.ML`), CrossRef, Semantic Scholar | DBLP, OpenReview, ACL Anthology, IEEE Xplore, ACM DL | arXiv (`cs.LG`, `cs.CV`, `cs.CL`, `cs.RO`, `cs.AI`) |
| **Biomedicine / Clinical / Bioinformatics** | OpenAlex, CrossRef | PubMed / Europe PMC (MeSH terms), ClinicalTrials.gov, Cochrane | bioRxiv, medRxiv |
| **Physics / Chemistry / Materials Science** | OpenAlex, arXiv (`physics.*`, `cond-mat.*`, `quant-ph`), CrossRef | APS, ACS, RSC, Nature Portfolio, ScienceDirect, Web of Science | arXiv, ChemRxiv |
| **Engineering / Control / Signal / Energy** | OpenAlex, CrossRef, arXiv (`eess.*`, `math.OC`) | IEEE Xplore, ASME, SAE, SpringerLink, Scopus | arXiv, TechRxiv |
| **Economics / Finance / Social Sciences** | OpenAlex, CrossRef, arXiv (`econ.*`, `q-fin.*`) | Google Scholar, RePEc, JSTOR, NBER | SSRN, NBER Working Papers, SocArXiv |
| **Interdisciplinary / Applied Math** | OpenAlex, arXiv (`math.*`, `stat.*`), CrossRef | Google Scholar, Semantic Scholar, Dimensions | arXiv, OSF Preprints |

### Query Syntax Translation Quick Sheet

- **OpenAlex (`scripts/search_papers.py --sources openalex`)**: Uses keyword/phrase full-text + title/abstract search. Prefer 4–8 focused keywords without excessive nested parentheses. Filter publication years via `--year-from` / `--year-to`.
- **arXiv (`scripts/search_papers.py --sources arxiv`)**: Supports field prefixes like `ti:"exact phrase"`, `abs:keyword`, `cat:cs.CV`, joined by `AND` / `OR` / `ANDNOT`. Pass raw terms to the script (which searches `all:` cleanly) or specify `--arxiv-cat cs.LG`.
- **Google Scholar / IEEE / WoS (Manual Boolean Export)**:
  ```text
  ("domain term A" OR "synonym A2")
  AND ("task term B" OR "synonym B2")
  AND ("constraint or mechanism C" OR "synonym C2")
  NOT ("unrelated meaning D")
  ```

---

## 3. Citation Snowballing Protocol

Keyword searches alone systematically miss papers that use **different terminology for the same problem or mechanism**. Once initial Track A/B queries yield candidates, perform 1–2 rounds of snowballing via `scripts/snowball_citations.py`:

1. **Select 2–4 Seed Papers**:
   - 1–2 foundational/highly cited papers defining the domain task or dominant paradigm.
   - 1–2 recent (last 2–3 years) papers closest to the user's proposed mechanism or bottleneck.
2. **Backward Snowballing (`--direction backward`)**:
   - Follow the seed's **references** to recover canonical baselines, original mathematical formulations, and where shared domain assumptions originated.
3. **Forward Snowballing (`--direction forward`)**:
   - Follow papers **citing** the seed (filter `--year-from` to the last 2–4 years) to discover follow-up fixes, critiques, stronger baselines, and potential scoops that already solved the seed's bottleneck.
4. **Provenance Tracking**:
   - Keep provenance tags (`search:trackA`, `snowball_backward_from:<seed>`, `snowball_forward_from:<seed>`) so every paper in `candidates.json` has an auditable discovery trail.

---

## 4. Preprint vs. Peer-Reviewed Deduplication Rules

ArXiv/bioRxiv preprints frequently appear alongside their later conference/journal versions under slightly modified titles, author lists, or years. Follow these rules:

1. **Canonical Record Priority**:
   - If a paper exists as both a preprint (arXiv/bioRxiv/SSRN) and a peer-reviewed publication (journal or top conference), merge them into **one canonical entry**:
     - Use the **peer-reviewed venue, DOI, and publication year** as primary metadata.
     - Preserve the `arxiv_id` and original preprint submission year in metadata (`first_seen_year` / `arxiv_id`) so **Time Anchor** comparisons remain historically fair.
2. **Explicit Status Tagging**:
   - `peer-reviewed`: Published in an indexed journal or peer-reviewed conference proceedings.
   - `preprint`: Only found on arXiv/bioRxiv/medRxiv/SSRN/OpenReview-under-review; flag explicitly in Step 4/5 because claims/ablations have not passed peer review (and may change in camera-ready versions).
   - `retracted`: Immediately flag `[RETRACTED]` and exclude from baseline/novelty arguments unless citing why it failed.
3. **Fuzzy Title Matching**:
   - Normalize titles by lowercasing, stripping punctuation/subtitles-after-colon checks, and comparing token similarity before adding new candidates.

---

## 5. Saturation & Stopping Criteria

Stop expanding Step 2 retrieval when **all three** hold:
1. Track A keyword queries + 1–2 rounds of backward/forward snowballing stop revealing new methodological schools (newly surfaced papers only repeat known families).
2. At least **2–3 recent papers (within the last 24 months)** and **1 negative-result/survey/benchmark check** have been inspected for scoop risk.
3. Every paper advancing to Step 3 carries verified metadata (`VERIFIED` or `VERIFIED_PREPRINT_ONLY`) from `scripts/verify_citations.py` or a directly inspected primary PDF/publisher URL.
