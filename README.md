# rigorous-literature-review

> A structured, domain-agnostic AI Agent Skill for **academic literature retrieval, citation snowballing, anti-hallucination reference verification, column-aware PDF mechanism dissection, and bidirectional bias-resistant novelty positioning**.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-green.svg)](https://www.python.org/)

---

## Why This Skill Exists

When LLMs assist with literature reviews and novelty assessment, they routinely fail in **both** directions:
- **False Negatives (Unfair Rejection)**: Declaring an idea "already done" from an abstract alone, dismissing legitimate engineering/mathematical synthesis as "mere A+B stacking" (*modular reductionism*), or judging constrained vertical-domain work against unconstrained general-domain SOTA.
- **False Positives (Sycophancy & Hallucination)**: Validating weak ideas without reading direct competitors' full texts, missing recent 2024–2026 preprints, or fabricating plausible-sounding citations and ablation numbers.

`rigorous-literature-review` combines **divergent research ideation** with **strict full-text falsification** across five modular stages and zero-mandatory-dependency Python tooling.

---

## Core Features

### Six Bidirectional Anti-Bias Guardrails
1. **Decouple retrieval from judgment** — Never declare "strongest competitor" or issue final novelty verdicts during search or abstract screening.
2. **Evidence Confidence Tiers (`L0`–`L3`)** — Base methodological claims strictly on inspected Methods, Experiments/Ablations, and Limitations; explicitly flag missing details as `[缺少正文细节，无法判定]`.
3. **Reject modular reductionism** — Evaluate the concrete mathematical, physical, optimization, statistical, or engineering barriers preventing naive component combination.
4. **Enforce time & domain anchors** — Benchmark against contemporary baselines from the same publication window and domain constraint regime.
5. **No unverified citations** — Ground paper lists via live academic APIs (OpenAlex, arXiv, CrossRef, optional Semantic Scholar) and explicitly verify DOIs, arXiv IDs, preprint-vs-published status, and retractions.
6. **Reviewer #2 Steelman Stress-Test & Confidence Ceilings** — Counter sycophancy with concrete paper-backed rejection attacks; any Q1 competitor below `L3` caps the verdict at `PROVISIONAL`.

### Five-Stage Workflow (Enter at Any Stage)
1. **Step 1 — Domain Constraint Anchor Card (`anchor.md`)**: Lock task I/O, hard constraints, existing bottlenecks, proposed angle, and explicit negative scope.
2. **Step 2 — Dual-Track Retrieval + Snowballing (`candidates.json` / `candidates.md`)**: Separate **Track A** (in-domain precision) from **Track B** (cross-domain mechanisms), run backward/forward citation snowballing, and deduplicate preprints vs. peer-reviewed versions.
3. **Step 3 — Three Screening Gates (`screening.md`) + Optional `L1` Exploratory Hypothesis Brief**: Filter by Setting Compatibility, Transfer Failure, and Evaluation Alignment; optionally surface `[L1 初步假说 · 待全文证伪]` collision-risk radars and divergent research hypotheses before reading full PDFs.
4. **Step 4 — Single-Paper Full-Text Mechanism Card (`cards/<key>.md`)**: Extract 7 structured sections per paper, including the mandatory **Degeneration Test** (*if the core change is removed, which prior method does it degenerate into?*) and an **Anti-Marketing Audit** (*Claim vs. Mechanism*).
5. **Step 5 — Multi-Paper Comparison, Novelty Audit & Related Work Blueprint (`synthesis.md`)**: Compare 5–15 cards per batch across a Multi-Dimensional Matrix, Q1–Q4 Four-Quadrant Classification, 4 Concrete Novelty Types, Reviewer #2 Steelman Stress-Test, and Pain-Point-Driven Related Work Outline.

---

## Directory Layout

```text
rigorous-literature-review/
├── SKILL.md                           # Main skill trigger, 5-stage workflow & guardrails
├── references/
│   ├── search-playbook.md             # Dual-track query patterns, DB routing, snowballing & dedup
│   ├── templates.md                   # Standardized Markdown templates for Steps 1–5 + 3B Brief
│   └── novelty-rubric.md              # Evidence Tiers (L0–L3), Combination Barrier & Reviewer #2 rubric
└── scripts/
    ├── _lit_common.py                 # Stdlib HTTP client, preprint/published dedup, BibTeX/MD export
    ├── init_review_workspace.py       # Create & audit persistent review workspaces (init / status)
    ├── search_papers.py               # Multi-API search (OpenAlex, arXiv, CrossRef, optional S2)
    ├── snowball_citations.py          # Backward (references) & forward (cited-by) citation snowballing
    ├── verify_citations.py            # Anti-hallucination DOI/arXiv/title/retraction verifier
    └── extract_pdf_sections.py        # Two-column-aware academic PDF section & limitation extractor
```

---

## Installation

Clone directly into your global skills directory (compatible with Antigravity, Codex, Claude Code, and other `SKILL.md`-compatible agents):

```bash
# macOS / Linux
git clone https://github.com/Aflen72/1.git ~/.agents/skills/rigorous-literature-review

# Windows (PowerShell)
git clone https://github.com/Aflen72/1.git "$env:USERPROFILE\.agents\skills\rigorous-literature-review"
```

### Dependencies
- **Academic retrieval, snowballing, verification & workspace scripts**: Pure **Python 3.9+ standard library** (zero third-party dependencies required).
- **PDF section extraction (`extract_pdf_sections.py`)**: Automatically detects `pymupdf` (`pip install pymupdf`, recommended for two-column academic PDFs), with automatic fallback to `pypdf`, `pdfplumber`, `pypdfium2`, or `pdftotext`.
- **Optional API environment variables** (for higher rate limits; all APIs work without keys):
  - `OPENALEX_EMAIL` / `OPENALEX_API_KEY`
  - `S2_API_KEY` (Semantic Scholar)

---

## Quick CLI Usage

```bash
# 1. Initialize a persistent literature review workspace
python scripts/init_review_workspace.py init --dir ./lit-review/my-topic --topic "My Research Topic"

# 2. Multi-source retrieval with preprint/published deduplication
python scripts/search_papers.py \
  --query "sparse view CT diffusion reconstruction" \
  --sources openalex,arxiv,crossref --track A --year-from 2022 --limit 20 \
  --merge-into ./lit-review/my-topic/candidates.json \
  --out-md ./lit-review/my-topic/candidates.md \
  --out-bibtex ./lit-review/my-topic/candidates.bib

# 3. Backward + forward citation snowballing on a key seed paper
python scripts/snowball_citations.py \
  --doi "10.1109/CVPR.2016.90" --direction both --year-from 2023 --limit 25 \
  --merge-into ./lit-review/my-topic/candidates.json \
  --out-md ./lit-review/my-topic/candidates.md

# 4. Verify citations / catch hallucinations & retractions (.json, .bib, .md, .txt)
python scripts/verify_citations.py --input ./lit-review/my-topic/candidates.bib

# 5. Extract Methods, Experiments & Limitations from a two-column PDF
python scripts/extract_pdf_sections.py paper.pdf --toc-only
python scripts/extract_pdf_sections.py paper.pdf --sections abstract,method,experiments,limitations,conclusion

# 6. Audit workspace progress & Verdict Confidence Ceiling (checks Q1 L3 coverage)
python scripts/init_review_workspace.py status --dir ./lit-review/my-topic
```

---

## License

MIT License — see [LICENSE](./LICENSE).
