#!/usr/bin/env python3
"""Initialize and audit a persistent workspace for rigorous-literature-review.

Subcommands:
  init   --dir <path> --topic "<topic>"   Create workspace files & directories.
  status --dir <path>                     Audit progress, evidence tiers, and Q1 ceiling.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lit_common import ensure_utf8_stdio, load_candidates_store, save_candidates_store


def _anchor_template(topic: str) -> str:
    today = date.today().isoformat()
    return f"""# Domain Constraint Anchor Card

- **Topic / Working Title**: {topic}
- **Date Anchored**: {today}
- **Primary Discipline & Subfield**: <!-- TODO -->

## 1. Domain & Specific Task Formulation
- **Task Definition**: <!-- TODO -->
- **Input Modality & Structure**: <!-- TODO -->
- **Output / Prediction Target**: <!-- TODO -->
- **Operating Scale**: <!-- TODO -->

## 2. Domain Hard Constraints (Why Generic SOTA Breaks)
- **Data / Supervision Constraints**: <!-- TODO -->
- **Physical / Mathematical / Safety Constraints**: <!-- TODO -->
- **Distribution Shift / Confounders**: <!-- TODO -->
- **Compute / Latency / Engineering Limits**: <!-- TODO -->

## 3. Existing Domain Bottlenecks
- <!-- Concrete failure mode #1 -->
- <!-- Concrete failure mode #2 -->

## 4. Core Proposed Angle (Hypothesis Under Evaluation)
- **Assumption / Mechanism Changed**: <!-- TODO -->
- **Expected Effect**: <!-- TODO -->
- **Explicit Out-of-Scope (Negative Scope)**: <!-- TODO -->
"""


def _screening_template() -> str:
    return """# Three-Gate Screening Log (Step 3)

| Key | Track | Gate 1: Setting Compatibility | Gate 2: Transfer Failure Analysis (If Generic / Track B) | Gate 3: Evaluation Alignment | Disposition | Priority |
| :--- | :---: | :--- | :--- | :--- | :--- | :---: |

## Full-Text Reading Queue (For Step 4)
<!-- List P0 (Potential Q1) papers first; all Q1 candidates must reach Evidence Tier L3 before final Step 5 verdict -->
"""


def _synthesis_template() -> str:
    return """# Multi-Paper Comparison, Novelty Audit & Related Work Blueprint (Step 5)

- **Anchor Card**: `anchor.md`
- **Overall Verdict Status**: `PROVISIONAL — Pending Full-Text Inspection`

## 1. Multi-Dimensional Comparison Matrix
| Paper & Year | Evidence Tier | Problem & Setting | Core Assumptions | Bottleneck Attribution | Core Mechanism Difference | Ablation & Failure Boundaries |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |

## 2. Four-Quadrant Classification (Q1–Q4)
| Quadrant | Assigned Papers | Matching Rationale (vs. Anchor Card) | Narrative Role in Related Work |
| :--- | :--- | :--- | :--- |
| **Q1: Direct Competitors** | | Same domain problem + similar mechanism/angle | Head-to-head mechanism & assumption differentiation |
| **Q2: Same-Domain Alternatives** | | Same domain problem + different mechanism/assumptions | Mainline baselines showing why our angle fits domain bottlenecks better |
| **Q3: Cross-Domain References** | | Different domain problem + similar mechanism | Transferable inspiration with explicit domain adaptation barriers |
| **Q4: Generic Background** | | Generic SOTA ignoring domain constraints | Motivation counterexamples proving why off-the-shelf methods fail |

## 3. Structured Novelty Audit
<!-- Fill using references/novelty-rubric.md -->

## 4. Reviewer #2 Steelman Stress-Test & Defense Plan
| # | Harsh Reviewer Attack (Steelman) | Cited Q1/Q2/Q3 Ammunition | Attack Severity | Required Evidence / Ablation / Reframing |
| :-: | :--- | :--- | :---: | :--- |

## 5. Research Gaps & Pain-Point-Driven Related Work Outline
<!-- Group by unbroken assumptions & technical pain points, never chronologically -->
"""


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.dir).resolve()
    cards_dir = root / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)

    created: List[str] = []
    skipped: List[str] = []

    files = {
        root / "anchor.md": _anchor_template(args.topic or root.name),
        root / "screening.md": _screening_template(),
        root / "synthesis.md": _synthesis_template(),
        root / "candidates.md": "# Candidate Paper Registry (Step 2)\n\nRun `scripts/search_papers.py` or `scripts/snowball_citations.py` with `--merge-into candidates.json --out-md candidates.md`.\n",
    }
    for path, content in files.items():
        if path.exists() and not args.force:
            skipped.append(path.name)
        else:
            path.write_text(content, encoding="utf-8")
            created.append(path.name)

    cand_json = root / "candidates.json"
    if not cand_json.exists() or args.force:
        save_candidates_store(cand_json, {"topic": args.topic or root.name, "queries": [], "candidates": []})
        created.append("candidates.json")
    else:
        skipped.append("candidates.json")

    print(f"Workspace initialized: {root}")
    if created:
        print(f"  Created: {', '.join(created)}")
    if skipped:
        print(f"  Kept existing: {', '.join(skipped)}")
    print(f"  Cards directory: {cards_dir}")
    return 0


def _parse_frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---", text, flags=re.DOTALL)
    if not m:
        return {}
    meta: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            v = v.split("#", 1)[0].strip().strip('"').strip("'")
            meta[k.strip().lower()] = v
    return meta


def cmd_status(args: argparse.Namespace) -> int:
    root = Path(args.dir).resolve()
    if not root.exists():
        print(f"ERROR: Workspace directory not found: {root}", file=sys.stderr)
        return 1

    print(f"=== Literature Review Workspace Status: {root} ===")

    # 1. Anchor Card check
    anchor = root / "anchor.md"
    if anchor.exists():
        atext = anchor.read_text(encoding="utf-8", errors="replace")
        todos = len(re.findall(r"<!--\s*TODO", atext, flags=re.IGNORECASE))
        status_str = "READY" if todos == 0 else f"INCOMPLETE ({todos} TODO placeholders remaining)"
        print(f"[Step 1] anchor.md: {status_str}")
    else:
        print("[Step 1] anchor.md: MISSING")

    # 2. Candidates check
    cand_json = root / "candidates.json"
    if cand_json.exists():
        store = load_candidates_store(cand_json)
        cands = store.get("candidates") or []
        track_a = sum(1 for c in cands if "A" in (c.get("tracks") or []))
        track_b = sum(1 for c in cands if "B" in (c.get("tracks") or []))
        verified = sum(1 for c in cands if str(c.get("verification_status", "")).startswith("VERIFIED"))
        preprints = sum(1 for c in cands if c.get("publication_status") == "preprint")
        retracted = sum(1 for c in cands if c.get("is_retracted") or c.get("publication_status") == "retracted")
        print(
            f"[Step 2] candidates.json: {len(cands)} total "
            f"(Track A: {track_a}, Track B: {track_b}, Verified: {verified}, Preprints: {preprints}, Retracted: {retracted})"
        )
    else:
        print("[Step 2] candidates.json: MISSING")

    # 3. Screening check
    screening = root / "screening.md"
    if screening.exists():
        stext = screening.read_text(encoding="utf-8", errors="replace")
        rows = [ln for ln in stext.splitlines() if ln.startswith("|") and not ln.startswith("| Key") and not ln.startswith("| :---")]
        print(f"[Step 3] screening.md: {len(rows)} screened row(s)")
    else:
        print("[Step 3] screening.md: MISSING")

    # 4. Mechanism cards check
    cards_dir = root / "cards"
    tier_counts = {"L0": 0, "L1": 0, "L2": 0, "L3": 0, "UNKNOWN": 0}
    q_counts = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0, "UNASSIGNED": 0}
    q1_below_l3: List[str] = []
    missing_detail_cards: List[str] = []

    card_files = sorted(cards_dir.glob("*.md")) if cards_dir.exists() else []
    for cf in card_files:
        text = cf.read_text(encoding="utf-8", errors="replace")
        fm = _parse_frontmatter(text)
        tier = fm.get("evidence_tier", "UNKNOWN").upper()
        if tier not in tier_counts:
            tier = "UNKNOWN"
        tier_counts[tier] += 1

        quad = fm.get("preliminary_quadrant", "UNASSIGNED").upper()
        if quad not in q_counts:
            quad = "UNASSIGNED"
        q_counts[quad] += 1

        if quad == "Q1" and tier != "L3":
            q1_below_l3.append(f"{cf.stem} ({tier})")
        if "缺少正文细节" in text or "Missing full-text detail" in text:
            missing_detail_cards.append(cf.stem)

    print(
        f"[Step 4] cards/: {len(card_files)} mechanism card(s) | "
        f"Tiers: L3={tier_counts['L3']}, L2={tier_counts['L2']}, L1={tier_counts['L1']}, L0={tier_counts['L0']} | "
        f"Quadrants: Q1={q_counts['Q1']}, Q2={q_counts['Q2']}, Q3={q_counts['Q3']}, Q4={q_counts['Q4']}"
    )

    # 5. Verdict Confidence Ceiling check
    if len(card_files) == 0:
        ceiling = "EXPLORATORY (No mechanism cards extracted yet)"
    elif q1_below_l3:
        ceiling = f"PROVISIONAL — Q1 competitors below L3: {', '.join(q1_below_l3)}"
    elif tier_counts["L3"] == 0:
        ceiling = "EXPLORATORY — No L3 full-text cards yet"
    else:
        ceiling = "ELIGIBLE FOR CONFIRMED-EVIDENCE (All tagged Q1 cards are L3)"

    print(f"[Step 5] Verdict Confidence Ceiling: {ceiling}")
    if missing_detail_cards:
        print(f"  Cards containing missing-full-text flags: {', '.join(missing_detail_cards)}")
    if len(card_files) > 15:
        print("  WARNING: >15 cards detected. Cluster by methodological school into batches of 5-15 for Step 5.")
    return 0


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Initialize or audit a rigorous-literature-review workspace.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Create a persistent literature review workspace.")
    p_init.add_argument("--dir", required=True, help="Target workspace directory path.")
    p_init.add_argument("--topic", default="", help="Working research topic title.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing template files.")
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Audit workspace completeness and Evidence Confidence Ceiling.")
    p_status.add_argument("--dir", required=True, help="Existing workspace directory path.")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
