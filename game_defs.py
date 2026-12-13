import os

TILE = 48
COLS = 20
ROWS = 12
CANVAS_W = COLS * TILE
CANVAS_H = ROWS * TILE
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE = os.path.join(BASE_DIR, "save_data.json")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")

# 90s 16-bit palette
PAL_BG = "#1a1c2c"
PAL_PANEL = "#29366f"
PAL_DARK = "#141624"
PAL_BORDER = "#566c86"
PAL_TEXT = "#f4f4f4"
PAL_GOLD = "#ffcd75"
PAL_RED = "#b13e53"
PAL_PINK = "#ef7d57"
PAL_GREEN = "#38b764"
PAL_LIME = "#a7f070"
PAL_BLUE = "#41a6f6"
PAL_CYAN = "#73eff7"
PAL_PURPLE = "#c084fc"

FONT_HUD = ("Consolas", 10, "bold")
FONT_BTN = ("Segoe UI", 9, "bold")
FONT_TITLE = ("Segoe UI", 9, "bold")
FONT_HERO = ("Segoe UI", 22, "bold")
FONT_ACTION = ("Segoe UI", 10, "bold")
FONT_SMALL = ("Consolas", 8)

STAGES = [
    {
        "id": 0,
        "name": "STAGE 1: EMERALD CROSSROADS",
        "stars": "★☆☆",
        "biome": "emerald",
        "desc": "Classic winding valley. Balanced turns and build space.",
        "goal_wave": 10,
        "start_gold": 175,
        "waypoints": [(0, 2), (4, 2), (4, 8), (9, 8), (9, 3), (14, 3), (14, 9), (19, 9)],
    },
    {
        "id": 1,
        "name": "STAGE 2: TWIN SERPENT",
        "stars": "★★☆",
        "biome": "desert",
        "desc": "Long double-loop canyon. Great for Frost & Cannon combos.",
        "goal_wave": 15,
        "start_gold": 200,
        "waypoints": [(0, 1), (16, 1), (16, 4), (3, 4), (3, 7), (16, 7), (16, 10), (19, 10)],
    },
    {
        "id": 2,
        "name": "STAGE 3: IRON GAUNTLET",
        "stars": "★★★",
        "biome": "volcanic",
        "desc": "Fast tight zigzag! High pressure, rapid waves.",
        "goal_wave": 20,
        "start_gold": 230,
        "waypoints": [(0, 9), (3, 9), (3, 2), (7, 2), (7, 9), (11, 9), (11, 2), (15, 2), (15, 8), (19, 8)],
    },
]

PERK_DEFS = [
    {"id": "start_gold",      "name": "TREASURY",          "cost": 1, "desc": "+25 Starting Gold every run"},
    {"id": "tower_range",     "name": "EAGLE EYE",         "cost": 2, "desc": "+8% Range for all towers"},
    {"id": "spell_cd",        "name": "ARCANE FLOW",       "cost": 2, "desc": "-15% Spell Cooldowns"},
    {"id": "bastion_armor",   "name": "IRON KEEP",         "cost": 2, "desc": "+5 Max Bastion HP"},
    {"id": "bounty",          "name": "BOUNTY HUNTER",     "cost": 2, "desc": "+10% Kill Gold"},
    {"id": "crit_mastery",    "name": "KEEN STRIKES",      "cost": 2, "desc": "+6% Global Crit Chance"},
    {"id": "evo_discount",    "name": "MASTER BLUEPRINTS", "cost": 2, "desc": "-15% Lv.5 Evolution Cost"},
    {"id": "mine_efficiency", "name": "DEEP VEINS",        "cost": 2, "desc": "+25% Gold Mine & Wave Bonus"},
    {"id": "fast_start",      "name": "ROYAL GUARD",       "cost": 3, "desc": "Start every run with Keep Bows Lv.1"},
]

ACHIEVEMENT_DEFS = [
    {"id": "quartermaster",    "name": "QUARTERMASTER",     "desc": "Defeat 25 enemies",                  "reward": 1, "stat": "total_kills",         "target": 25},
    {"id": "undead_slayer",    "name": "UNDEAD SLAYER",     "desc": "Defeat 500 enemies",                 "reward": 2, "stat": "total_kills",         "target": 500},
    {"id": "full_battery",     "name": "FULL BATTERY",      "desc": "Deploy 5 towers in one run",         "reward": 1, "stat": None,                  "target": 5},
    {"id": "high_roller",      "name": "HIGH ROLLER",       "desc": "Reach 5,000 score in a run",         "reward": 1, "stat": None,                  "target": 5000},
    {"id": "arcade_legend",    "name": "ARCADE LEGEND",     "desc": "Reach 25,000 score in a run",        "reward": 2, "stat": None,                  "target": 25000},
    {"id": "hold_the_line",    "name": "HOLD THE LINE",     "desc": "Survive Wave 10",                    "reward": 1, "stat": None,                  "target": 10},
    {"id": "endless_survivor", "name": "ENDLESS SURVIVOR",  "desc": "Reach Wave 25",                      "reward": 2, "stat": None,                  "target": 25},
    {"id": "boss_hunter",      "name": "BOSS HUNTER",       "desc": "Slay 5 Boss Titans",                 "reward": 2, "stat": "bosses_slain",        "target": 5},
    {"id": "master_architect", "name": "MASTER ARCHITECT",  "desc": "Unlock 3 Lv.5 Evolutions",           "reward": 1, "stat": "evolutions_unlocked", "target": 3},
    {"id": "untouchable",      "name": "UNTOUCHABLE",       "desc": "Clear 5 Perfect Waves",              "reward": 1, "stat": "perfect_waves",       "target": 5},
    {"id": "stage_clear",      "name": "ROAD WARDEN",       "desc": "Clear any stage",                    "reward": 1, "stat": None,                  "target": 1},
    {"id": "grand_marshal",    "name": "GRAND MARSHAL",     "desc": "Earn Gold Medal on all 3 stages",    "reward": 3, "stat": None,                  "target": 3},
    {"id": "daredevil",        "name": "DAREDEVIL",         "desc": "Clear a stage with a Mutator active","reward": 2, "stat": "mutator_clears",      "target": 1},
]

MUTATOR_DEFS = [
    {"id": "armored", "name": "ARMORED",    "mult": 0.25, "desc": "+35% Enemy HP (+25% Score)"},
    {"id": "turbo",   "name": "TURBO",      "mult": 0.25, "desc": "+30% Enemy Speed (+25% Score)"},
    {"id": "nosell",  "name": "NO SELLING", "mult": 0.30, "desc": "Cannot sell towers (+30% Score)"},
]

MEDAL_STARS = {"BRONZE": 1, "SILVER": 2, "GOLD": 3}

TOWER_DEFS = {
    "archer": {
        "name": "ARCHER", "cost": 50, "color": PAL_BLUE, "accent": PAL_CYAN,
        "range": 150, "damage": 18, "fire_rate": 1.85, "proj_speed": 470,
        "splash": 0, "slow": 0.0,
        "desc": "Fast single-target arrows. Hits air (Bats)."
    },
    "cannon": {
        "name": "CANNON", "cost": 90, "color": PAL_PINK, "accent": PAL_GOLD,
        "range": 135, "damage": 44, "fire_rate": 0.78, "proj_speed": 310,
        "splash": 64, "slow": 0.0,
        "desc": "Heavy splash shells. Ground targets only."
    },
    "frost": {
        "name": "FROST", "cost": 75, "color": PAL_CYAN, "accent": "#ffffff",
        "range": 130, "damage": 12, "fire_rate": 1.25, "proj_speed": 370,
        "splash": 50, "slow": 0.45,
        "desc": "Chills & slows enemies in an area."
    },
    "sniper": {
        "name": "LASER", "cost": 120, "color": PAL_PURPLE, "accent": "#ffffff",
        "range": 250, "damage": 90, "fire_rate": 0.6, "proj_speed": 0,
        "splash": 0, "slow": 0.0,
        "desc": "Long-range instant beam. High single-target DPS."
    },
    "alchemist": {
        "name": "ALCHEMIST", "cost": 85, "color": PAL_LIME, "accent": PAL_GREEN,
        "range": 140, "damage": 14, "fire_rate": 1.05, "proj_speed": 340,
        "splash": 52, "slow": 0.0, "poison_dps": 14.0, "poison_dur": 4.0,
        "desc": "Acid splash + Poison DoT (melts Knight shields)."
    },
}

EVO_DEFS = {
    "archer": [
        ("multishot", "MULTISHOT", 160, "3x Arrows"),
        ("marksman",  "MARKSMAN",  160, "+RNG/CRIT/DMG"),
    ],
    "cannon": [
        ("mortar", "MEGA MORTAR", 180, "+Splash & Stun"),
        ("flak",   "FLAK TURRET", 180, "+90% Fire Rate"),
    ],
    "frost": [
        ("permachill", "PERMA-CHILL", 160, "65% Slow + Hits Bats"),
        ("shatter",    "ICE SHATTER", 160, "Slowed +30% DMG"),
    ],
    "sniper": [
        ("chain",    "CHAIN BEAM", 200, "Bounces 2x"),
        ("meltdown", "MELTDOWN",   200, "Ramps Target DMG"),
    ],
    "alchemist": [
        ("plague", "PLAGUE BREW",   170, "2x Poison + Big Splash"),
        ("beacon", "WAR ALCHEMIST", 170, "+22% SPD Aura Nearby"),
    ],
}

ENEMY_DEFS = {
    "scout":   {"name": "Runner",   "hp": 45,   "speed": 98,  "reward": 10,  "color": "#fee761", "radius": 11, "note": "Fast flanker."},
    "soldier": {"name": "Zombie",   "hp": 95,   "speed": 66,  "reward": 14,  "color": PAL_RED,   "radius": 14, "note": "Standard undead."},
    "tank":    {"name": "Brute",    "hp": 265,  "speed": 42,  "reward": 28,  "color": "#94b0c2", "radius": 17, "note": "High HP armored walker."},
    "swarm":   {"name": "Crawler",  "hp": 28,   "speed": 118, "reward": 6,   "color": PAL_LIME,  "radius": 9,  "note": "Tiny, fast, comes in packs."},
    "bat":     {"name": "Bat",      "hp": 62,   "speed": 122, "reward": 13,  "color": PAL_PURPLE,"radius": 12, "note": "Flying! Immune to Frost slow unless Perma-Chill."},
    "necro":   {"name": "Necro",    "hp": 145,  "speed": 52,  "reward": 26,  "color": PAL_CYAN,  "radius": 15, "note": "Summons 2 Crawlers every 4.8s."},
    "knight":  {"name": "Knight",   "hp": 190,  "speed": 54,  "reward": 24,  "color": PAL_BLUE,  "radius": 15, "note": "Has rechargeable-like energy shield."},
    "boss":    {"name": "Titan",    "hp": 1050, "speed": 34,  "reward": 140, "color": PAL_PURPLE,"radius": 21, "note": "Every 5 waves. War Cry hastes allies & stuns nearest tower."},
}

BOSS_NAMES = ["IRON GOLEM", "DREAD KNIGHT", "CYBER WYRM", "ABYSS TITAN", "OMEGA REX"]
TARGET_MODES = ["First", "Strongest", "Closest", "Weakest", "Air First", "Last"]

HERO_DEFS = {
    "paladin": {
        "name": "SIR GIDEON",
        "title": "Paladin",
        "color": PAL_GOLD,
        "range": 95,
        "damage": 34,
        "fire_rate": 1.15,
        "active_name": "DIVINE SLAM",
        "active_cd": 16.0,
        "desc": "Shockwave cleave (3x targets). [R] Stuns & heals +1 HP.",
    },
    "ranger": {
        "name": "VEX",
        "title": "Arcane Ranger",
        "color": PAL_LIME,
        "range": 210,
        "damage": 28,
        "fire_rate": 1.65,
        "active_name": "ARROW STORM",
        "active_cd": 14.0,
        "desc": "Long-range arcane bolts. [R] Fires 8 rapid bolts.",
    },
}
