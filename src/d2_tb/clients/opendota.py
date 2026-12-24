import re
import time
from typing import Optional, Dict, Any, List
import aiohttp
from d2_tb.config import logger
from d2_tb.clients.liquipedia import LiquipediaClient


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


class OpenDotaClient:
    """Unified OpenDota API client for personal matches, pro matches, and Tier 1 filtering."""

    BASE_URL = "https://api.opendota.com/api"
    LEAGUE_CACHE_TTL = 3600

    def __init__(self, liquipedia: Optional[LiquipediaClient] = None):
        self.liquipedia = liquipedia or LiquipediaClient()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
        self._leagues_cache: Dict[int, Dict[str, Any]] = {}
        self._leagues_cache_time: float = 0.0
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(ssl=False, limit=10)
            self._session = aiohttp.ClientSession(connector=connector, headers=self.headers)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    async def _get_json(self, path: str, timeout_sec: int = 30) -> Any:
        url = f"{self.BASE_URL}{path}"
        try:
            session = await self._get_session()
            timeout = aiohttp.ClientTimeout(total=timeout_sec)
            async with session.get(url, timeout=timeout) as resp:
                if resp.status == 200:
                    return await resp.json()
                logger.warning(f"OpenDota {path} returned HTTP {resp.status}")
        except Exception as e:
            logger.error(f"OpenDota request error ({path}): {e}")
        return None

    async def get_latest_personal_match(self, player_id: str) -> Optional[Dict[str, Any]]:
        data = await self._get_json(f"/players/{player_id}/matches?limit=1", timeout_sec=45)
        return data[0] if isinstance(data, list) and data else None

    async def get_match_details(self, match_id: int) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/matches/{match_id}", timeout_sec=45)

    async def get_recent_pro_matches(self) -> List[Dict[str, Any]]:
        data = await self._get_json("/proMatches", timeout_sec=30)
        return data if isinstance(data, list) else []

    async def get_leagues(self, force_refresh: bool = False) -> Dict[int, Dict[str, Any]]:
        now = time.time()
        if not force_refresh and self._leagues_cache and (now - self._leagues_cache_time) < self.LEAGUE_CACHE_TTL:
            return self._leagues_cache

        data = await self._get_json("/leagues", timeout_sec=30)
        if isinstance(data, list):
            self._leagues_cache = {int(lg["leagueid"]): lg for lg in data if lg.get("leagueid")}
            self._leagues_cache_time = now
        return self._leagues_cache

    async def is_tier1_match(
        self,
        match_summary: Dict[str, Any],
        tournament_filters: Optional[List[str]] = None,
        team_filters: Optional[List[str]] = None,
    ) -> bool:
        league_id = match_summary.get("leagueid")
        league_name = match_summary.get("league_name") or ""
        radiant_name = match_summary.get("radiant_name") or ""
        dire_name = match_summary.get("dire_name") or ""

        if team_filters:
            r_low, d_low = radiant_name.lower(), dire_name.lower()
            if not any(tf.lower() in r_low or tf.lower() in d_low for tf in team_filters):
                return False

        if tournament_filters:
            l_low = league_name.lower()
            if not any(tf.lower() in l_low for tf in tournament_filters):
                return False

        leagues = await self.get_leagues()
        league_info = leagues.get(int(league_id), {}) if league_id else {}
        if (league_info.get("tier") or "").lower() == "premium":
            return True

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
        for m in await self.get_recent_pro_matches():
            if await self.is_tier1_match(m, tournament_filters, team_filters):
                return m
        return None
