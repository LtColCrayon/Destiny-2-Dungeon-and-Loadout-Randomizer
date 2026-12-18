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


def load_progress() -> dict:
    default_data = {
        "completed_encounters": {},
        "completed_dungeons": {},
        "run_history": [],
    }
    if not os.path.exists(SAVE_FILE):
        return default_data

    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for key, val in default_data.items():
            data.setdefault(key, val)
        return data
    except (json.JSONDecodeError, OSError):
        return default_data


def save_progress(data: dict) -> None:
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
    return load_progress()
