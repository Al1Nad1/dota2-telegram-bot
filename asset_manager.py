import os
import requests
import urllib3
from PIL import Image
from io import BytesIO

# Disable the annoying "Insecure Request" warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class AssetManager:
    # Let's try Valve's official CDN directly if OpenDota is acting up.
    # It is usually faster for images.
    BASE_URL = "https://cdn.dota2.com"
    
    # We still need OpenDota for the names (mapping ID -> Name)
    HERO_CONSTANTS_URL = "https://api.opendota.com/api/constants/heroes"
    ITEM_CONSTANTS_URL = "https://api.opendota.com/api/constants/items"

    def __init__(self):
        self.assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        self.hero_map = {}
        self.item_map = {}
        
        # Ensure folders exist
        os.makedirs(f"{self.assets_dir}/heroes", exist_ok=True)
        os.makedirs(f"{self.assets_dir}/items", exist_ok=True)
        
        self._load_mappings()

    def get_hero_path(self, hero_id: int) -> str:
        """Ensures the hero image is cached locally and returns its file path."""
        hero_name = self.hero_map.get(hero_id, "unknown")
        file_path = f"{self.assets_dir}/heroes/{hero_name}.png"
        if not os.path.exists(file_path):
            url = f"{self.BASE_URL}/apps/dota2/images/heroes/{hero_name}_lg.png"
            self._download_and_save(url, file_path)
        return file_path

    def get_item_path(self, item_id: int) -> str:
        """Ensures the item image is cached locally and returns its file path (or empty string)."""
        if not item_id or item_id == 0:
            return ""
        item_name = self.item_map.get(item_id, "recipe")
        file_path = f"{self.assets_dir}/items/{item_name}.png"
        if not os.path.exists(file_path):
            url = f"{self.BASE_URL}/apps/dota2/images/items/{item_name}_lg.png"
            self._download_and_save(url, file_path)
        return file_path

    def _load_mappings(self):
        print("Loading Asset Mappings...")
        # We use verify=False here to fix the Mac SSL issue
        try:
            r = requests.get(self.HERO_CONSTANTS_URL, verify=False)
            if r.status_code == 200:
                data = r.json()
                for h_name, h_data in data.items():
                    short_name = h_data['name'].replace('npc_dota_hero_', '')
                    self.hero_map[h_data['id']] = short_name
        except Exception as e:
            print(f"Failed to load Hero Mappings: {e}")

        try:
            r = requests.get(self.ITEM_CONSTANTS_URL, verify=False)
            if r.status_code == 200:
                data = r.json()
                for i_name, i_data in data.items():
                    if i_data and 'id' in i_data:
                        self.item_map[i_data['id']] = i_name
        except Exception as e:
            print(f"Failed to load Item Mappings: {e}")

    def get_hero_image(self, hero_id: int) -> Image.Image:
        hero_name = self.hero_map.get(hero_id, "unknown")
        # Standardize filename
        file_path = f"{self.assets_dir}/heroes/{hero_name}.png"
        
        if os.path.exists(file_path):
            try:
                return Image.open(file_path)
            except:
                pass # If file is corrupted, re-download
            
        # Valve CDN URL for Heroes
        url = f"{self.BASE_URL}/apps/dota2/images/heroes/{hero_name}_lg.png"
        return self._download_and_save(url, file_path)

    def get_item_image(self, item_id: int) -> Image.Image:
        if item_id == 0: return None
        
        item_name = self.item_map.get(item_id, "recipe")
        file_path = f"{self.assets_dir}/items/{item_name}.png"
        
        if os.path.exists(file_path):
            try:
                return Image.open(file_path)
            except:
                pass
            
        # Valve CDN URL for Items
        url = f"{self.BASE_URL}/apps/dota2/images/items/{item_name}_lg.png"
        return self._download_and_save(url, file_path)

    def _download_and_save(self, url, path):
        print(f"Downloading: {url}...") # DEBUG PRINT
        try:
            # Fake Browser Headers + SSL Ignore
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36"
            }
            # verify=False is the KEY fix here
            r = requests.get(url, headers=headers, timeout=20, verify=False)
            
            if r.status_code == 200:
                img = Image.open(BytesIO(r.content))
                img.save(path)
                print(f"✅ Saved: {path}")
                return img
            else:
                print(f"❌ Failed to download (Status {r.status_code}): {url}")
        except Exception as e:
            print(f"❌ Exception downloading {url}: {e}")
        
        # Still return black box if it truly fails, but now we know why
        return Image.new('RGB', (64, 36), color=(20, 20, 20))