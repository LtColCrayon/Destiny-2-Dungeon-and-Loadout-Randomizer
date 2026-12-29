from copy import deepcopy
from dataclasses import replace
import streamlit as st
from bungie_auth import (
    get_valid_access_token,
    get_web_auth_url,
    handle_web_oauth_callback,
    is_web_mode,
)
from bungie_api import (
    fetch_profile_data,
    get_primary_destiny_account,
    get_pullable_collectibles,
)
from fireteam_sync import get_fireteam_hub
from manifest import CLASS_MAP, build_pullable_gear_pool, ensure_manifest_updated
from progress_tracker import (
    load_progress,
    mark_encounter_complete,
    reset_all_progress,
    reset_dungeon_encounters,
    save_progress,
)
from randomizer import (
    DUNGEONS,
    SUBCLASS_ELEMENTS,
    RandomizerConfig,
    extract_roll_item_hashes,
    filter_pool_for_character,
    get_owned_item_hashes,
    roll_encounter,
    roll_random_dungeon,
)

st.set_page_config(
    page_title="Destiny 2 Dungeon & Build Randomizer",
    page_icon="💠",
    layout="wide",
)

if is_web_mode():
    web_tokens = handle_web_oauth_callback()
    if not web_tokens:
        st.markdown(
            "<h1 style='text-align: center;'>💠 Destiny 2 Dungeon & Build Randomizer</h1>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<p style='text-align: center;'>Sign in with your Bungie.net account to sync your Vault, Collections, and Fireteam.</p>",
            unsafe_allow_html=True,
        )
        _, c_mid, _ = st.columns([2, 1, 2])
        with c_mid:
            st.link_button(
                "Login with Bungie.net",
                get_web_auth_url(),
                type="primary",
                use_container_width=True,
            )
        st.stop()

@st.cache_resource(show_spinner="Checking & loading Destiny 2 Manifest...")

def load_manifest_cached():
    return ensure_manifest_updated()

@st.cache_data(ttl=600, show_spinner="Syncing Bungie.net Profile & Collections...")

def load_user_profile_and_pools(access_token: str) -> tuple[str, str, dict]:
    tables = load_manifest_cached()
    m_type, m_id = get_primary_destiny_account(access_token)
    profile = fetch_profile_data(access_token, m_type, m_id)

    user_info = profile.get("profile", {}).get("data", {}).get("userInfo", {})
    g_name = user_info.get("bungieGlobalDisplayName")
    g_code = user_info.get("bungieGlobalDisplayNameCode")
    if g_name and g_code:
        display_name = f"{g_name}#{g_code:04d}"
    elif g_name:
        display_name = g_name
    else:
        display_name = f"Guardian_{m_id[-4:]}"

    pools_by_rarity = {r: {} for r in ("Legendary", "Rare", "Uncommon", "Common")}
    for char_id, char_info in profile["characters"]["data"].items():
        class_name = CLASS_MAP.get(char_info["classType"])
        if not class_name:
            continue
        pullable_hashes = get_pullable_collectibles(profile, char_id)
        raw_pool = build_pullable_gear_pool(pullable_hashes, tables)
        owned_hashes = get_owned_item_hashes(profile, char_id)

        for rarity in pools_by_rarity:
            pools_by_rarity[rarity][class_name] = filter_pool_for_character(
                raw_pool, class_name, owned_hashes, min_rarity=rarity
            )

    return m_id, display_name, pools_by_rarity

def get_all_unique_item_names(pools_by_rarity: dict) -> list[str]:
    names = set()
    common_pools = pools_by_rarity.get("Common", {})
    for class_pool in common_pools.values():
        for slot_items in class_pool.values():
            for item in slot_items:
                if item.get("name"):
                    names.add(item["name"])
    return sorted(names)

def render_item_card(slot: str, item: dict | None, key_prefix: str = "", allow_lock: bool = True):
    with st.container(border=True):
        top_left, top_right = st.columns([2, 2])
        top_left.caption(f"**{slot}**")
        if item and allow_lock:
            top_right.toggle("Lock", key=f"{key_prefix}lock_{slot}", label_visibility="visible")

        if not item:
            st.warning("No pullable items available.")
            return

        col_icon, col_info = st.columns([1, 4])
        with col_icon:
            if item.get("icon"):
                st.image(item["icon"], width=56)
        with col_info:
            rarity_badge = (
                "🟡" if item["rarity"] == "Exotic"
                else "🟣" if item["rarity"] == "Legendary"
                else "🔵"
            )
            st.markdown(f"{rarity_badge} **{item['name']}**")
            meta = f"{item['rarity']} {item['itemTypeDisplay']}"
            if item.get("ammoType"):
                meta += f" • {item['ammoType']} Ammo"
            st.caption(meta)

        if item.get("inVaultOrInventory"):
            st.success("✅ Already in Vault / Inventory", icon="📦")
        else:
            st.info(f"**Pull from Collections:** `{item['collectionsPath']}`")

def render_build_loadout(roll: dict, key_prefix: str = "", allow_lock: bool = True, compact: bool = False):
    st.markdown(f"#### Active Class: **{roll['class']}**")

    if roll.get("subclass"):
        sub = roll["subclass"]
        with st.container(border=True):
            sub_left, sub_right = st.columns([4, 1])
            sub_left.markdown(f"##### ⚡ Subclass: **{sub['element']}**")
            if allow_lock:
                sub_right.toggle("Lock Subclass", key=f"{key_prefix}lock_subclass")

            s1, s2, s3 = st.columns(3)
            s1.markdown(f"**Super:** {sub['Super']}\n\n**Class Ability:** {sub['Class Ability']}")
            s2.markdown(f"**Jump:** {sub['Jump']}\n\n**Grenade:** {sub['Grenade']}")
            s3.markdown(f"**Melee:** {sub['Melee']}\n\n**Aspects:** {', '.join(sub['Aspects'])}")
            st.markdown(f"**Fragments ({sub['FragmentSlots']} Slots):** {', '.join(sub['Fragments'])}")

    if roll.get("weapons"):
        st.markdown("**Weapons**")
        w_cols = st.columns(1 if compact else 3)
        for idx, slot in enumerate(["Kinetic", "Energy", "Power"]):
            with w_cols[0 if compact else idx]:
                render_item_card(slot, roll["weapons"].get(slot), key_prefix=key_prefix, allow_lock=allow_lock)

    if roll.get("armor"):
        st.markdown("**Armor**")
        a_cols = st.columns(1 if compact else 5)
        for idx, slot in enumerate(["Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]):
            with a_cols[0 if compact else idx]:
                render_item_card(slot, roll["armor"].get(slot), key_prefix=key_prefix, allow_lock=allow_lock)

def render_dungeon_summary_history(dungeon_name: str, encounter_history: list[dict]):
    st.success(f"🏆 **{dungeon_name} Complete!** Here is a summary of the gear used per encounter:")

    if not encounter_history:
        st.info("No loadout history was recorded for this run (Dungeon Only mode).")
        return

    for entry in encounter_history:
        with st.expander(f"Encounter: **{entry['encounter']}**", expanded=True):
            members_map = entry.get("members", {})
            if not members_map:
                continue
            cols = st.columns(len(members_map))
            for col, (_, m_snap) in zip(cols, members_map.items()):
                with col:
                    with st.container(border=True):
                        st.markdown(f"#### 🛡️ {m_snap['name']}")
                        roll = m_snap.get("roll")
                        if not roll:
                            st.caption("Dungeon Only (No gear rolled)")
                            continue

                        sub_txt = roll["subclass"]["element"] if roll.get("subclass") else "N/A"
                        st.markdown(f"**Class:** {roll['class']}  •  **Subclass:** {sub_txt}")

                        if roll.get("weapons"):
                            w_lines = [
                                f"**{slot}:** {item['name']}"
                                for slot, item in roll["weapons"].items()
                                if item
                            ]
                            if w_lines:
                                st.markdown("**Weapons:** " + " | ".join(w_lines))

                        if roll.get("armor"):
                            a_lines = [
                                f"**{slot}:** {item['name']}"
                                for slot, item in roll["armor"].items()
                                if item
                            ]
                            if a_lines:
                                st.markdown("**Armor:** " + " | ".join(a_lines))

if "dungeon_name" not in st.session_state:
    st.session_state.dungeon_name = None
    st.session_state.encounters = []
    st.session_state.encounter_idx = 0
    st.session_state.current_roll = None

if "locked_slots" not in st.session_state:
    st.session_state.locked_slots = {}

if "used_item_hashes" not in st.session_state:
    st.session_state.used_item_hashes = set()

if "solo_locked_class" not in st.session_state:
    st.session_state.solo_locked_class = None

if "solo_run_complete" not in st.session_state:
    st.session_state.solo_run_complete = False

if "solo_encounter_history" not in st.session_state:
    st.session_state.solo_encounter_history = []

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

def reset_solo_to_fresh():
    clear_all_locks()
    st.session_state.dungeon_name = None
    st.session_state.encounters = []
    st.session_state.encounter_idx = 0
    st.session_state.current_roll = None
    st.session_state.all_cleared_notice = False
    st.session_state.used_item_hashes = set()
    st.session_state.solo_locked_class = None
    st.session_state.solo_run_complete = False
    st.session_state.solo_encounter_history = []

def render_full_settings_suite(pools_by_rarity: dict, active_lobby_code: str | None, hub, member_id: str) -> RandomizerConfig:
    with st.container(border=True):
        st.subheader("Run Settings")

        c1, c2, c3 = st.columns(3)
        with c1:
            mode_choice = st.radio(
                "Randomizer Mode",
                options=["Dungeon + Build", "Dungeon Only"],
                index=0,
                key="cfg_mode_choice",
            )
            dungeon_only = mode_choice == "Dungeon Only"

        with c2:
            class_mode_choice = st.radio(
                "Character Class",
                options=["Set Class", "Random Class"],
                index=0,
                disabled=dungeon_only,
                key="cfg_class_mode",
            )
            class_mode = "random" if class_mode_choice == "Random Class" else "set"
            selected_class = st.selectbox(
                "Select Class",
                options=["Titan", "Hunter", "Warlock"],
                disabled=dungeon_only or (class_mode == "random"),
                key="cfg_selected_class",
            )
            if class_mode == "random":
                st.radio(
                    "Class Lock Scope (After Roll)",
                    options=["Lock for Current Dungeon", "Lock for Entire Run"],
                    index=0,
                    disabled=dungeon_only,
                    key="cfg_class_lock_scope",
                )

        with c3:
            sub_mode_choice = st.radio(
                "Subclass Element",
                options=["Random Subclass", "Set Subclass"],
                index=0,
                disabled=dungeon_only,
                key="cfg_sub_mode",
            )
            subclass_mode = "set" if sub_mode_choice == "Set Subclass" else "random"
            selected_subclass = st.selectbox(
                "Select Subclass",
                options=SUBCLASS_ELEMENTS,
                disabled=dungeon_only or (subclass_mode == "random"),
                key="cfg_selected_subclass",
            )

        st.divider()

        s1, s2, s3 = st.columns(3)
        with s1:
            scope_label = st.selectbox(
                "What to Randomize",
                options=["Everything (Subclass + Weapons + Armor)", "Weapons Only", "Subclass Only", "Custom"],
                disabled=dungeon_only,
                key="cfg_scope",
            )
            scope_map = {
                "Everything (Subclass + Weapons + Armor)": "everything",
                "Weapons Only": "weapons_only",
                "Subclass Only": "subclass_only",
                "Custom": "custom",
            }
            randomize_scope = scope_map[scope_label]

            roll_sub = st.checkbox(
                "Randomize Subclass",
                value=True,
                disabled=dungeon_only or randomize_scope != "custom",
                key="cfg_roll_sub",
            )
            roll_wep = st.checkbox(
                "Randomize Weapons",
                value=True,
                disabled=dungeon_only or randomize_scope != "custom",
                key="cfg_roll_wep",
            )
            roll_arm = st.checkbox(
                "Randomize Armor",
                value=True,
                disabled=dungeon_only or randomize_scope != "custom",
                key="cfg_roll_arm",
            )

        with s2:
            min_rarity = st.selectbox(
                "Minimum Gear Rarity",
                options=["Legendary", "Rare", "Uncommon", "Common"],
                index=0,
                disabled=dungeon_only,
                key="cfg_min_rarity",
            )
            exotic_chance = (
                st.slider(
                    "Exotic Roll Chance (%)",
                    min_value=0,
                    max_value=100,
                    value=80,
                    step=5,
                    disabled=dungeon_only,
                    key="cfg_exotic_chance",
                )
                / 100.0
            )
            allow_double_ammo = st.toggle(
                "Allow Double Primary / Double Special",
                value=False,
                disabled=dungeon_only,
                help="When off, forces 1 Primary and 1 Special weapon across Kinetic & Energy slots.",
                key="cfg_double_ammo",
            )

        with s3:
            source_options = {
                "Both (Vault + Collections)": "both",
                "Vault / Inventory Only": "vault",
                "Collections Only": "collections",
            }
            wep_source_label = st.selectbox(
                "Weapon Source",
                options=list(source_options.keys()),
                disabled=dungeon_only,
                key="cfg_wep_source",
            )
            arm_source_label = st.selectbox(
                "Armor Source",
                options=list(source_options.keys()),
                disabled=dungeon_only,
                key="cfg_arm_source",
            )
            restrict_flair = st.toggle(
                "Restrict Flair Items",
                value=True,
                disabled=dungeon_only,
                help="Excludes items categorized under Flair in Collections.",
                key="cfg_restrict_flair",
            )
            block_used_items = st.toggle(
                "Block Used Items",
                value=False,
                disabled=dungeon_only,
                help="Prevents already-rolled weapons and armor from rolling again until cleared.",
                key="cfg_block_used",
            )

        f1, f2 = st.columns([3, 1])
        with f1:
            st.multiselect(
                "Restrict Specific Items",
                options=get_all_unique_item_names(pools_by_rarity),
                default=[],
                disabled=dungeon_only,
                key="cfg_blocked_items",
            )
        with f2:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            if st.button("Reset Used Items History", use_container_width=True, key="cfg_reset_used"):
                st.session_state.used_item_hashes = set()
                if active_lobby_code:
                    hub.reset_member_used_items(active_lobby_code, member_id)
                st.toast("Used items history cleared!")

    return build_config_from_session_state()

def get_host_class_lock_scope() -> str:
    raw = st.session_state.get("cfg_class_lock_scope", "Lock for Current Dungeon")
    return "run" if raw == "Lock for Entire Run" else "dungeon"

def build_config_from_session_state() -> RandomizerConfig:
    mode_choice = st.session_state.get("cfg_mode_choice", "Dungeon + Build")
    dungeon_only = mode_choice == "Dungeon Only"
    class_mode_choice = st.session_state.get("cfg_class_mode", "Set Class")
    class_mode = "random" if class_mode_choice == "Random Class" else "set"
    selected_class = st.session_state.get("cfg_selected_class", "Titan")
    sub_mode_choice = st.session_state.get("cfg_sub_mode", "Random Subclass")
    subclass_mode = "set" if sub_mode_choice == "Set Subclass" else "random"
    selected_subclass = st.session_state.get("cfg_selected_subclass", "Solar")

    scope_map = {
        "Everything (Subclass + Weapons + Armor)": "everything",
        "Weapons Only": "weapons_only",
        "Subclass Only": "subclass_only",
        "Custom": "custom",
    }
    randomize_scope = scope_map.get(
        st.session_state.get("cfg_scope", "Everything (Subclass + Weapons + Armor)"),
        "everything",
    )
    source_options = {
        "Both (Vault + Collections)": "both",
        "Vault / Inventory Only": "vault",
        "Collections Only": "collections",
    }
    exotic_chance = st.session_state.get("cfg_exotic_chance", 80) / 100.0

    return RandomizerConfig(
        class_mode=class_mode,
        selected_class=selected_class,
        subclass_mode=subclass_mode,
        selected_subclass=selected_subclass,
        dungeon_only=dungeon_only,
        randomize_scope=randomize_scope,
        roll_subclass=st.session_state.get("cfg_roll_sub", True),
        roll_weapons=st.session_state.get("cfg_roll_wep", True),
        roll_armor=st.session_state.get("cfg_roll_arm", True),
        min_rarity=st.session_state.get("cfg_min_rarity", "Legendary"),
        weapon_exotic_chance=exotic_chance,
        armor_exotic_chance=exotic_chance,
        allow_double_ammo=st.session_state.get("cfg_double_ammo", False),
        block_used_items=st.session_state.get("cfg_block_used", False),
        restrict_flair=st.session_state.get("cfg_restrict_flair", True),
        blocked_item_names=set(st.session_state.get("cfg_blocked_items", [])),
        weapon_source=source_options.get(st.session_state.get("cfg_wep_source", "Both (Vault + Collections)"), "both"),
        armor_source=source_options.get(st.session_state.get("cfg_arm_source", "Both (Vault + Collections)"), "both"),
    )

try:
    current_token = get_valid_access_token()
    member_id, display_name, pools_by_rarity = load_user_profile_and_pools(current_token)
except Exception as e:
    st.error(f"Failed to load Bungie profile or Manifest: {e}")
    if is_web_mode() and st.button("Reset Login Session"):
        st.session_state.pop("bungie_tokens", None)
        st.rerun()
    st.stop()

hub = get_fireteam_hub()
active_lobby_code = st.session_state.get("lobby_code")
active_lobby = hub.get_lobby(active_lobby_code) if active_lobby_code else None
if active_lobby_code and not active_lobby:
    st.session_state.pop("lobby_code", None)
    active_lobby_code = None

is_lobby_host = bool(active_lobby and active_lobby["host_id"] == member_id)

with st.sidebar:
    st.caption(f"Logged in as **{display_name}**")
    st.code(f"/invite {display_name}", language=None)

    if active_lobby:
        st.divider()
        role_label = "Host" if is_lobby_host else "Teammate"
        st.header(f"Fireteam ({len(active_lobby['members'])}/3)")
        st.success(f"Room Code: **{active_lobby_code}** ({role_label})")

        for mid, m_data in active_lobby["members"].items():
            crown = "👑 " if mid == active_lobby["host_id"] else "🛡️ "
            ready_tag = " ✅" if (not active_lobby.get("dungeon_name") and m_data.get("is_ready")) else ""
            st.markdown(f"**{crown}{m_data['name']}**{ready_tag}")
            st.code(f"/invite {m_data['name']}", language=None)

        st.subheader("Fireteam Options")
        if is_lobby_host:
            other_members = {
                mid: m["name"]
                for mid, m in active_lobby["members"].items()
                if mid != member_id
            }
            if other_members:
                kick_target = st.selectbox(
                    "Select Player to Kick",
                    options=list(other_members.keys()),
                    format_func=lambda x: other_members[x],
                    key="sb_kick_select",
                )
                if st.button("Kick Player", use_container_width=True, key="sb_kick_btn"):
                    hub.kick_member(active_lobby_code, member_id, kick_target)
                    st.rerun()

            if st.button("End Session", use_container_width=True, help="Saves current session and closes the Fireteam lobby.", key="sb_end_session"):
                hub.end_session(active_lobby_code)
                st.session_state.pop("lobby_code", None)
                st.toast("Session saved and Fireteam closed.")
                st.rerun()

            if st.button("Reset Run", use_container_width=True, help="Resets current progress and returns to Fresh Run Display.", key="sb_reset_run"):
                hub.reset_run_to_fresh(active_lobby_code)
                st.rerun()

            if st.button("End Run", use_container_width=True, key="sb_end_run_trigger"):
                st.session_state["confirm_end_run"] = True

            if st.session_state.get("confirm_end_run"):
                st.warning("⚠️ **Warning:** Ending the run will permanently delete your run save data and close the Fireteam lobby.")
                c_yes, c_no = st.columns(2)
                if c_yes.button("Confirm Delete", type="primary", use_container_width=True, key="sb_end_run_yes"):
                    st.session_state.pop("confirm_end_run", None)
                    hub.end_run_and_wipe(active_lobby_code)
                    st.session_state.pop("lobby_code", None)
                    reset_solo_to_fresh()
                    st.rerun()
                if c_no.button("Cancel", use_container_width=True, key="sb_end_run_no"):
                    st.session_state.pop("confirm_end_run", None)
                    st.rerun()
        else:
            if st.button("Leave Fireteam", use_container_width=True, key="sb_leave_ft"):
                hub.leave_lobby(active_lobby_code, member_id)
                st.session_state.pop("lobby_code", None)
                st.rerun()

    st.divider()
    st.subheader("Dungeon Checklist")
    prog = active_lobby["progress"] if active_lobby else load_progress()
    total_clears = sum(prog["completed_dungeons"].values())
    st.metric("Total Full Dungeon Clears", total_clears)

    with st.expander("View Dungeon Checklist", expanded=True):
        for d_key, d_encs in DUNGEONS.items():
            done = prog["completed_encounters"].get(d_key, [])
            clears = prog["completed_dungeons"].get(d_key, 0)
            st.markdown(f"**{d_key}** ({len(done)}/{len(d_encs)} • Clears: {clears})")

        if st.button("Reset All Saved Progress", use_container_width=True, key="sb_reset_all_prog"):
            if active_lobby_code:
                hub.reset_run_to_fresh(active_lobby_code)
            else:
                reset_all_progress()
                reset_solo_to_fresh()
            st.rerun()

    if st.button("Refresh Bungie Inventory Cache", use_container_width=True, key="sb_refresh_cache"):
        load_user_profile_and_pools.clear()
        st.rerun()

    st.divider()
    st.caption(
        "Want to self-host? Go to "
        "[D2 Dungeon Randomizer](https://github.com)."
    )

st.markdown(
    "<h1 style='text-align: center;'>Destiny 2 Dungeon & Build Randomizer</h1>",
    unsafe_allow_html=True,
)

@st.fragment(run_every="3s")

def render_fireteam_board(code: str):
    lobby = hub.get_lobby(code)
    if not lobby:
        st.warning("This Fireteam room no longer exists.")
        st.session_state.pop("lobby_code", None)
        st.rerun()

    am_i_host = lobby["host_id"] == member_id
    members = lobby["members"]

    if member_id not in members:
        st.warning("You were removed from the Fireteam room.")
        st.session_state.pop("lobby_code", None)
        st.rerun()

    prefix = f"ft_{code}_{member_id}_"
    user_locks = {
        slot: st.session_state.get(f"{prefix}lock_{slot}", False)
        for slot in ["Kinetic", "Energy", "Power", "Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]
    }
    user_sub_lock = st.session_state.get(f"{prefix}lock_subclass", False)
    user_class_pref = st.session_state.get(f"ft_fresh_class_{code}_{member_id}", "Random")
    user_sub_pref = st.session_state.get(f"ft_fresh_sub_{code}_{member_id}", "Random")
    guest_scope_raw = st.session_state.get(f"ft_fresh_scope_{code}_{member_id}", "Lock for Current Dungeon")
    guest_scope = "run" if guest_scope_raw == "Lock for Entire Run" else "dungeon"
    hub.sync_member_preferences(
        code,
        member_id,
        user_locks,
        user_sub_lock,
        user_class_pref,
        user_sub_pref,
        class_lock_scope=guest_scope,
    )

    if not lobby["dungeon_name"]:
        all_ready = hub.are_all_members_ready(code)
        ready_count = sum(1 for m in members.values() if m.get("is_ready"))

        _, center_col, _ = st.columns([1, 3, 1])
        with center_col:
            if am_i_host:
                b_col1, b_col2 = st.columns(2)
                with b_col1:
                    if st.button(
                        "Roll New Random Dungeon",
                        type="primary",
                        use_container_width=True,
                        disabled=not all_ready,
                        key="ft_fresh_roll_btn",
                    ):
                        cfg = build_config_from_session_state()
                        hub.roll_new_dungeon(code, cfg, host_class_lock_scope=get_host_class_lock_scope())
                        st.rerun()
                with b_col2:
                    manual_dungeon = st.selectbox(
                        "Select Dungeon",
                        options=["Select Dungeon"] + list(DUNGEONS.keys()),
                        label_visibility="collapsed",
                        disabled=not all_ready,
                        key="ft_fresh_manual_dungeon",
                    )
                    if manual_dungeon != "Select Dungeon" and all_ready:
                        cfg = build_config_from_session_state()
                        hub.roll_new_dungeon(
                            code,
                            cfg,
                            manual_dungeon,
                            DUNGEONS[manual_dungeon],
                            host_class_lock_scope=get_host_class_lock_scope(),
                        )
                        st.rerun()

                if not all_ready:
                    st.info(
                        f"Waiting for all Fireteam members to lock in settings ({ready_count}/{len(members)} Ready)."
                    )
            else:
                st.info(
                    f"Lock in your Class and Subclass below. Waiting for Host to start ({ready_count}/{len(members)} Ready)."
                )

            st.divider()

            if am_i_host:
                render_full_settings_suite(pools_by_rarity, code, hub, member_id)
                host_locked_in = st.toggle(
                    "🔒 Lock In Settings",
                    value=members[member_id].get("is_ready", False),
                    key=f"ft_ready_toggle_{code}_{member_id}",
                )
                if host_locked_in != members[member_id].get("is_ready", False):
                    hub.set_member_ready(code, member_id, host_locked_in)
                    st.rerun()
            else:
                with st.container(border=True):
                    st.subheader("Your Fireteam Loadout Preferences")
                    p1, p2 = st.columns(2)
                    with p1:
                        chosen_c = st.selectbox(
                            "Choose Class",
                            options=["Random", "Titan", "Hunter", "Warlock"],
                            key=f"ft_fresh_class_{code}_{member_id}",
                        )
                        if chosen_c == "Random":
                            st.radio(
                                "Class Lock Scope (After Roll)",
                                options=["Lock for Current Dungeon", "Lock for Entire Run"],
                                index=0,
                                key=f"ft_fresh_scope_{code}_{member_id}",
                            )
                    with p2:
                        st.selectbox(
                            "Choose Subclass",
                            options=["Random"] + SUBCLASS_ELEMENTS,
                            key=f"ft_fresh_sub_{code}_{member_id}",
                        )

                    guest_locked_in = st.toggle(
                        "🔒 Lock In Settings",
                        value=members[member_id].get("is_ready", False),
                        key=f"ft_ready_toggle_{code}_{member_id}",
                    )
                    if guest_locked_in != members[member_id].get("is_ready", False):
                        hub.set_member_ready(code, member_id, guest_locked_in)
                        st.rerun()

        return

    if lobby.get("run_complete"):
        render_dungeon_summary_history(lobby["dungeon_name"], lobby.get("encounter_history", []))
        st.divider()

        if am_i_host:
            cfg = build_config_from_session_state()
            lock_scope = get_host_class_lock_scope()
            s1, s2, s3, s4 = st.columns(4)
            with s1:
                if st.button("Roll Next Random Dungeon", type="primary", use_container_width=True, key="ft_sum_roll_next"):
                    hub.roll_new_dungeon(code, cfg, host_class_lock_scope=lock_scope)
                    st.rerun()
            with s2:
                next_manual = st.selectbox(
                    "Select Next Dungeon",
                    options=["Select Next Dungeon"] + list(DUNGEONS.keys()),
                    label_visibility="collapsed",
                    key="ft_sum_select_next",
                )
                if next_manual != "Select Next Dungeon":
                    hub.roll_new_dungeon(
                        code,
                        cfg,
                        next_manual,
                        DUNGEONS[next_manual],
                        host_class_lock_scope=lock_scope,
                    )
                    st.rerun()
            with s3:
                if st.button("Save & Keep Progress", use_container_width=True, key="ft_sum_save"):
                    save_progress(lobby["progress"])
                    st.toast("💾 Dungeon progress saved!")
            with s4:
                if st.button("End Run", use_container_width=True, key="ft_sum_end_trigger"):
                    st.session_state["confirm_ft_sum_end"] = True

            if st.session_state.get("confirm_ft_sum_end"):
                st.warning("⚠️ **Warning:** Ending the run will permanently delete your run save data and close the Fireteam lobby.")
                cy, cn = st.columns(2)
                if cy.button("Confirm Delete & End Run", type="primary", use_container_width=True, key="ft_sum_end_yes"):
                    st.session_state.pop("confirm_ft_sum_end", None)
                    hub.end_run_and_wipe(code)
                    st.session_state.pop("lobby_code", None)
                    reset_solo_to_fresh()
                    st.rerun()
                if cn.button("Cancel", use_container_width=True, key="ft_sum_end_no"):
                    st.session_state.pop("confirm_ft_sum_end", None)
                    st.rerun()
        else:
            st.info("Waiting for the Fireteam Host to roll the next dungeon or end the run.")
        return

    d_name = lobby["dungeon_name"]
    encs = lobby["encounters"]
    idx = lobby["encounter_idx"]

    st.subheader(f"Dungeon: {d_name}")
    st.progress((idx + 1) / len(encs), text=f"Encounter {idx + 1} of {len(encs)}: **{encs[idx]}**")

    if lobby.get("all_cleared_notice"):
        st.success("All dungeons have been cleared! Reset progress to go again.")

    done_for_dungeon = lobby["progress"]["completed_encounters"].get(d_name, [])
    clears_for_dungeon = lobby["progress"]["completed_dungeons"].get(d_name, 0)
    st.caption(
        f"**Fireteam Clears:** {clears_for_dungeon}  |  "
        + "  •  ".join([f"{'✅' if e in done_for_dungeon else '⬜'} {e}" for e in encs])
    )

    if am_i_host:
        nav1, nav2, nav3, nav4 = st.columns([1, 1.5, 1.5, 1])
        cfg = build_config_from_session_state()
        lock_scope = get_host_class_lock_scope()
        with nav1:
            if st.button("Previous", disabled=(idx == 0), use_container_width=True, key="ft_prev"):
                hub.step_encounter(code, -1, cfg, host_class_lock_scope=lock_scope)
                st.rerun()
        with nav2:
            if not lobby["dungeon_only"]:
                if st.button("Reroll Fireteam Builds", use_container_width=True, key="ft_reroll"):
                    hub.reroll_builds(code, cfg, host_class_lock_scope=lock_scope)
                    st.rerun()
        with nav3:
            is_final = idx >= len(encs) - 1
            complete_label = "Complete Final Encounter" if is_final else "✅ Complete & Next"
            if st.button(complete_label, type="primary", use_container_width=True, key="ft_complete"):
                hub.complete_encounter(code, cfg, host_class_lock_scope=lock_scope)
                st.rerun()
        with nav4:
            if st.button("Reset Run Marks", use_container_width=True, key="ft_reset"):
                hub.reset_lobby_run_marks(code)
                st.rerun()
    else:
        st.info("Waiting for the Fireteam Host to advance encounters (auto-syncs every 3s).")

    if not lobby["dungeon_only"]:
        cols = st.columns(len(members))
        for col, (mid, m_data) in zip(cols, members.items()):
            with col:
                with st.container(border=True):
                    is_this_host = mid == lobby["host_id"]
                    is_me = mid == member_id
                    crown = "👑 " if is_this_host else ""
                    st.markdown(f"### {crown}{m_data['name']}")

                    if m_data.get("current_roll"):
                        render_build_loadout(
                            m_data["current_roll"],
                            key_prefix=f"ft_{code}_{mid}_",
                            allow_lock=is_me,
                            compact=(len(members) > 1),
                        )
                    else:
                        st.caption("No build rolled yet.")

if active_lobby_code:
    render_fireteam_board(active_lobby_code)
    st.stop()
def perform_solo_roll(
    config: RandomizerConfig,
    keep_locks: bool = False,
    prev_cls: str | None = None,
    is_new_dungeon: bool = False,
) -> dict | None:
    if config.dungeon_only:
        return None

    if is_new_dungeon and get_host_class_lock_scope() != "run":
        st.session_state.solo_locked_class = None

    effective_cfg = config
    if config.class_mode == "random" and st.session_state.get("solo_locked_class"):
        effective_cfg = replace(
            config,
            class_mode="set",
            selected_class=st.session_state.solo_locked_class,
        )

    character_pools = pools_by_rarity[effective_cfg.min_rarity]
    new_roll = roll_encounter(
        effective_cfg,
        character_pools,
        locked_items=get_locked_items() if keep_locks else None,
        locked_subclass=get_locked_subclass() if keep_locks else None,
        previous_class=prev_cls,
        used_item_hashes=st.session_state.used_item_hashes,
    )
    if new_roll and new_roll.get("class"):
        st.session_state.solo_locked_class = new_roll["class"]
    st.session_state.used_item_hashes.update(extract_roll_item_hashes(new_roll))
    return new_roll

if not st.session_state.dungeon_name:
    _, center_col, _ = st.columns([1, 3, 1])
    with center_col:
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            roll_clicked = st.button(
                "Roll New Random Dungeon",
                type="primary",
                use_container_width=True,
                key="solo_roll_btn",
            )
        with b_col2:
            manual_dungeon = st.selectbox(
                "Select Dungeon",
                options=["Select Dungeon"] + list(DUNGEONS.keys()),
                label_visibility="collapsed",
                key="solo_manual_dungeon",
            )

        ft_col1, ft_col2 = st.columns(2)
        with ft_col1:
            with st.expander("Create Fireteam Room", expanded=False):
                new_room = st.text_input(
                    "Room Name (optional)",
                    max_chars=16,
                    placeholder="Auto-generated if blank",
                    key="center_create_room_name",
                )
                new_pass = st.text_input(
                    "Password (optional)",
                    type="password",
                    key="center_create_room_pass",
                )
                if st.button("Create Lobby", type="primary", use_container_width=True, key="center_create_btn"):
                    ok, result = hub.create_lobby(
                        member_id,
                        display_name,
                        pools_by_rarity,
                        load_progress(),
                        custom_code=new_room,
                        password=new_pass,
                    )
                    if ok:
                        st.session_state["lobby_code"] = result
                        st.rerun()
                    else:
                        st.error(result)

        with ft_col2:
            with st.expander("Join Fireteam Room", expanded=False):
                join_code = st.text_input(
                    "Room Name / Code",
                    max_chars=16,
                    placeholder="e.g. A7X9Q",
                    key="center_join_room_code",
                )
                join_pass = st.text_input(
                    "Password (if required)",
                    type="password",
                    key="center_join_room_pass",
                )
                if st.button("Join Room", use_container_width=True, key="center_join_btn") and join_code:
                    ok, msg = hub.join_lobby(
                        join_code,
                        member_id,
                        display_name,
                        pools_by_rarity,
                        password=join_pass,
                    )
                    if ok:
                        st.session_state["lobby_code"] = join_code.strip().upper()
                        st.rerun()
                    else:
                        st.error(msg)

        config = render_full_settings_suite(pools_by_rarity, None, hub, member_id)

    if roll_clicked:
        clear_all_locks()
        prog = load_progress()
        cleared_names = {d for d, count in prog["completed_dungeons"].items() if count > 0}
        d_name, encs, all_cleared = roll_random_dungeon(
            exclude=st.session_state.dungeon_name,
            completed_dungeons=cleared_names,
        )
        st.session_state.dungeon_name = d_name
        st.session_state.encounters = encs
        st.session_state.encounter_idx = 0
        st.session_state.all_cleared_notice = all_cleared
        st.session_state.solo_run_complete = False
        st.session_state.solo_encounter_history = []
        st.session_state.current_roll = perform_solo_roll(config, keep_locks=False, is_new_dungeon=True)
        st.rerun()

    if manual_dungeon != "Select Dungeon":
        clear_all_locks()
        st.session_state.dungeon_name = manual_dungeon
        st.session_state.encounters = DUNGEONS[manual_dungeon]
        st.session_state.encounter_idx = 0
        st.session_state.all_cleared_notice = False
        st.session_state.solo_run_complete = False
        st.session_state.solo_encounter_history = []
        st.session_state.current_roll = perform_solo_roll(config, keep_locks=False, is_new_dungeon=True)
        st.rerun()

    st.stop()

config = build_config_from_session_state()

if st.session_state.get("solo_run_complete"):
    render_dungeon_summary_history(
        st.session_state.dungeon_name,
        st.session_state.get("solo_encounter_history", []),
    )
    st.divider()

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        if st.button("Roll Next Random Dungeon", type="primary", use_container_width=True, key="solo_sum_roll_next"):
            clear_all_locks()
            prog = load_progress()
            cleared_names = {d for d, count in prog["completed_dungeons"].items() if count > 0}
            d_name, encs, all_cleared = roll_random_dungeon(
                exclude=st.session_state.dungeon_name,
                completed_dungeons=cleared_names,
            )
            st.session_state.dungeon_name = d_name
            st.session_state.encounters = encs
            st.session_state.encounter_idx = 0
            st.session_state.all_cleared_notice = all_cleared
            st.session_state.solo_run_complete = False
            st.session_state.solo_encounter_history = []
            st.session_state.current_roll = perform_solo_roll(config, keep_locks=False, is_new_dungeon=True)
            st.rerun()

    with s2:
        next_manual = st.selectbox(
            "Select Next Dungeon",
            options=["Select Next Dungeon"] + list(DUNGEONS.keys()),
            label_visibility="collapsed",
            key="solo_sum_select_next",
        )
        if next_manual != "Select Next Dungeon":
            clear_all_locks()
            st.session_state.dungeon_name = next_manual
            st.session_state.encounters = DUNGEONS[next_manual]
            st.session_state.encounter_idx = 0
            st.session_state.all_cleared_notice = False
            st.session_state.solo_run_complete = False
            st.session_state.solo_encounter_history = []
            st.session_state.current_roll = perform_solo_roll(config, keep_locks=False, is_new_dungeon=True)
            st.rerun()

    with s3:
        if st.button("Save & Keep Progress", use_container_width=True, key="solo_sum_save"):
            save_progress(load_progress())
            st.toast("Dungeon progress saved!")

    with s4:
        if st.button("End Run", use_container_width=True, key="solo_sum_end_trigger"):
            st.session_state["confirm_solo_sum_end"] = True

    if st.session_state.get("confirm_solo_sum_end"):
        st.warning("**Warning:** Ending the run will permanently delete your run save data.")
        cy, cn = st.columns(2)
        if cy.button("Confirm Delete & End Run", type="primary", use_container_width=True, key="solo_sum_end_yes"):
            st.session_state.pop("confirm_solo_sum_end", None)
            reset_all_progress()
            reset_solo_to_fresh()
            st.rerun()
        if cn.button("Cancel", use_container_width=True, key="solo_sum_end_no"):
            st.session_state.pop("confirm_solo_sum_end", None)
            st.rerun()

    st.stop()

st.divider()

d_name = st.session_state.dungeon_name
encs = st.session_state.encounters
idx = st.session_state.encounter_idx

st.subheader(f"Dungeon: {d_name}")
st.progress((idx + 1) / len(encs), text=f"Encounter {idx + 1} of {len(encs)}: **{encs[idx]}**")

if st.session_state.get("all_cleared_notice"):
    st.success("All dungeons have been cleared! Reset progress to go again.")

prog = load_progress()
done_for_dungeon = prog["completed_encounters"].get(d_name, [])
clears_for_dungeon = prog["completed_dungeons"].get(d_name, 0)

st.caption(
    f"**Full Clears:** {clears_for_dungeon}  |  "
    + "  •  ".join([f"{'✅' if e in done_for_dungeon else '⬜'} {e}" for e in encs])
)

nav1, nav2, nav3, nav4 = st.columns([1, 1.5, 1.5, 1])
prev_cls = st.session_state.current_roll["class"] if st.session_state.current_roll else None

with nav1:
    if st.button("Previous", disabled=(idx == 0), use_container_width=True):
        st.session_state.encounter_idx -= 1
        st.session_state.current_roll = perform_solo_roll(config, keep_locks=True, prev_cls=prev_cls)
        st.rerun()

with nav2:
    if not config.dungeon_only:
        if st.button("Reroll Build", use_container_width=True):
            st.session_state.current_roll = perform_solo_roll(config, keep_locks=True, prev_cls=prev_cls)
            st.rerun()

with nav3:
    is_final = idx >= len(encs) - 1
    complete_label = "Complete Final Encounter" if is_final else "✅ Complete & Next"
    if st.button(complete_label, type="primary", use_container_width=True):
        snapshot = {
            "encounter": encs[idx],
            "members": {
                member_id: {
                    "name": display_name,
                    "roll": deepcopy(st.session_state.current_roll),
                }
            },
        }
        hist = st.session_state.solo_encounter_history
        existing_i = next((i for i, h in enumerate(hist) if h["encounter"] == encs[idx]), None)
        if existing_i is not None:
            hist[existing_i] = snapshot
        else:
            hist.append(snapshot)

        mark_encounter_complete(d_name, encs[idx], encs, class_used=prev_cls or "N/A")
        if is_final:
            st.session_state.solo_run_complete = True
        else:
            st.session_state.encounter_idx += 1
            st.session_state.current_roll = perform_solo_roll(config, keep_locks=True, prev_cls=prev_cls)
        st.rerun()

with nav4:
    if st.button(
        "Reset Run Marks",
        use_container_width=True,
        help="Clears checkmarks for this dungeon so you can start a fresh run.",
    ):
        reset_dungeon_encounters(d_name)
        st.session_state.encounter_idx = 0
        st.session_state.solo_encounter_history = []
        st.rerun()

roll = st.session_state.current_roll
if not config.dungeon_only and roll:
    render_build_loadout(roll, key_prefix="", allow_lock=True, compact=False)
