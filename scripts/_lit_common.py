#!/usr/bin/env python3
"""Shared utilities for the rigorous-literature-review skill scripts.

Pure Python standard-library implementation (zero mandatory third-party deps)
for academic API access, metadata normalization, preprint-vs-published
deduplication, and JSON/Markdown/BibTeX persistence.
"""

from __future__ import annotations

import difflib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

USER_AGENT_BASE = "rigorous-literature-review-skill/1.0"

PREPRINT_VENUES = {
    "arxiv",
    "biorxiv",
    "medrxiv",
    "chemrxiv",
    "ssrn",
    "techrxiv",
    "socarxiv",
    "psyarxiv",
    "osf preprints",
    "research square",
    "preprints.org",
    "authorea",
    "openreview",
}

PREPRINT_DOI_PREFIXES = (
    "10.48550/arxiv.",
    "10.1101/",
    "10.2139/ssrn.",
    "10.21203/rs.",
    "10.26434/chemrxiv",
    "10.36227/techrxiv",
    "10.31219/",
    "10.31234/",
    "10.31235/",
    "10.20944/preprints",
)

GENERIC_PUBLISHERS = {
    "elsevier bv",
    "cold spring harbor laboratory",
    "cornell university",
    "center for open science",
    "research square platform llc",
    "ieee",
    "mdpi ag",
}

STOPWORDS = {
    "a", "an", "the", "of", "for", "in", "on", "to", "with", "via", "by",
    "and", "or", "from", "using", "toward", "towards", "based", "learning",
    "study", "analysis", "novel", "improved", "efficient", "deep", "neural",
}


def ensure_utf8_stdio() -> None:
    """Configure UTF-8 stdout/stderr on Windows consoles when supported."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_headers(extra: Optional[Dict[str, str]] = None, email: Optional[str] = None) -> Dict[str, str]:
    contact = email or os.environ.get("OPENALEX_EMAIL") or os.environ.get("ACADEMIC_API_EMAIL") or ""
    ua = f"{USER_AGENT_BASE} (mailto:{contact})" if contact else USER_AGENT_BASE
    headers = {
        "User-Agent": ua,
        "Accept": "application/json, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    if extra:
        headers.update(extra)
    return headers


def http_get_text(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 25,
    retries: int = 2,
) -> Tuple[Optional[str], Optional[str]]:
    """Perform a polite HTTP GET with retry on 429/5xx. Returns (text, error_msg)."""
    req_headers = build_headers(headers)
    last_err: Optional[str] = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=req_headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace"), None
        except urllib.error.HTTPError as exc:
            body_preview = ""
            try:
                body_preview = exc.read(300).decode("utf-8", errors="replace").strip()
            except Exception:
                pass
            last_err = f"HTTP {exc.code}: {exc.reason}" + (f" ({body_preview[:140]})" if body_preview else "")
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait_s = 1.5 * (2 ** attempt)
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if retry_after and retry_after.isdigit():
                    wait_s = min(float(retry_after), 8.0)
                time.sleep(wait_s)
                continue
            return None, last_err
        except urllib.error.URLError as exc:
            last_err = f"Network/URL error: {exc.reason}"
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))
                continue
            return None, last_err
        except Exception as exc:
            return None, f"Unexpected HTTP error: {exc}"
    return None, last_err


def http_get_json(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 25,
    retries: int = 2,
) -> Tuple[Optional[Any], Optional[str]]:
    text, err = http_get_text(url, headers=headers, timeout=timeout, retries=retries)
    if err is not None or text is None:
        return None, err
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"JSON parse error: {exc}"


def normalize_doi(raw: Optional[str]) -> str:
    if not raw:
        return ""
    s = str(raw).strip()
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    return s.strip().rstrip(".").lower()


def normalize_arxiv_id(raw: Optional[str]) -> str:
    if not raw:
        return ""
    s = str(raw).strip()
    s = re.sub(r"^https?://arxiv\.org/(abs|pdf)/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\.pdf$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^arxiv:\s*", "", s, flags=re.IGNORECASE)
    # Match new-style (YYMM.NNNNN) or old-style (cat/NNNNNNN), strip version suffix vN
    m = re.search(r"(\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?", s, flags=re.IGNORECASE)
    if m:
        return m.group(1).lower()
    return ""


def clean_text(raw: Optional[str]) -> str:
    if not raw:
        return ""
    s = html.unescape(str(raw))
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def normalize_title(raw: Optional[str]) -> str:
    s = clean_text(raw).lower()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    max_pos = -1
    for positions in inverted_index.values():
        if positions:
            local_max = max(positions)
            if local_max > max_pos:
                max_pos = local_max
    if max_pos < 0 or max_pos > 20000:
        return ""
    tokens = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            if 0 <= pos <= max_pos:
                tokens[pos] = word
    return clean_text(" ".join(t for t in tokens if t))


def infer_publication_status(
    venue: str,
    doi: str = "",
    arxiv_id: str = "",
    work_type: str = "",
    is_retracted: bool = False,
) -> str:
    if is_retracted:
        return "retracted"
    v_low = (venue or "").strip().lower()
    w_low = (work_type or "").strip().lower()
    d_low = (doi or "").strip().lower()

    is_preprint_doi = any(d_low.startswith(pref) for pref in PREPRINT_DOI_PREFIXES)
    is_preprint_venue = (not v_low) or ("preprint" in v_low) or any(pv in v_low for pv in PREPRINT_VENUES) or (v_low in GENERIC_PUBLISHERS)

    # SSRN / bioRxiv / Research Square DOIs with no real journal container are always preprints
    if is_preprint_doi and is_preprint_venue:
        return "preprint"
    if w_low in ("preprint", "posted-content") and is_preprint_venue:
        return "preprint"
    if is_preprint_venue:
        if arxiv_id or is_preprint_doi or any(pv in v_low for pv in PREPRINT_VENUES) or "preprint" in v_low:
            return "preprint"
        return "unknown"
    return "peer-reviewed"


def make_citation_key(authors: List[str], year: Optional[int], title: str) -> str:
    surname = "unknown"
    if authors:
        first = authors[0].strip()
        if "," in first:
            cand = first.split(",", 1)[0].strip()
        else:
            parts = first.split()
            cand = parts[-1] if parts else first
        cand = re.sub(r"[^a-zA-Z0-9]", "", cand).lower()
        if cand:
            surname = cand
    year_str = str(year) if year else "nd"
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", (title or "").lower()) if len(w) >= 3 and w not in STOPWORDS]
    kw = words[0] if words else "paper"
    return f"{surname}{year_str}{kw}"


def parse_openalex_work(work: Dict[str, Any], track: str = "", provenance: str = "") -> Dict[str, Any]:
    title = clean_text(work.get("display_name") or work.get("title") or "")
    year = work.get("publication_year")
    doi = normalize_doi(work.get("doi"))
    ids = work.get("ids") or {}
    openalex_id = str(work.get("id") or ids.get("openalex") or "").strip()
    if openalex_id.startswith("https://openalex.org/"):
        openalex_id = openalex_id.rsplit("/", 1)[-1]

    arxiv_id = ""
    if doi.startswith("10.48550/arxiv."):
        arxiv_id = normalize_arxiv_id(doi.replace("10.48550/arxiv.", ""))

    primary_loc = work.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    venue = clean_text(source_obj.get("display_name") or "")
    oa_pdf_url = primary_loc.get("pdf_url") or (work.get("open_access") or {}).get("oa_url") or ""

    # Inspect alternate locations for arXiv ID or peer-reviewed venue upgrade
    for loc in work.get("locations") or []:
        if not isinstance(loc, dict):
            continue
        landing = str(loc.get("landing_page_url") or "")
        pdf_u = str(loc.get("pdf_url") or "")
        if not arxiv_id:
            for candidate_url in (landing, pdf_u):
                if "arxiv.org" in candidate_url.lower():
                    arxiv_id = normalize_arxiv_id(candidate_url)
                    if arxiv_id:
                        break
        if not oa_pdf_url and pdf_u:
            oa_pdf_url = pdf_u
        loc_src = (loc.get("source") or {}).get("display_name") or ""
        loc_type = (loc.get("source") or {}).get("type") or ""
        if loc_src and infer_publication_status(venue) != "peer-reviewed" and loc_type in ("journal", "conference"):
            venue = clean_text(loc_src)

    authors: List[str] = []
    for auth in work.get("authorships") or []:
        name = ((auth or {}).get("author") or {}).get("display_name")
        if name:
            authors.append(clean_text(name))

    is_retracted = bool(work.get("is_retracted"))
    pub_status = infer_publication_status(
        venue=venue,
        doi=doi,
        arxiv_id=arxiv_id,
        work_type=str(work.get("type") or ""),
        is_retracted=is_retracted,
    )
    abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
    citations = work.get("cited_by_count")
    url = f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else (work.get("id") or ""))

    verif = "RETRACTED" if is_retracted else ("VERIFIED_PREPRINT_ONLY" if pub_status == "preprint" else "VERIFIED")
    return {
        "citation_key": make_citation_key(authors, year, title),
        "title": title,
        "authors": authors,
        "year": int(year) if isinstance(year, int) else None,
        "first_seen_year": int(year) if isinstance(year, int) else None,
        "venue": venue or ("arXiv" if arxiv_id else ""),
        "publication_status": pub_status,
        "is_retracted": is_retracted,
        "doi": doi,
        "arxiv_id": arxiv_id,
        "openalex_id": openalex_id,
        "url": url,
        "oa_pdf_url": oa_pdf_url,
        "citations": int(citations) if isinstance(citations, int) else None,
        "abstract": abstract,
        "tracks": [track] if track else [],
        "provenance": [provenance] if provenance else [],
        "sources": ["openalex"],
        "verification_status": verif,
    }


def _status_rank(status: str) -> int:
    return {"retracted": 4, "peer-reviewed": 3, "preprint": 2, "unknown": 1}.get(status, 0)


def _records_match(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if a.get("doi") and b.get("doi") and normalize_doi(a["doi"]) == normalize_doi(b["doi"]):
        return True
    if a.get("arxiv_id") and b.get("arxiv_id") and normalize_arxiv_id(a["arxiv_id"]) == normalize_arxiv_id(b["arxiv_id"]):
        return True
    if a.get("openalex_id") and b.get("openalex_id") and a["openalex_id"] == b["openalex_id"]:
        return True
    sim = title_similarity(a.get("title", ""), b.get("title", ""))
    if sim >= 0.93:
        ya, yb = a.get("year"), b.get("year")
        if ya is None or yb is None or abs(int(ya) - int(yb)) <= 2:
            return True
    return False


def _merge_two(base: Dict[str, Any], incoming: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two records representing the same paper, preferring peer-reviewed canonical metadata."""
    merged = dict(base)
    base_rank = _status_rank(base.get("publication_status", "unknown"))
    inc_rank = _status_rank(incoming.get("publication_status", "unknown"))

    # Promote peer-reviewed or retracted metadata over preprint/unknown
    if inc_rank > base_rank:
        for field in ("venue", "publication_status", "year", "verification_status"):
            if incoming.get(field):
                merged[field] = incoming[field]
        if incoming.get("doi") and not incoming["doi"].startswith("10.48550/arxiv."):
            merged["doi"] = incoming["doi"]
        if incoming.get("url"):
            merged["url"] = incoming["url"]

    # Always keep canonical non-arXiv DOI if available, and preserve arXiv ID & earliest year
    if not merged.get("doi") and incoming.get("doi"):
        merged["doi"] = incoming["doi"]
    elif (
        merged.get("doi", "").startswith("10.48550/arxiv.")
        and incoming.get("doi")
        and not incoming["doi"].startswith("10.48550/arxiv.")
    ):
        merged["doi"] = incoming["doi"]

    if not merged.get("arxiv_id") and incoming.get("arxiv_id"):
        merged["arxiv_id"] = incoming["arxiv_id"]
    if not merged.get("openalex_id") and incoming.get("openalex_id"):
        merged["openalex_id"] = incoming["openalex_id"]
    if not merged.get("oa_pdf_url") and incoming.get("oa_pdf_url"):
        merged["oa_pdf_url"] = incoming["oa_pdf_url"]
    if not merged.get("venue") and incoming.get("venue"):
        merged["venue"] = incoming["venue"]

    years = [y for y in (base.get("first_seen_year"), base.get("year"), incoming.get("first_seen_year"), incoming.get("year")) if isinstance(y, int)]
    if years:
        merged["first_seen_year"] = min(years)
    if merged.get("year") is None and incoming.get("year") is not None:
        merged["year"] = incoming["year"]

    if len(incoming.get("authors") or []) > len(merged.get("authors") or []):
        merged["authors"] = incoming["authors"]
    if len(incoming.get("abstract") or "") > len(merged.get("abstract") or ""):
        merged["abstract"] = incoming["abstract"]
    if len(incoming.get("title") or "") > len(merged.get("title") or "") and not merged.get("title"):
        merged["title"] = incoming["title"]

    c_base = merged.get("citations")
    c_inc = incoming.get("citations")
    if isinstance(c_inc, int) and (c_base is None or c_inc > c_base):
        merged["citations"] = c_inc

    if base.get("is_retracted") or incoming.get("is_retracted"):
        merged["is_retracted"] = True
        merged["publication_status"] = "retracted"
        merged["verification_status"] = "RETRACTED"

    for list_field in ("tracks", "provenance", "sources"):
        seen = list(merged.get(list_field) or [])
        for item in incoming.get(list_field) or []:
            if item and item not in seen:
                seen.append(item)
        merged[list_field] = seen

    if merged.get("doi"):
        merged["url"] = f"https://doi.org/{merged['doi']}"
    elif merged.get("arxiv_id") and not merged.get("url"):
        merged["url"] = f"https://arxiv.org/abs/{merged['arxiv_id']}"

    if not merged.get("citation_key"):
        merged["citation_key"] = make_citation_key(merged.get("authors") or [], merged.get("year"), merged.get("title") or "")
    return merged


def merge_candidates(existing: List[Dict[str, Any]], incoming: Iterable[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int, int]:
    """Deduplicate and merge candidate records. Returns (merged_list, added_count, updated_count)."""
    merged = [dict(r) for r in existing]
    added = 0
    updated = 0
    for rec in incoming:
        if not rec.get("title"):
            continue
        matched_idx = None
        for idx, cur in enumerate(merged):
            if _records_match(cur, rec):
                matched_idx = idx
                break
        if matched_idx is not None:
            merged[matched_idx] = _merge_two(merged[matched_idx], rec)
            updated += 1
        else:
            merged.append(dict(rec))
            added += 1

    # Ensure unique citation keys
    used_keys: Dict[str, int] = {}
    for rec in merged:
        base_key = rec.get("citation_key") or make_citation_key(rec.get("authors") or [], rec.get("year"), rec.get("title") or "")
        base_key = re.sub(r"[^a-zA-Z0-9_\-]", "", base_key) or "paper"
        if base_key not in used_keys:
            used_keys[base_key] = 1
            rec["citation_key"] = base_key
        else:
            suffix_idx = used_keys[base_key]
            used_keys[base_key] += 1
            # Keep existing distinct key if already suffixed and unique
            cur_k = rec.get("citation_key", "")
            if cur_k and cur_k != base_key and cur_k not in used_keys:
                used_keys[cur_k] = 1
            else:
                suffix = chr(ord("a") + min(suffix_idx, 25))
                new_k = f"{base_key}{suffix}"
                while new_k in used_keys:
                    suffix_idx += 1
                    new_k = f"{base_key}_{suffix_idx}"
                used_keys[new_k] = 1
                rec["citation_key"] = new_k
    return merged, added, updated


def load_candidates_store(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {"updated_at": "", "queries": [], "candidates": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {"updated_at": "", "queries": [], "candidates": data}
    data.setdefault("queries", [])
    data.setdefault("candidates", [])
    return data


def save_candidates_store(path: Path, store: Dict[str, Any]) -> None:
    store["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _md_escape(text: Any, max_len: int = 160) -> str:
    s = clean_text(str(text or "")).replace("|", "\\|")
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def render_candidates_markdown(store: Dict[str, Any]) -> str:
    lines: List[str] = [
        "# Candidate Paper Registry (Step 2 — Factual Metadata Only)",
        "",
        "> **Guardrail**: Retrieval is decoupled from novelty judgment. Do NOT declare strongest competitors or novelty verdicts here.",
        f"> **Last Updated (UTC)**: `{store.get('updated_at', '')}` | **Total Unique Candidates**: `{len(store.get('candidates', []))}`",
        "",
    ]

    queries = store.get("queries") or []
    if queries:
        lines.extend([
            "## Queries & Snowball Runs Executed",
            "| Date | Type | Track | Sources | Query / Seed | Added | Merged/Updated |",
            "| :--- | :--- | :---: | :--- | :--- | :---: | :---: |",
        ])
        for q in queries:
            lines.append(
                f"| {_md_escape(q.get('date'), 20)} | {_md_escape(q.get('kind', 'search'), 20)} "
                f"| {_md_escape(q.get('track', '-'), 8)} | {_md_escape(', '.join(q.get('sources') or []), 35)} "
                f"| `{_md_escape(q.get('query', ''), 90)}` | {q.get('added', 0)} | {q.get('updated', 0)} |"
            )
        lines.append("")

    candidates = store.get("candidates") or []
    lines.extend([
        "## Candidate Pool",
        "| Key | Title | Year / Venue | Pub Status | Verification | Citations | Track & Provenance | Identifier |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |",
    ])
    for c in candidates:
        year_str = str(c.get("year") or "n.d.")
        if c.get("first_seen_year") and c.get("year") and c["first_seen_year"] < c["year"]:
            year_str = f"{c['year']} (preprint {c['first_seen_year']})"
        venue = _md_escape(c.get("venue") or "-", 40)
        title = _md_escape(c.get("title") or "-", 110)
        url = c.get("url") or ""
        title_cell = f"[{title}]({url})" if url else title
        tracks = ",".join(c.get("tracks") or ["-"])
        prov = "; ".join((c.get("provenance") or [])[:2])
        track_prov = _md_escape(f"Track {tracks} ({prov})" if prov else f"Track {tracks}", 60)
        ident_parts = []
        if c.get("doi"):
            ident_parts.append(f"DOI:`{c['doi']}`")
        if c.get("arxiv_id"):
            ident_parts.append(f"arXiv:`{c['arxiv_id']}`")
        ident = " / ".join(ident_parts) if ident_parts else "-"
        cites = str(c["citations"]) if c.get("citations") is not None else "-"
        lines.append(
            f"| `{c.get('citation_key', '')}` | {title_cell} | {year_str} / {venue} "
            f"| {c.get('publication_status', 'unknown')} | {c.get('verification_status', 'UNVERIFIED')} "
            f"| {cites} | {track_prov} | {ident} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_bibtex(candidates: List[Dict[str, Any]]) -> str:
    entries: List[str] = []
    for c in candidates:
        key = c.get("citation_key") or "unknown"
        pub = c.get("publication_status", "unknown")
        entry_type = "misc" if pub == "preprint" else "article"
        authors = " and ".join(c.get("authors") or ["Unknown"])
        title = (c.get("title") or "").replace("{", "\\{").replace("}", "\\}")
        year = c.get("year") or ""
        venue = c.get("venue") or ""
        fields = [
            f"  title = {{{title}}}",
            f"  author = {{{authors}}}",
        ]
        if year:
            fields.append(f"  year = {{{year}}}")
        if venue:
            venue_field = "howpublished" if entry_type == "misc" else "journal"
            fields.append(f"  {venue_field} = {{{venue}}}")
        if c.get("doi"):
            fields.append(f"  doi = {{{c['doi']}}}")
        if c.get("arxiv_id"):
            fields.append(f"  eprint = {{{c['arxiv_id']}}}")
            fields.append("  archivePrefix = {arXiv}")
        if c.get("url"):
            fields.append(f"  url = {{{c['url']}}}")
        entries.append(f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + ("\n" if entries else "")
