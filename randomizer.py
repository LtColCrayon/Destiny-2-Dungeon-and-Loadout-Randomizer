from dataclasses import dataclass, field
import random
from manifest import CLASS_MAP

DUNGEONS = {
    "The Shattered Throne": ["Labyrinth (Erebus)", "Vorgeth, the Boundless Hunger", "Dûl Incaru, the Eternal Return"],
    "Pit of Heresy": ["Necropolis", "Tunnels of Despair", "Chamber of Suffering", "The Harrow", "Zulmak, Instrument of Torment"],
    "Prophecy": ["Phalanx Echo", "Wasteland & Hexahedron", "Kell Echo"],
    "Grasp of Avarice": ["Rusted Gangplank (Loot Cave)", "Phry'zhia the Insatiable", "Fallen Shield", "Captain Avarokk"],
    "Duality": ["Nightmare of Gahlran", "Unlock the Vault", "Nightmare of Caiatl"],
    "Spire of the Watcher": ["Ascend the Spire", "Akelous, the Siren's Current", "Persys, Primordial Ruin"],
    "Ghosts of the Deep": ["Hive Ritual", "Ecthar, the Shield of Savathûn", "Simmumah ur-Nokru"],
    "Warlord's Ruin": ["Rathil, First Broken Knight", "Locus of Wailing Grief", "Hefnd's Vengeance"],
    "Vesper's Host": ["Activation", "Raneiks Unified", "The Corrupted Puppeteer"],
    "Sundered Doctrine": ["Riddle / First Encounter", "Zoetic Lockset", "Kerrev, the Erased"],
    "Equilibrium": ["First Encounter", "Second Encounter", "Dredgen Sere"],
}

SUBCLASS_ELEMENTS = ["Solar", "Void", "Arc", "Stasis", "Strand", "Prismatic"]

SUBCLASSES = {
    "Titan": {
        "Solar": {
            "Supers": ["Hammer of Sol", "Burning Maul"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Incendiary Grenade", "Thermite Grenade", "Solar Grenade", "Fusion Grenade", "Tripmine Grenade", "Swarm Grenade", "Healing Grenade", "Firebolt Grenade"],
            "Melees": ["Throwing Hammer", "Hammer Strike"],
            "Aspects": ["Sol Invictus", "Roaring Flames", "Consecration"],
        },
        "Void": {
            "Supers": ["Ward of Dawn", "Sentinel Shield", "Twilight Arsenal"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Vortex Grenade", "Void Spike", "Void Wall", "Suppressor Grenade", "Scatter Grenade", "Magnetic Grenade", "Axion Bolt"],
            "Melees": ["Shield Throw", "Shield Bash"],
            "Aspects": ["Bastion", "Controlled Demolition", "Offensive Bulwark", "Unbreakable"],
        },
        "Arc": {
            "Supers": ["Fists of Havoc", "Thundercrash"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade", "Thruster"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Flashbang Grenade", "Pulse Grenade", "Lightning Grenade", "Storm Grenade", "Skip Grenade", "Flux Grenade", "Arcbolt Grenade"],
            "Melees": ["Seismic Strike", "Ballistic Slam", "Thunderclap"],
            "Aspects": ["Touch of Thunder", "Juggernaut", "Knockout", "Storm's Keep"],
        },
        "Stasis": {
            "Supers": ["Glacial Quake"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Glacier Grenade", "Duskfield Grenade", "Coldsnap Grenade"],
            "Melees": ["Shiver Strike"],
            "Aspects": ["Cryoclasm", "Tectonic Harvest", "Howl of the Storm", "Diamond Lance"],
        },
        "Strand": {
            "Supers": ["Bladefury"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Grapple", "Shackle Grenade", "Threadling Grenade"],
            "Melees": ["Frenzied Blade"],
            "Aspects": ["Into the Fray", "Drengr's Lash", "Flechette Storm", "Banner of War"],
        },
        "Prismatic": {
            "Supers": ["Thundercrash", "Twilight Arsenal", "Bladefury", "Hammer of Sol", "Glacial Quake"],
            "Class Abilities": ["Towering Barricade", "Rally Barricade", "Thruster"],
            "Jumps": ["High Lift", "Strafe Lift", "Catapult Lift"],
            "Grenades": ["Pulse Grenade", "Suppressor Grenade", "Thermite Grenade", "Glacier Grenade", "Shackle Grenade"],
            "Melees": ["Thunderclap", "Shield Throw", "Hammer Strike", "Shiver Strike", "Frenzied Blade"],
            "Aspects": ["Knockout", "Unbreakable", "Consecration", "Diamond Lance", "Drengr's Lash"],
        },
    },
    "Hunter": {
        "Solar": {
            "Supers": ["Golden Gun - Deadshot", "Golden Gun - Marksman", "Blade Barrage"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge", "Acrobat's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump"],
            "Grenades": ["Incendiary Grenade", "Thermite Grenade", "Solar Grenade", "Fusion Grenade", "Tripmine Grenade", "Swarm Grenade", "Healing Grenade", "Firebolt Grenade"],
            "Melees": ["Knife Trick", "Proximity Explosive Knife", "Lightweight Knife", "Weighted Throwing Knife"],
            "Aspects": ["Knock 'Em Down", "On Your Mark", "Gunpowder Gamble"],
        },
        "Void": {
            "Supers": ["Shadowshot: Deadfall", "Shadowshot: Moebius Quiver", "Spectral Blades"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump", "Blink"],
            "Grenades": ["Vortex Grenade", "Void Spike", "Void Wall", "Suppressor Grenade", "Scatter Grenade", "Magnetic Grenade", "Axion Bolt"],
            "Melees": ["Snare Bomb"],
            "Aspects": ["Vanishing Step", "Trapper's Ambush", "Stylish Executioner", "On the Prowl"],
        },
        "Arc": {
            "Supers": ["Arc Staff", "Gathering Storm", "Storm's Edge"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump", "Blink"],
            "Grenades": ["Flashbang Grenade", "Pulse Grenade", "Lightning Grenade", "Storm Grenade", "Skip Grenade", "Flux Grenade", "Arcbolt Grenade"],
            "Melees": ["Combination Blow", "Disorienting Blow"],
            "Aspects": ["Flow State", "Tempest Strike", "Lethal Current", "Ascension"],
        },
        "Stasis": {
            "Supers": ["Silence and Squall"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump"],
            "Grenades": ["Glacier Grenade", "Duskfield Grenade", "Coldsnap Grenade"],
            "Melees": ["Withering Blade"],
            "Aspects": ["Shatterdive", "Winter's Shroud", "Grim Harvest", "Touch of Winter"],
        },
        "Strand": {
            "Supers": ["Silkstrike"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump"],
            "Grenades": ["Grapple", "Shackle Grenade", "Threadling Grenade"],
            "Melees": ["Threaded Spike"],
            "Aspects": ["Widow's Silk", "Ensnaring Slam", "Threaded Specter", "Whirling Maelstrom"],
        },
        "Prismatic": {
            "Supers": ["Golden Gun - Marksman", "Storm's Edge", "Shadowshot: Deadfall", "Silence and Squall", "Silkstrike"],
            "Class Abilities": ["Marksman's Dodge", "Gambler's Dodge", "Acrobat's Dodge"],
            "Jumps": ["High Jump", "Strafe Jump", "Triple Jump", "Blink"],
            "Grenades": ["Swarm Grenade", "Arcbolt Grenade", "Magnetic Grenade", "Duskfield Grenade", "Grapple"],
            "Melees": ["Knife Trick", "Combination Blow", "Snare Bomb", "Withering Blade", "Threaded Spike"],
            "Aspects": ["Gunpowder Gamble", "Ascension", "Stylish Executioner", "Winter's Shroud", "Threaded Specter"],
        },
    },
    "Warlock": {
        "Solar": {
            "Supers": ["Daybreak", "Well of Radiance", "Song of Flame"],
            "Class Abilities": ["Healing Rift", "Empowering Rift", "Phoenix Dive"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide"],
            "Grenades": ["Incendiary Grenade", "Thermite Grenade", "Solar Grenade", "Fusion Grenade", "Tripmine Grenade", "Swarm Grenade", "Healing Grenade", "Firebolt Grenade"],
            "Melees": ["Celestial Fire", "Incinerator Snap"],
            "Aspects": ["Icarus Dash", "Heat Rises", "Touch of Flame", "Hellion"],
        },
        "Void": {
            "Supers": ["Nova Bomb: Vortex", "Nova Bomb: Cataclysm", "Nova Warp"],
            "Class Abilities": ["Healing Rift", "Empowering Rift"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide", "Blink"],
            "Grenades": ["Vortex Grenade", "Void Spike", "Void Wall", "Suppressor Grenade", "Scatter Grenade", "Magnetic Grenade", "Axion Bolt"],
            "Melees": ["Pocket Singularity"],
            "Aspects": ["Chaos Accelerant", "Feed the Void", "Child of the Old Gods"],
        },
        "Arc": {
            "Supers": ["Chaos Reach", "Stormtrance"],
            "Class Abilities": ["Healing Rift", "Empowering Rift"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide"],
            "Grenades": ["Flashbang Grenade", "Pulse Grenade", "Lightning Grenade", "Storm Grenade", "Skip Grenade", "Flux Grenade", "Arcbolt Grenade"],
            "Melees": ["Ball Lightning", "Chain Lightning"],
            "Aspects": ["Arc Soul", "Lightning Surge", "Electrostatic Mind", "Ionic Sentry"],
        },
        "Stasis": {
            "Supers": ["Winter's Wrath"],
            "Class Abilities": ["Healing Rift", "Empowering Rift"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide"],
            "Grenades": ["Glacier Grenade", "Duskfield Grenade", "Coldsnap Grenade"],
            "Melees": ["Penumbral Blast"],
            "Aspects": ["Iceflare Bolts", "Frostpulse", "Bleak Watcher", "Glacial Harvest"],
        },
        "Strand": {
            "Supers": ["Needlestorm"],
            "Class Abilities": ["Healing Rift", "Empowering Rift"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide"],
            "Grenades": ["Grapple", "Shackle Grenade", "Threadling Grenade"],
            "Melees": ["Arcane Needle"],
            "Aspects": ["Weaver's Call", "Mindspun Invocation", "The Wanderer", "Weavewalk"],
        },
        "Prismatic": {
            "Supers": ["Song of Flame", "Nova Bomb: Cataclysm", "Stormtrance", "Winter's Wrath", "Needlestorm"],
            "Class Abilities": ["Healing Rift", "Empowering Rift", "Phoenix Dive"],
            "Jumps": ["Burst Glide", "Strafe Glide", "Balanced Glide", "Blink"],
            "Grenades": ["Healing Grenade", "Vortex Grenade", "Storm Grenade", "Coldsnap Grenade", "Threadling Grenade"],
            "Melees": ["Incinerator Snap", "Pocket Singularity", "Chain Lightning", "Penumbral Blast", "Arcane Needle"],
            "Aspects": ["Hellion", "Feed the Void", "Lightning Surge", "Bleak Watcher", "Weaver's Call"],
        },
    },
}

FRAGMENTS = {
    "Solar": [
        "Ember of Ashes", "Ember of Beams", "Ember of Benevolence", "Ember of Blistering",
        "Ember of Char", "Ember of Combustion", "Ember of Empyrean", "Ember of Eruption",
        "Ember of Mercy", "Ember of Resolve", "Ember of Searing", "Ember of Singeing",
        "Ember of Solace", "Ember of Tempering", "Ember of Torches", "Ember of Wonder",
    ],
    "Void": [
        "Echo of Cessation", "Echo of Dilation", "Echo of Domineering", "Echo of Exchange",
        "Echo of Expulsion", "Echo of Harvest", "Echo of Instability", "Echo of Leeching",
        "Echo of Obscurity", "Echo of Persistence", "Echo of Provision", "Echo of Remnants",
        "Echo of Reprisal", "Echo of Starvation", "Echo of Undermining", "Echo of Vigilance",
    ],
    "Arc": [
        "Spark of Amplitude", "Spark of Beacons", "Spark of Brilliance", "Spark of Discharge",
        "Spark of Feedback", "Spark of Focus", "Spark of Frequency", "Spark of Haste",
        "Spark of Instinct", "Spark of Ions", "Spark of Magnitude", "Spark of Momentum",
        "Spark of Recharge", "Spark of Resistance", "Spark of Shock", "Spark of Volts",
    ],
    "Stasis": [
        "Whisper of Bonds", "Whisper of Chains", "Whisper of Chill", "Whisper of Conduction",
        "Whisper of Durance", "Whisper of Fissures", "Whisper of Fractures", "Whisper of Hedrons",
        "Whisper of Hunger", "Whisper of Impetus", "Whisper of Refraction", "Whisper of Rending",
        "Whisper of Reversal", "Whisper of Rime", "Whisper of Shards", "Whisper of Torment",
    ],
    "Strand": [
        "Thread of Ascent", "Thread of Binding", "Thread of Continuity", "Thread of Evolution",
        "Thread of Finality", "Thread of Fury", "Thread of Generation", "Thread of Isolation",
        "Thread of Mind", "Thread of Propagation", "Thread of Rebirth", "Thread of Transmutation",
        "Thread of Warding", "Thread of Wisdom",
    ],
    "Prismatic": [
        "Facet of Awakening", "Facet of Balance", "Facet of Blessing", "Facet of Bravery",
        "Facet of Command", "Facet of Courage", "Facet of Dawn", "Facet of Defiance",
        "Facet of Devotion", "Facet of Dominance", "Facet of Generosity", "Facet of Grace",
        "Facet of Honor", "Facet of Hope", "Facet of Justice", "Facet of Mending",
        "Facet of Protection", "Facet of Purpose", "Facet of Ruin", "Facet of Sacrifice",
        "Facet of Solitude",
    ],
}

ASPECT_SLOTS = {
    # Titan
    "Sol Invictus": 2, "Roaring Flames": 2, "Consecration": 2,
    "Bastion": 2, "Controlled Demolition": 2, "Offensive Bulwark": 2, "Unbreakable": 2,
    "Touch of Thunder": 2, "Juggernaut": 2, "Knockout": 2, "Storm's Keep": 2,
    "Cryoclasm": 2, "Tectonic Harvest": 2, "Howl of the Storm": 2, "Diamond Lance": 3,
    "Into the Fray": 2, "Drengr's Lash": 2, "Flechette Storm": 2, "Banner of War": 2,
    # Hunter
    "Knock 'Em Down": 2, "On Your Mark": 3, "Gunpowder Gamble": 2,
    "Vanishing Step": 2, "Trapper's Ambush": 2, "Stylish Executioner": 2, "On the Prowl": 2,
    "Flow State": 2, "Tempest Strike": 2, "Lethal Current": 2, "Ascension": 2,
    "Shatterdive": 2, "Winter's Shroud": 2, "Grim Harvest": 2, "Touch of Winter": 2,
    "Widow's Silk": 2, "Ensnaring Slam": 2, "Threaded Specter": 2, "Whirling Maelstrom": 2,
    # Warlock
    "Icarus Dash": 2, "Heat Rises": 2, "Touch of Flame": 2, "Hellion": 2,
    "Chaos Accelerant": 2, "Feed the Void": 2, "Child of the Old Gods": 2,
    "Arc Soul": 2, "Lightning Surge": 2, "Electrostatic Mind": 2, "Ionic Sentry": 2,
    "Iceflare Bolts": 2, "Frostpulse": 2, "Bleak Watcher": 2, "Glacial Harvest": 2,
    "Weaver's Call": 2, "Mindspun Invocation": 2, "The Wanderer": 2, "Weavewalk": 2,
    # Prismatic overrides
    "Prismatic:Knockout": 2,
    "Prismatic:Stylish Executioner": 2,
    "Prismatic:Feed the Void": 2,
    "Prismatic:Unbreakable": 3, "Prismatic:Consecration": 3, "Prismatic:Diamond Lance": 3, "Prismatic:Drengr's Lash": 3,
    "Prismatic:Gunpowder Gamble": 3, "Prismatic:Ascension": 3, "Prismatic:Winter's Shroud": 3, "Prismatic:Threaded Specter": 3,
    "Prismatic:Hellion": 3, "Prismatic:Lightning Surge": 3, "Prismatic:Bleak Watcher": 3, "Prismatic:Weaver's Call": 3,
}

WEAPON_SLOTS = ["Kinetic", "Energy", "Power"]
ARMOR_SLOTS = ["Helmet", "Gauntlets", "Chest", "Legs", "Class Item"]


@dataclass
class RandomizerConfig:
    class_mode: str = "set"
    selected_class: str = "Hunter"
    subclass_mode: str = "random"
    selected_subclass: str = "Solar"
    dungeon_only: bool = False
    randomize_scope: str = "everything"
    roll_subclass: bool = True
    roll_weapons: bool = True
    roll_armor: bool = True
    min_rarity: str = "Legendary"
    weapon_exotic_chance: float = 0.80
    armor_exotic_chance: float = 0.80
    allow_double_ammo: bool = False
    block_used_items: bool = False
    restrict_flair: bool = True
    blocked_item_names: set[str] = field(default_factory=set)
    weapon_source: str = "both"
    armor_source: str = "both"

    def active_flags(self) -> tuple[bool, bool, bool]:
        if self.dungeon_only:
            return (False, False, False)
        if self.randomize_scope == "everything":
            return (True, True, True)
        if self.randomize_scope == "weapons_only":
            return (False, True, False)
        if self.randomize_scope == "subclass_only":
            return (True, False, False)
        return (self.roll_subclass, self.roll_weapons, self.roll_armor)

def get_owned_item_hashes(profile: dict, character_id: str) -> set[int]:
    owned = set()
    for item in profile.get("profileInventory", {}).get("data", {}).get("items", []):
        owned.add(int(item["itemHash"]))
    for item in profile.get("characterInventories", {}).get("data", {}).get(character_id, {}).get("items", []):
        owned.add(int(item["itemHash"]))
    for item in profile.get("characterEquipment", {}).get("data", {}).get(character_id, {}).get("items", []):
        owned.add(int(item["itemHash"]))
    return owned


def filter_pool_for_character(
    gear_pool: dict[str, list[dict]],
    class_name: str,
    owned_hashes: set[int],
    min_rarity: str = "Legendary",
) -> dict[str, list[dict]]:
    allowed_rarities = {"Exotic"}
    if min_rarity in ("Legendary", "Rare", "Uncommon", "Common"):
        allowed_rarities.add("Legendary")
    if min_rarity in ("Rare", "Uncommon", "Common"):
        allowed_rarities.add("Rare")
    if min_rarity in ("Uncommon", "Common"):
        allowed_rarities.add("Uncommon")
    if min_rarity == "Common":
        allowed_rarities.add("Common")

    filtered = {}
    for slot, items in gear_pool.items():
        slot_items = []
        for item in items:
            if item["classType"] not in ("Any", class_name):
                continue
            if item["rarity"] not in allowed_rarities:
                continue

            enriched = dict(item)
            enriched["inVaultOrInventory"] = item["itemHash"] in owned_hashes
            slot_items.append(enriched)
        filtered[slot] = slot_items

    return filtered

def _apply_item_filters(
        items: list[dict],
        source_mode: str,
        restrict_flair: bool,
        blocked_names: set[str],
        used_hashes: set[int],
) -> list[dict]:
    eligible = []
    for item in items:
        if restrict_flair and "flair" in item.get("collectionsPath", "").lower():
            continue
        if blocked_names and item.get("name") in blocked_names:
            continue
        if used_hashes and item.get("itemHash") in used_hashes:
            continue
        in_vault = bool(item.get("inVaultOrInventory"))
        if source_mode == "vault" and not in_vault:
            continue
        if source_mode == "collections" and in_vault:
            continue
        eligible.append(item)

    if not eligible and used_hashes:
        return _apply_item_filters(items, source_mode, restrict_flair, blocked_names, set())

    return eligible

def roll_subclass(class_name: str, fixed_element: str | None = None) -> dict:
    class_subs = SUBCLASSES[class_name]
    if fixed_element and fixed_element in class_subs:
        element = fixed_element
    else:
        element = random.choice(list(class_subs.keys()))
    sub_data = class_subs[element]

    chosen_aspects = random.sample(sub_data["Aspects"], k=2)

    total_slots = 0
    for aspect in chosen_aspects:
        key = f"{element}:{aspect}" if f"{element}:{aspect}" in ASPECT_SLOTS else aspect
        total_slots += ASPECT_SLOTS.get(key, 2)

    available_fragments = FRAGMENTS[element]
    chosen_fragments = random.sample(available_fragments, k=min(total_slots, len(available_fragments)))

    return {
        "element": element,
        "Super": random.choice(sub_data["Supers"]),
        "Class Ability": random.choice(sub_data["Class Abilities"]),
        "Jump": random.choice(sub_data["Jumps"]),
        "Grenade": random.choice(sub_data["Grenades"]),
        "Melee": random.choice(sub_data["Melees"]),
        "Aspects": chosen_aspects,
        "FragmentSlots": total_slots,
        "Fragments": chosen_fragments,
    }

def _roll_group(
    slots: list[str],
    filtered_pool: dict[str, list[dict]],
    exotic_chance: float = 0.80,
    allow_double_ammo: bool = True,
    locked_items: dict[str, dict] | None = None,
    source_mode: str = "both",
    restrict_flair: bool = True,
    blocked_names: set[str] | None = None,
    used_hashes: set[int] | None = None,
) -> dict[str, dict]:
    locked_items = locked_items or {}
    blocked_names = blocked_names or set()
    used_hashes = used_hashes or set()
    rolled = {}

    effective_pool = {
        s: _apply_item_filters(
            filtered_pool.get(s, []),
            source_mode=source_mode,
            restrict_flair=restrict_flair,
            blocked_names=blocked_names,
            used_hashes=used_hashes,
        )
        for s in slots
    }

    locked_exotic_slot = None
    for s in slots:
        if s in locked_items and locked_items[s]:
            rolled[s] = locked_items[s]
            if locked_items[s].get("rarity") == "Exotic":
                locked_exotic_slot = s

    unlocked_slots = [s for s in slots if s not in rolled]

    exotic_slot = locked_exotic_slot
    if not locked_exotic_slot and unlocked_slots and random.random() < exotic_chance:
        eligible_exotic_slots = [
            s for s in unlocked_slots
            if any(i["rarity"] == "Exotic" for i in effective_pool.get(s, []))
        ]
        if eligible_exotic_slots:
            exotic_slot = random.choice(eligible_exotic_slots)

    for slot in unlocked_slots:
        candidates = effective_pool.get(slot, [])
        if not candidates:
            rolled[slot] = None
            continue

        if slot == exotic_slot:
            exotics = [i for i in candidates if i["rarity"] == "Exotic"]
            rolled[slot] = random.choice(exotics)
        else:
            non_exotics = [i for i in candidates if i["rarity"] != "Exotic"]
            rolled[slot] = random.choice(non_exotics) if non_exotics else random.choice(candidates)

    if not allow_double_ammo and set(slots) == set(WEAPON_SLOTS):
        kin_ammo = rolled["Kinetic"].get("ammoType") if rolled.get("Kinetic") else None
        eng_ammo = rolled["Energy"].get("ammoType") if rolled.get("Energy") else None

        if kin_ammo and eng_ammo and kin_ammo == eng_ammo:
            needed_ammo = "Special" if kin_ammo == "Primary" else "Primary"
            swap_order = [s for s in ("Energy", "Kinetic") if s in unlocked_slots]
            random.shuffle(swap_order)

            for s in swap_order:
                replacements = [
                    i for i in effective_pool.get(s, [])
                    if i.get("ammoType") == needed_ammo and (s == exotic_slot or i["rarity"] != "Exotic")
                ]
                if replacements:
                    rolled[s] = random.choice(replacements)
                    break

    return rolled

def roll_encounter(
    config: RandomizerConfig,
    character_pools: dict[str, dict[str, list[dict]]],
    locked_items: dict[str, dict] | None = None,
    locked_subclass: dict | None = None,
    previous_class: str | None = None,
    used_item_hashes: set[int] | None = None,
) -> dict:
    available_classes = list(character_pools.keys())
    if config.class_mode == "random" or config.selected_class not in character_pools:
        chosen_class = random.choice(available_classes)
    else:
        chosen_class = config.selected_class

    same_class = chosen_class == previous_class
    effective_locks = locked_items if (locked_items and same_class) else {}
    effective_sub = locked_subclass if (locked_subclass and same_class) else None
    fixed_el = config.selected_subclass if config.subclass_mode == "set" else None

    do_subclass, do_weapons, do_armor = config.active_flags()
    pool = character_pools[chosen_class]
    active_used = used_item_hashes if config.block_used_items else set()

    return {
        "class": chosen_class,
        "subclass": (
            (effective_sub if effective_sub else roll_subclass(chosen_class, fixed_element=fixed_el))
            if do_subclass
            else None
        ),
        "weapons": (
            _roll_group(
                WEAPON_SLOTS,
                pool,
                exotic_chance=config.weapon_exotic_chance,
                allow_double_ammo=config.allow_double_ammo,
                locked_items=effective_locks,
                source_mode=config.weapon_source,
                restrict_flair=config.restrict_flair,
                blocked_names=config.blocked_item_names,
                used_hashes=active_used,
            )
            if do_weapons
            else None
        ),
        "armor": (
            _roll_group(
                ARMOR_SLOTS,
                pool,
                exotic_chance=config.armor_exotic_chance,
                allow_double_ammo=True,
                locked_items=effective_locks,
                source_mode=config.armor_source,
                restrict_flair=config.restrict_flair,
                blocked_names=config.blocked_item_names,
                used_hashes=active_used,
            )
            if do_armor
            else None
        ),
    }

def extract_roll_item_hashes(roll: dict | None) -> set[int]:
    if not roll:
        return set()
    hashes = set()
    for group in ("weaponss", "armor"):
        for item in (roll.get(group) or {}).values():
            if item and item.get("itemHash"):
                hashes.add(int(item["itemHash"]))
    return hashes

def roll_random_dungeon(
    exclude: str | None = None,
    completed_dungeons: set[str] | list[str] | None = None,
) -> tuple[str, list[str], bool]:
    cleared = set(completed_dungeons or [])
    uncleared_pool = [d for d in DUNGEONS.keys() if d not in cleared and d != exclude]

    if not uncleared_pool:
        uncleared_pool = [d for d in DUNGEONS.keys() if d != exclude]

    all_cleared = len(cleared) >= len(DUNGEONS)
    choices = uncleared_pool or list(DUNGEONS.keys())
    dungeon_name = random.choice(choices)
    return dungeon_name, DUNGEONS[dungeon_name], all_cleared
