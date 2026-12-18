import requests
from bungie_auth import get_api_key, get_valid_access_token

BASE_URL = "https://www.bungie.net/Platform"
CLASS_MAP = {0: "Titan", 1: "Hunter", 2: "Warlock"}

# Bitmask: NotAcquired (1) | Invisible (4) | PurchaseDisabled (64)
UNPULLABLE_MASK = 1 | 4 | 64


def get_headers(access_token: str) -> dict:
    return {
        "X-API-Key": get_api_key(),
        "Authorization": f"Bearer {access_token}",
    }


def get_primary_destiny_account(access_token: str) -> tuple[int, str]:
    url = f"{BASE_URL}/User/GetMembershipsForCurrentUser/"
    resp = requests.get(url, headers=get_headers(access_token))
    resp.raise_for_status()
    data = resp.json()["Response"]

    primary_id = data.get("primaryMembershipId")
    for membership in data["destinyMemberships"]:
        if primary_id and membership["membershipId"] == primary_id:
            return membership["membershipType"], membership["membershipId"]

    first = data["destinyMemberships"][0]
    return first["membershipType"], first["membershipId"]


def fetch_profile_data(access_token: str, membership_type: int, membership_id: str) -> dict:
    # 100: Profile, 102: Vault, 200: Characters, 201: Character Inventory, 205: Equipped, 800: Collectibles
    components = "100,102,200,201,205,800"
    url = f"{BASE_URL}/Destiny2/{membership_type}/Profile/{membership_id}/?components={components}"
    resp = requests.get(url, headers=get_headers(access_token))
    resp.raise_for_status()
    return resp.json()["Response"]


def get_pullable_collectibles(profile: dict, character_id: str) -> list[int]:
    prof_col = profile["profileCollectibles"]["data"]["collectibles"]
    char_col = profile["characterCollectibles"]["data"][character_id]["collectibles"]
    merged = {**prof_col, **char_col}

    return [
        int(c_hash)
        for c_hash, info in merged.items()
        if (info["state"] & UNPULLABLE_MASK) == 0
    ]


if __name__ == "__main__":
    token = get_valid_access_token()
    m_type, m_id = get_primary_destiny_account(token)
    profile = fetch_profile_data(token, m_type, m_id)

    characters = profile["characters"]["data"]
    print(f"Connected! Found {len(characters)} characters:\n")
    for char_id, char_info in characters.items():
        class_name = CLASS_MAP.get(char_info["classType"], "Unknown")
        pullable = get_pullable_collectibles(profile, char_id)
        print(f" - {class_name} (ID: {char_id}, Light: {char_info['light']}) -> {len(pullable)} pullable collectibles")
