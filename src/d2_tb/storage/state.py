import json
import os
from typing import Dict, Any, List, Optional
from d2_tb.config import Config

MAX_PROCESSED_HISTORY = 250


class StateManager:
    """Persists subscriptions, filters, and processed match IDs to state.json."""

    def __init__(self, path: Optional[str] = None):
        self.path = str(path or Config.STATE_FILE)
        self.data: Dict[str, Any] = {
            "pro_chat_ids": [],
            "processed_pro_matches": [],
            "filters": {
                "tournaments": [],
                "teams": [],
            },
            "personal_chat_ids": [],
            "personal_last_match_id": None,
            "chat_languages": {},
        }
        self.load()

    def load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    self.data.update(loaded)
                    self.data.setdefault("filters", {"tournaments": [], "teams": []})
                    self.data["filters"].setdefault("tournaments", [])
                    self.data["filters"].setdefault("teams", [])
                    self.data.setdefault("pro_chat_ids", [])
                    self.data.setdefault("processed_pro_matches", [])
                    self.data.setdefault("personal_chat_ids", [])
                    self.data.setdefault("chat_languages", {})
            except Exception:
                pass

    def save(self) -> None:
        tmp_path = f"{self.path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp_path, self.path)

    def add_pro_chat(self, chat_id: int) -> None:
        if chat_id not in self.data["pro_chat_ids"]:
            self.data["pro_chat_ids"].append(chat_id)
            self.save()

    def remove_pro_chat(self, chat_id: int) -> None:
        if chat_id in self.data["pro_chat_ids"]:
            self.data["pro_chat_ids"].remove(chat_id)
            self.save()

    def get_pro_chats(self) -> List[int]:
        return list(self.data.get("pro_chat_ids", []))

    def is_pro_match_processed(self, match_id: int) -> bool:
        return int(match_id) in self.data.get("processed_pro_matches", [])

    def mark_pro_match_processed(self, match_id: int) -> None:
        mid = int(match_id)
        processed: List[int] = self.data.setdefault("processed_pro_matches", [])
        if mid not in processed:
            processed.append(mid)
            if len(processed) > MAX_PROCESSED_HISTORY:
                self.data["processed_pro_matches"] = processed[-MAX_PROCESSED_HISTORY:]
            self.save()

    def get_filters(self) -> Dict[str, List[str]]:
        return self.data["filters"]

    def add_tournament_filter(self, name: str) -> None:
        clean = name.strip()
        if clean and clean.lower() not in [t.lower() for t in self.data["filters"]["tournaments"]]:
            self.data["filters"]["tournaments"].append(clean)
            self.save()

    def add_team_filter(self, name: str) -> None:
        clean = name.strip()
        if clean and clean.lower() not in [t.lower() for t in self.data["filters"]["teams"]]:
            self.data["filters"]["teams"].append(clean)
            self.save()

    def clear_filters(self) -> None:
        self.data["filters"] = {"tournaments": [], "teams": []}
        self.save()

    def add_personal_chat(self, chat_id: int) -> None:
        if chat_id not in self.data["personal_chat_ids"]:
            self.data["personal_chat_ids"].append(chat_id)
            self.save()

    def remove_personal_chat(self, chat_id: int) -> None:
        if chat_id in self.data["personal_chat_ids"]:
            self.data["personal_chat_ids"].remove(chat_id)
            self.save()

    def get_personal_chats(self) -> List[int]:
        return list(self.data.get("personal_chat_ids", []))

    def get_personal_last_match_id(self) -> Optional[int]:
        return self.data.get("personal_last_match_id")

    def set_personal_last_match_id(self, match_id: int) -> None:
        self.data["personal_last_match_id"] = int(match_id)
        self.save()

    def get_chat_lang(self, chat_id: int) -> str:
        return self.data.get("chat_languages", {}).get(str(chat_id), "en")

    def set_chat_lang(self, chat_id: int, lang: str) -> None:
        self.data.setdefault("chat_languages", {})[str(chat_id)] = lang if lang in ("en", "fa") else "en"
        self.save()
