import aiohttp
import re
import time
from typing import Optional, Dict, Any, List, Set
from config import logger
from liquipedia_client import LiquipediaClient


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


class ProMatchClient:
    """Fetches Tier 1 pro matches from OpenDota API, enriched with Liquipedia Tier 1 list."""

    BASE_URL = "https://api.opendota.com/api"
    LEAGUE_CACHE_TTL = 3600  # 1 hour

    def __init__(self, liquipedia: Optional[LiquipediaClient] = None):
        self.liquipedia = liquipedia or LiquipediaClient()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
        self._leagues_cache: Dict[int, Dict[str, Any]] = {}
        self._leagues_cache_time: float = 0.0

    async def get_leagues(self, force_refresh: bool = False) -> Dict[int, Dict[str, Any]]:
        now = time.time()
        if not force_refresh and self._leagues_cache and (now - self._leagues_cache_time) < self.LEAGUE_CACHE_TTL:
            return self._leagues_cache

        url = f"{self.BASE_URL}/leagues"
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers, ssl=False) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        self._leagues_cache = {
                            int(lg["leagueid"]): lg for lg in data if lg.get("leagueid")
                        }
                        self._leagues_cache_time = now
                        return self._leagues_cache
                    logger.warning(f"OpenDota /leagues returned {resp.status}")
        except Exception as e:
            logger.error(f"Error fetching OpenDota leagues: {e}")
        return self._leagues_cache

    async def get_recent_pro_matches(self) -> List[Dict[str, Any]]:
        url = f"{self.BASE_URL}/proMatches"
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers, ssl=False) as resp:
                    if resp.status == 200:
                        return await resp.json()
                    logger.warning(f"OpenDota /proMatches returned {resp.status}")
        except Exception as e:
            logger.error(f"Error fetching OpenDota proMatches: {e}")
        return []

    async def get_match_details(self, match_id: int) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE_URL}/matches/{match_id}"
        try:
            timeout = aiohttp.ClientTimeout(total=45)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers, ssl=False) as resp:
                    if resp.status == 200:
                        return await resp.json()
                    logger.warning(f"OpenDota /matches/{match_id} returned {resp.status}")
        except Exception as e:
            logger.error(f"Error fetching match {match_id}: {e}")
        return None

    async def is_tier1_match(
        self,
        match_summary: Dict[str, Any],
        tournament_filters: Optional[List[str]] = None,
        team_filters: Optional[List[str]] = None,
    ) -> bool:
        """
        Determines whether a proMatch belongs to a Tier 1 tournament and matches user filters.
        Uses OpenDota league tier ('premium') + Liquipedia Tier 1 tournament name matching.
        """
        league_id = match_summary.get("leagueid")
        league_name = match_summary.get("league_name") or ""
        radiant_name = match_summary.get("radiant_name") or ""
        dire_name = match_summary.get("dire_name") or ""

        # Apply user team filters first if set
        if team_filters:
            r_low = radiant_name.lower()
            d_low = dire_name.lower()
            if not any(tf.lower() in r_low or tf.lower() in d_low for tf in team_filters):
                return False

        # Apply user tournament filters if set
        if tournament_filters:
            l_low = league_name.lower()
            if not any(tf.lower() in l_low for tf in tournament_filters):
                return False

        leagues = await self.get_leagues()
        league_info = leagues.get(int(league_id), {}) if league_id else {}
        tier = (league_info.get("tier") or "").lower()

        # Primary fast check: Valve/OpenDota 'premium' tier
        if tier == "premium":
            return True

        # Secondary check: Match against Liquipedia Tier 1 tournaments
        tier1_list = await self.liquipedia.get_tier1_tournaments()
        norm_league = _normalize_name(league_name)
        if norm_league and tier1_list:
            for t in tier1_list:
                norm_t = _normalize_name(t["name"])
                if norm_t and (norm_t in norm_league or norm_league in norm_t):
                    return True

        return False

    async def get_latest_tier1_match(
        self,
        tournament_filters: Optional[List[str]] = None,
        team_filters: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        matches = await self.get_recent_pro_matches()
        for m in matches:
            if await self.is_tier1_match(m, tournament_filters, team_filters):
                return m
        return None
