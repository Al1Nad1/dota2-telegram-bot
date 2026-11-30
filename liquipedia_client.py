import aiohttp
import re
import time
from html import unescape
from typing import List, Dict
from config import logger


class LiquipediaClient:
    """Fetches active/upcoming/recent Tier 1 tournaments from Liquipedia MediaWiki API."""

    API_URL = "https://liquipedia.net/dota2/api.php"
    CACHE_TTL_SECONDS = 1800  # 30 minutes to respect Liquipedia rate limits

    def __init__(self):
        self.headers = {
            "User-Agent": "D2-TB-TelegramBot/1.0 (https://github.com/d2-tb; personal-use)",
            "Accept-Encoding": "gzip",
        }
        self._cache: List[Dict[str, str]] = []
        self._cache_time: float = 0.0

    async def get_tier1_tournaments(self, force_refresh: bool = False) -> List[Dict[str, str]]:
        """Returns a list of Tier 1 tournament dicts: {'name': ..., 'title': ..., 'href': ...}."""
        now = time.time()
        if not force_refresh and self._cache and (now - self._cache_time) < self.CACHE_TTL_SECONDS:
            return self._cache

        tournaments = await self._fetch_from_page("Portal:Tournaments")
        if not tournaments:
            tournaments = await self._fetch_from_page("Tier_1_Tournaments")

        if tournaments:
            self._cache = tournaments
            self._cache_time = now
        return self._cache

    async def _fetch_from_page(self, page: str) -> List[Dict[str, str]]:
        params = {
            "action": "parse",
            "page": page,
            "format": "json",
            "prop": "text",
        }
        try:
            timeout = aiohttp.ClientTimeout(total=25)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(
                    self.API_URL, params=params, headers=self.headers, ssl=False
                ) as resp:
                    if resp.status != 200:
                        logger.warning(f"Liquipedia API returned {resp.status} for {page}")
                        return []
                    payload = await resp.json()
                    html = payload.get("parse", {}).get("text", {}).get("*", "")
                    if not html:
                        return []
                    return self._parse_tournaments_html(html, page)
        except Exception as e:
            logger.warning(f"Liquipedia fetch failed for {page}: {e}")
            return []

    def _parse_tournaments_html(self, html: str, page: str) -> List[Dict[str, str]]:
        results: List[Dict[str, str]] = []
        seen = set()

        # Primary: Portal:Tournaments table2 rows marked explicitly as Tier 1 Tournaments
        portal_pattern = re.compile(
            r'<a[^>]+title="Tier 1 Tournaments"[^>]*>Tier 1</a>\s*</td>\s*'
            r'<td[^>]+data-sort-value="([^"]+)"[^>]*>.*?'
            r'<a[^>]+href="/dota2/([^"#]+)"[^>]*title="([^"]+)"',
            re.DOTALL | re.IGNORECASE,
        )
        for sort_val, href, title in portal_pattern.findall(html):
            name = unescape(sort_val or title).strip()
            if not name:
                continue
            key = name.lower()
            if key not in seen:
                seen.add(key)
                results.append({"name": name, "title": unescape(title).strip(), "href": href})

        # Fallback: Tier_1_Tournaments page format
        if not results:
            t1_pattern = re.compile(
                r'<div[^>]*class="[^"]*(?:Tournament|gridCell)[^"]*"[^>]*>.*?'
                r'<a[^>]+href="/dota2/([^"#]+)"[^>]*title="([^"]+)"[^>]*>([^<]+)</a>',
                re.DOTALL | re.IGNORECASE,
            )
            for href, title, text in t1_pattern.findall(html):
                name = unescape(text).strip()
                if not name or len(name) < 3:
                    continue
                if any(skip in href for skip in ("File:", "Category:", "Template:", "Liquipedia:", "Portal:")):
                    continue
                key = name.lower()
                if key not in seen:
                    seen.add(key)
                    results.append({"name": name, "title": unescape(title).strip(), "href": href})

        logger.info(f"Liquipedia ({page}): parsed {len(results)} Tier 1 tournament entries")
        return results[:50]
