import aiohttp
import asyncio
from typing import Optional, Dict, Any
from config import logger

class DotaClient:
    # We use OpenDota for EVERYTHING now.
    BASE_URL = "https://api.opendota.com/api"

    def __init__(self, api_key: str = None):
        # Fake a browser user-agent to bypass blocks
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
        }

    async def get_latest_match(self, player_id: str) -> Optional[Dict[str, Any]]:
        """Fetches the most recent match ID using OpenDota."""
        url = f"{self.BASE_URL}/players/{player_id}/matches?limit=1"
        try:
            # Long timeout (45s) for slow connections
            timeout = aiohttp.ClientTimeout(total=45)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers, ssl=False) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data:
                            return data[0]
                    else:
                        logger.error(f"OpenDota Error (History): {response.status}")
        except Exception as e:
            logger.error(f"Connection Error in get_latest_match: {e}")
        return None

    async def get_match_details(self, match_id: int) -> Optional[Dict[str, Any]]:
        """Fetches full details using OpenDota."""
        url = f"{self.BASE_URL}/matches/{match_id}"
        try:
            timeout = aiohttp.ClientTimeout(total=45)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=self.headers, ssl=False) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        logger.error(f"OpenDota Error (Details): {response.status}")
        except Exception as e:
            logger.error(f"Connection Error in get_match_details: {e}")
        return None