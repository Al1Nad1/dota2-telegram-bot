import io
import os
from pathlib import Path
from typing import Dict, Any, List
from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright
from asset_manager import AssetManager

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

# Dota 2 minimap coordinates (200x200 viewBox) for tower & barracks bitmasks
RADIANT_TOWER_COORDS = [
    (20, 82),   # 0: Top T1
    (20, 114),  # 1: Top T2
    (20, 144),  # 2: Top T3
    (78, 122),  # 3: Mid T1
    (58, 142),  # 4: Mid T2
    (41, 159),  # 5: Mid T3
    (138, 180), # 6: Bot T1
    (96, 180),  # 7: Bot T2
    (56, 180),  # 8: Bot T3
    (24, 166),  # 9: Top T4
    (33, 175),  # 10: Bot T4
]

DIRE_TOWER_COORDS = [
    (62, 20),   # 0: Top T1
    (104, 20),  # 1: Top T2
    (144, 20),  # 2: Top T3
    (122, 78),  # 3: Mid T1
    (142, 58),  # 4: Mid T2
    (159, 41),  # 5: Mid T3
    (180, 118), # 6: Bot T1
    (180, 86),  # 7: Bot T2
    (180, 56),  # 8: Bot T3
    (166, 24),  # 9: Top T4
    (175, 33),  # 10: Bot T4
]

RADIANT_RAX_COORDS = [
    (15, 152), (25, 152),  # Top Melee/Ranged
    (33, 162), (39, 168),  # Mid Melee/Ranged
    (48, 175), (48, 185),  # Bot Melee/Ranged
]

DIRE_RAX_COORDS = [
    (152, 15), (152, 25),  # Top Melee/Ranged
    (162, 33), (168, 39),  # Mid Melee/Ranged
    (175, 48), (185, 48),  # Bot Melee/Ranged
]


def _file_uri(path: str) -> str:
    if not path:
        return ""
    return Path(path).resolve().as_uri()


class ScorecardRenderer:
    """Renders a high-res Dota 2 post-match infographic via Jinja2 + Playwright."""

    def __init__(self, assets: AssetManager = None):
        self.assets = assets or AssetManager()
        self.env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
        self._playwright = None
        self._browser = None

    async def _get_browser(self):
        if self._browser and self._browser.is_connected():
            return self._browser
        self._playwright = await async_playwright().start()
        launch_args = ["--no-sandbox", "--disable-dev-shm-usage"]
        try:
            self._browser = await self._playwright.chromium.launch(
                channel="chrome", headless=True, args=launch_args
            )
        except Exception:
            self._browser = await self._playwright.chromium.launch(
                headless=True, args=launch_args
            )
        return self._browser

    def _build_buildings(self, match_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        buildings: List[Dict[str, Any]] = []
        tr = match_data.get("tower_status_radiant", 0) or 0
        td = match_data.get("tower_status_dire", 0) or 0
        rr = match_data.get("barracks_status_radiant", 0) or 0
        rd = match_data.get("barracks_status_dire", 0) or 0

        for idx, (x, y) in enumerate(RADIANT_TOWER_COORDS):
            alive = bool((tr >> idx) & 1)
            buildings.append({"kind": "tower", "x": x, "y": y, "color": "#4ade80" if alive else "#2b3038"})
        for idx, (x, y) in enumerate(DIRE_TOWER_COORDS):
            alive = bool((td >> idx) & 1)
            buildings.append({"kind": "tower", "x": x, "y": y, "color": "#f87171" if alive else "#2b3038"})
        for idx, (x, y) in enumerate(RADIANT_RAX_COORDS):
            alive = bool((rr >> idx) & 1)
            buildings.append({"kind": "rax", "x": x, "y": y, "color": "#22c55e" if alive else "#2b3038"})
        for idx, (x, y) in enumerate(DIRE_RAX_COORDS):
            alive = bool((rd >> idx) & 1)
            buildings.append({"kind": "rax", "x": x, "y": y, "color": "#ef4444" if alive else "#2b3038"})
        return buildings

    def _format_player(self, p: Dict[str, Any], highlight_player_id: int = None) -> Dict[str, Any]:
        hero_uri = _file_uri(self.assets.get_hero_path(p.get("hero_id", 0)))
        items = [
            _file_uri(self.assets.get_item_path(p.get(f"item_{i}", 0)))
            for i in range(6)
        ]
        neutral = _file_uri(self.assets.get_item_path(p.get("item_neutral", 0)))
        name = p.get("name") or p.get("personaname") or "Anonymous"
        net_worth = p.get("net_worth") or p.get("total_gold") or 0
        acc_id = p.get("account_id")
        is_highlighted = bool(highlight_player_id and acc_id and int(acc_id) == int(highlight_player_id))
        return {
            "name": name,
            "level": p.get("level", 1),
            "hero_img": hero_uri,
            "net_worth": f"{net_worth:,}",
            "lh": p.get("last_hits", 0),
            "dn": p.get("denies", 0),
            "gpm": p.get("gold_per_min", 0),
            "xpm": p.get("xp_per_min", 0),
            "kills": p.get("kills", 0),
            "deaths": p.get("deaths", 0),
            "assists": p.get("assists", 0),
            "hero_dmg": p.get("hero_damage", 0) or 0,
            "tower_dmg": p.get("tower_damage", 0) or 0,
            "items": items,
            "neutral": neutral,
            "scepter": bool(p.get("aghanims_scepter")),
            "shard": bool(p.get("aghanims_shard")),
            "highlighted": is_highlighted,
        }

    def _build_draft(self, match_data: Dict[str, Any], rad_raw: List[Dict[str, Any]], dire_raw: List[Dict[str, Any]]) -> Dict[str, Any]:
        picks_bans = sorted(match_data.get("picks_bans") or [], key=lambda x: x.get("order", 0))
        rad_picks = []
        dire_picks = []
        bans = []

        for entry in picks_bans:
            hero_uri = _file_uri(self.assets.get_hero_path(entry.get("hero_id", 0)))
            order_num = entry.get("order", 0) + 1
            if entry.get("is_pick"):
                item = {"img": hero_uri, "order": order_num}
                if entry.get("team") == 0:
                    rad_picks.append(item)
                else:
                    dire_picks.append(item)
            else:
                bans.append({"img": hero_uri, "team": entry.get("team", 0)})

        # Fallback for pub modes without picks_bans: show picked heroes in slot order
        if not rad_picks and not dire_picks:
            for idx, p in enumerate(rad_raw[:5], start=1):
                rad_picks.append({"img": _file_uri(self.assets.get_hero_path(p.get("hero_id", 0))), "order": idx})
            for idx, p in enumerate(dire_raw[:5], start=1):
                dire_picks.append({"img": _file_uri(self.assets.get_hero_path(p.get("hero_id", 0))), "order": idx})

        pick_rows = []
        for i in range(5):
            rp = rad_picks[i] if i < len(rad_picks) else {"img": "", "order": "-"}
            dp = dire_picks[i] if i < len(dire_picks) else {"img": "", "order": "-"}
            pick_rows.append({
                "rad_img": rp["img"],
                "rad_order": rp["order"],
                "dire_img": dp["img"],
                "dire_order": dp["order"],
            })

        return {"pick_rows": pick_rows, "bans": bans}

    async def render_match(self, match_data: Dict[str, Any], highlight_player_id: int = None) -> io.BytesIO:
        players = match_data.get("players", [])
        rad_raw = [p for p in players if (p.get("player_slot", 0) < 128)]
        dire_raw = [p for p in players if (p.get("player_slot", 0) >= 128)]

        radiant_players = [self._format_player(p, highlight_player_id) for p in rad_raw]
        dire_players = [self._format_player(p, highlight_player_id) for p in dire_raw]

        radiant_by_dmg = sorted(radiant_players, key=lambda x: x["hero_dmg"], reverse=True)
        dire_by_dmg = sorted(dire_players, key=lambda x: x["hero_dmg"], reverse=True)
        radiant_by_tower = sorted(radiant_players, key=lambda x: x["tower_dmg"], reverse=True)
        dire_by_tower = sorted(dire_players, key=lambda x: x["tower_dmg"], reverse=True)

        rad_gold = sum((p.get("total_gold") or p.get("net_worth") or 0) for p in rad_raw)
        dire_gold = sum((p.get("total_gold") or p.get("net_worth") or 0) for p in dire_raw)
        total_gold = max(rad_gold + dire_gold, 1)
        rad_gold_pct = round((rad_gold / total_gold) * 100, 1)

        duration = int(match_data.get("duration", 0) or 0)
        duration_str = f"{duration // 60}:{duration % 60:02d}"

        rad_team = match_data.get("radiant_team") or {}
        dire_team = match_data.get("dire_team") or {}
        league = match_data.get("league") or {}

        lobby_type = match_data.get("lobby_type")
        game_mode = match_data.get("game_mode")
        if league.get("name"):
            badge_name = league["name"]
        elif game_mode == 23:
            badge_name = "TURBO MATCH"
        elif lobby_type == 7:
            badge_name = "RANKED MATCH"
        else:
            badge_name = "PUBLIC MATCH"

        draft = self._build_draft(match_data, rad_raw, dire_raw)

        template = self.env.get_template("scorecard.html")
        html = template.render(
            match_id=match_data.get("match_id", ""),
            duration_str=duration_str,
            radiant_win=bool(match_data.get("radiant_win")),
            radiant_score=match_data.get("radiant_score", 0),
            dire_score=match_data.get("dire_score", 0),
            radiant_name=rad_team.get("name") or match_data.get("radiant_name") or "RADIANT",
            dire_name=dire_team.get("name") or match_data.get("dire_name") or "DIRE",
            radiant_logo=rad_team.get("logo_url") or "",
            dire_logo=dire_team.get("logo_url") or "",
            league_name=badge_name,
            radiant_players=radiant_players,
            dire_players=dire_players,
            radiant_by_dmg=radiant_by_dmg,
            dire_by_dmg=dire_by_dmg,
            radiant_by_tower=radiant_by_tower,
            dire_by_tower=dire_by_tower,
            radiant_gold_k=round(rad_gold / 1000),
            dire_gold_k=round(dire_gold / 1000),
            radiant_gold_pct=rad_gold_pct,
            buildings=self._build_buildings(match_data),
            pick_rows=draft["pick_rows"],
            bans=draft["bans"],
        )

        # Write temporary HTML next to templates so file:// URIs work cleanly
        tmp_html = os.path.join(TEMPLATE_DIR, "_render_tmp.html")
        with open(tmp_html, "w", encoding="utf-8") as f:
            f.write(html)

        browser = await self._get_browser()
        page = await browser.new_page(viewport={"width": 1280, "height": 740}, device_scale_factor=2)
        try:
            await page.goto(Path(tmp_html).resolve().as_uri(), wait_until="load")
            png_bytes = await page.screenshot(type="png")
        finally:
            await page.close()

        buf = io.BytesIO(png_bytes)
        buf.seek(0)
        return buf
