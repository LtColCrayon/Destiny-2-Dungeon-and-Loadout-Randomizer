import json
import os
import requests
import sys
from bungie_auth import get_api_key

HOST = "https://www.bungie.net"
MANIFEST_URL = HOST + "/Platform/Destiny2/Manifest/"

BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
CACHE_DIR = os.path.join(BASE_DIR, "manifest_cache")
VERSION_FILE = os.path.join(CACHE_DIR, "version.txt")

TABLES = [
    "DestinyCollectibleDefinition",
    "DestinyInventoryItemDefinition",
    "DestinyPresentationNodeDefinition",
]

BUCKET_MAP = {
    1498876634: "Kinetic",
    2465295065: "Energy",
    953998645: "Power",
    3448274439: "Helmet",
    3551918588: "Gauntlets",
    14239492: "Chest",
    20886954: "Legs",
    1585787867: "Class Item",
}

TIER_MAP = {6: "Exotic", 5: "Legendary", 4: "Rare", 3: "Uncommon", 2: "Common"}
AMMO_MAP = {1: "Primary", 2: "Special", 3: "Heavy"}
CLASS_MAP = {0: "Titan", 1: "Hunter", 2: "Warlock", 3: "Any"}


def ensure_manifest_updated() -> dict[str, dict]:
    """Checks Bungie's current Manifest version, downloads updated JSON tables if needed, and loads them."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    headers = {"X-API-Key": get_api_key()}

    resp = requests.get(MANIFEST_URL, headers=headers)
    resp.raise_for_status()
    manifest_meta = resp.json()["Response"]

    latest_version = manifest_meta["version"]
    en_paths = manifest_meta["jsonWorldComponentContentPaths"]["en"]

    current_version = ""
    if os.path.exists(VERSION_FILE):
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            current_version = f.read().strip()

    needs_update = current_version != latest_version
    if needs_update:
        print(f"Updating Destiny 2 Manifest to version: {latest_version}...")

    loaded_tables = {}
    for table_name in TABLES:
        cache_path = os.path.join(CACHE_DIR, f"{table_name}.json")
        if needs_update or not os.path.exists(cache_path):
            print(f" -> Downloading {table_name}...")
            table_url = HOST + en_paths[table_name]
            t_resp = requests.get(table_url)
            t_resp.raise_for_status()
            with open(cache_path, "w", encoding="utf-8") as f:
                f.write(t_resp.text)

        with open(cache_path, "r", encoding="utf-8") as f:
            loaded_tables[table_name] = json.load(f)

    if needs_update:
        with open(VERSION_FILE, "w", encoding="utf-8") as f:
            f.write(latest_version)
        print("Manifest cache updated successfully!\n")

    return loaded_tables


def get_collections_path(collectible_def: dict, node_defs: dict) -> str:
    """Walks up parentNodeHashes to build the in-game Collections menu path (e.g., Weapons > Kinetic > Hand Cannons)."""
    breadcrumbs = []
    parent_hashes = collectible_def.get("parentNodeHashes", [])

    curr_hash = str(parent_hashes[0]) if parent_hashes else None
    visited = set()

    while curr_hash and curr_hash in node_defs and curr_hash not in visited:
        visited.add(curr_hash)
        node = node_defs[curr_hash]
        name = node.get("displayProperties", {}).get("name", "").strip()
        if name and name.lower() != "collections":
            breadcrumbs.append(name)

        next_parents = node.get("parentNodeHashes", [])
        curr_hash = str(next_parents[0]) if next_parents else None

    breadcrumbs.reverse()
    return " > ".join(breadcrumbs) if breadcrumbs else "Collections"


def build_pullable_gear_pool(pullable_hashes: list[int], tables: dict[str, dict]) -> dict[str, list[dict]]:
    """Resolves pullable collectible hashes into structured gear items grouped by equipment slot."""
    col_defs = tables["DestinyCollectibleDefinition"]
    item_defs = tables["DestinyInventoryItemDefinition"]
    node_defs = tables["DestinyPresentationNodeDefinition"]

    gear_pool = {slot: [] for slot in BUCKET_MAP.values()}

    for c_hash in pullable_hashes:
        c_def = col_defs.get(str(c_hash))
        if not c_def:
            continue

        item_hash = str(c_def.get("itemHash", ""))
        item_def = item_defs.get(item_hash)
        if not item_def:
            continue

        inventory = item_def.get("inventory", {})
        bucket_hash = inventory.get("bucketTypeHash")
        slot_name = BUCKET_MAP.get(bucket_hash)

        if not slot_name:
            continue

        display = item_def.get("displayProperties", {})
        equip_block = item_def.get("equippingBlock", {})

        gear_item = {
            "collectibleHash": c_hash,
            "itemHash": int(item_hash),
            "name": display.get("name", "Unknown Item"),
            "icon": HOST + display["icon"] if display.get("icon") else "",
            "slot": slot_name,
            "rarity": TIER_MAP.get(inventory.get("tierType"), "Unknown"),
            "classType": CLASS_MAP.get(item_def.get("classType"), "Any"),
            "itemTypeDisplay": item_def.get("itemTypeDisplayName", ""),
            "ammoType": AMMO_MAP.get(equip_block.get("ammoType"), None),
            "collectionsPath": get_collections_path(c_def, node_defs),
        }
        gear_pool[slot_name].append(gear_item)

    return gear_pool


if __name__ == "__main__":
    from bungie_auth import get_valid_access_token
    from bungie_api import get_primary_destiny_account, fetch_profile_data, get_pullable_collectibles

    tables = ensure_manifest_updated()
    token = get_valid_access_token()
    m_type, m_id = get_primary_destiny_account(token)
    profile = fetch_profile_data(token, m_type, m_id)

    first_char_id = next(iter(profile["characters"]["data"]))
    pullable = get_pullable_collectibles(profile, first_char_id)
    pool = build_pullable_gear_pool(pullable, tables)

    print("Pullable Gear Breakdown for First Character:")
    for slot, items in pool.items():
        print(f" - {slot}: {len(items)} items")
        if items:
            sample = items[0]
            print(f"     Example: {sample['name']} ({sample['rarity']}) -> [{sample['collectionsPath']}]")
