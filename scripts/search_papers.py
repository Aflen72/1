#!/usr/bin/env python3
"""Multi-source academic literature search with preprint/published deduplication.

Queries free public academic APIs (OpenAlex, arXiv, CrossRef, optional Semantic Scholar),
normalizes metadata, merges preprint + peer-reviewed duplicates while preserving both
arXiv ID and canonical DOI, and writes JSON / Markdown / BibTeX outputs.

Pure Python standard library (zero mandatory third-party dependencies).
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date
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
    make_citation_key,
    merge_candidates,
    normalize_arxiv_id,
    normalize_doi,
    parse_openalex_work,
    render_bibtex,
    render_candidates_markdown,
    save_candidates_store,
)


def search_openalex(
    query: str,
    limit: int,
    year_from: Optional[int],
    year_to: Optional[int],
    sort: str,
    track: str,
    provenance: str,
    email: Optional[str] = None,
    api_key: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    params: Dict[str, str] = {
        "search": query,
        "per-page": str(min(max(limit, 1), 50)),
    }
    filters: List[str] = []
    if year_from:
        filters.append(f"from_publication_date:{year_from}-01-01")
    if year_to:
        filters.append(f"to_publication_date:{year_to}-12-31")
    if filters:
        params["filter"] = ",".join(filters)

    if sort == "citations":
        params["sort"] = "cited_by_count:desc"
    elif sort == "year":
        params["sort"] = "publication_year:desc"

    contact = email or os.environ.get("OPENALEX_EMAIL")
    if contact:
        params["mailto"] = contact
    key = api_key or os.environ.get("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key

    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    data, err = http_get_json(url)
    if err or not isinstance(data, dict):
        return [], f"OpenAlex error: {err or 'invalid payload'}"

    results = [parse_openalex_work(w, track=track, provenance=provenance) for w in data.get("results") or []]
    return results, None


def search_arxiv(
    query: str,
    limit: int,
    year_from: Optional[int],
    year_to: Optional[int],
    sort: str,
    track: str,
    provenance: str,
    arxiv_cat: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    # Build arXiv query cleanly: allow raw arXiv field syntax if user already included it
    if any(tok in query for tok in ("ti:", "abs:", "au:", "cat:", "all:")):
        search_q = query
    else:
        search_q = f"all:{query}"
    if arxiv_cat:
        search_q = f"({search_q}) AND cat:{arxiv_cat}"

    sort_by = "submittedDate" if sort == "year" else "relevance"
    params = {
        "search_query": search_q,
        "start": "0",
        "max_results": str(min(max(limit, 1), 50)),
        "sortBy": sort_by,
        "sortOrder": "descending",
    }
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    xml_text, err = http_get_text(url)
    if err or not xml_text:
        return [], f"arXiv error: {err or 'empty response'}"

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return [], f"arXiv XML parse error: {exc}"

    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    records: List[Dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        raw_id = (entry.findtext("atom:id", "", ns) or "").strip()
        arxiv_id = normalize_arxiv_id(raw_id)
        title = clean_text(entry.findtext("atom:title", "", ns))
        if not title or title.lower() == "error":
            continue
        abstract = clean_text(entry.findtext("atom:summary", "", ns))
        published = (entry.findtext("atom:published", "", ns) or "").strip()
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None
        if year_from and year and year < year_from:
            continue
        if year_to and year and year > year_to:
            continue

        authors = [
            clean_text(a.findtext("atom:name", "", ns))
            for a in entry.findall("atom:author", ns)
            if a.findtext("atom:name", "", ns)
        ]
        doi = normalize_doi(entry.findtext("arxiv:doi", "", ns))
        journal_ref = clean_text(entry.findtext("arxiv:journal_ref", "", ns))
        primary_cat_el = entry.find("arxiv:primary_category", ns)
        primary_cat = primary_cat_el.attrib.get("term", "") if primary_cat_el is not None else ""

        venue = journal_ref if journal_ref else (f"arXiv ({primary_cat})" if primary_cat else "arXiv")
        pub_status = "peer-reviewed" if journal_ref else "preprint"
        verif = "VERIFIED" if pub_status == "peer-reviewed" else "VERIFIED_PREPRINT_ONLY"
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else ""
        url_rec = f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else raw_id)

        records.append({
            "citation_key": make_citation_key(authors, year, title),
            "title": title,
            "authors": authors,
            "year": year,
            "first_seen_year": year,
            "venue": venue,
            "publication_status": pub_status,
            "is_retracted": False,
            "doi": doi,
            "arxiv_id": arxiv_id,
            "openalex_id": "",
            "url": url_rec,
            "oa_pdf_url": pdf_url,
            "citations": None,
            "abstract": abstract,
            "tracks": [track] if track else [],
            "provenance": [provenance] if provenance else [],
            "sources": ["arxiv"],
            "verification_status": verif,
        })
    return records, None


def search_crossref(
    query: str,
    limit: int,
    year_from: Optional[int],
    year_to: Optional[int],
    sort: str,
    track: str,
    provenance: str,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    params: Dict[str, str] = {
        "query.bibliographic": query,
        "rows": str(min(max(limit, 1), 40)),
    }
    filters: List[str] = []
    if year_from:
        filters.append(f"from-pub-date:{year_from}")
    if year_to:
        filters.append(f"until-pub-date:{year_to}")
    if filters:
        params["filter"] = ",".join(filters)
    if sort == "citations":
        params["sort"] = "is-referenced-by-count"
        params["order"] = "desc"
    elif sort == "year":
        params["sort"] = "published"
        params["order"] = "desc"

    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(params)
    data, err = http_get_json(url)
    if err or not isinstance(data, dict):
        return [], f"CrossRef error: {err or 'invalid payload'}"

    items = ((data.get("message") or {}).get("items")) or []
    records: List[Dict[str, Any]] = []
    for item in items:
        titles = item.get("title") or []
        title = clean_text(titles[0] if titles else "")
        if not title:
            continue
        doi = normalize_doi(item.get("DOI"))
        year = None
        for df in ("published-print", "published-online", "issued", "created"):
            parts = ((item.get(df) or {}).get("date-parts") or [[]])[0]
            if parts and isinstance(parts[0], int):
                year = parts[0]
                break

        authors: List[str] = []
        for a in item.get("author") or []:
            given = a.get("given") or ""
            family = a.get("family") or ""
            full = f"{given} {family}".strip() or (a.get("name") or "")
            if full:
                authors.append(clean_text(full))

        containers = item.get("container-title") or []
        venue = clean_text(containers[0] if containers else (item.get("publisher") or ""))
        work_type = str(item.get("type") or "")
        pub_status = infer_publication_status(venue=venue, doi=doi, work_type=work_type)
        abstract = clean_text(item.get("abstract") or "")
        cites = item.get("is-referenced-by-count")

        records.append({
            "citation_key": make_citation_key(authors, year, title),
            "title": title,
            "authors": authors,
            "year": year,
            "first_seen_year": year,
            "venue": venue,
            "publication_status": pub_status,
            "is_retracted": False,
            "doi": doi,
            "arxiv_id": normalize_arxiv_id(doi.replace("10.48550/arxiv.", "")) if doi.startswith("10.48550/arxiv.") else "",
            "openalex_id": "",
            "url": f"https://doi.org/{doi}" if doi else str(item.get("URL") or ""),
            "oa_pdf_url": "",
            "citations": int(cites) if isinstance(cites, int) else None,
            "abstract": abstract,
            "tracks": [track] if track else [],
            "provenance": [provenance] if provenance else [],
            "sources": ["crossref"],
            "verification_status": "VERIFIED_PREPRINT_ONLY" if pub_status == "preprint" else "VERIFIED",
        })
    return records, None


def search_semantic_scholar(
    query: str,
    limit: int,
    year_from: Optional[int],
    year_to: Optional[int],
    track: str,
    provenance: str,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    fields = "title,authors,year,venue,citationCount,externalIds,abstract,openAccessPdf,url"
    params: Dict[str, str] = {
        "query": query,
        "limit": str(min(max(limit, 1), 50)),
        "fields": fields,
    }
    if year_from and year_to:
        params["year"] = f"{year_from}-{year_to}"
    elif year_from:
        params["year"] = f"{year_from}-"
    elif year_to:
        params["year"] = f"-{year_to}"

    extra_headers: Dict[str, str] = {}
    s2_key = os.environ.get("S2_API_KEY")
    if s2_key:
        extra_headers["x-api-key"] = s2_key

    url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(params)
    data, err = http_get_json(url, headers=extra_headers, retries=1)
    if err or not isinstance(data, dict):
        return [], f"Semantic Scholar error: {err or 'invalid payload'}"

    records: List[Dict[str, Any]] = []
    for p in data.get("data") or []:
        title = clean_text(p.get("title") or "")
        if not title:
            continue
        ext = p.get("externalIds") or {}
        doi = normalize_doi(ext.get("DOI"))
        arxiv_id = normalize_arxiv_id(ext.get("ArXiv"))
        venue = clean_text(p.get("venue") or "")
        year = p.get("year") if isinstance(p.get("year"), int) else None
        authors = [clean_text(a.get("name")) for a in (p.get("authors") or []) if a.get("name")]
        pub_status = infer_publication_status(venue=venue, doi=doi, arxiv_id=arxiv_id)
        oa_pdf = (p.get("openAccessPdf") or {}).get("url") or ""

        records.append({
            "citation_key": make_citation_key(authors, year, title),
            "title": title,
            "authors": authors,
            "year": year,
            "first_seen_year": year,
            "venue": venue or ("arXiv" if arxiv_id else ""),
            "publication_status": pub_status,
            "is_retracted": False,
            "doi": doi,
            "arxiv_id": arxiv_id,
            "openalex_id": "",
            "url": f"https://doi.org/{doi}" if doi else (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else (p.get("url") or "")),
            "oa_pdf_url": oa_pdf,
            "citations": p.get("citationCount") if isinstance(p.get("citationCount"), int) else None,
            "abstract": clean_text(p.get("abstract") or ""),
            "tracks": [track] if track else [],
            "provenance": [provenance] if provenance else [],
            "sources": ["s2"],
            "verification_status": "VERIFIED_PREPRINT_ONLY" if pub_status == "preprint" else "VERIFIED",
        })
    return records, None


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Search multiple free academic APIs with preprint/published deduplication.")
    parser.add_argument("--query", required=True, help="Search query string.")
    parser.add_argument(
        "--sources",
        default="openalex,arxiv,crossref",
        help="Comma-separated sources from: openalex,arxiv,crossref,s2 (default: openalex,arxiv,crossref).",
    )
    parser.add_argument("--track", choices=["A", "B"], default="A", help="Retrieval track tag (A=In-domain, B=Cross-domain).")
    parser.add_argument("--label", default="", help="Optional provenance label (e.g. Q-A1).")
    parser.add_argument("--year-from", type=int, default=None, help="Minimum publication year.")
    parser.add_argument("--year-to", type=int, default=None, help="Maximum publication year.")
    parser.add_argument("--arxiv-cat", default=None, help="Optional arXiv category filter (e.g. cs.LG, cs.CV).")
    parser.add_argument("--limit", type=int, default=15, help="Max results per source (default: 15).")
    parser.add_argument("--sort", choices=["relevance", "citations", "year"], default="relevance", help="Sort order.")
    parser.add_argument("--email", default=None, help="Optional email for OpenAlex polite pool.")
    parser.add_argument("--openalex-api-key", default=None, help="Optional OpenAlex API key (or env OPENALEX_API_KEY).")
    parser.add_argument("--merge-into", default=None, help="Path to existing candidates.json to merge results into.")
    parser.add_argument("--out-json", default=None, help="Optional path to save output JSON.")
    parser.add_argument("--out-md", default=None, help="Optional path to write Markdown candidate registry.")
    parser.add_argument("--out-bibtex", default=None, help="Optional path to export BibTeX.")
    args = parser.parse_args()

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    prov = args.label or f"search:{args.track}:{args.query[:40]}"

    fetched: List[Dict[str, Any]] = []
    warnings: List[str] = []
    active_sources: List[str] = []

    for src in sources:
        if src == "openalex":
            recs, err = search_openalex(
                args.query, args.limit, args.year_from, args.year_to, args.sort,
                args.track, prov, email=args.email, api_key=args.openalex_api_key,
            )
        elif src == "arxiv":
            recs, err = search_arxiv(
                args.query, args.limit, args.year_from, args.year_to, args.sort,
                args.track, prov, arxiv_cat=args.arxiv_cat,
            )
        elif src == "crossref":
            recs, err = search_crossref(
                args.query, args.limit, args.year_from, args.year_to, args.sort,
                args.track, prov,
            )
        elif src in ("s2", "semanticscholar"):
            recs, err = search_semantic_scholar(
                args.query, args.limit, args.year_from, args.year_to, args.track, prov,
            )
        else:
            warnings.append(f"Unknown source skipped: {src}")
            continue

        if err:
            warnings.append(err)
        else:
            active_sources.append(src)
            fetched.extend(recs)
            print(f"[{src}] fetched {len(recs)} record(s)", file=sys.stderr)

    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    if not fetched and warnings:
        print("ERROR: All queried academic APIs failed (check network/sandbox connectivity or API keys).", file=sys.stderr)
        return 2

    if args.merge_into:
        store_path = Path(args.merge_into)
        store = load_candidates_store(store_path)
    else:
        store_path = None
        store = {"queries": [], "candidates": []}

    merged, added, updated = merge_candidates(store["candidates"], fetched)

    # Sort combined results cleanly
    if args.sort == "citations":
        merged.sort(key=lambda r: (r.get("citations") or -1, r.get("year") or 0), reverse=True)
    elif args.sort == "year":
        merged.sort(key=lambda r: (r.get("year") or 0, r.get("citations") or -1), reverse=True)

    store["candidates"] = merged
    store["queries"].append({
        "date": date.today().isoformat(),
        "kind": "search",
        "track": args.track,
        "sources": active_sources,
        "query": args.query,
        "added": added,
        "updated": updated,
    })

    if store_path:
        save_candidates_store(store_path, store)
    if args.out_json:
        save_candidates_store(Path(args.out_json), store)
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(render_candidates_markdown(store), encoding="utf-8")
    if args.out_bibtex:
        Path(args.out_bibtex).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_bibtex).write_text(render_bibtex(merged), encoding="utf-8")

    # Always print concise summary to stdout
    print(f"Merged {len(fetched)} raw hits -> {len(merged)} unique candidates (added={added}, updated={updated}).")
    if not args.out_md:
        print()
        print(render_candidates_markdown({"updated_at": date.today().isoformat(), "queries": [], "candidates": merged[:25]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
