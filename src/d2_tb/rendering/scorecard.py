import io
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright
from d2_tb.rendering.assets import AssetManager

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

RADIANT_TOWER_COORDS = [
    (20, 82), (20, 114), (20, 144),
    (78, 122), (58, 142), (41, 159),
    (138, 180), (96, 180), (56, 180),
    (24, 166), (33, 175),
]
DIRE_TOWER_COORDS = [
    (62, 20), (104, 20), (144, 20),
    (122, 78), (142, 58), (159, 41),
    (180, 118), (180, 86), (180, 56),
    (166, 24), (175, 33),
]
RADIANT_RAX_COORDS = [
    (15, 152), (25, 152),
    (33, 162), (39, 168),
    (48, 175), (48, 185),
]
DIRE_RAX_COORDS = [
    (152, 15), (152, 25),
    (162, 33), (168, 39),
    (175, 48), (185, 48),
]


def _file_uri(path: str) -> str:
    return Path(path).resolve().as_uri() if path else ""


class ScorecardRenderer:
    """Renders a high-res Dota 2 post-match infographic via Jinja2 + persistent Playwright Chromium."""

    def __init__(self, assets: Optional[AssetManager] = None):
        self.assets = assets or AssetManager()
        self.env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))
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

    async def warmup(self) -> None:
        """Pre-launches Chromium on bot startup so first render is instant."""
        await self._get_browser()

    async def close(self) -> None:
        """Closes persistent Playwright browser & instance."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    def _build_buildings(self, match_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        buildings: List[Dict[str, Any]] = []
        tr = match_data.get("tower_status_radiant", 0) or 0
        td = match_data.get("tower_status_dire", 0) or 0
        rr = match_data.get("barracks_status_radiant", 0) or 0
        rd = match_data.get("barracks_status_dire", 0) or 0

        for idx, (x, y) in enumerate(RADIANT_TOWER_COORDS):
            buildings.append({"kind": "tower", "x": x, "y": y, "color": "#4ade80" if (tr >> idx) & 1 else "#2b3038"})
        for idx, (x, y) in enumerate(DIRE_TOWER_COORDS):
            buildings.append({"kind": "tower", "x": x, "y": y, "color": "#f87171" if (td >> idx) & 1 else "#2b3038"})
        for idx, (x, y) in enumerate(RADIANT_RAX_COORDS):
            buildings.append({"kind": "rax", "x": x, "y": y, "color": "#22c55e" if (rr >> idx) & 1 else "#2b3038"})
        for idx, (x, y) in enumerate(DIRE_RAX_COORDS):
            buildings.append({"kind": "rax", "x": x, "y": y, "color": "#ef4444" if (rd >> idx) & 1 else "#2b3038"})
        return buildings

    def _format_player(self, p: Dict[str, Any], highlight_player_id: Optional[int] = None) -> Dict[str, Any]:
        hero_uri = _file_uri(self.assets.get_hero_path(p.get("hero_id", 0)))
        items = [_file_uri(self.assets.get_item_path(p.get(f"item_{i}", 0))) for i in range(6)]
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

    def _build_draft(
        self, match_data: Dict[str, Any], rad_raw: List[Dict[str, Any]], dire_raw: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        picks_bans = sorted(match_data.get("picks_bans") or [], key=lambda x: x.get("order", 0))
        rad_picks, dire_picks, bans = [], [], []

        for entry in picks_bans:
            hero_uri = _file_uri(self.assets.get_hero_path(entry.get("hero_id", 0)))
            order_num = entry.get("order", 0) + 1
            if entry.get("is_pick"):
                item = {"img": hero_uri, "order": order_num}
                (rad_picks if entry.get("team") == 0 else dire_picks).append(item)
            else:
                bans.append({"img": hero_uri, "team": entry.get("team", 0)})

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
                "rad_img": rp["img"], "rad_order": rp["order"],
                "dire_img": dp["img"], "dire_order": dp["order"],
            })
        return {"pick_rows": pick_rows, "bans": bans}

    async def render_match(self, match_data: Dict[str, Any], highlight_player_id: Optional[int] = None) -> io.BytesIO:
        players = match_data.get("players", [])
        rad_raw = [p for p in players if p.get("player_slot", 0) < 128]
        dire_raw = [p for p in players if p.get("player_slot", 0) >= 128]

        radiant_players = [self._format_player(p, highlight_player_id) for p in rad_raw]
        dire_players = [self._format_player(p, highlight_player_id) for p in dire_raw]

        rad_gold = sum((p.get("total_gold") or p.get("net_worth") or 0) for p in rad_raw)
        dire_gold = sum((p.get("total_gold") or p.get("net_worth") or 0) for p in dire_raw)
        rad_gold_pct = round((rad_gold / max(rad_gold + dire_gold, 1)) * 100, 1)

        duration = int(match_data.get("duration", 0) or 0)
        rad_team = match_data.get("radiant_team") or {}
        dire_team = match_data.get("dire_team") or {}
        league = match_data.get("league") or {}

        if league.get("name"):
            badge_name = league["name"]
        elif match_data.get("game_mode") == 23:
            badge_name = "TURBO MATCH"
        elif match_data.get("lobby_type") == 7:
            badge_name = "RANKED MATCH"
        else:
            badge_name = "PUBLIC MATCH"

        draft = self._build_draft(match_data, rad_raw, dire_raw)
        html = self.env.get_template("scorecard.html").render(
            match_id=match_data.get("match_id", ""),
            duration_str=f"{duration // 60}:{duration % 60:02d}",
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
            radiant_by_dmg=sorted(radiant_players, key=lambda x: x["hero_dmg"], reverse=True),
            dire_by_dmg=sorted(dire_players, key=lambda x: x["hero_dmg"], reverse=True),
            radiant_by_tower=sorted(radiant_players, key=lambda x: x["tower_dmg"], reverse=True),
            dire_by_tower=sorted(dire_players, key=lambda x: x["tower_dmg"], reverse=True),
            radiant_gold_k=round(rad_gold / 1000),
            dire_gold_k=round(dire_gold / 1000),
            radiant_gold_pct=rad_gold_pct,
            buildings=self._build_buildings(match_data),
            pick_rows=draft["pick_rows"],
            bans=draft["bans"],
        )

        tmp_html = TEMPLATE_DIR / "_render_tmp.html"
        tmp_html.write_text(html, encoding="utf-8")

        browser = await self._get_browser()
        page = await browser.new_page(viewport={"width": 1280, "height": 740}, device_scale_factor=1.5)
        try:
            try:
                await page.goto(tmp_html.resolve().as_uri(), wait_until="load", timeout=15000)
            except Exception:
                await page.goto(tmp_html.resolve().as_uri(), wait_until="domcontentloaded", timeout=10000)
            img_bytes = await page.screenshot(type="jpeg", quality=92)
        finally:
            await page.close()

        buf = io.BytesIO(img_bytes)
        buf.seek(0)
        return buf
