import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from d2_tb.storage.state import StateManager
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.bot.handlers import build_pro_caption, build_personal_caption
from d2_tb.bot.i18n import match_button_action, build_main_keyboard
from d2_tb.rendering.scorecard import ScorecardRenderer


class TestStateManager(unittest.TestCase):
    def test_pro_chat_and_match_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = os.path.join(tmp, "state.json")
            sm = StateManager(path=state_path)
            sm.add_pro_chat(12345)
            self.assertEqual(sm.get_pro_chats(), [12345])

            sm.mark_pro_match_processed(999)
            self.assertTrue(sm.is_pro_match_processed(999))

            sm_reloaded = StateManager(path=state_path)
            self.assertEqual(sm_reloaded.get_pro_chats(), [12345])
            self.assertTrue(sm_reloaded.is_pro_match_processed(999))

    def test_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            sm = StateManager(path=os.path.join(tmp, "state.json"))
            sm.add_team_filter("Liquid")
            sm.add_tournament_filter("BLAST")
            self.assertEqual(sm.get_filters()["teams"], ["Liquid"])
            self.assertEqual(sm.get_filters()["tournaments"], ["BLAST"])
            sm.clear_filters()
            self.assertEqual(sm.get_filters(), {"tournaments": [], "teams": []})

    def test_chat_language_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "state.json")
            sm = StateManager(path=path)
            self.assertEqual(sm.get_chat_lang(777), "en")
            sm.set_chat_lang(777, "fa")
            sm2 = StateManager(path=path)
            self.assertEqual(sm2.get_chat_lang(777), "fa")


class TestBilingualMenu(unittest.TestCase):
    def test_button_action_mapping(self):
        self.assertEqual(match_button_action("🏆 Latest Pro Match"), "pro_latest")
        self.assertEqual(match_button_action("🏆 آخرین بازی پرو"), "pro_latest")
        self.assertEqual(match_button_action("🌐 فارسی / English"), "lang_switch")
        self.assertEqual(match_button_action("random text"), "")

    def test_keyboard_rows(self):
        kb_en = build_main_keyboard("en")
        kb_fa = build_main_keyboard("fa")
        self.assertEqual(len(kb_en.keyboard), 5)
        self.assertEqual(len(kb_fa.keyboard), 5)
        self.assertEqual(len(kb_fa.keyboard[0]), 2)


class TestRendererLifecycle(unittest.TestCase):
    def test_get_browser_method_defined_properly(self):
        import inspect
        src = inspect.getsource(ScorecardRenderer._get_browser)
        self.assertIn("async_playwright", src)
        self.assertIn("chromium.launch", src)


class TestCaptions(unittest.TestCase):
    def test_pro_caption(self):
        cap = build_pro_caption({
            "match_id": 111,
            "duration": 1865,
            "radiant_win": True,
            "radiant_score": 25,
            "dire_score": 12,
            "radiant_team": {"name": "Team Liquid"},
            "dire_team": {"name": "Team Spirit"},
            "league": {"name": "BLAST SLAM IX"},
        })
        self.assertIn("BLAST SLAM IX", cap)
        self.assertIn("Team Liquid", cap)
        self.assertIn("31:05", cap)

    def test_personal_caption(self):
        cap = build_personal_caption({
            "match_id": 222,
            "duration": 2400,
            "radiant_win": False,
            "players": [{
                "account_id": 42,
                "player_slot": 128,
                "kills": 10, "deaths": 2, "assists": 15,
                "gold_per_min": 650, "xp_per_min": 780,
            }],
        }, player_id=42)
        self.assertIn("VICTORY", cap)
        self.assertIn("10/2/15", cap)
        self.assertIn("650", cap)


if __name__ == "__main__":
    unittest.main()
