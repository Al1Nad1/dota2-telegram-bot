import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from d2_tb.storage.state import StateManager
from d2_tb.clients.opendota import OpenDotaClient
from d2_tb.bot.handlers import build_pro_caption, build_personal_caption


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
