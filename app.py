import streamlit as st
from bungie_auth import get_valid_access_token
from bungie_api import get_primary_destiny_account, fetch_profile_data, get_pullable_collectibles
from manifest import CLASS_MAP, ensure_manifest_updated, build_pullable_gear_pool
from randomizer import (
    DUNGEONS,
    RandomizerConfig,
    get_owned_item_hashes,
    filter_pool_for_character,
    roll_encounter,
    roll_random_dungeon,
)

st.set_page_config(page_title="Destiny 2 Dungeon & Build Randomizer", page_icon="💠", layout="wide")

@st.cache_resource(show_spinner="Checking & loading Destiny 2 Manifest...")
def load_manifest_cached():
    return ensure_manifest_updated()

@st.cache_data(ttl=600, show_spinner="Syncing Bungie.net Profile & Collections...")
def load_character_pools(min_rarity: str):
    tables = load_manifest_cached()
    token = get_valid_access_token()
    m_type, m_id = get_primary_destiny_account(token)
    profile = fetch_profile_data(token, m_type, m_id)

    pools_by_class = {}
    for char_id, char_info in profile["characters"]["data"].items():
        class_name = CLASS_MAP.get(char_info["classType"])
        if not class_name:
            continue
        pullable_hashes = get_pullable_collectibles(profile, char_id)
        raw_pool = build_pullable_gear_pool(pullable_hashes, tables)
        owned_hashes = get_owned_item_hashes(profile, char_id)
        pools_by_class[class_name] = filter_pool_for_character(
            raw_pool, class_name, owned_hashes, min_rarity=min_rarity
        )
    return pools_by_class

def render_item_card(slot: str, item: dict | None):
    with st.container(border=True):
        top_left, top_right = st.columns([2, 2])
        top_left.caption(f"**{slot}**")
        if item:
            top_right.toggle("🔒 Lock", key=f"lock_{slot}", label_visibility="visible")

        if not item:
            st.warning("No pullable items available.")
            return

        col_icon, col_info = st.columns([1, 4])
        with col_icon:
            if item.get("icon"):
                st.image(item["icon"], width=56)
        with col_info:
            rarity_badge = "🟡" if item["rarity"] == "Exotic" else "🟣" if item["rarity"] == "Legendary" else "🔵"
            st.markdown(f"{rarity_badge} **{item['name']}**")
            meta = f"{item['rarity']} {item['itemTypeDisplay']}"
            if item.get("ammoType"):
                meta += f" • {item['ammoType']} Ammo"
            st.caption(meta)

        if item.get("inVaultOrInventory"):
            st.success("✅ Already in Vault / Inventory", icon="📦")
        else:
            st.info(f"📥 **Pull from Collections:** `{item['collectionsPath']}`")

if "dungeon_name" not in st.session_state:
    st.session_state.dungeon_name = None
    st.session_state.encounters = []
    st.session_state.encounter_idx = 0
    st.session_state.current_roll = None

if "locked_slots" not in st.session_state:
    st.session_state.locked_slots = {}

def get_locked_items() -> dict:
    locked = {}
    roll = st.session_state.get("current_roll")
    if not roll:
        return locked
    for group_key in ("weapons", "armor"):
        group = roll.get(group_key) or {}
        for slot, item in group.items():
            if st.session_state.get(f"lock_{slot}", False) and item:
                locked[slot] = item
    return locked

def get_locked_subclass() -> dict | None:
    roll = st.session_state.get("current_roll")
    if roll and st.session_state.get("lock_subclass", False):
        return roll.get("subclass")
    return None

def clear_all_locks():
    for slot in ["Kinetic", "Energy", "Power", "Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]:
        st.session_state[f"lock_{slot}"] = False
    st.session_state["lock_subclass"] = False
with st.sidebar:
    st.header("⚙️ Randomizer Settings")

    mode_choice = st.radio(
        "Randomizer Mode",
        options=["Dungeon + Build", "Dungeon Only"],
        index=0,
    )
    dungeon_only = mode_choice == "Dungeon Only"

    class_mode_choice = st.radio(
        "Character Class",
        options=["Set Class", "Random Class"],
        index=0,
        disabled=dungeon_only,
    )
    class_mode = "random" if class_mode_choice == "Random Class" else "set"
    selected_class = st.selectbox(
        "Select Class",
        options=["Titan", "Hunter", "Warlock"],
        disabled=dungeon_only or (class_mode == "random"),
    )

    st.divider()

    scope_label = st.selectbox(
        "What to Randomize",
        options=["Everything (Subclass + Weapons + Armor)", "Weapons Only", "Subclass Only", "Custom"],
        disabled=dungeon_only,
    )
    scope_map = {
        "Everything (Subclass + Weapons + Armor)": "everything",
        "Weapons Only": "weapons_only",
        "Subclass Only": "subclass_only",
        "Custom": "custom",
    }
    randomize_scope = scope_map[scope_label]

    roll_sub = st.checkbox("Randomize Subclass", value=True, disabled=dungeon_only or randomize_scope != "custom")
    roll_wep = st.checkbox("Randomize Weapons", value=True, disabled=dungeon_only or randomize_scope != "custom")
    roll_arm = st.checkbox("Randomize Armor", value=True, disabled=dungeon_only or randomize_scope != "custom")

    st.divider()

    allow_double_ammo = st.toggle(
        "Allow Double Primary / Double Special",
        value=False,
        disabled=dungeon_only,
        help="When off, forces 1 Primary and 1 Special weapon across Kinetic & Energy slots.",
    )
    min_rarity = st.selectbox(
        "Minimum Gear Rarity",
        options=["Legendary", "Rare", "Uncommon", "Common"],
        index=0,
        disabled=dungeon_only,
    )
    exotic_chance = st.slider(
        "Exotic Roll Chance (%)",
        min_value=0,
        max_value=100,
        value=80,
        step=5,
        disabled=dungeon_only,
    ) / 100.0

    st.divider()
    if st.button("Refresh Bungie Inventory Cache", use_container_width=True):
        load_character_pools.clear()
        st.rerun()

config = RandomizerConfig(
    class_mode=class_mode,
    selected_class=selected_class,
    dungeon_only=dungeon_only,
    randomize_scope=randomize_scope,
    roll_subclass=roll_sub,
    roll_weapons=roll_wep,
    roll_armor=roll_arm,
    min_rarity=min_rarity,
    weapon_exotic_chance=exotic_chance,
    armor_exotic_chance=exotic_chance,
    allow_double_ammo=allow_double_ammo,
)

try:
    character_pools = load_character_pools(min_rarity)
except Exception as e:
    st.error(f"Failed to load Bungie profile or Manifest: {e}")
    st.stop()
st.title("💠 Destiny 2 Dungeon & Build Randomizer")

col_btn1, col_btn2, col_spacer = st.columns([2, 2, 3])
with col_btn1:
    if st.button("Roll New Random Dungeon", type="primary", use_container_width=True):
        clear_all_locks()
        d_name, encs = roll_random_dungeon(exclude=st.session_state.dungeon_name)
        st.session_state.dungeon_name = d_name
        st.session_state.encounters = encs
        st.session_state.encounter_idx = 0
        st.session_state.current_roll = roll_encounter(config, character_pools) if not dungeon_only else None

with col_btn2:
    manual_dungeon = st.selectbox(
        "Or Choose Dungeon",
        options=["-- Select --"] + list(DUNGEONS.keys()),
        label_visibility="collapsed",
    )
    if manual_dungeon != "-- Select --" and manual_dungeon != st.session_state.dungeon_name:
        clear_all_locks()
        st.session_state.dungeon_name = manual_dungeon
        st.session_state.encounters = DUNGEONS[manual_dungeon]
        st.session_state.encounter_idx = 0
        st.session_state.current_roll = roll_encounter(config, character_pools) if not dungeon_only else None

# Active Run Display
if not st.session_state.dungeon_name:
    st.info("Configure your rules in the sidebar and click **Roll New Random Dungeon** to begin.")
    st.stop()

st.divider()

d_name = st.session_state.dungeon_name
encs = st.session_state.encounters
idx = st.session_state.encounter_idx

st.subheader(f"Dungeon: {d_name}")
st.progress((idx + 1) / len(encs), text=f"Encounter {idx + 1} of {len(encs)}: **{encs[idx]}**")

# Encounter Navigation & Reroll Controls
nav1, nav2, nav3 = st.columns([1, 2, 1])
prev_cls = st.session_state.current_roll["class"] if st.session_state.current_roll else None

with nav1:
    if st.button("Previous Encounter", disabled=(idx == 0), use_container_width=True):
        st.session_state.encounter_idx -= 1
        if not dungeon_only:
            st.session_state.current_roll = roll_encounter(
                config,
                character_pools,
                locked_items=get_locked_items(),
                locked_subclass=get_locked_subclass(),
                previous_class=prev_cls,
            )
        st.rerun()

with nav2:
    if not dungeon_only:
        if st.button("Reroll Current Encounter Build", use_container_width=True):
            st.session_state.current_roll = roll_encounter(
                config,
                character_pools,
                locked_items=get_locked_items(),
                locked_subclass=get_locked_subclass(),
                previous_class=prev_cls,
            )
            st.rerun()

with nav3:
    is_final = idx >= len(encs) - 1
    next_label = "Dungeon Complete!" if is_final else "Next Encounter"
    if st.button(next_label, disabled=is_final, type="primary", use_container_width=True):
        st.session_state.encounter_idx += 1
        if not dungeon_only:
            st.session_state.current_roll = roll_encounter(
                config,
                character_pools,
                locked_items=get_locked_items(),
                locked_subclass=get_locked_subclass(),
                previous_class=prev_cls,
            )
        st.rerun()

roll = st.session_state.current_roll
if not dungeon_only and roll:
    st.markdown(f"### Active Class: **{roll['class']}**")

    if roll["subclass"]:
        sub = roll["subclass"]
        with st.container(border=True):
            sub_left, sub_right = st.columns([4, 1])
            sub_left.markdown(f"#### ⚡ Subclass: **{sub['element']}**")
            sub_right.toggle("🔒 Lock Subclass", key="lock_subclass")

            s1, s2, s3 = st.columns(3)
            s1.markdown(f"**Super:** {sub['Super']}\n\n**Class Ability:** {sub['Class Ability']}")
            s2.markdown(f"**Jump:** {sub['Jump']}\n\n**Grenade:** {sub['Grenade']}")
            s3.markdown(f"**Melee:** {sub['Melee']}\n\n**Aspects:** {', '.join(sub['Aspects'])}")
            st.markdown(f"**Fragments ({sub['FragmentSlots']} Slots):** {', '.join(sub['Fragments'])}")

    if roll["weapons"]:
        st.markdown("Weapons")
        w_cols = st.columns(3)
        for col, slot in zip(w_cols, ["Kinetic", "Energy", "Power"]):
            with col:
                render_item_card(slot, roll["weapons"].get(slot))

    if roll["armor"]:
        st.markdown("Armor")
        a_cols = st.columns(5)
        for col, slot in zip(a_cols, ["Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]):
            with col:
                render_item_card(slot, roll["armor"].get(slot))
