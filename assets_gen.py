import math
import os
import struct
import wave
from PIL import Image, ImageEnhance

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
KENNEY_DIR = os.path.join(ASSETS_DIR, "kenney_td")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")
os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(SFX_DIR, exist_ok=True)


def save_pixel_art(name: str, grid: list[str], palette: dict[str, tuple[int, int, int, int]], size: int = 48):
    h = len(grid)
    w = len(grid[0])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette:
                px[x, y] = palette[ch]
    img = img.resize((size, size), Image.NEAREST)
    img.save(os.path.join(ASSETS_DIR, f"{name}.png"))


def save_ice_variant(name: str):
    path = os.path.join(ASSETS_DIR, f"{name}.png")
    if not os.path.exists(path):
        return
    img = Image.open(path).convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 0:
                px[x, y] = (min(255, int(r * 0.4 + 55)), min(255, int(g * 0.72 + 80)), 255, a)
    img.save(os.path.join(ASSETS_DIR, f"{name}_ice.png"))


def pixelate_and_tint(img: Image.Image, pixel_res: int, final_size: int, tint_rgb: tuple[float, float, float] | None = None) -> Image.Image:
    # Downscale to retro resolution then upscale nearest-neighbor for authentic 90s pixel look
    small = img.convert("RGBA").resize((pixel_res, pixel_res), Image.BILINEAR)
    px = small.load()
    for y in range(pixel_res):
        for x in range(pixel_res):
            r, g, b, a = px[x, y]
            if a < 90:
                px[x, y] = (0, 0, 0, 0)
            else:
                if tint_rgb:
                    r = min(255, int(r * tint_rgb[0]))
                    g = min(255, int(g * tint_rgb[1]))
                    b = min(255, int(b * tint_rgb[2]))
                # Slight 16-bit color quantization
                r = (r // 16) * 16
                g = (g // 16) * 16
                b = (b // 16) * 16
                px[x, y] = (r, g, b, 255)
    return small.resize((final_size, final_size), Image.NEAREST)


def build_kenney_towers():
    """Use downloaded CC0 Kenney Tower Defense sprites, pixelated to 90s 16-bit style."""
    specs = {
        "archer": ("towerDefense_tile180.png", "towerDefense_tile249.png", (0.85, 1.05, 1.35), (0.65, 0.95, 1.4)),
        "cannon": ("towerDefense_tile181.png", "towerDefense_tile250.png", (1.1, 0.9, 0.75), (1.35, 0.82, 0.55)),
        "frost":     ("towerDefense_tile182.png", "towerDefense_tile205.png", (0.75, 1.15, 1.35), (0.65, 1.25, 1.5)),
        "sniper":    ("towerDefense_tile180.png", "towerDefense_tile206.png", (1.05, 0.75, 1.3), (1.25, 0.7, 1.45)),
        "alchemist": ("towerDefense_tile183.png", "towerDefense_tile245.png", (0.75, 1.25, 0.75), (0.75, 1.45, 0.65)),
    }
    for t_type, (base_file, tur_file, base_tint, tur_tint) in specs.items():
        base_path = os.path.join(KENNEY_DIR, base_file)
        tur_path = os.path.join(KENNEY_DIR, tur_file)
        if os.path.exists(base_path) and os.path.exists(tur_path):
            base_im = pixelate_and_tint(Image.open(base_path), 22, 46, base_tint)
            base_im.save(os.path.join(ASSETS_DIR, f"tower_base_{t_type}.png"))

            # Kenney turrets point UP (-90 deg). Rotate -90 deg so index 0 points RIGHT (0 rad)
            raw_tur = Image.open(tur_path).convert("RGBA").rotate(-90, expand=False)
            for idx in range(16):
                deg = -idx * (360.0 / 16.0)
                rot = raw_tur.rotate(deg, resample=Image.BILINEAR)
                retro_tur = pixelate_and_tint(rot, 24, 46, tur_tint)
                retro_tur.save(os.path.join(ASSETS_DIR, f"turret_{t_type}_{idx}.png"))


def generate_sfx(filename: str, duration: float, freq_start: float, freq_end: float, waveform: str = "square", volume: float = 0.25):
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    path = os.path.join(SFX_DIR, filename)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        phase = 0.0
        for i in range(n_samples):
            t = i / n_samples
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            env = (1.0 - t) ** 1.4
            if waveform == "square":
                val = 1.0 if math.sin(phase) >= 0 else -1.0
            elif waveform == "saw":
                val = ((phase / math.pi) % 2.0) - 1.0
            elif waveform == "noise":
                val = 1.0 if ((i * 1103515245 + 12345) >> 16) & 1 else -1.0
            else:
                val = math.sin(phase)
            sample = max(-32767, min(32767, int(val * env * volume * 32767)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def _midi_to_hz(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def generate_chiptune_bgm(filename: str, bpm: float, lead_notes: list[int], bass_notes: list[int], step_beats: float = 0.5, volume: float = 0.14):
    sample_rate = 22050
    step_dur = (60.0 / bpm) * step_beats
    n_steps = len(lead_notes)
    total_samples = int(n_steps * step_dur * sample_rate)
    samples_per_step = max(1, total_samples // n_steps)
    path = os.path.join(SFX_DIR, filename)
    with wave.open(path, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        p_lead = 0.0
        p_bass = 0.0
        for idx in range(n_steps):
            ln = lead_notes[idx]
            bn = bass_notes[idx % len(bass_notes)]
            f_lead = _midi_to_hz(ln) if ln > 0 else 0.0
            f_bass = _midi_to_hz(bn) if bn > 0 else 0.0
            for j in range(samples_per_step):
                local_t = j / samples_per_step
                val = 0.0
                if f_lead > 0:
                    p_lead += 2.0 * math.pi * f_lead / sample_rate
                    sq = 1.0 if (p_lead % (2.0 * math.pi)) < 1.8 else -1.0
                    env = max(0.15, 1.0 - local_t * 0.75)
                    val += sq * env * 0.55
                if f_bass > 0:
                    p_bass += 2.0 * math.pi * f_bass / sample_rate
                    tri = 2.0 * abs(2.0 * ((p_bass / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
                    val += tri * 0.65
                sample = max(-32767, min(32767, int(val * volume * 32767)))
                frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def generate_all():
    # --- 1. Terrain Tiles (16x16 -> 48x48) ---
    grass_pal = {
        "g": (36, 108, 60, 255),
        "d": (26, 82, 46, 255),
        "m": (44, 126, 70, 255),
        "l": (64, 158, 86, 255),
        "y": (255, 205, 117, 255),
        "w": (244, 244, 244, 255),
    }
    grass_1 = [
        "gggggmgggggggggg",
        "gglggmgggdgggggg",
        "ggmggggggggglggg",
        "gggdggggmmgggggg",
        "gggggggglggggdgg",
        "glggggggggggmggg",
        "ggggdggmggglgggg",
        "gggggggggggggggg",
        "gggmglgggdgggggg",
        "gggggggggggglggg",
        "ggdggggmmggggggg",
        "gggggglgggggdggg",
        "glggggggggggggmg",
        "ggggggggdggmglgg",
        "ggggdggggggggggg",
        "gggggmgggggggggg",
    ]
    grass_2 = [
        "ggggggggmggggggg",
        "ggdggggglggggggg",
        "ggggmggggggggdgg",
        "ggglggggggywgggg",
        "ggggggggdgggglgg",
        "gdggggggggmggggg",
        "gggglggmgggdgggg",
        "gggggggggggggggg",
        "ggggdggglggggmgg",
        "ggmggggggggggdgg",
        "gglggggggggggggg",
        "ggggggdggggglggg",
        "gdyggggggmgggggg",
        "gggggggglggggdgg",
        "gggglggggggmgggg",
        "gggggggggggggggg",
    ]
    save_pixel_art("tile_grass_1", grass_1, grass_pal, 48)
    save_pixel_art("tile_grass_2", grass_2, grass_pal, 48)

    path_pal = {
        "d": (58, 38, 46, 255),
        "b": (106, 62, 56, 255),
        "s": (156, 102, 72, 255),
        "h": (196, 140, 96, 255),
    }
    path_grid = [
        "dbbbbbbbbbbbbbbd",
        "dhhhhbbdhhhhbbbd",
        "dhsssbdhssssssbd",
        "dssssbdhssssssbd",
        "dbbbbddbbbbbbbbd",
        "dhhbbdhhhhhhbbbd",
        "dhsbdhsssssshsbd",
        "dssbdhsssssshsbd",
        "dbbbddbbbbbbbbbd",
        "dhhhhhhbbdhhhhbd",
        "dhsssssbdhssssbd",
        "dssssssbdhssssbd",
        "dbbbbbbbdbbbbbbd",
        "dhhhbbhhhhhbbbbd",
        "dhssbdsssssbbbbd",
        "dbbbbbbbbbbbbbbd",
    ]
    save_pixel_art("tile_path", path_grid, path_pal, 48)

    gold_pal = dict(grass_pal, **{"o": (26, 28, 44, 255), "a": (247, 118, 34, 255), "y": (254, 231, 97, 255), "w": (255, 255, 255, 255)})
    gold_grid = [
        "gggggggggggggggg",
        "gggggggggggggggg",
        "ggggggoooooggggg",
        "gggggoyyywoggggg",
        "ggggoyyyyyyogggg",
        "ggggoyyaayyogggg",
        "ggggoyyooayogggg",
        "gggggoyyyogggggg",
        "ggggggoooogggggg",
        "gggggggggggggggg",
        "ggggooyyoooggggg",
        "gggooyyywyoogggg",
        "gggooyaaayoogggg",
        "ggggoooooooogggg",
        "gggggggggggggggg",
        "gggggggggggggggg",
    ]
    save_pixel_art("tile_gold", gold_grid, gold_pal, 48)

    shrine_pal = dict(grass_pal, **{"o": (26, 28, 44, 255), "c": (65, 166, 246, 255), "b": (115, 239, 247, 255), "w": (255, 255, 255, 255)})
    shrine_grid = [
        "gggggggggggggggg",
        "gggggggooogggggg",
        "ggggggobwogggggg",
        "gggggobbbogggggg",
        "gggggobccogggggg",
        "ggggggocoggggggg",
        "gggoooccccoooggg",
        "ggocccccccccbogg",
        "ggobccwwwwccbogg",
        "ggocccccccccbogg",
        "gggoooccccoooggg",
        "ggggggocoggggggg",
        "gggggobccogggggg",
        "gggggobbbogggggg",
        "ggggggoooogggggg",
        "gggggggggggggggg",
    ]
    save_pixel_art("tile_shrine", shrine_grid, shrine_pal, 48)

    rock_pal = dict(grass_pal, **{"o": (26, 28, 44, 255), "k": (90, 105, 136, 255), "s": (139, 155, 180, 255), "w": (192, 203, 220, 255), "r": (58, 68, 102, 255)})
    rock_grid = [
        "gggggggggggggggg",
        "gggggggggggggggg",
        "gggggooooooggggg",
        "gggoowwwwwsogggg",
        "ggowwsssssskoggg",
        "gowwsssssssskogg",
        "gowsssskkkssskgg",
        "gossskkkkkkkskgg",
        "goskkkkkkkkrrkgg",
        "gookkkkkrrrrrogg",
        "ggookkrrrrrroogg",
        "gggooooooooorggg",
        "gggggggggggggggg",
        "gggggggggggggggg",
        "gggggggggggggggg",
        "gggggggggggggggg",
    ]
    save_pixel_art("tile_rock", rock_grid, rock_pal, 48)

    # --- 2. Spawn Portal & Bastion Keep ---
    portal_pal = {"o": (26, 28, 44, 255), "p": (93, 39, 93, 255), "m": (177, 62, 83, 255), "g": (167, 240, 112, 255), "c": (56, 183, 100, 255)}
    portal_grid = [
        "....oooooooo....",
        "..ooppppppppoo..",
        ".opppccccccpppo.",
        ".oppccggggccppo.",
        "oppcggoooooggcpo",
        "oppcgommmmogccpo",
        "oppcgomggmogccpo",
        "oppcgomggmogccpo",
        "oppcgommmmogccpo",
        "oppcggoooooggcpo",
        ".oppccggggccppo.",
        ".opppccccccpppo.",
        "..ooppppppppoo..",
        "....oooooooo....",
        "................",
        "................",
    ]
    save_pixel_art("spawn_portal", portal_grid, portal_pal, 48)
    portal_grid_1 = [
        "....oooooooo....",
        "..ooppppppppoo..",
        ".opppggggggpppo.",
        ".oppggccccggppo.",
        "oppgcoooooocgcpo",
        "oppgcomggmogccpo",
        "oppgcommmmogccpo",
        "oppgcommmmogccpo",
        "oppgcomggmogccpo",
        "oppgcoooooocgcpo",
        ".oppggccccggppo.",
        ".opppggggggpppo.",
        "..ooppppppppoo..",
        "....oooooooo....",
        "................",
        "................",
    ]
    save_pixel_art("spawn_portal_0", portal_grid, portal_pal, 48)
    save_pixel_art("spawn_portal_1", portal_grid_1, portal_pal, 48)

    castle_pal = {
        "o": (26, 28, 44, 255), "s": (139, 155, 180, 255), "l": (192, 203, 220, 255),
        "d": (90, 105, 136, 255), "r": (177, 62, 83, 255), "y": (255, 205, 117, 255), "w": (115, 62, 57, 255),
    }
    castle_grid = [
        "oo.oo.oooo.oo.oo",
        "oloololllloololo",
        "osssssssssssssso",
        "oddddddddddddddo",
        "osllssssssllssso",
        "osssssssssssssso",
        "odddddoooodddddo",
        "ossssowyywosssso",
        "ossssowwwwosssso",
        "oddddowwwwoddddo",
        "osssllwwwwllssso",
        "osssrrwwwwrrssso",
        "odddrrwwwwrrdddo",
        "osssrrwwwwrrssso",
        "oooooooooooooooo",
        "................",
    ]
    castle_grid_1 = [
        "oo.oo.oooo.oo.oo",
        "oloololllloololo",
        "osssssssssssssso",
        "oddddddddddddddo",
        "osllssssssllssso",
        "osssssssssssssso",
        "odddddoooodddddo",
        "ossssowyywosssso",
        "ossssowwwwosssso",
        "oddddowwwwoddddo",
        "osssllwwwwllssso",
        "osssyywwwwyyssso",
        "odddrrwwwwrrdddo",
        "osssyywwwwyyssso",
        "oooooooooooooooo",
        "................",
    ]
    save_pixel_art("bastion_keep", castle_grid, castle_pal, 48)
    save_pixel_art("bastion_keep_0", castle_grid, castle_pal, 48)
    save_pixel_art("bastion_keep_1", castle_grid_1, castle_pal, 48)

    # --- 3. Upgraded CC0 Kenney Tower Assets ---
    build_kenney_towers()

    # --- 4. Animated Walking Zombie Sprites (2 Frames each + Ice Variants) ---
    # Scout Zombie (Runner - green skin, torn yellow shirt, alternating legs)
    scout_pal = {"o": (26, 28, 44, 255), "z": (114, 203, 89, 255), "d": (56, 138, 62, 255), "y": (254, 231, 97, 255), "e": (244, 63, 94, 255), "p": (71, 85, 105, 255)}
    scout_0 = [
        ".....oooooo.....",
        "....ozzzzzzo....",
        "....ozezzezo....",
        "....ozddddzo....",
        "..oooyyyyyyooo..",
        ".ozzdyyyyyydzzo.",
        "..oooyyyyyyooo..",
        ".....oppppo.....",
        "....oppooppo....",
        "...oppo..oppo...",
        "...ooo....ooo...",
        "................",
    ]
    scout_1 = [
        "................",
        ".....oooooo.....",
        "....ozzzzzzo....",
        "....ozezzezo....",
        "....ozddddzo....",
        "..oooyyyyyyooo..",
        ".ozzdyyyyyydzzo.",
        "..oooyyyyyyooo..",
        ".....oppppo.....",
        "....oppooppo....",
        "....oppo.oppo...",
        "....ooo...ooo...",
    ]
    save_pixel_art("enemy_scout_0", [r.ljust(16, ".") for r in scout_0] + ["."*16]*4, scout_pal, 34)
    save_pixel_art("enemy_scout_1", [r.ljust(16, ".") for r in scout_1] + ["."*16]*4, scout_pal, 34)

    # Soldier Zombie (Walker - zombie green head, red tattered armor, reaching arms)
    sol_pal = {"o": (26, 28, 44, 255), "z": (98, 186, 86, 255), "r": (177, 62, 83, 255), "h": (239, 125, 87, 255), "e": (254, 231, 97, 255), "b": (58, 68, 102, 255)}
    sol_0 = [
        ".....oooooo.....",
        "....ozzzzzzo....",
        "....ozezzezo....",
        "....ozzzzzzo....",
        "..ooorrrrrrooo..",
        ".ozzoorhhroozzo.",
        "....oorrrroo....",
        ".....orrrro.....",
        "....obboobbo....",
        "...obbo..obbo...",
        "...ooo....ooo...",
        "................",
    ]
    sol_1 = [
        "................",
        ".....oooooo.....",
        "....ozzzzzzo....",
        "....ozezzezo....",
        "....ozzzzzzo....",
        ".oooorrrrrrooo..",
        "ozzoorrhhroozzo.",
        "....oorrrroo....",
        ".....orrrro.....",
        ".....obboobbo...",
        ".....obbo.obbo..",
        ".....ooo...ooo..",
    ]
    save_pixel_art("enemy_soldier_0", sol_0 + ["."*16]*4, sol_pal, 38)
    save_pixel_art("enemy_soldier_1", sol_1 + ["."*16]*4, sol_pal, 38)

    # Tank Zombie (Armored Brute - heavy steel shoulder pads, stomping walk)
    tank_pal = {"o": (26, 28, 44, 255), "z": (82, 152, 74, 255), "g": (90, 105, 136, 255), "l": (192, 203, 220, 255), "r": (244, 63, 94, 255)}
    tank_0 = [
        "....oooooooo....",
        "...ozzzzzzzzo...",
        "...ozzrzzrzzo...",
        ".ooollllllllooo.",
        "olggoggggggogglo",
        "ogggoggggggogggo",
        "ozzzoggggggozzzo",
        ".ooooggggggoooo.",
        "....oggoogg.....",
        "...oggo..oggo...",
        "...ooo....ooo...",
        "................",
    ]
    tank_1 = [
        "................",
        "....oooooooo....",
        "...ozzzzzzzzo...",
        "...ozzrzzrzzo...",
        ".ooollllllllooo.",
        "olggoggggggogglo",
        "ogggoggggggogggo",
        "ozzzoggggggozzzo",
        ".ooooggggggoooo.",
        ".....oggooggo...",
        "....oggo..oggo..",
        "....ooo....ooo..",
    ]
    tank_0[8] = "....oggooggo...."
    save_pixel_art("enemy_tank_0", tank_0 + ["."*16]*4, tank_pal, 44)
    save_pixel_art("enemy_tank_1", tank_1 + ["."*16]*4, tank_pal, 44)

    # Swarm Crawler (Tiny fast ghoul)
    swarm_pal = {"o": (26, 28, 44, 255), "l": (167, 240, 112, 255), "g": (56, 183, 100, 255), "r": (244, 63, 94, 255)}
    swarm_0 = [
        "................",
        "......oooo......",
        ".....ollllo.....",
        "....olroorlo....",
        "....olgggglo....",
        "...ooggggggoo...",
        "...oo.oooo.oo...",
        "..oo........oo..",
        "................",
    ]
    swarm_1 = [
        "................",
        "................",
        "......oooo......",
        ".....ollllo.....",
        "....olroorlo....",
        "....olgggglo....",
        "...ooggggggoo...",
        "....oo....oo....",
        "................",
    ]
    save_pixel_art("enemy_swarm_0", swarm_0 + ["."*16]*7, swarm_pal, 28)
    save_pixel_art("enemy_swarm_1", swarm_1 + ["."*16]*7, swarm_pal, 28)

    # Boss Zombie Titan (Horned Necro-Golem stomping)
    boss_pal = {"o": (26, 28, 44, 255), "p": (168, 42, 168, 255), "g": (255, 205, 117, 255), "r": (244, 63, 94, 255), "z": (98, 186, 86, 255)}
    boss_0 = [
        ".oo..........oo.",
        ".ogo........ogo.",
        "..ogooooooooogo.",
        "..opzzpzzpzzppo.",
        "..opzrrppzrrppo.",
        ".oopppppppppppoo",
        "opppggggggggpppo",
        "ozzzppppppppzzzo",
        ".ooopppoopppooo.",
        "...oppp..pppo...",
        "..opppo..opppo..",
        "..oooo....oooo..",
    ]
    boss_1 = [
        "................",
        ".oo..........oo.",
        ".ogo........ogo.",
        "..ogooooooooogo.",
        "..opzzpzzpzzppo.",
        "..opzrrppzrrppo.",
        ".oopppppppppppoo",
        "opppggggggggpppo",
        "ozzzppppppppzzzo",
        ".ooopppoopppooo.",
        "....oppp.pppo...",
        "....oooo.oooo...",
    ]
    save_pixel_art("enemy_boss_0", boss_0 + ["."*16]*4, boss_pal, 50)
    save_pixel_art("enemy_boss_1", boss_1 + ["."*16]*4, boss_pal, 50)

    for ename in ["scout", "soldier", "tank", "swarm", "boss"]:
        save_ice_variant(f"enemy_{ename}_0")
        save_ice_variant(f"enemy_{ename}_1")

    # Necromancer (hooded dark mage with glowing cyan staff)
    necro_pal = {"o": (26, 28, 44, 255), "p": (93, 39, 93, 255), "v": (168, 85, 247, 255), "c": (115, 239, 247, 255), "z": (114, 203, 89, 255), "w": (115, 62, 57, 255)}
    necro_0 = [
        ".....oooooo.....",
        "....oppppppo....",
        "...opvvvvvvpo...",
        "...opvoooovpo...",
        "...opozcczopo...",
        "...oppppppppo...",
        "..oowpppppppo...",
        "..ocwoppppppo...",
        "..oowoppppppo...",
        "....oppp..ppo...",
        "....opp....pp...",
        "....ooo....oo...",
    ]
    necro_1 = [
        "................",
        ".....oooooo.....",
        "....oppppppo....",
        "...opvvvvvvpo...",
        "...opvoooovpo...",
        "...opozcczopo...",
        "..ocwoppppppo...",
        "..oowoppppppo...",
        "....ooppppppo...",
        "....oppp..ppo...",
        ".....opp..pp....",
        ".....ooo..oo....",
    ]
    save_pixel_art("enemy_necro_0", necro_0 + ["."*16]*4, necro_pal, 40)
    save_pixel_art("enemy_necro_1", necro_1 + ["."*16]*4, necro_pal, 40)

    # Flying Bat (2-frame flapping wings)
    bat_pal = {"o": (26, 28, 44, 255), "d": (58, 68, 102, 255), "p": (148, 82, 165, 255), "r": (244, 63, 94, 255)}
    bat_0 = [
        "................",
        ".oo..........oo.",
        "oppo........oppo",
        "opppo..oo..opppo",
        ".opppooppoooppo.",
        "..oppppppppppo..",
        "...opprppprpo...",
        "....oppppppo....",
        ".....oooooo.....",
    ]
    bat_1 = [
        "................",
        "................",
        ".....oooooo.....",
        "....oppppppo....",
        "...opprppprpo...",
        "..ooppppppppoo..",
        ".opppooppoooppo.",
        "opppo..oo..opppo",
        ".ooo........ooo.",
    ]
    save_pixel_art("enemy_bat_0", bat_0 + ["."*16]*7, bat_pal, 34)
    save_pixel_art("enemy_bat_1", bat_1 + ["."*16]*7, bat_pal, 34)

    # Shielded Knight (steel helm + glowing blue shield)
    knight_pal = {"o": (26, 28, 44, 255), "s": (192, 203, 220, 255), "d": (90, 105, 136, 255), "b": (65, 166, 246, 255), "c": (115, 239, 247, 255), "r": (177, 62, 83, 255)}
    knight_0 = [
        ".....oooooo.....",
        "....orrrrrro....",
        "....osssssso....",
        "....osooooos....",
        "..oooddddddooo..",
        ".obbcoddddoosso.",
        ".obbcoddddoosso.",
        ".obbboddddooo...",
        "..oooossssoo....",
        "....oddo.oddo...",
        "....ooo...ooo...",
        "................",
    ]
    knight_1 = [
        "................",
        ".....oooooo.....",
        "....orrrrrro....",
        "....osssssso....",
        "....osooooos....",
        ".ooooddddddooo..",
        "obbcodddddoosso.",
        "obbcodddddoosso.",
        "obbbodddddooo...",
        "..oooossssoo....",
        ".....oddo.oddo..",
        ".....ooo...ooo..",
    ]
    save_pixel_art("enemy_knight_0", knight_0 + ["."*16]*4, knight_pal, 40)
    save_pixel_art("enemy_knight_1", knight_1 + ["."*16]*4, knight_pal, 40)

    for ename in ["necro", "bat", "knight"]:
        save_ice_variant(f"enemy_{ename}_0")
        save_ice_variant(f"enemy_{ename}_1")

    # --- 4b-hero. Hero / Commander Sprites (2 frames each) ---
    pal_pal = {"o": (26, 28, 44, 255), "g": (255, 205, 117, 255), "s": (192, 203, 220, 255), "r": (177, 62, 83, 255), "w": (255, 255, 255, 255), "b": (65, 166, 246, 255)}
    pal_0 = [
        ".....oooooo.....",
        "....oggggggo....",
        "...ogwwwwwwgo...",
        "...ogobbbobgo...",
        "..oorggggggroo..",
        ".orrggssssggrro.",
        ".orrgssssssgrro.",
        "....oggggggo....",
        "....osssssso....",
        "....oss..sso....",
        "....ooo..ooo....",
        "................",
    ]
    pal_1 = [
        "................",
        ".....oooooo.....",
        "....oggggggo....",
        "...ogwwwwwwgo...",
        "...ogobbbobgo...",
        ".ooorggggggrooo.",
        "orrrggssssggrrro",
        "....oggggggo....",
        "....osssssso....",
        ".....oss.sso....",
        ".....ooo.ooo....",
        "................",
    ]
    save_pixel_art("hero_paladin_0", pal_0 + ["."*16]*4, pal_pal, 42)
    save_pixel_art("hero_paladin_1", pal_1 + ["."*16]*4, pal_pal, 42)

    ran_pal = {"o": (26, 28, 44, 255), "e": (56, 183, 100, 255), "l": (167, 240, 112, 255), "c": (115, 239, 247, 255), "w": (162, 102, 70, 255), "d": (26, 84, 46, 255)}
    ran_0 = [
        ".....oooooo.....",
        "....oeeeeeeo....",
        "...oelllllleo...",
        "...oeocccocoe...",
        "..ooweeeeeewoo..",
        ".ocwoeeeeeeowco.",
        ".ocwoeddddeowco.",
        "....oeeeeeeo....",
        "....oddddddo....",
        "....odd..ddo....",
        "....ooo..ooo....",
        "................",
    ]
    ran_1 = [
        "................",
        ".....oooooo.....",
        "....oeeeeeeo....",
        "...oelllllleo...",
        "...oeocccocoe...",
        ".oooweeeeeewooo.",
        "occwoeddddeowcco",
        "....oeeeeeeo....",
        "....oddddddo....",
        ".....odd.ddo....",
        ".....ooo.ooo....",
        "................",
    ]
    save_pixel_art("hero_ranger_0", ran_0 + ["."*16]*4, ran_pal, 42)
    save_pixel_art("hero_ranger_1", ran_1 + ["."*16]*4, ran_pal, 42)

    # --- 4c. Optional CRT Scanline Overlay (960x576) ---
    crt = Image.new("RGBA", (960, 576), (0, 0, 0, 0))
    cpx = crt.load()
    for y in range(0, 576, 3):
        for x in range(960):
            cpx[x, y] = (10, 12, 20, 52)
    crt.save(os.path.join(ASSETS_DIR, "crt_overlay.png"))

    # --- 4b. 90s Retro Main Menu Backdrop (310x162 -> 1240x650 NEAREST) ---
    mw, mh = 310, 162
    menu_im = Image.new("RGBA", (mw, mh), (20, 22, 42, 255))
    mpx = menu_im.load()
    # Dithered 16-bit twilight sky
    sky_bands = [
        (18, 18, 44, 255),
        (28, 26, 66, 255),
        (44, 34, 88, 255),
        (76, 42, 98, 255),
        (124, 52, 92, 255),
        (178, 76, 82, 255),
    ]
    for y in range(118):
        band_f = (y / 118.0) * (len(sky_bands) - 1)
        idx = int(band_f)
        frac = band_f - idx
        use_next = ((x_d := 0) or True)
        for x in range(mw):
            c_idx = idx + (1 if (idx + 1 < len(sky_bands) and ((x + y) % 2 == 0 and frac > 0.35 or frac > 0.72)) else 0)
            mpx[x, y] = sky_bands[c_idx]

    # Pixel Moon with subtle halo
    mx, my = 252, 34
    for y in range(my - 18, my + 19):
        for x in range(mx - 18, mx + 19):
            if 0 <= x < mw and 0 <= y < mh:
                d2 = (x - mx) ** 2 + (y - my) ** 2
                if d2 <= 169:
                    mpx[x, y] = (255, 224, 150, 255) if (x - mx + 3) ** 2 + (y - my + 2) ** 2 > 110 else (255, 248, 215, 255)
                elif d2 <= 289 and (x + y) % 2 == 0:
                    r0, g0, b0, _ = mpx[x, y]
                    mpx[x, y] = (min(255, r0 + 18), min(255, g0 + 14), min(255, b0 + 22), 255)

    # Far & Mid mountain ranges
    for x in range(mw):
        mh_y = 80 + int(14 * math.sin(x * 0.032) + 7 * math.cos(x * 0.085))
        for y in range(mh_y, 126):
            mpx[x, y] = (46, 38, 78, 255)
        mh_y2 = 94 + int(9 * math.sin(x * 0.055 + 1.4) + 5 * math.cos(x * 0.12))
        for y in range(mh_y2, 126):
            mpx[x, y] = (30, 28, 56, 255)

    # Midground dark forest ridge with pine tips
    for x in range(mw):
        pine = 4 if (x % 7 in (2, 3)) else (2 if (x % 7 in (1, 4)) else 0)
        fh_y = 107 + int(4 * math.sin(x * 0.11 + 1.2)) - pine
        for y in range(fh_y, 128):
            mpx[x, y] = (20, 44, 40, 255)

    # Silhouette Castle Keep on Left & Watchtower on Right
    def fill_rect(x1, y1, x2, y2, col):
        for yy in range(max(0, y1), min(mh, y2)):
            for xx in range(max(0, x1), min(mw, x2)):
                mpx[xx, yy] = col

    castle_col = (24, 24, 42, 255)
    brick_hi = (44, 48, 80, 255)
    # Left fortress
    fill_rect(14, 62, 66, 128, castle_col)
    fill_rect(22, 46, 58, 64, castle_col)
    for bx in range(14, 66, 6):
        fill_rect(bx, 58, bx + 4, 62, castle_col)
    for bx in range(22, 58, 6):
        fill_rect(bx, 42, bx + 4, 46, castle_col)
    fill_rect(18, 68, 24, 126, brick_hi)
    # Castle banner
    fill_rect(38, 30, 40, 46, (148, 176, 194, 255))
    fill_rect(40, 31, 49, 37, (177, 62, 83, 255))
    # Glowing castle windows & torches
    fill_rect(30, 52, 34, 57, (255, 205, 117, 255))
    fill_rect(44, 52, 48, 57, (255, 205, 117, 255))
    fill_rect(36, 76, 42, 84, (239, 125, 87, 255))
    fill_rect(18, 55, 20, 58, (255, 231, 97, 255))
    fill_rect(60, 55, 62, 58, (255, 231, 97, 255))

    # Right watchtower
    fill_rect(256, 68, 294, 128, castle_col)
    fill_rect(262, 54, 288, 70, castle_col)
    for bx in range(262, 288, 6):
        fill_rect(bx, 50, bx + 4, 54, castle_col)
    fill_rect(274, 40, 276, 54, (148, 176, 194, 255))
    fill_rect(276, 41, 284, 46, (65, 166, 246, 255))
    fill_rect(272, 62, 278, 68, (115, 239, 247, 255))
    fill_rect(272, 82, 278, 90, (255, 205, 117, 255))

    # Ground & cobblestone road at bottom
    fill_rect(0, 126, mw, 134, (32, 88, 50, 255))
    fill_rect(0, 134, mw, 154, (115, 62, 57, 255))
    for x in range(0, mw, 10):
        fill_rect(x + 1, 136, x + 8, 142, (162, 102, 70, 255))
        fill_rect((x + 5) % mw, 144, min(mw, (x + 5) % mw + 7), 151, (142, 84, 58, 255))
    fill_rect(0, 154, mw, mh, (26, 28, 44, 255))

    menu_im.resize((1238, 650), Image.NEAREST).save(os.path.join(ASSETS_DIR, "menu_bg.png"))

    # --- 5. Retro Chiptune WAV Sound Effects & Looping BGM ---
    generate_sfx("shoot.wav", 0.07, 680, 240, "square", 0.16)
    generate_sfx("boom.wav", 0.16, 180, 48, "noise", 0.25)
    generate_sfx("laser.wav", 0.11, 1100, 320, "saw", 0.18)
    generate_sfx("frost.wav", 0.10, 520, 880, "sine", 0.16)
    generate_sfx("build.wav", 0.11, 330, 660, "square", 0.20)
    generate_sfx("wave.wav", 0.24, 220, 520, "square", 0.22)
    generate_sfx("skill.wav", 0.28, 880, 140, "saw", 0.24)
    generate_sfx("hurt.wav", 0.18, 160, 70, "square", 0.24)
    generate_sfx("victory.wav", 0.45, 440, 880, "square", 0.22)
    generate_sfx("boss.wav", 0.38, 140, 65, "saw", 0.24)

    # 90s Chiptune Title Theme (Am -> F -> G -> Em heroic loop)
    title_lead = [
        69, 72, 76, 72, 79, 76, 72, 69,
        65, 69, 72, 69, 76, 72, 69, 65,
        67, 71, 74, 71, 79, 74, 71, 67,
        64, 67, 71, 74, 76, 74, 71, 67,
    ]
    title_bass = [
        45, 45, 57, 45, 45, 45, 57, 45,
        41, 41, 53, 41, 41, 41, 53, 41,
        43, 43, 55, 43, 43, 43, 55, 43,
        40, 40, 52, 40, 43, 43, 55, 43,
    ]
    generate_chiptune_bgm("bgm_title.wav", 128, title_lead, title_bass, 0.5, 0.11)

    # 90s Chiptune Battle Theme (driving fast action loop)
    battle_lead = [
        64, 0, 67, 71, 76, 0, 74, 71,
        72, 0, 71, 69, 67, 69, 71, 0,
        64, 0, 67, 71, 79, 0, 76, 74,
        72, 71, 69, 67, 66, 67, 71, 0,
    ]
    battle_bass = [
        40, 52, 40, 52, 40, 52, 40, 52,
        45, 57, 45, 57, 43, 55, 43, 55,
        40, 52, 40, 52, 40, 52, 40, 52,
        45, 57, 43, 55, 42, 54, 47, 59,
    ]
    generate_chiptune_bgm("bgm_battle.wav", 148, battle_lead, battle_bass, 0.5, 0.10)


if __name__ == "__main__":
    generate_all()
    print("Upgraded CC0 Kenney towers + walking zombie sprites generated in:", ASSETS_DIR)
