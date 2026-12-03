#!/usr/bin/env python3
"""Anti-hallucination citation verifier against CrossRef, OpenAlex, and arXiv.

Checks a single paper (--doi / --arxiv / --title) or a batch file
(.json candidates store, .bib BibTeX, or .md/.txt citation list) and classifies
each entry as:
  - VERIFIED
  - VERIFIED_PREPRINT_ONLY
  - METADATA_MISMATCH
  - RETRACTED
  - UNVERIFIED_POSSIBLE_HALLUCINATION
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lit_common import (
    clean_text,
    ensure_utf8_stdio,
    http_get_json,
    http_get_text,
    infer_publication_status,
    load_candidates_store,
    normalize_arxiv_id,
    normalize_doi,
    parse_openalex_work,
    title_similarity,
)


def _lookup_crossref_doi(doi: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/:")
    data, err = http_get_json(url)
    if err or not isinstance(data, dict) or not data.get("message"):
        return None, err
    m = data["message"]
    titles = m.get("title") or []
    year = None
    for df in ("published-print", "published-online", "issued", "created"):
        parts = ((m.get(df) or {}).get("date-parts") or [[]])[0]
        if parts and isinstance(parts[0], int):
            year = parts[0]
            break
    containers = m.get("container-title") or []
    venue = clean_text(containers[0] if containers else (m.get("publisher") or ""))
    authors = []
    for a in m.get("author") or []:
        full = f"{a.get('given', '')} {a.get('family', '')}".strip() or a.get("name", "")
        if full:
            authors.append(clean_text(full))
    return {
        "title": clean_text(titles[0] if titles else ""),
        "year": year,
        "venue": venue,
        "authors": authors,
        "doi": normalize_doi(m.get("DOI") or doi),
        "publication_status": infer_publication_status(venue=venue, doi=doi, work_type=str(m.get("type") or "")),
        "is_retracted": False,
        "source": "crossref",
    }, None


def _lookup_openalex(doi: str = "", title: str = "", email: Optional[str] = None, api_key: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    params: Dict[str, str] = {}
    contact = email or os.environ.get("OPENALEX_EMAIL")
    if contact:
        params["mailto"] = contact
    key = api_key or os.environ.get("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key

    if doi:
        qs = urllib.parse.urlencode(params)
        url = "https://api.openalex.org/works/https://doi.org/" + urllib.parse.quote(doi, safe="/:") + (f"?{qs}" if qs else "")
        data, err = http_get_json(url)
        if not err and isinstance(data, dict) and data.get("id"):
            rec = parse_openalex_work(data)
            rec["source"] = "openalex"
            return rec, None
        return None, err

    if title:
        params["search"] = title
        params["per-page"] = "5"
        data, err = http_get_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
        if err or not isinstance(data, dict):
            return None, err
        best_rec, best_sim = None, 0.0
        for w in data.get("results") or []:
            rec = parse_openalex_work(w)
            sim = title_similarity(title, rec.get("title") or "")
            if sim > best_sim:
                best_rec, best_sim = rec, sim
        if best_rec:
            best_rec["source"] = "openalex"
            best_rec["_title_sim"] = best_sim
            return best_rec, None
    return None, None


def _lookup_arxiv(arxiv_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": arxiv_id})
    xml_text, err = http_get_text(url)
    if err or not xml_text:
        return None, err
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return None, str(exc)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        return None, "arXiv entry not found"
    title = clean_text(entry.findtext("atom:title", "", ns))
    if not title or title.lower() == "error":
        return None, "arXiv entry invalid"
    published = (entry.findtext("atom:published", "", ns) or "").strip()
    year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None
    authors = [clean_text(a.findtext("atom:name", "", ns)) for a in entry.findall("atom:author", ns) if a.findtext("atom:name", "", ns)]
    doi = normalize_doi(entry.findtext("arxiv:doi", "", ns))
    jref = clean_text(entry.findtext("arxiv:journal_ref", "", ns))
    return {
        "title": title,
        "year": year,
        "venue": jref or "arXiv",
        "authors": authors,
        "doi": doi,
        "arxiv_id": arxiv_id,
        "publication_status": "peer-reviewed" if jref else "preprint",
        "is_retracted": False,
        "source": "arxiv",
    }, None


def _lookup_crossref_title(title: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode({"query.title": title, "rows": "3"})
    data, err = http_get_json(url)
    if err or not isinstance(data, dict):
        return None, err
    best, best_sim = None, 0.0
    for m in ((data.get("message") or {}).get("items")) or []:
        t = clean_text((m.get("title") or [""])[0])
        sim = title_similarity(title, t)
        if sim > best_sim:
            year = None
            for df in ("published-print", "published-online", "issued", "created"):
                parts = ((m.get(df) or {}).get("date-parts") or [[]])[0]
                if parts and isinstance(parts[0], int):
                    year = parts[0]
                    break
            containers = m.get("container-title") or []
            venue = clean_text(containers[0] if containers else (m.get("publisher") or ""))
            doi = normalize_doi(m.get("DOI"))
            best = {
                "title": t,
                "year": year,
                "venue": venue,
                "doi": doi,
                "publication_status": infer_publication_status(venue=venue, doi=doi, work_type=str(m.get("type") or "")),
                "is_retracted": False,
                "source": "crossref",
                "_title_sim": sim,
            }
            best_sim = sim
    return best, None


def verify_one(
    item: Dict[str, Any],
    email: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    raw_title = clean_text(item.get("title") or "")
    raw_doi = normalize_doi(item.get("doi"))
    raw_arxiv = normalize_arxiv_id(item.get("arxiv_id") or item.get("arxiv") or "")
    raw_year = item.get("year")
    try:
        raw_year = int(raw_year) if raw_year is not None and str(raw_year).strip().isdigit() else None
    except ValueError:
        raw_year = None

    matched: Optional[Dict[str, Any]] = None
    notes: List[str] = []
    errors: List[str] = []

    # 1. Verify DOI directly if given
    if raw_doi:
        oa_rec, oa_err = _lookup_openalex(doi=raw_doi, email=email, api_key=api_key)
        cr_rec, cr_err = _lookup_crossref_doi(raw_doi)
        if oa_rec:
            matched = oa_rec
            if cr_rec and not matched.get("venue") and cr_rec.get("venue"):
                matched["venue"] = cr_rec["venue"]
        elif cr_rec:
            matched = cr_rec
        else:
            notes.append(f"DOI `{raw_doi}` failed to resolve in OpenAlex/CrossRef")
            if oa_err:
                errors.append(f"openalex:{oa_err}")
            if cr_err:
                errors.append(f"crossref:{cr_err}")

    # 2. Verify arXiv ID directly if given
    if not matched and raw_arxiv:
        ax_rec, ax_err = _lookup_arxiv(raw_arxiv)
        if ax_rec:
            matched = ax_rec
            # Check if OpenAlex knows a peer-reviewed published version
            oa_pub, _ = _lookup_openalex(title=ax_rec["title"], email=email, api_key=api_key)
            if oa_pub and title_similarity(ax_rec["title"], oa_pub.get("title") or "") >= 0.90:
                if oa_pub.get("publication_status") == "peer-reviewed":
                    notes.append(f"Published version found: {oa_pub.get('venue')} ({oa_pub.get('year')}, DOI:{oa_pub.get('doi')})")
                    oa_pub["arxiv_id"] = raw_arxiv
                    matched = oa_pub
                elif oa_pub.get("is_retracted"):
                    matched["is_retracted"] = True
        elif ax_err:
            errors.append(f"arxiv:{ax_err}")

    # 3. Verify by title lookup if still unmatched
    if not matched and raw_title:
        oa_rec, oa_err = _lookup_openalex(title=raw_title, email=email, api_key=api_key)
        cr_rec, cr_err = _lookup_crossref_title(raw_title)
        if oa_err:
            errors.append(f"openalex:{oa_err}")
        if cr_err:
            errors.append(f"crossref:{cr_err}")

        oa_sim = (oa_rec or {}).get("_title_sim", 0.0)
        cr_sim = (cr_rec or {}).get("_title_sim", 0.0)
        if oa_rec and oa_sim >= cr_sim:
            matched = oa_rec
        elif cr_rec:
            matched = cr_rec

    # Classify verdict
    if not matched:
        status = "NETWORK_OR_API_ERROR" if errors and not (raw_doi and "404" in " ".join(errors)) else "UNVERIFIED_POSSIBLE_HALLUCINATION"
        return {
            "input": item,
            "status": status,
            "title_similarity": 0.0,
            "matched": None,
            "notes": notes + errors,
        }

    sim = title_similarity(raw_title, matched.get("title") or "") if raw_title else 1.0
    mismatches: List[str] = []

    if matched.get("is_retracted"):
        status = "RETRACTED"
        notes.append("OpenAlex flags this work as RETRACTED.")
    elif raw_title and sim < 0.78:
        status = "METADATA_MISMATCH" if raw_doi or raw_arxiv else "UNVERIFIED_POSSIBLE_HALLUCINATION"
        mismatches.append(f"Title mismatch (sim={sim:.2f}): expected '{raw_title}', got '{matched.get('title')}'")
    else:
        if raw_year and matched.get("year") and abs(raw_year - int(matched["year"])) > 2:
            mismatches.append(f"Year mismatch: claimed {raw_year}, registry says {matched['year']}")
        if raw_doi and matched.get("doi") and raw_doi != matched["doi"] and not raw_doi.startswith("10.48550/"):
            mismatches.append(f"DOI mismatch: claimed {raw_doi}, registry says {matched['doi']}")

        if mismatches:
            status = "METADATA_MISMATCH"
        elif matched.get("publication_status") == "preprint":
            status = "VERIFIED_PREPRINT_ONLY"
        else:
            status = "VERIFIED"

    return {
        "input": item,
        "status": status,
        "title_similarity": round(sim, 3),
        "matched": {
            "title": matched.get("title"),
            "year": matched.get("year"),
            "venue": matched.get("venue"),
            "doi": matched.get("doi") or "",
            "arxiv_id": matched.get("arxiv_id") or raw_arxiv,
            "publication_status": matched.get("publication_status"),
            "source": matched.get("source"),
        },
        "notes": notes + mismatches,
    }


def load_batch(path: Path) -> List[Dict[str, Any]]:
    ext = path.suffix.lower()
    raw = path.read_text(encoding="utf-8", errors="replace")
    if ext == ".json":
        store = load_candidates_store(path)
        return store.get("candidates") or []

    if ext == ".bib":
        entries: List[Dict[str, Any]] = []
        for block in re.split(r"(?=@\w+\s*\{)", raw):
            block = block.strip()
            if not block.startswith("@"):
                continue
            def _field(name: str) -> str:
                m = re.search(rf"\b{name}\s*=\s*(?:\{{([^{{}}]*(?:\{{[^{{}}]*\}}[^{{}}]*)*)\}}|\"([^\"]*)\"|(\d{{4}}))", block, flags=re.IGNORECASE | re.DOTALL)
                if not m:
                    return ""
                return clean_text(m.group(1) or m.group(2) or m.group(3) or "")
            key_m = re.match(r"@\w+\s*\{\s*([^,\s]+)", block)
            entries.append({
                "citation_key": key_m.group(1) if key_m else "",
                "title": _field("title").replace("{", "").replace("}", ""),
                "year": _field("year") or None,
                "doi": _field("doi"),
                "arxiv_id": _field("eprint"),
            })
        return [e for e in entries if e.get("title") or e.get("doi") or e.get("arxiv_id")]

    # Markdown or plain text: one reference per non-empty line
    items: List[Dict[str, Any]] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("| :---"):
            continue
        s = re.sub(r"^[-*•\d.)\]]+\s*", "", s)
        doi_m = re.search(r"(10\.\d{4,9}/[^\s,;\]\)|>]+)", s)
        ax_m = re.search(r"arXiv[:\s]*(\d{4}\.\d{4,5})", s, flags=re.IGNORECASE)
        yr_m = re.search(r"\b(19\d{2}|20\d{2})\b", s)
        # Strip URLs/DOIs to get rough title string
        title_guess = re.sub(r"https?://\S+", "", s)
        title_guess = re.sub(r"doi:\s*\S+", "", title_guess, flags=re.IGNORECASE).strip(" .|\"'")
        items.append({
            "title": title_guess,
            "doi": doi_m.group(1) if doi_m else "",
            "arxiv_id": ax_m.group(1) if ax_m else "",
            "year": int(yr_m.group(1)) if yr_m else None,
        })
    return items


def render_report_md(results: List[Dict[str, Any]]) -> str:
    counts: Dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    lines = [
        "# Citation Verification Report",
        "",
        f"- **Total Checked**: `{len(results)}` | **Summary**: {summary}",
        "",
        "| # | Input Title / ID | Verdict | Sim | Canonical Match (Year / Venue / ID) | Notes |",
        "| :-: | :--- | :---: | :-: | :--- | :--- |",
    ]
    for idx, r in enumerate(results, 1):
        inp = r["input"]
        label = inp.get("title") or inp.get("doi") or inp.get("arxiv_id") or "-"
        label = clean_text(label).replace("|", "\\|")[:80]
        m = r.get("matched") or {}
        if m:
            ident = m.get("doi") or (f"arXiv:{m.get('arxiv_id')}" if m.get("arxiv_id") else "-")
            m_str = f"{clean_text(m.get('title') or '').replace('|', '\\|')[:70]} ({m.get('year') or 'n.d.'} / {clean_text(m.get('venue') or '-')[:30]} / `{ident}`)"
        else:
            m_str = "-"
        note_str = clean_text("; ".join(r.get("notes") or [])).replace("|", "\\|")[:100]
        lines.append(f"| {idx} | {label} | **{r['status']}** | {r['title_similarity']:.2f} | {m_str} | {note_str} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Verify citations against CrossRef, OpenAlex, and arXiv to catch hallucinations/retractions.")
    parser.add_argument("--input", default=None, help="Batch file (.json, .bib, .md, .txt).")
    parser.add_argument("--doi", default=None, help="Single paper DOI to verify.")
    parser.add_argument("--arxiv", default=None, help="Single paper arXiv ID to verify.")
    parser.add_argument("--title", default=None, help="Single paper title to verify.")
    parser.add_argument("--year", type=int, default=None, help="Claimed publication year for single paper.")
    parser.add_argument("--email", default=None, help="Optional email for OpenAlex polite pool.")
    parser.add_argument("--openalex-api-key", default=None, help="Optional OpenAlex API key.")
    parser.add_argument("--out-json", default=None, help="Optional path to save JSON report.")
    parser.add_argument("--out-md", default=None, help="Optional path to save Markdown report.")
    args = parser.parse_args()

    items: List[Dict[str, Any]] = []
    if args.input:
        items = load_batch(Path(args.input))
    elif args.doi or args.arxiv or args.title:
        items = [{"title": args.title or "", "doi": args.doi or "", "arxiv_id": args.arxiv or "", "year": args.year}]
    else:
        parser.error("Provide --input <file> or at least one of --doi / --arxiv / --title.")

    results = [verify_one(it, email=args.email, api_key=args.openalex_api_key) for it in items]
    md = render_report_md(results)

    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(md, encoding="utf-8")

    print(md)
    bad = [r for r in results if r["status"] in ("UNVERIFIED_POSSIBLE_HALLUCINATION", "RETRACTED", "METADATA_MISMATCH")]
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
