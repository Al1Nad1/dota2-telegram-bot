from PIL import Image, ImageDraw, ImageFont
import io
from typing import Dict, Any
# Import our new Asset Manager
from asset_manager import AssetManager

class ImageGenerator:
    def __init__(self):
        self.assets = AssetManager()
        self.font_large = ImageFont.load_default()
        
    def generate_match_summary(self, match_data: Dict[str, Any], player_id: int) -> io.BytesIO:
        # 1. Setup Canvas (800x500 px)
        width, height = 800, 500
        background_color = (15, 15, 20) # Very dark blue/grey
        img = Image.new('RGB', (width, height), color=background_color)
        draw = ImageDraw.Draw(img)

        # 2. Find Player Data
        players_list = match_data.get('players', [])
        p = next((x for x in players_list if x['account_id'] == int(player_id)), None)
        
        if not p:
            draw.text((10, 10), "Player not found", fill="white")
            return self._save_to_bytes(img)

        # 3. Header Area (Victory/Defeat)
        is_radiant = p['player_slot'] < 128
        radiant_win = match_data['radiant_win']
        won = (is_radiant and radiant_win) or (not is_radiant and not radiant_win)
        
        status_color = (46, 204, 113) if won else (231, 76, 60) # Green or Red
        draw.rectangle([(0, 0), (width, 10)], fill=status_color)
        draw.text((20, 20), f"MATCH ID: {match_data['match_id']}", fill=(100, 100, 100))
        draw.text((width - 100, 20), "VICTORY" if won else "DEFEAT", fill=status_color)

        # 4. Draw Hero Image (Large, Top Left)
        hero_img = self.assets.get_hero_image(p['hero_id'])
        if hero_img:
            # Resize hero image to be bigger (e.g., 200px wide)
            hero_img = hero_img.resize((200, 112)) 
            img.paste(hero_img, (20, 50))

        # 5. Draw Stats (Next to Hero)
        stats_x = 240
        y = 60
        line_h = 25
        
        # K/D/A big text
        draw.text((stats_x, y), f"K / D / A", fill=(150, 150, 150))
        draw.text((stats_x, y + 20), f"{p['kills']} / {p['deaths']} / {p['assists']}", fill="white")
        
        # Gold & XP
        draw.text((stats_x + 150, y), "GPM / XPM", fill=(150, 150, 150))
        draw.text((stats_x + 150, y + 20), f"{p['gold_per_min']} / {p['xp_per_min']}", fill=(241, 196, 15))

        # Damage
        draw.text((stats_x + 300, y), "HERO DMG", fill=(150, 150, 150))
        draw.text((stats_x + 300, y + 20), f"{p['hero_damage']}", fill=(231, 76, 60))

        draw.text((stats_x + 400, y), "TOWER DMG", fill=(150, 150, 150))
        draw.text((stats_x + 400, y + 20), f"{p['tower_damage']}", fill=(200, 200, 200))

        # 6. Draw Items (The Inventory Grid)
        # Dota items are usually 88x64 pixels.
        draw.text((20, 180), "INVENTORY", fill=(100, 100, 100))
        
        item_ids = [
            p.get('item_0', 0), p.get('item_1', 0), p.get('item_2', 0),
            p.get('item_3', 0), p.get('item_4', 0), p.get('item_5', 0)
        ]
        
        neutral_item = p.get('item_neutral', 0)

        # Draw Main 6 Items
        start_x, start_y = 20, 200
        for i, item_id in enumerate(item_ids):
            item_img = self.assets.get_item_image(item_id)
            if item_img:
                item_img = item_img.resize((85, 64)) # Resize slightly to fit
                img.paste(item_img, (start_x + (i * 90), start_y))
        
        # Draw Neutral Item (Separate circle/box)
        if neutral_item:
            n_img = self.assets.get_item_image(neutral_item)
            if n_img:
                n_img = n_img.resize((60, 45))
                # Draw a small circle or label for Neutral
                draw.text((start_x + (6 * 90) + 20, start_y - 15), "NEUTRAL", fill=(100, 100, 100))
                img.paste(n_img, (start_x + (6 * 90) + 20, start_y))

        return self._save_to_bytes(img)

    def _save_to_bytes(self, img: Image.Image) -> io.BytesIO:
        output = io.BytesIO()
        img.save(output, format='JPEG', quality=95)
        output.seek(0)
        return output