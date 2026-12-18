from dataclasses import replace
import random
import string
import threading
import time
import streamlit as st
import re
from progress_tracker import mark_encounter_complete, reset_dungeon_encounters
from randomizer import (
    RandomizerConfig,
    extract_roll_item_hashes,
    roll_encounter,
    roll_random_dungeon,
)

class FireteamHub:
    def __init__(self):
        self.lock = threading.Lock()
        self.lobbies: dict[str, dict] = {}

    def _generate_code(self, length: int = 5) -> str:
        chars = string.ascii_uppercase + string.digits
        while True:
            code = "".join(random.choices(chars, k=length))
            if code not in self.lobbies:
                return code

    def _cleanup_expired(self, max_idle_seconds: int = 4 * 3600):
        cutoff = time.time() - max_idle_seconds
        self.lobbies = {
            k: v for k, v in self.lobbies.items() if v["updated_at"] > cutoff
        }

    def _default_member_entry(self, name: str, pools_by_rarity: dict) -> dict:
        return {
            "name": name,
            "pools_by_rarity": pools_by_rarity,
            "current_roll": None,
            "locked_slots": {},
            "lock_subclass": False,
            "used_item_hashes": set(),
            "class_pref": "Random",
            "subclass_pref": "Random",
        }

    def create_lobby(
        self,
        host_id: str,
        host_name: str,
        pools_by_rarity: dict,
        progress_data: dict,
        custom_code: str = "",
        password: str = "",
    ) -> tuple[bool, str]:
        with self.lock:
            self._cleanup_expired()
            if len(self.lobbies) >= 100:
                return False, "Serverlobby limit reached. Try again later."
            cleaned_code = re.sub(r"[^A-Z0-9_-]", "", custom_code.strip().upper())
            code = cleaned_code if cleaned_code else self._generate_code()
            if code in self.lobbies:
                return False, f"Room '{code}' is already active."
            
            self.lobbies[code] = {
                "host_id": host_id,
                "password": password.strip(),
                "updated_at": time.time(),
                "dungeon_name": None,
                "encounters": [],
                "encounter_idx": 0,
                "all_cleared_notice": False,
                "dungeon_only": False,
                "progress": {
                    "completed_encounters": {
                        k: list(v) for k, v in progress_data.get("completed_encounters", {}).items()
                    },
                    "completed_dungeons": dict(progress_data.get("completed_dungeons", {})),
                },
                "members": {
                    host_id: self._default_member_entry(host_name, pools_by_rarity)
                },
            }
            return True, code

    def join_lobby(
        self,
        code: str,
        member_id: str,
        member_name: str,
        pools_by_rarity: dict,
        password: str = "",
    ) -> tuple[bool, str]:
        code = code.strip().upper()
        with self.lock:
            self._cleanup_expired()
            lobby = self.lobbies.get(code)
            if not lobby:
                return False, "Room not found or expired."
            if lobby["password"] and lobby["password"] != password.strip():
                return False, "Room not found or expired."
            if member_id not in lobby["members"] and len(lobby["members"]) >= 3:
                return False, "Fireteam is full (3/3 Guardians)."

            if member_id in lobby["members"]:
                lobby["members"][member_id]["pools_by_rarity"] = pools_by_rarity
            else:
                lobby["members"][member_id] = self._default_member_entry(member_name, pools_by_rarity)
            lobby["updated_at"] = time.time()
            return True, "Joined fireteam."

    def leave_lobby(self, code: str, member_id: str):
        code = code.strip().upper()
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby:
                return
            lobby["members"].pop(member_id, None)
            if not lobby["members"]:
                self.lobbies.pop(code, None)
                return
            if lobby["host_id"] == member_id:
                lobby["host_id"] = next(iter(lobby["members"]))
            lobby["updated_at"] = time.time()

    def kick_member(self, code: str, host_id: str, target_member_id: str) -> bool:
        code = code.strip().upper()
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby or lobby["host_id"] != host_id:
                return False
            if target_member_id == host_id or target_member_id not in lobby["members"]:
                return False

            lobby["members"].pop(target_member_id, None)
            lobby["updated_at"] = time.time()
            return True

    def get_lobby(self, code: str) -> dict | None:
        with self.lock:
            self._cleanup_expired()
            return self.lobbies.get(code.strip().upper())

    def sync_member_preferences(
        self,
        code: str,
        member_id: str,
        locked_slots: dict[str, bool],
        lock_subclass: bool,
        class_pref: str,
        subclass_pref: str,
    ):
        with self.lock:
            lobby = self.lobbies.get(code)
            if lobby and member_id in lobby["members"]:
                m = lobby["members"][member_id]
                m["locked_slots"] = dict(locked_slots)
                m["lock_subclass"] = lock_subclass
                m["class_pref"] = class_pref
                m["subclass_pref"] = subclass_pref

    def reset_member_used_items(self, code: str, member_id: str):
        with self.lock:
            lobby = self.lobbies.get(code)
            if lobby and member_id in lobby["members"]:
                lobby["members"][member_id]["used_item_hashes"] = set()
                lobby["updated_at"] = time.time()

    def _get_member_locked_items(self, member: dict) -> dict:
        roll = member.get("current_roll")
        if not roll:
            return {}
        locked = {}
        for group_key in ("weapons", "armor"):
            group = roll.get(group_key) or {}
            for slot, item in group.items():
                if member["locked_slots"].get(slot, False) and item:
                    locked[slot] = item
        return locked

    def _get_member_locked_subclass(self, member: dict) -> dict | None:
        roll = member.get("current_roll")
        if roll and member.get("lock_subclass", False):
            return roll.get("subclass")
        return None

    def _roll_all_members(self, lobby: dict, base_config: RandomizerConfig, keep_locks: bool):
        for member in lobby["members"].values():
            if base_config.dungeon_only:
                member["current_roll"] = None
                continue

            if not keep_locks:
                member["locked_slots"] = {}
                member["lock_subclass"] = False

            c_pref = member.get("class_pref", "Random")
            s_pref = member.get("subclass_pref", "Random")

            member_cfg = replace(
                base_config,
                class_mode="random" if c_pref == "Random" else "set",
                selected_class=c_pref if c_pref != "Random" else base_config.selected_class,
                subclass_mode="random" if s_pref == "Random" else "set",
                selected_subclass=s_pref if s_pref != "Random" else base_config.selected_subclass,
            )

            pools = member["pools_by_rarity"].get(member_cfg.min_rarity) or next(
                iter(member["pools_by_rarity"].values())
            )
            prev_cls = member["current_roll"]["class"] if (keep_locks and member["current_roll"]) else None
            new_roll = roll_encounter(
                member_cfg,
                pools,
                locked_items=self._get_member_locked_items(member) if keep_locks else {},
                locked_subclass=self._get_member_locked_subclass(member) if keep_locks else None,
                previous_class=prev_cls,
                used_item_hashes=member.setdefault("used_item_hashes", set()),
            )
            member["current_roll"] = new_roll
            member["used_item_hashes"].update(extract_roll_item_hashes(new_roll))

    def roll_new_dungeon(
        self,
        code: str,
        config: RandomizerConfig,
        manual_dungeon: str | None = None,
        manual_encounters: list[str] | None = None,
    ):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby:
                return

            if manual_dungeon and manual_encounters:
                d_name, encs, all_cleared = manual_dungeon, manual_encounters, False
            else:
                cleared_names = {
                    d for d, count in lobby["progress"]["completed_dungeons"].items() if count > 0
                }
                d_name, encs, all_cleared = roll_random_dungeon(
                    exclude=lobby["dungeon_name"],
                    completed_dungeons=cleared_names,
                )

            lobby["dungeon_name"] = d_name
            lobby["encounters"] = encs
            lobby["encounter_idx"] = 0
            lobby["all_cleared_notice"] = all_cleared
            lobby["dungeon_only"] = config.dungeon_only
            self._roll_all_members(lobby, config, keep_locks=False)
            lobby["updated_at"] = time.time()

    def reroll_builds(self, code: str, config: RandomizerConfig):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby:
                return
            lobby["dungeon_only"] = config.dungeon_only
            self._roll_all_members(lobby, config, keep_locks=True)
            lobby["updated_at"] = time.time()

    def step_encounter(self, code: str, delta: int, config: RandomizerConfig):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby or not lobby["encounters"]:
                return
            new_idx = max(0, min(len(lobby["encounters"]) - 1, lobby["encounter_idx"] + delta))
            lobby["encounter_idx"] = new_idx
            lobby["dungeon_only"] = config.dungeon_only
            self._roll_all_members(lobby, config, keep_locks=True)
            lobby["updated_at"] = time.time()

    def complete_encounter(self, code: str, config: RandomizerConfig):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby or not lobby["dungeon_name"]:
                return

            d_name = lobby["dungeon"]["name"]
            encs = lobby["dungeon"]["encounters"]
            idx = lobby["encounter_idx"]
            enc_name = encs[idx]

            prog = lobby["progress"]
            completed_enc = prog.setdefault("completed_encounters", {}).setdefault(d_name, [])
            if enc_name not in completed_enc:
                completed_enc.append(enc_name)

            if all(e in completed_enc for e in encs):
                if d_name not in prog.setdefault("completed_dungeons", []):
                    prog["completed_dungeons"].append(d_name)

            host_member = lobby["members"].get(lobby["host_id"], {})
            host_class = (host_member.get("current_roll") or {}).get("class", "N/A")
            updated_host_prog = mark_encounter_complete(
                d_name, enc_name, encs, class_used=host_class
            )
            lobby["progress"] = updated_host_prog

            if idx + 1 < len(encs):
                lobby["encounter_index"] = idx + 1
                if not lobby["dungeon_only"]:
                    self._roll_all_members_locked(lobby, config)
            else:
                lobby["run_complete"] = True
            self._touch(lobby)

    def reset_lobby_run_marks(self, code: str):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby or not lobby["dungeon"]:
                return
            d_name = lobby["dungeon"]["name"]
            lobby["progress"] = reset_dungeon_encounters(d_name)
            lobby["encounter_idx"] = 0
            lobby["run_complete"] = False
            self._touch(lobby)

@st.cache_resource
def get_fireteam_hub() -> FireteamHub:
    return FireteamHub()
