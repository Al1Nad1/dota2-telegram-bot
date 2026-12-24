import json
import os
from io import BytesIO
from pathlib import Path
import requests
import urllib3
from PIL import Image
from d2_tb.config import Config, logger

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class AssetManager:
    """Downloads and caches hero and item PNGs from Valve CDN using OpenDota constants."""

    BASE_URL = "https://cdn.dota2.com"
    HERO_CONSTANTS_URL = "https://api.opendota.com/api/constants/heroes"
    ITEM_CONSTANTS_URL = "https://api.opendota.com/api/constants/items"

    def __init__(self, assets_dir: Path = None):
        self.assets_dir = Path(assets_dir or Config.ASSETS_DIR)
        self.hero_map = {}
        self.item_map = {}

        os.makedirs(self.assets_dir / "heroes", exist_ok=True)
        os.makedirs(self.assets_dir / "items", exist_ok=True)

        self._refreshed = False
        self._http = requests.Session()
        self._http.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })
        self._load_mappings()

    def _load_mappings(self, force_refresh: bool = False) -> None:
        heroes_cache = self.assets_dir / "heroes.json"
        items_cache = self.assets_dir / "items.json"

        # Load from local cache first for instant startup
        if not force_refresh and heroes_cache.exists() and items_cache.exists():
            try:
                self.hero_map = {int(k): v for k, v in json.loads(heroes_cache.read_text(encoding="utf-8")).items()}
                self.item_map = {int(k): v for k, v in json.loads(items_cache.read_text(encoding="utf-8")).items()}
                if self.hero_map and self.item_map:
                    logger.info("Loaded hero & item mappings from local cache.")
                    return
            except Exception:
                pass

        self._refreshed = True

        logger.info("Fetching hero & item asset mappings from OpenDota...")
        try:
            r = requests.get(self.HERO_CONSTANTS_URL, timeout=20, verify=False)
            if r.status_code == 200:
                for _, h_data in r.json().items():
                    short_name = h_data["name"].replace("npc_dota_hero_", "")
                    self.hero_map[h_data["id"]] = short_name
                heroes_cache.write_text(json.dumps(self.hero_map), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to load hero mappings: {e}")

        try:
            r = requests.get(self.ITEM_CONSTANTS_URL, timeout=20, verify=False)
            if r.status_code == 200:
                for i_name, i_data in r.json().items():
                    if i_data and "id" in i_data:
                        self.item_map[i_data["id"]] = i_name
                items_cache.write_text(json.dumps(self.item_map), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to load item mappings: {e}")

    def get_hero_path(self, hero_id: int) -> str:
        if hero_id and hero_id not in self.hero_map and not self._refreshed:
            self._load_mappings(force_refresh=True)
        hero_name = self.hero_map.get(hero_id, "unknown")
        file_path = self.assets_dir / "heroes" / f"{hero_name}.png"
        if not file_path.exists():
            url = f"{self.BASE_URL}/apps/dota2/images/heroes/{hero_name}_lg.png"
            self._download_and_save(url, str(file_path))
        return str(file_path)

    def get_item_path(self, item_id: int) -> str:
        if not item_id or item_id == 0:
            return ""
        if item_id not in self.item_map and not self._refreshed:
            self._load_mappings(force_refresh=True)
        item_name = self.item_map.get(item_id, "recipe")
        file_path = self.assets_dir / "items" / f"{item_name}.png"
        if not file_path.exists():
            url = f"{self.BASE_URL}/apps/dota2/images/items/{item_name}_lg.png"
            self._download_and_save(url, str(file_path))
        return str(file_path)

    def _download_and_save(self, url: str, path: str) -> Image.Image:
        try:
            r = self._http.get(url, timeout=8, verify=False)
            if r.status_code == 200:
                img = Image.open(BytesIO(r.content))
                img.save(path)
                return img
            logger.warning(f"Asset download failed ({r.status_code}): {url}")
        except Exception as e:
            logger.warning(f"Asset download error ({url}): {e}")
        placeholder = Image.new("RGB", (64, 36), color=(20, 20, 20))
        try:
            placeholder.save(path)
        except Exception:
            pass
        return placeholder
