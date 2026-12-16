import random
import string
import threading
import time
import streamlit as st
from randomizer import RandomizerConfig, roll_encounter, roll_random_dungeon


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
            code = custom_code.strip().upper() if custom_code.strip() else self._generate_code()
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
                    host_id: {
                        "name": host_name,
                        "pools_by_rarity": pools_by_rarity,
                        "current_roll": None,
                        "locked_slots": {},
                        "lock_subclass": False,
                    }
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
            if member_id not in lobby["members"] and len(lobby["members"]) >= 3:
                return False, "Fireteam is full (3/3 Guardians)."

            if member_id in lobby["members"]:
                lobby["members"][member_id]["pools_by_rarity"] = pools_by_rarity
            else:
                lobby["members"][member_id] = {
                    "name": member_name,
                    "pools_by_rarity": pools_by_rarity,
                    "current_roll": None,
                    "locked_slots": {},
                    "lock_subclass": False,
                }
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

    def sync_member_locks(
        self,
        code: str,
        member_id: str,
        locked_slots: dict[str, bool],
        lock_subclass: bool,
    ):
        with self.lock:
            lobby = self.lobbies.get(code)
            if lobby and member_id in lobby["members"]:
                lobby["members"][member_id]["locked_slots"] = dict(locked_slots)
                lobby["members"][member_id]["lock_subclass"] = lock_subclass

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

    def _roll_all_members(self, lobby: dict, config: RandomizerConfig, keep_locks: bool):
        for member in lobby["members"].values():
            if config.dungeon_only:
                member["current_roll"] = None
                continue

            if not keep_locks:
                member["locked_slots"] = {}
                member["lock_subclass"] = False

            pools = member["pools_by_rarity"].get(config.min_rarity) or next(
                iter(member["pools_by_rarity"].values())
            )
            prev_cls = member["current_roll"]["class"] if (keep_locks and member["current_roll"]) else None
            member["current_roll"] = roll_encounter(
                config,
                pools,
                locked_items=self._get_member_locked_items(member) if keep_locks else {},
                locked_subclass=self._get_member_locked_subclass(member) if keep_locks else None,
                previous_class=prev_cls,
            )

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

            d_name = lobby["dungeon_name"]
            encs = lobby["encounters"]
            idx = lobby["encounter_idx"]
            enc_name = encs[idx]

            done = lobby["progress"]["completed_encounters"].setdefault(d_name, [])
            if enc_name not in done:
                done.append(enc_name)

            if all(e in done for e in encs):
                lobby["progress"]["completed_dungeons"][d_name] = (
                    lobby["progress"]["completed_dungeons"].get(d_name, 0) + 1
                )
                lobby["progress"]["completed_encounters"][d_name] = []

            if idx < len(encs) - 1:
                lobby["encounter_idx"] += 1
                lobby["dungeon_only"] = config.dungeon_only
                self._roll_all_members(lobby, config, keep_locks=True)

            lobby["updated_at"] = time.time()

    def reset_lobby_run_marks(self, code: str):
        with self.lock:
            lobby = self.lobbies.get(code)
            if not lobby or not lobby["dungeon_name"]:
                return
            lobby["progress"]["completed_encounters"][lobby["dungeon_name"]] = []
            lobby["encounter_idx"] = 0
            lobby["updated_at"] = time.time()


@st.cache_resource
def get_fireteam_hub() -> FireteamHub:
    return FireteamHub()
