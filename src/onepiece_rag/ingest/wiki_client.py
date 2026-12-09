"""Small, polite client for the One Piece Wiki's MediaWiki API.

Three ideas live here:
  1. Politeness  - one shared session, a descriptive User-Agent, and a minimum
                   gap between requests so we never hammer a free service.
  2. Retries     - transient failures (timeouts, 429, 5xx) are retried with
                   exponential backoff (1s, 2s, 4s, ...). Permanent failures
                   (404, "page missing") are NOT retried: asking again won't help.
  3. Pagination  - list endpoints return results in pages plus a "continue"
                   token; we keep asking until the token disappears.
"""

import time

import requests

API_URL = "https://onepiece.fandom.com/api.php"
USER_AGENT = "onepiece-rag-learning-project/0.1 (educational RAG project)"

MIN_GAP_SECONDS = 1.0       # politeness: at most ~1 request per second
MAX_ATTEMPTS = 4            # 1 try + 3 retries
TIMEOUT_SECONDS = 30
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class PageNotFound(Exception):
    """The wiki says this page doesn't exist. Permanent, so never retried."""


class WikiClient:
    def __init__(self, min_gap: float = MIN_GAP_SECONDS):
        self.session = requests.Session()          # reuses the TCP connection
        self.session.headers["User-Agent"] = USER_AGENT
        self.min_gap = min_gap
        self._last_request_at = 0.0

    # ---------- low level ----------

    def _wait_turn(self) -> None:
        """Sleep just long enough to keep MIN_GAP between requests."""
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.min_gap:
            time.sleep(self.min_gap - elapsed)
        self._last_request_at = time.monotonic()

    def _get(self, params: dict) -> dict:
        params = {**params, "format": "json", "formatversion": 2}
        last_error = ""
        for attempt in range(MAX_ATTEMPTS):
            self._wait_turn()
            try:
                resp = self.session.get(API_URL, params=params, timeout=TIMEOUT_SECONDS)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = repr(exc)
                wait = 2 ** attempt
            else:
                if resp.status_code not in RETRYABLE_STATUS:
                    resp.raise_for_status()        # 4xx other than 429: fail fast
                    return resp.json()
                last_error = f"HTTP {resp.status_code}"
                # If the server tells us how long to wait (429), respect it.
                wait = float(resp.headers.get("Retry-After", 2 ** attempt))

            if attempt < MAX_ATTEMPTS - 1:
                print(f"  ! {last_error}; retry {attempt + 1} in {wait:.0f}s")
                time.sleep(wait)
        raise RuntimeError(f"Gave up after {MAX_ATTEMPTS} attempts: {last_error}")

    # ---------- public API ----------

    def list_subpages(self, parent: str) -> list[str]:
        """All non-redirect subpages of `parent`, e.g. 'Nami' -> ['Nami/History', ...]."""
        params = {
            "action": "query",
            "list": "allpages",
            "apprefix": f"{parent}/",
            "apfilterredir": "nonredirects",   # skip alias pages (avoids duplicate text)
            "aplimit": "max",
        }
        titles: list[str] = []
        while True:
            data = self._get(params)
            titles += [p["title"] for p in data["query"]["allpages"]]
            if "continue" not in data:
                return titles
            params.update(data["continue"])    # ask for the next page of results

    def get_wikitext(self, title: str) -> dict:
        """Raw wikitext + revision id for one page."""
        data = self._get({
            "action": "parse",
            "page": title,
            "prop": "wikitext|revid",
            "redirects": 1,
        })
        if "error" in data:
            if data["error"].get("code") == "missingtitle":
                raise PageNotFound(title)
            raise RuntimeError(f"API error for {title!r}: {data['error']}")
        parsed = data["parse"]
        return {"title": parsed["title"], "revid": parsed["revid"], "wikitext": parsed["wikitext"]}
