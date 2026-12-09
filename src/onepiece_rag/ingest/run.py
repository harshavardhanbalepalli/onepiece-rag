"""Ingestion pipeline: DISCOVER -> EXTRACT (data/raw) -> TRANSFORM (data/processed).

Run:   uv run python -m onepiece_rag.ingest.run              # fetch missing pages + transform
       uv run python -m onepiece_rag.ingest.run --refresh    # re-download everything
       uv run python -m onepiece_rag.ingest.run --transform-only

Idempotency:
  - Each page maps to ONE deterministic filename (slug of its title), so a
    re-run overwrites instead of duplicating.
  - EXTRACT skips pages already in data/raw/, so a crashed run resumes.
  - Files are written atomically (tmp file + rename): a crash mid-write
    never leaves a half-written JSON that later steps would choke on.
  - TRANSFORM always rebuilds processed/ from raw/: no network, seconds to re-run.
"""

import argparse
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from onepiece_rag.ingest.clean import split_sections
from onepiece_rag.ingest.wiki_client import PageNotFound, WikiClient

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

WIKI_BASE = "https://onepiece.fandom.com/wiki/"
LICENSE = "One Piece Wiki (Fandom), CC BY-SA"

# --- ADR 003 page-selection rules ---
CREW = [
    "Monkey D. Luffy", "Roronoa Zoro", "Nami", "Usopp", "Sanji",
    "Tony Tony Chopper", "Nico Robin", "Franky", "Brook", "Jinbe",
]
SUBPAGE_PREFIXES = ("History", "Abilities and Powers", "Personality", "Relationships")
EXCLUDE_KEYWORDS = ("Non-Canon",)   # anime filler: contradicts canon, confuses evals


def slug(title: str) -> str:
    """'Monkey D. Luffy/History' -> 'Monkey_D._Luffy__History' (safe, deterministic)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", title.replace("/", "__"))


def write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)   # atomic on the same filesystem


def keep_subpage(title: str) -> bool:
    sub = title.split("/", 1)[1]
    return sub.startswith(SUBPAGE_PREFIXES) and not any(k in sub for k in EXCLUDE_KEYWORDS)


def discover(client: WikiClient) -> list[str]:
    titles: list[str] = []
    for member in CREW:
        subpages = [t for t in client.list_subpages(member) if keep_subpage(t)]
        titles += [member, *subpages]
        print(f"  {member}: main + {len(subpages)} subpages")
    return titles


def extract(client: WikiClient, titles: list[str], refresh: bool) -> None:
    fetched = skipped = missing = 0
    for title in titles:
        path = RAW_DIR / f"{slug(title)}.json"
        if path.exists() and not refresh:
            skipped += 1
            continue
        try:
            page = client.get_wikitext(title)
        except PageNotFound:
            print(f"  ! missing page: {title}")
            missing += 1
            continue
        page["fetched_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        write_json_atomic(path, page)
        fetched += 1
        print(f"  fetched {title} ({len(page['wikitext']):,} chars)")
    print(f"EXTRACT: {fetched} fetched, {skipped} already present, {missing} missing")


def transform() -> None:
    pages = sections = 0
    for raw_path in sorted(RAW_DIR.glob("*.json")):
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        secs = split_sections(raw["wikitext"])
        write_json_atomic(PROCESSED_DIR / raw_path.name, {
            "title": raw["title"],
            "url": WIKI_BASE + quote(raw["title"].replace(" ", "_"), safe="/:"),
            "revid": raw["revid"],
            "source": LICENSE,
            "sections": secs,
        })
        pages += 1
        sections += len(secs)
    print(f"TRANSFORM: {pages} pages -> {sections} sections in {PROCESSED_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true", help="re-download pages already in data/raw")
    parser.add_argument("--transform-only", action="store_true", help="skip network, rebuild processed/")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    if not args.transform_only:
        client = WikiClient()
        print("DISCOVER")
        titles = discover(client)
        print(f"  -> {len(titles)} pages selected")
        print("EXTRACT")
        extract(client, titles, args.refresh)
    print("TRANSFORM")
    transform()


if __name__ == "__main__":
    main()
