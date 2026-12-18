import requests
import streamlit as st
from bungie_auth import (
    get_api_key,
    get_valid_access_token,
    get_web_auth_url,
    handle_web_oauth_callback,
    is_web_mode,
)
from bungie_api import get_primary_destiny_account, fetch_profile_data, get_pullable_collectibles
from manifest import CLASS_MAP, ensure_manifest_updated, build_pullable_gear_pool
from randomizer import (
    DUNGEONS,
    SUBCLASS_ELEMENTS,
    RandomizerConfig,
    extract_roll_item_hashes,
    get_owned_item_hashes,
    filter_pool_for_character,
    roll_encounter,
    roll_random_dungeon,
)
from progress_tracker import (
    load_progress,
    mark_encounter_complete,
    reset_dungeon_encounters,
    reset_all_progress,
)
from fireteam_sync import get_fireteam_hub

st.set_page_config(page_title="Destiny 2 Dungeon & Build Randomizer", page_icon="💠", layout="wide")

if is_web_mode():
    web_tokens = handle_web_oauth_callback()
    if not web_tokens:
        st.title("💠 Destiny 2 Dungeon & Build Randomizer")
        st.markdown("Sign in with your Bungie.net account to sync your Vault, Collections, and Fireteam.")
        st.link_button("Login with Bungie.net", get_web_auth_url(), type="primary")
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
            rarity_badge = "🟡" if item["rarity"] == "Exotic" else "🟣" if item["rarity"] == "Legendary" else "🔵"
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
if "dungeon_name" not in st.session_state:
    st.session_state.dungeon_name = None
    st.session_state.encounters = []
    st.session_state.encounter_idx = 0
    st.session_state.current_roll = None

if "locked_slots" not in st.session_state:
    st.session_state.locked_slots = {}

if "used_item_hashes" not in st.session_state:
    st.session_state.used_item_hashes = set()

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
disable_rules_for_guest = bool(active_lobby and not is_lobby_host)
with st.sidebar:
    st.caption(f"Logged in as **{display_name}**")
    st.caption("One-click copy '/invite':")
    st.code(f"/invite {display_name}", language=None)
    st.header("Fireteam Sync")

    if not active_lobby:
        with st.expander("Create Fireteam Room", expanded=True):
            new_room = st.text_input("Room Name (optional)", max_chars=16, placeholder="Auto-generated if blank")
            new_pass = st.text_input("Password (optional)", type="password", key="create_room_pass")
            if st.button("Create Lobby", type="primary", use_container_width=True):
                ok, result = hub.create_lobby(
                    member_id, display_name, pools_by_rarity, load_progress(),
                    custom_code=new_room, password=new_pass,
                )
                if ok:
                    st.session_state["lobby_code"] = result
                    st.rerun()
                else:
                    st.error(result)

        with st.expander("Join Fireteam Room", expanded=True):
            join_code = st.text_input("Room Name / Code", max_chars=16, placeholder="e.g. A7X9Q")
            join_pass = st.text_input("Password (if required)", type="password", key="join_room_pass")
            if st.button("Join Room", use_container_width=True) and join_code:
                ok, msg = hub.join_lobby(join_code, member_id, display_name, pools_by_rarity, password=join_pass)
                if ok:
                    st.session_state["lobby_code"] = join_code.strip().upper()
                    st.rerun()
                else:
                    st.error(msg)
    else:
        role_label = "Host" if is_lobby_host else "Teammate"
        st.success(f"Room Code: **{active_lobby_code}** ({role_label})")
        if st.button("Leave Fireteam", use_container_width=True):
            hub.leave_lobby(active_lobby_code, member_id)
            st.session_state.pop("lobby_code", None)
            st.rerun()

    st.divider()
    st.header("Randomizer Settings")
    if disable_rules_for_guest:
        st.caption("Rules are controlled by the Fireteam Host.")

    mode_choice = st.radio(
        "Randomizer Mode",
        options=["Dungeon + Build", "Dungeon Only"],
        index=0,
        disabled=disable_rules_for_guest,
    )
    dungeon_only = mode_choice == "Dungeon Only"

    class_mode_choice = st.radio(
        "Character Class",
        options=["Set Class", "Random Class"],
        index=0,
        disabled=dungeon_only or disable_rules_for_guest,
    )
    class_mode = "random" if class_mode_choice == "Random Class" else "set"
    selected_class = st.selectbox(
        "Select Class",
        options=["Titan", "Hunter", "Warlock"],
        disabled=dungeon_only or (class_mode == "random") or disable_rules_for_guest,
    )

    sub_mode_choice = st.radio(
        "Subclass Element",
        options=["Random Subclass", "Set Subclass"],
        index=0,
        disabled=dungeon_only or disable_rules_for_guest,
    )
    subclass_mode = "set" if sub_mode_choice == "Set Subclass" else "random"
    selected_subclass = st.selectbox(
        "Select Subclass",
        options=SUBCLASS_ELEMENTS,
        disabled=dungeon_only or (subclass_mode == "random") or disable_rules_for_guest,
    )

    st.divider()

    scope_label = st.selectbox(
        "What to Randomize",
        options=["Everything (Subclass + Weapons + Armor)", "Weapons Only", "Subclass Only", "Custom"],
        disabled=dungeon_only or disable_rules_for_guest,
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
        disabled=dungeon_only or randomize_scope != "custom" or disable_rules_for_guest,
    )
    roll_wep = st.checkbox(
        "Randomize Weapons",
        value=True,
        disabled=dungeon_only or randomize_scope != "custom" or disable_rules_for_guest,
    )
    roll_arm = st.checkbox(
        "Randomize Armor",
        value=True,
        disabled=dungeon_only or randomize_scope != "custom" or disable_rules_for_guest,
    )

    st.divider()

    allow_double_ammo = st.toggle(
        "Allow Double Primary / Double Special",
        value=False,
        disabled=dungeon_only or disable_rules_for_guest,
        help="When off, forces 1 Primary and 1 Special weapon across Kinetic & Energy slots.",
    )
    min_rarity = st.selectbox(
        "Minimum Gear Rarity",
        options=["Legendary", "Rare", "Uncommon", "Common"],
        index=0,
        disabled=dungeon_only or disable_rules_for_guest,
    )
    exotic_chance = (
        st.slider(
            "Exotic Roll Chance (%)",
            min_value=0,
            max_value=100,
            value=80,
            step=5,
            disabled=dungeon_only or disable_rules_for_guest,
        )
        / 100.0
    )

    st.divider()
    st.subheader("Gear Filters")

    source_options = {
        "Both (Vault + Collections)": "both",
        "Vault / Inventory Only": "vault",
        "Collections Only": "collections",
    }
    wep_source_label = st.selectbox(
        "Weapon Source",
        options=list(source_options.keys()),
        disabled=dungeon_only or disable_rules_for_guest,
    )
    arm_source_label = st.selectbox(
        "Armor Source",
        options=list(source_options.keys()),
        disabled=dungeon_only or disable_rules_for_guest,
    )
    weapon_source = source_options[wep_source_label]
    armor_source = source_options[arm_source_label]

    restrict_flair = st.toggle(
        "Restrict Flair Items",
        value=True,
        disabled=dungeon_only or disable_rules_for_guest,
        help="Excludes items catergorized under Flair in Collections.",
    )
    block_used_items = st.toggle(
        "Block Used Items",
        value=False,
        disabled=dungeon_only or disable_rules_for_guest,
        help="Prevents already-rolled weapons and armor from rolling again until cleared.",
    )
    if st.button("Reset Used Items History", use_container_width=True):
        st.session_state.used_item_hashes = set()
        if active_lobby_code:
            hub.reset_member_used_items(active_lobby_code, member_id)
        st.toast("Used items history cleared!")

    blocked_items_list = st.multiselect(
        "Restrict Specific Items",
        options=get_all_unique_item_names(pools_by_rarity),
        default=[],
        disabled=dungeon_only or disable_rules_for_guest,
    )

    st.divider()
    if st.button("Refresh Bungie Inventory Cache", use_container_width=True):
        load_user_profile_and_pools.clear()
        st.rerun()

    st.divider()
    st.subheader("Saved Progress")
    prog = load_progress()
    total_clears = sum(prog["completed_dungeons"].values())
    st.metric("Total Full Dungeon Clears", total_clears)

    with st.expander("View Dungeon Checklist"):
        for d_key, d_encs in DUNGEONS.items():
            done = prog["completed_encounters"].get(d_key, [])
            clears = prog["completed_dungeons"].get(d_key, 0)
            st.markdown(f"**{d_key}** ({len(done)}/{len(d_encs)} • Clears: {clears})")
        if st.button("Reset All Saved Progress", use_container_width=True):
            reset_all_progress()
            st.rerun()

config = RandomizerConfig(
    class_mode=class_mode,
    selected_class=selected_class,
    subclass_mode=subclass_mode,
    selected_subclass=selected_subclass,
    dungeon_only=dungeon_only,
    randomize_scope=randomize_scope,
    roll_subclass=roll_sub,
    roll_weapons=roll_wep,
    roll_armor=roll_arm,
    min_rarity=min_rarity,
    weapon_exotic_chance=exotic_chance,
    armor_exotic_chance=exotic_chance,
    allow_double_ammo=allow_double_ammo,
    block_used_items=block_used_items,
    restrict_flair=restrict_flair,
    blocked_item_names=set(blocked_items_list),
    weapon_source=weapon_source,
    armor_source=armor_source,
)

st.title("Destiny 2 Dungeon & Build Randomizer")


@st.fragment(run_every="3s")
def render_fireteam_board(code: str):
    lobby = hub.get_lobby(code)
    if not lobby:
        st.warning("This Fireteam room no longer exists.")
        st.session_state.pop("lobby_code", None)
        return

    am_i_host = lobby["host_id"] == member_id
    members = lobby["members"]

    if member_id in members:
        prefix = f"ft_{code}_{member_id}_"
        user_locks = {
            slot: st.session_state.get(f"{prefix}lock_{slot}", False)
            for slot in ["Kinetic", "Energy", "Power", "Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]
        }
        user_sub_lock = st.session_state.get(f"{prefix}lock_subclass", False)
        user_class_pref = st.session_state.get(f"{prefix}class_pref", "Random")
        user_sub_pref = st.session_state.get(f"{prefix}subclass_pref", "Random")
        hub.sync_member_preferences(code, member_id, user_locks, user_sub_lock, user_class_pref, user_sub_pref)

    if member_id not in members:
        st.warning("You were removed from the Fireteam room by the host.")
        st.session_state.pop("lobby_code", None)
        st.rerun()

    member_badges = [
        f"{'👑' if mid == lobby['host_id'] else '🛡️'} **{m['name']}**"
        for mid, m in members.items()
    ]
    st.markdown(f"**Connected Fireteam ({len(members)}/3):** " + "  •  ".join(member_badges))

    if am_i_host:
        col_btn1, col_btn2, col_spacer = st.columns([2, 2, 3])
        with col_btn1:
            if st.button("Roll New Random Dungeon", type="primary", use_container_width=True, key="ft_roll_dungeon"):
                hub.roll_new_dungeon(code, config)
                st.rerun()
        with col_btn2:
            manual_dungeon = st.selectbox(
                "Or Choose Dungeon",
                options=["-- Select --"] + list(DUNGEONS.keys()),
                label_visibility="collapsed",
                key="ft_manual_dungeon",
            )
            if manual_dungeon != "-- Select --" and manual_dungeon != lobby["dungeon_name"]:
                hub.roll_new_dungeon(code, config, manual_dungeon, DUNGEONS[manual_dungeon])
                st.rerun()
    else:
        st.info("Waiting for the Fireteam Host to roll or advance encounters (auto-syncs every 3s).")

    if not lobby["dungeon_name"]:
        if am_i_host:
            st.info("Configure rules in the sidebar and click **Roll New Random Dungeon** to start for your fireteam.")
        return

    st.divider()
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
        with nav1:
            if st.button("Previous", disabled=(idx == 0), use_container_width=True, key="ft_prev"):
                hub.step_encounter(code, -1, config)
                st.rerun()
        with nav2:
            if not lobby["dungeon_only"]:
                if st.button("Reroll Fireteam Builds", use_container_width=True, key="ft_reroll"):
                    hub.reroll_builds(code, config)
                    st.rerun()
        with nav3:
            is_final = idx >= len(encs) - 1
            complete_label = "Complete Final Encounter" if is_final else "✅ Complete & Next"
            if st.button(complete_label, type="primary", use_container_width=True, key="ft_complete"):
                hub.complete_encounter(code, config)
                st.rerun()
        with nav4:
            if st.button("Reset Run Marks", use_container_width=True, key="ft_reset"):
                hub.reset_lobby_run_marks(code)
                st.rerun()

    if not lobby["dungeon_only"]:
        cols = st.columns(len(members))
        for col, (mid, m_data) in zip(cols, members.items()):
            with col:
                with st.container(border=True):
                    is_this_host = mid == lobby["host_id"]
                    is_me = mid == member_id
                    crown = "👑 " if is_this_host else ""

                    head_left, head_right = st.columns([3, 1])
                    head_left.markdown(f"### {crown}{m_data['name']}")
                    if am_i_host and not is_this_host:
                        if head_right.button("Kick", key=f"kick_{code}_{mid}", use_container_width=True):
                            hub.kick_member(code, member_id, mid)
                            st.rerun()

                    st.code(f"/invite {m_data['name']}", language=None)

                    if is_me:
                        p1, p2 = st.columns(2)
                        p1.selectbox(
                            "My Class",
                            options=["Random", "Titan", "Hunter", "Warlock"],
                            key=f"ft_{code}_{mid}_class_pref",
                        )
                        p2.selectbox(
                            "My Subclass",
                            options=["Random"] + SUBCLASS_ELEMENTS,
                            key=f"ft_{code}_{mid}_subclass_pref",
                        )
                    else:
                        st.caption(
                            f"Prefs: **{m_data.get('class_pref', 'Random')}** • "
                            f"**{m_data.get('subclass_pref', 'Random')}**"
                        )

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

character_pools = pools_by_rarity[min_rarity]

def perform_solo_roll(keep_locks: bool = False, prev_cls: str | None = None) -> dict | None:
    if dungeon_only:
        return None
    new_roll = roll_encounter(
        config,
        character_pools,
        locked_items=get_locked_items() if keep_locks else None,
        locked_subclass=get_locked_subclass() if keep_locks else None,
        previous_class=prev_cls,
        used_item_hashes=st.session_state.used_item_hashes,
    )
    st.session_state.used_item_hashes.update(extract_roll_item_hashes(new_roll))
    return new_roll

col_btn1, col_btn2, col_spacer = st.columns([2, 2, 3])
with col_btn1:
    if st.button("Roll New Random Dungeon", type="primary", use_container_width=True):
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
        st.session_state.current_roll = perform_solo_roll(keep_locks=False)
        st.rerun()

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
        st.session_state.current_roll = perform_solo_roll(keep_locks=False)
        st.rerun()

if not st.session_state.dungeon_name:
    st.info("Configure your rules in the sidebar and click **Roll New Random Dungeon** to begin.")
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
        st.session_state.current_roll = perform_solo_roll(keep_locks=True, prev_cls=prev_cls)
        st.rerun()

with nav2:
    if not dungeon_only:
        if st.button("Reroll Build", use_container_width=True):
            st.session_state.current_roll = perform_solo_roll(keep_locks=True, prev_cls=prev_cls)
            st.rerun()

with nav3:
    is_final = idx >= len(encs) - 1
    complete_label = "Complete Final Encounter" if is_final else "✅ Complete & Next"
    if st.button(complete_label, type="primary", use_container_width=True):
        mark_encounter_complete(member_id, d_name, encs[idx], encs, class_used=prev_cls or "N/A")
        if is_final:
            st.toast(f"🏆 {d_name} marked complete in Dungeon Checklist!")
        else:
            st.session_state.encounter_idx += 1
            st.session_state.current_roll = perform_solo_roll(keep_locks=True, prev_cls=prev_cls)
        st.rerun()

with nav4:
    if st.button(
        "Reset Run Marks",
        use_container_width=True,
        help="Clears checkmarks for this dungeon so you can start a fresh run.",
    ):
        reset_dungeon_encounters(d_name)
        st.session_state.encounter_idx = 0
        st.rerun()

roll = st.session_state.current_roll
if not dungeon_only and roll:
    render_build_loadout(roll, key_prefix="", allow_lock=True, compact=False)
