# ADR 003: Data source and ingestion

- **Date:** 2026-12-08
- **Status:** Accepted

## Context
The RAG system needs text that is **split into named sections**, because every answer
must cite the page and section it came from, and Day 2's chunker is section-based.
Constraints: a 6-day plan, so ingestion must take about a day, not a week; an 8GB Mac,
so no heavy tooling; the source is a free community service, so we must be polite
(rate-limited, identified, no hammering); the One Piece Wiki on Fandom is CC BY-SA, so
we must credit it; and the eval set needs facts I can verify, so I want canon story
content, not filler. The wiki stores each Straw Hat across many **subpages**
(`History`, `Abilities and Powers`, ...). The main page alone is often just
"Appearance", so page selection matters as much as text extraction.

## Options

### How to extract the text
1. **HTML from the API (`action=parse`, `prop=text`)**: templates are already
   rendered / − we'd be dealing with tags, hrefs, navigation tabs and tables; ~17×
   larger than wikitext (Luffy: 577 KB vs 33 KB).
2. **Wikitext from the API (`prop=wikitext`)**: more organised and neat; `== headings ==`
   make sections easy to find / − the price is removing templates (`{{Qref}}`,
   infoboxes) and unwrapping links. Blindly deleting markup would lose the visible
   text inside wikilinks (`captain of the [[Straw Hat Pirates]]` → `captain of the`),
   and regex can't handle nested `{{ {{ }} }}`. So we parse into a tree first, then
   remove nodes.
3. **Scrape the website**: no API to learn / − ads, images and site chrome break the
   content; breaks whenever Fandom redesigns; less polite. Not suitable at all.
   (A plain-text `extracts` API exists on Wikipedia, but Fandom doesn't support it.)

### Which pages to collect
1. **Main page only** (~10 pages): simple / − misses most facts (e.g. the straw hat
   story lives in `History`).
2. **Main page + allowlisted subpages** (~60 pages): covers story, powers,
   personality and family / − rules must handle inconsistent subpage names.
3. **All subpages** (~150+): maximum coverage / − Gallery/Misc junk, filler, more
   duplicates, slower ingest.

## Decision
- **Source:** One Piece Wiki MediaWiki API (`onepiece.fandom.com/api.php`).
- **Extraction:** wikitext, cleaned with `mwparserfromhell`: remove templates,
  `<ref>`, comments and File/Category links from the tree **first**, then
  `strip_code()` to unwrap links and formatting.
- **Pages:** the 10 Straw Hats; main page + subpages whose name starts with `History`,
  `Abilities and Powers`, `Personality` or `Relationships`. Prefix rules, not a fixed
  list, because names differ per character (Sanji has `Personality` + `Relationships`,
  others have `Personality and Relationships`). Result: **63 pages**.
- **Filler excluded:** any `Non-Canon` subpage. Anime-only stories can contradict the
  manga and would make eval answers ambiguous.
- **Redirects skipped:** we skip redirect pages, because all of them lead to pages we
  already collect another way. The source has few pages, so we could confirm that no
  page is missed by skipping redirects. If we blindly followed redirect links, we'd
  have to check for duplicates ourselves (a visited set keyed on `pageid`).
- **Sections:** leaf sections. Split at every heading, so each paragraph is stored
  once, with a heading path (`Past > Childhood`) for citations.
- **Storage:** JSON files. `data/raw/` holds the untouched API response (replay log);
  `data/processed/` holds clean sections with title, URL, revid and licence. Transform
  always rebuilds processed from raw.
- **Politeness and retries:** ≥1 s between requests, a descriptive User-Agent. We retry
  only on 429, 500, 502, 503 and 504, with increasing wait times (honouring
  `Retry-After`), so we don't overload the server. Never on 404 / missing page.
- **Idempotency:** one file per page title, like a hashmap, so re-runs never create
  duplicates. Existing raw files are skipped, so a crashed run resumes. Writes are
  atomic (tmp file + rename).

## Consequences
- **Gains:** clean, citable sections from 63 pages (1,182 sections, 3.5 MB) in ~90 s;
  re-runs are safe and fast (0 fetched, no duplicates); a cleaning bug can be fixed by
  re-running `--transform-only` with no network calls.
- **Give-ups:**
  - **Infobox data is lost** (bounty, age, Devil Fruit name): it lives inside
    templates, which we delete.
  - **Chapter/episode numbers in `{{Qref}}` are dropped**, so citations can only point
    to wiki sections, not manga chapters (recoverable from raw later).
  - **Anime-only and filler facts are out of scope.**
  - Only the 10 Straw Hats: questions about other characters, arcs or Devil Fruit
    pages can't be answered.
- **Risks → mitigations:**
  - Skipping redirects could hide content → verified all 12 in-scope redirects resolve
    to pages we already have.
  - Wiki renames create new redirects or pages over time → re-run the redirect check
    when using `--refresh`; automate it if the source grows or becomes unknown.
  - The cleaner leaks markup into text (it already happened with `thumb|` captions and
    `<ref>` text) → tested against real pages; check processed data for `{{`, `[[`,
    `<ref`, `thumb|` after each change.
  - Huge or tiny sections (7 to 33,100 chars) hurt retrieval → handled by the Day 2
    chunker (ADR 004).
  - Fandom rate-limits or blocks us → 1 req/s, User-Agent, backoff; raw cache means we
    rarely need to re-fetch.
