import datetime
import json
import os
import sys

BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
SAVE_FILE = os.path.join(BASE_DIR, "progress_save.json")

# Configurable save retention period (default: 90 days / ~3 months)
MAX_SAVE_AGE_DAYS = 90


def _default_progress_data() -> dict:
    return {
        "last_updated": datetime.datetime.now().isoformat(),
        "completed_encounters": {},
        "completed_dungeons": {},
        "run_history": [],
    }


def _is_save_expired(data: dict) -> bool:
    last_updated_str = data.get("last_updated")
    if not last_updated_str:
        return False
    try:
        last_updated = datetime.datetime.fromisoformat(last_updated_str)
        age = datetime.datetime.now() - last_updated
        return age.days >= MAX_SAVE_AGE_DAYS
    except ValueError:
        return False


def load_progress() -> dict:
    if not os.path.exists(SAVE_FILE):
        return _default_progress_data()

    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        if _is_save_expired(data):
            return reset_all_progress()

        default_data = _default_progress_data()
        for key, val in default_data.items():
            data.setdefault(key, val)
        return data
    except (json.JSONDecodeError, OSError):
        return _default_progress_data()


def save_progress(data: dict) -> None:
    data["last_updated"] = datetime.datetime.now().isoformat()
    with open(SAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def mark_encounter_complete(
    dungeon_name: str,
    encounter_name: str,
    all_encounters: list[str],
    class_used: str = "N/A",
) -> dict:
    data = load_progress()
    done_list = data["completed_encounters"].setdefault(dungeon_name, [])

    if encounter_name not in done_list:
        done_list.append(encounter_name)

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    data["run_history"].insert(0, {
        "timestamp": timestamp,
        "dungeon": dungeon_name,
        "encounter": encounter_name,
        "class": class_used,
    })
    data["run_history"] = data["run_history"][:50]

    if all(enc in done_list for enc in all_encounters):
        data["completed_dungeons"][dungeon_name] = data["completed_dungeons"].get(dungeon_name, 0) + 1

    save_progress(data)
    return data


def reset_dungeon_encounters(dungeon_name: str) -> dict:
    data = load_progress()
    data["completed_encounters"][dungeon_name] = []
    save_progress(data)
    return data


def reset_all_progress() -> dict:
    """Wipes all saved progress."""
    if os.path.exists(SAVE_FILE):
        os.remove(SAVE_FILE)
    return _default_progress_data()
