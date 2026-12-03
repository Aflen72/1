#!/usr/bin/env python3
"""Structured academic PDF section extractor for Step 4 Full-Text Mechanism Cards.

Extracts text in column-aware reading order (handling two-column conference/journal
PDFs cleanly via PyMuPDF/fitz, with automatic fallback to pypdf, pdfplumber,
pypdfium2, or pdftotext) and splits the paper into canonical sections with [Page N]
markers so Methods, Experiments/Ablations, and Limitations are never hallucinated.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lit_common import ensure_utf8_stdio


SECTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("abstract", re.compile(r"^(?:[0-9IVX]+\.?\s*)?abstract\b", re.IGNORECASE)),
    ("introduction", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:introduction|overview|background and motivation)\b", re.IGNORECASE)),
    ("related_work", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:related\s+work|literature\s+review|prior\s+work|background|preliminaries\s+and\s+related)\b", re.IGNORECASE)),
    ("method", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:method|methods|methodology|approach|proposed\s+\w+|framework|model|algorithm|formulation|problem\s+formulation|preliminaries|theoretical\s+analysis|theory|architecture|system\s+design|materials\s+and\s+methods)\b", re.IGNORECASE)),
    ("experiments", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:experiment|experiments|experimental\s+\w+|evaluation|empirical\s+\w+|results|results\s+and\s+analysis|ablation|benchmarks?|case\s+stud(?:y|ies)|implementation\s+details)\b", re.IGNORECASE)),
    ("limitations", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:limitation|limitations|discussion|discussion\s+and\s+limitations?|failure\s+cases?|broader\s+impact|ethical\s+considerations?|threats?\s+to\s+validity|societal\s+impact)\b", re.IGNORECASE)),
    ("conclusion", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:conclusion|conclusions|concluding\s+remarks|summary|summary\s+and\s+future\s+work|future\s+work)\b", re.IGNORECASE)),
    ("references", re.compile(r"^(?:[0-9IVX]+\.?\s*)?(?:references|bibliography)\b", re.IGNORECASE)),
    ("appendix", re.compile(r"^(?:appendix|appendices|supplementary\s+material|supplemental\s+material|[A-H]\.\s+\w+)\b", re.IGNORECASE)),
]

LIMITATION_KEYWORDS = re.compile(
    r"\b(limitation|limitations|failure\s+case|failure\s+mode|drawback|weakness|shortcoming|"
    r"caveat|threats?\s+to\s+validity|fails?\s+when|degrades?\s+when|cannot\s+handle|"
    r"restricted\s+to|assumes?\s+that|future\s+work\s+will\s+address|computational\s+bottleneck)\b",
    re.IGNORECASE,
)


@dataclass
class SectionChunk:
    canonical: str
    heading: str
    start_page: int
    end_page: int
    lines: List[str]

    @property
    def text(self) -> str:
        return "\n".join(self.lines).strip()


def _extract_pages_fitz(pdf_path: Path) -> List[str]:
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        import fitz  # type: ignore

    pages: List[str] = []
    with fitz.open(str(pdf_path)) as doc:
        for page in doc:
            w = float(page.rect.width or 612.0)
            raw_blocks = page.get_text("blocks") or []
            text_blocks = [b for b in raw_blocks if len(b) >= 5 and isinstance(b[4], str) and b[4].strip()]
            if not text_blocks:
                pages.append("")
                continue

            # Detect two-column layout cleanly
            left_blocks = [b for b in text_blocks if b[2] <= w * 0.54]
            right_blocks = [b for b in text_blocks if b[0] >= w * 0.46]
            span_blocks = [b for b in text_blocks if b[0] < w * 0.46 and b[2] > w * 0.54]

            if len(left_blocks) >= 2 and len(right_blocks) >= 2:
                # Partition spanning blocks into header (above columns), middle, and footer
                col_top = min(min(b[1] for b in left_blocks), min(b[1] for b in right_blocks))
                col_bot = max(max(b[3] for b in left_blocks), max(b[3] for b in right_blocks))
                top_span = sorted([b for b in span_blocks if b[3] <= col_top + 15], key=lambda b: (b[1], b[0]))
                bot_span = sorted([b for b in span_blocks if b[1] >= col_bot - 15], key=lambda b: (b[1], b[0]))
                mid_span = sorted([b for b in span_blocks if b not in top_span and b not in bot_span], key=lambda b: (b[1], b[0]))
                ordered = (
                    top_span
                    + sorted(left_blocks, key=lambda b: (b[1], b[0]))
                    + sorted(right_blocks, key=lambda b: (b[1], b[0]))
                    + mid_span
                    + bot_span
                )
            else:
                ordered = sorted(text_blocks, key=lambda b: (round(b[1], 1), b[0]))

            page_txt = "\n\n".join(b[4].strip() for b in ordered)
            pages.append(page_txt)
    return pages


def _extract_pages_pypdf(pdf_path: Path) -> List[str]:
    from pypdf import PdfReader  # type: ignore

    reader = PdfReader(str(pdf_path))
    return [(p.extract_text() or "") for p in reader.pages]


def _extract_pages_pdfplumber(pdf_path: Path) -> List[str]:
    import pdfplumber  # type: ignore

    pages: List[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for p in pdf.pages:
            pages.append(p.extract_text() or "")
    return pages


def _extract_pages_pypdfium2(pdf_path: Path) -> List[str]:
    import pypdfium2 as pdfium  # type: ignore

    pages: List[str] = []
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        for i in range(len(pdf)):
            page = pdf[i]
            textpage = page.get_textpage()
            pages.append(textpage.get_text_range() or "")
            textpage.close()
            page.close()
    finally:
        pdf.close()
    return pages


def _extract_pages_pdftotext(pdf_path: Path) -> List[str]:
    exe = shutil.which("pdftotext")
    if not exe:
        raise RuntimeError("pdftotext not found")
    proc = subprocess.run([exe, "-layout", str(pdf_path), "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    return proc.stdout.split("\f")


def extract_pdf_pages(pdf_path: Path) -> Tuple[List[str], str]:
    backends = [
        ("pymupdf", "pymupdf", _extract_pages_fitz),
        ("fitz (PyMuPDF)", "fitz", _extract_pages_fitz),
        ("pypdf", "pypdf", _extract_pages_pypdf),
        ("pdfplumber", "pdfplumber", _extract_pages_pdfplumber),
        ("pypdfium2", "pypdfium2", _extract_pages_pypdfium2),
    ]
    for label, mod_name, fn in backends:
        if importlib.util.find_spec(mod_name) is not None:
            return fn(pdf_path), label
    if shutil.which("pdftotext"):
        return _extract_pages_pdftotext(pdf_path), "pdftotext"
    raise RuntimeError(
        "No PDF backend available. Install PyMuPDF (`pip install pymupdf`) or pypdf (`pip install pypdf`)."
    )


def _match_heading(line: str, in_references: bool) -> Optional[Tuple[str, str]]:
    s = re.sub(r"\s+", " ", line).strip()
    if not s or len(s) > 95 or len(s) < 3:
        return None
    # Skip sentences ending with period (except numbered short headings) or math/table rows
    if s.endswith(".") and len(s) > 45:
        return None
    if sum(ch.isdigit() for ch in s) > len(s) * 0.45:
        return None
    # Avoid matching inline references once inside References unless it's Appendix
    if in_references:
        if re.match(r"^(?:appendix|appendices|supplementary\s+material|[A-H]\.\s+[A-Z])", s, flags=re.IGNORECASE):
            return ("appendix", s)
        return None

    for canonical, pat in SECTION_PATTERNS:
        if pat.match(s):
            # Guard against false positives like "Results show that our model achieves..."
            words = s.split()
            if len(words) > 10:
                continue
            if canonical == "abstract" and len(words) > 3:
                continue
            if canonical == "appendix" and re.match(r"^[A-H]\.\s+", s) and len(words) < 2:
                continue
            return (canonical, s)

    # Generic numbered top-level heading (e.g. "3. Physics-Constrained Diffusion") -> classify by context
    if re.match(r"^(?:[1-9]|1[0-5])(?:\.[1-9])?\s+[A-Z][A-Za-z0-9\-:,\s]{2,70}$", s) and len(s.split()) <= 10:
        low = s.lower()
        if any(k in low for k in ("ablation", "experiment", "eval", "result", "dataset", "setup", "benchmark")):
            return ("experiments", s)
        if any(k in low for k in ("limit", "discuss", "fail", "ethic", "broader", "impact", "validity")):
            return ("limitations", s)
        if any(k in low for k in ("conclu", "future", "summar")):
            return ("conclusion", s)
        if any(k in low for k in ("relat", "prior", "background", "review")):
            return ("related_work", s)
        if any(k in low for k in ("intro",)):
            return ("introduction", s)
        if re.match(r"^(?:[2-5])\s+", s):
            return ("method", s)
    return None


def segment_paper(pages: List[str]) -> List[SectionChunk]:
    sections: List[SectionChunk] = [
        SectionChunk(canonical="frontmatter", heading="Title & Frontmatter", start_page=1, end_page=1, lines=[])
    ]
    in_references = False

    for page_idx, page_text in enumerate(pages, start=1):
        # Re-join hyphenated line breaks cleanly
        cleaned_page = re.sub(r"(\w)-\n(\w)", r"\1\2", page_text)
        page_marked = False
        for raw_line in cleaned_page.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            hit = _match_heading(line, in_references=in_references)
            if hit:
                canon, heading = hit
                if canon == "references":
                    in_references = True
                elif canon == "appendix":
                    in_references = False
                sections.append(
                    SectionChunk(
                        canonical=canon,
                        heading=heading,
                        start_page=page_idx,
                        end_page=page_idx,
                        lines=[f"[Page {page_idx}]"],
                    )
                )
                page_marked = True
            else:
                cur = sections[-1]
                cur.end_page = page_idx
                if not page_marked:
                    cur.lines.append(f"[Page {page_idx}]")
                    page_marked = True
                cur.lines.append(line)

    return [s for s in sections if s.text]


def scan_embedded_limitations(pages: List[str]) -> List[str]:
    """Scan all non-reference pages for paragraphs mentioning limitations/failure modes."""
    hits: List[str] = []
    for page_idx, page_text in enumerate(pages, start=1):
        if re.search(r"^\s*references\s*$", page_text, flags=re.IGNORECASE | re.MULTILINE):
            # Stop scanning after References starts on this page
            page_text = re.split(r"^\s*references\s*$", page_text, maxsplit=1, flags=re.IGNORECASE | re.MULTILINE)[0]
        paragraphs = re.split(r"\n{2,}", page_text)
        for para in paragraphs:
            compact = re.sub(r"\s+", " ", para).strip()
            if len(compact) < 60:
                continue
            if LIMITATION_KEYWORDS.search(compact):
                hits.append(f"- **[Page {page_idx}]**: {compact[:700]}")
                if len(hits) >= 12:
                    return hits
    return hits


def parse_page_spec(spec: str, total_pages: int) -> List[int]:
    chosen: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = max(1, int(a))
            end = min(total_pages, int(b))
            chosen.extend(range(start, end + 1))
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                chosen.append(p)
    return sorted(set(chosen))


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Extract structured sections from an academic PDF for Step 4 Mechanism Cards.")
    parser.add_argument("pdf", help="Path to local PDF file.")
    parser.add_argument("--toc-only", action="store_true", help="Print detected section map, page ranges, and character counts only.")
    parser.add_argument(
        "--sections",
        default="frontmatter,abstract,method,experiments,limitations,conclusion",
        help="Comma-separated canonical sections to extract (or 'all'). Choices: frontmatter,abstract,introduction,related_work,method,experiments,limitations,conclusion,appendix,references.",
    )
    parser.add_argument("--pages", default=None, help="Optional explicit 1-indexed page ranges (e.g. '1-4,8-10') bypassing section filter.")
    parser.add_argument("--max-chars", type=int, default=40000, help="Maximum total characters to output (default: 40000).")
    parser.add_argument("--out", default=None, help="Optional output Markdown file path.")
    args = parser.parse_args()

    pdf_path = Path(args.pdf).resolve()
    if not pdf_path.exists():
        print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
        return 1

    try:
        pages, backend = extract_pdf_pages(pdf_path)
    except Exception as exc:
        print(f"ERROR: Failed to read PDF: {exc}", file=sys.stderr)
        return 2

    sections = segment_paper(pages)
    out_lines: List[str] = [
        f"# PDF Extraction: `{pdf_path.name}`",
        f"- **Backend**: `{backend}` | **Pages**: `{len(pages)}` | **Detected Sections**: `{len(sections)}`",
        "",
    ]

    if args.toc_only:
        out_lines.extend([
            "## Detected Section Structure",
            "| # | Canonical Bucket | Detected Heading | Pages | Chars |",
            "| :-: | :--- | :--- | :---: | ---: |",
        ])
        for idx, sec in enumerate(sections, 1):
            p_rng = f"{sec.start_page}" if sec.start_page == sec.end_page else f"{sec.start_page}-{sec.end_page}"
            out_lines.append(f"| {idx} | `{sec.canonical}` | {sec.heading.replace('|', '/')} | {p_rng} | {len(sec.text)} |")
        has_lim = any(s.canonical == "limitations" for s in sections)
        if not has_lim:
            out_lines.append("")
            out_lines.append("> **Note**: No standalone `Limitations` heading detected; requesting `--sections ...,limitations` will run an automatic embedded limitation/failure-mode paragraph scan.")
        rendered = "\n".join(out_lines) + "\n"
    elif args.pages:
        chosen = parse_page_spec(args.pages, len(pages))
        for pno in chosen:
            out_lines.append(f"## Page {pno}")
            out_lines.append(pages[pno - 1].strip())
            out_lines.append("")
        rendered = "\n".join(out_lines)
    else:
        wanted = {s.strip().lower() for s in args.sections.split(",") if s.strip()}
        include_all = "all" in wanted
        matched_secs = [s for s in sections if include_all or s.canonical in wanted]

        found_buckets = {s.canonical for s in matched_secs}
        missing_buckets = sorted(wanted - found_buckets) if not include_all else []
        out_lines.append(f"- **Requested Sections**: `{args.sections}`")
        if missing_buckets:
            out_lines.append(f"- **Not Matched by Heading**: `{', '.join(missing_buckets)}` *(inspect `--toc-only` or `--pages` if headings use custom titles)*")
        out_lines.append("")

        for sec in matched_secs:
            p_rng = f"p.{sec.start_page}" if sec.start_page == sec.end_page else f"pp.{sec.start_page}-{sec.end_page}"
            out_lines.append(f"## [{sec.canonical.upper()}] {sec.heading} ({p_rng})")
            out_lines.append(sec.text)
            out_lines.append("")

        if ("limitations" in wanted or include_all) and "limitations" not in found_buckets:
            embedded = scan_embedded_limitations(pages)
            out_lines.append("## [EMBEDDED LIMITATION / FAILURE-MODE SCAN]")
            if embedded:
                out_lines.extend(embedded)
            else:
                out_lines.append("*No explicit limitation or failure-mode paragraphs matched keyword scan — verify manually in Discussion/Conclusion before Step 4.*")
            out_lines.append("")

        rendered = "\n".join(out_lines)

    if len(rendered) > args.max_chars:
        rendered = (
            rendered[: args.max_chars]
            + f"\n\n> **[TRUNCATED at {args.max_chars} chars of {len(rendered)} total]** — re-run with `--sections` subset or `--pages` to inspect remaining sections without loss.\n"
        )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote extracted sections ({len(rendered)} chars) to {out_path}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
