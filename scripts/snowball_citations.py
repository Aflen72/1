#!/usr/bin/env python3
"""Backward (references) and forward (cited-by) citation snowballing via OpenAlex.

Resolves a seed paper by DOI, arXiv ID, OpenAlex ID, or Title, fetches its
references (backward) and/or citing works (forward), filters by year/citations/
keywords, deduplicates preprint vs. peer-reviewed versions, and merges into a
persistent candidates.json / candidates.md registry.
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lit_common import (
    ensure_utf8_stdio,
    http_get_json,
    load_candidates_store,
    merge_candidates,
    normalize_arxiv_id,
    normalize_doi,
    parse_openalex_work,
    render_candidates_markdown,
    save_candidates_store,
    title_similarity,
)


def _oa_params(email: Optional[str], api_key: Optional[str]) -> Dict[str, str]:
    params: Dict[str, str] = {}
    contact = email or os.environ.get("OPENALEX_EMAIL")
    if contact:
        params["mailto"] = contact
    key = api_key or os.environ.get("OPENALEX_API_KEY")
    if key:
        params["api_key"] = key
    return params


def resolve_seed_openalex(
    doi: Optional[str],
    arxiv: Optional[str],
    openalex_id: Optional[str],
    title: Optional[str],
    email: Optional[str],
    api_key: Optional[str],
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    base_params = _oa_params(email, api_key)

    def _fetch_direct(work_key: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        qs = urllib.parse.urlencode(base_params)
        url = f"https://api.openalex.org/works/{work_key}" + (f"?{qs}" if qs else "")
        data, err = http_get_json(url)
        if err or not isinstance(data, dict) or not data.get("id"):
            return None, err or "not found"
        return data, None

    if openalex_id:
        wid = openalex_id.strip().rsplit("/", 1)[-1]
        return _fetch_direct(wid)

    if doi:
        ndoi = normalize_doi(doi)
        work, err = _fetch_direct("https://doi.org/" + urllib.parse.quote(ndoi, safe="/:"))
        if work:
            return work, None
        return None, f"Could not resolve DOI {ndoi} in OpenAlex: {err}"

    if arxiv:
        aid = normalize_arxiv_id(arxiv)
        if aid:
            work, err = _fetch_direct("https://doi.org/" + urllib.parse.quote(f"10.48550/arxiv.{aid}", safe="/:"))
            if work:
                return work, None
            # Fallback: search by arXiv ID string
            params = dict(base_params)
            params.update({"search": aid, "per-page": "5"})
            data, err2 = http_get_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
            if isinstance(data, dict) and data.get("results"):
                return data["results"][0], None
            return None, f"Could not resolve arXiv ID {aid} in OpenAlex: {err or err2}"

    if title:
        params = dict(base_params)
        params.update({"search": title, "per-page": "5"})
        data, err = http_get_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
        if err or not isinstance(data, dict):
            return None, f"OpenAlex title search failed: {err}"
        best, best_sim = None, 0.0
        for cand in data.get("results") or []:
            sim = title_similarity(title, cand.get("display_name") or cand.get("title") or "")
            if sim > best_sim:
                best, best_sim = cand, sim
        if best and best_sim >= 0.65:
            return best, None
        return None, f"No OpenAlex seed matched title closely enough (best similarity={best_sim:.2f})."

    return None, "Provide one of --doi, --arxiv, --openalex-id, or --title."


def fetch_backward(
    seed_work: Dict[str, Any],
    seed_key: str,
    limit: int,
    track: str,
    email: Optional[str],
    api_key: Optional[str],
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    ref_urls = seed_work.get("referenced_works") or []
    if not ref_urls:
        return [], None
    ref_ids = [str(u).rsplit("/", 1)[-1] for u in ref_urls if u]
    # Fetch in chunks of 40 so query string stays short
    collected: List[Dict[str, Any]] = []
    base_params = _oa_params(email, api_key)
    max_to_fetch = min(len(ref_ids), max(limit * 2, 80))
    for i in range(0, max_to_fetch, 40):
        chunk = ref_ids[i : i + 40]
        params = dict(base_params)
        params.update({
            "filter": "openalex:" + "|".join(chunk),
            "per-page": str(len(chunk)),
        })
        data, err = http_get_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
        if err or not isinstance(data, dict):
            return collected, f"Backward fetch error: {err}"
        for w in data.get("results") or []:
            collected.append(parse_openalex_work(w, track=track, provenance=f"snowball_backward:{seed_key}"))
    return collected, None


def fetch_forward(
    seed_work: Dict[str, Any],
    seed_key: str,
    limit: int,
    year_from: Optional[int],
    sort: str,
    track: str,
    email: Optional[str],
    api_key: Optional[str],
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    seed_oa_id = str(seed_work.get("id") or "").rsplit("/", 1)[-1]
    if not seed_oa_id:
        return [], "Seed OpenAlex ID missing."

    filters = [f"cites:{seed_oa_id}"]
    if year_from:
        filters.append(f"from_publication_date:{year_from}-01-01")

    params = _oa_params(email, api_key)
    params.update({
        "filter": ",".join(filters),
        "per-page": str(min(max(limit, 1), 50)),
        "sort": "publication_year:desc" if sort == "year" else "cited_by_count:desc",
    })
    data, err = http_get_json("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
    if err or not isinstance(data, dict):
        return [], f"Forward fetch error: {err}"
    results = [
        parse_openalex_work(w, track=track, provenance=f"snowball_forward:{seed_key}")
        for w in data.get("results") or []
    ]
    return results, None


def apply_filters(
    records: List[Dict[str, Any]],
    year_from: Optional[int],
    year_to: Optional[int],
    min_citations: int,
    keyword: Optional[str],
    limit: int,
    sort: str,
) -> List[Dict[str, Any]]:
    kw_terms = [t.strip().lower() for t in (keyword or "").split(",") if t.strip()]
    out: List[Dict[str, Any]] = []
    for r in records:
        yr = r.get("year")
        if year_from and yr and yr < year_from:
            continue
        if year_to and yr and yr > year_to:
            continue
        cites = r.get("citations")
        if min_citations > 0 and (cites is None or cites < min_citations):
            continue
        if kw_terms:
            hay = f"{r.get('title', '')} {r.get('abstract', '')}".lower()
            if not any(t in hay for t in kw_terms):
                continue
        out.append(r)

    if sort == "year":
        out.sort(key=lambda r: (r.get("year") or 0, r.get("citations") or -1), reverse=True)
    else:
        out.sort(key=lambda r: (r.get("citations") or -1, r.get("year") or 0), reverse=True)
    return out[:limit]


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Backward/forward citation snowballing via OpenAlex.")
    seed_grp = parser.add_mutually_exclusive_group(required=True)
    seed_grp.add_argument("--doi", help="Seed paper DOI.")
    seed_grp.add_argument("--arxiv", help="Seed paper arXiv ID.")
    seed_grp.add_argument("--openalex-id", help="Seed paper OpenAlex ID (e.g. W2741809807).")
    seed_grp.add_argument("--title", help="Seed paper title (fuzzy lookup).")

    parser.add_argument("--direction", choices=["backward", "forward", "both"], default="both", help="Snowball direction.")
    parser.add_argument("--track", choices=["A", "B"], default="A", help="Track tag assigned to snowballed papers.")
    parser.add_argument("--year-from", type=int, default=None, help="Minimum publication year filter.")
    parser.add_argument("--year-to", type=int, default=None, help="Maximum publication year filter.")
    parser.add_argument("--min-citations", type=int, default=0, help="Minimum citation count filter.")
    parser.add_argument("--keyword", default=None, help="Optional comma-separated keywords (OR match on title+abstract).")
    parser.add_argument("--limit", type=int, default=25, help="Max results kept per direction (default: 25).")
    parser.add_argument("--sort", choices=["citations", "year"], default="citations", help="Sort order.")
    parser.add_argument("--email", default=None, help="Optional email for OpenAlex polite pool.")
    parser.add_argument("--openalex-api-key", default=None, help="Optional OpenAlex API key.")
    parser.add_argument("--merge-into", default=None, help="Existing candidates.json to merge snowballed hits into.")
    parser.add_argument("--out-json", default=None, help="Optional path to write JSON output.")
    parser.add_argument("--out-md", default=None, help="Optional path to write Markdown table.")
    args = parser.parse_args()

    seed_work, err = resolve_seed_openalex(
        doi=args.doi,
        arxiv=args.arxiv,
        openalex_id=args.openalex_id,
        title=args.title,
        email=args.email,
        api_key=args.openalex_api_key,
    )
    if err or not seed_work:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2

    seed_rec = parse_openalex_work(seed_work, track=args.track, provenance="snowball_seed")
    seed_key = seed_rec["citation_key"]
    print(
        f"Resolved seed: [{seed_key}] {seed_rec['title']} ({seed_rec['year']}, "
        f"citations={seed_rec['citations']}, refs={len(seed_work.get('referenced_works') or [])})",
        file=sys.stderr,
    )

    fetched: List[Dict[str, Any]] = [seed_rec]
    if args.direction in ("backward", "both"):
        back, b_err = fetch_backward(seed_work, seed_key, args.limit, args.track, args.email, args.openalex_api_key)
        if b_err:
            print(f"WARNING: {b_err}", file=sys.stderr)
        filtered_back = apply_filters(back, args.year_from, args.year_to, args.min_citations, args.keyword, args.limit, args.sort)
        print(f"[backward] {len(back)} fetched -> {len(filtered_back)} kept after filters", file=sys.stderr)
        fetched.extend(filtered_back)

    if args.direction in ("forward", "both"):
        fwd, f_err = fetch_forward(seed_work, seed_key, args.limit, args.year_from, args.sort, args.track, args.email, args.openalex_api_key)
        if f_err:
            print(f"WARNING: {f_err}", file=sys.stderr)
        filtered_fwd = apply_filters(fwd, args.year_from, args.year_to, args.min_citations, args.keyword, args.limit, args.sort)
        print(f"[forward] {len(fwd)} fetched -> {len(filtered_fwd)} kept after filters", file=sys.stderr)
        fetched.extend(filtered_fwd)

    if args.merge_into:
        store_path = Path(args.merge_into)
        store = load_candidates_store(store_path)
    else:
        store_path = None
        store = {"queries": [], "candidates": []}

    merged, added, updated = merge_candidates(store["candidates"], fetched)
    store["candidates"] = merged
    store["queries"].append({
        "date": date.today().isoformat(),
        "kind": f"snowball:{args.direction}",
        "track": args.track,
        "sources": ["openalex"],
        "query": f"seed={seed_key} ({seed_rec.get('doi') or seed_rec.get('openalex_id')})",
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

    print(f"Snowballing complete for {seed_key}: {len(merged)} unique candidates (added={added}, updated={updated}).")
    if not args.out_md:
        print()
        print(render_candidates_markdown({"updated_at": date.today().isoformat(), "queries": [], "candidates": merged[:25]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
