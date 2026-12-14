import datetime
import json
import math
import os
import random
import threading
import time
import tkinter as tk
import urllib.request
import webbrowser
from tkinter import messagebox
from PIL import Image, ImageDraw, ImageTk

from audio import RetroAudio
from game_defs import (
    ACHIEVEMENT_DEFS,
    ASSETS_DIR,
    BOSS_NAMES,
    CANVAS_H,
    CANVAS_W,
    COLS,
    ENEMY_DEFS,
    EVO_DEFS,
    FONT_ACTION,
    FONT_BTN,
    FONT_HERO,
    FONT_HUD,
    FONT_SMALL,
    FONT_TITLE,
    HERO_DEFS,
    MEDAL_STARS,
    MUTATOR_DEFS,
    PAL_BG,
    PAL_BLUE,
    PAL_BORDER,
    PAL_CYAN,
    PAL_DARK,
    PAL_GOLD,
    PAL_GREEN,
    PAL_LIME,
    PAL_PANEL,
    PAL_PINK,
    PAL_PURPLE,
    PAL_RED,
    PAL_TEXT,
    PERK_DEFS,
    ROWS,
    SAVE_FILE,
    STAGES,
    TARGET_MODES,
    TILE,
    TOWER_DEFS,
)


APP_VERSION = "v1.1.1"
UPDATE_API_URL = "https://api.github.com/repos/Jenggo-commit/tower-deff/releases/latest"
UPDATE_PAGE_URL = "https://github.com/Jenggo-commit/tower-deff/releases/latest"


class DihDefenseApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("DIH DEFENSE 1995 — RETRO EDITION")
        self.root.configure(bg=PAL_BG)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.audio = RetroAudio()
        self.best_wave = 0
        self.best_score = 0
        self.medals = {}       # stage_id str -> "GOLD" | "SILVER" | "BRONZE"
        self.achievements = []
        self.daily_streak = 0
        self.last_daily_date = ""
        self.playing_daily = False
        self.stats = {
            "total_kills": 0,
            "bosses_slain": 0,
            "evolutions_unlocked": 0,
            "perfect_waves": 0,
            "mutator_clears": 0,
        }
        self.perks = set()
        self.mutators = set()
        self.custom_map = None
        self.playing_custom = False
        self.show_dmg_numbers = True
        self.biome_tile_cache = {}
        self.saved_run = None  # dict or None
        self._load_save()
        self._load_sprites()

        self.screen = "menu"
        self.selected_stage_idx = 0
        self.selected_hero = "paladin"
        self.moving_hero = False
        self.endless_mode = False
        self.test_mode = False
        self.test_start_wave = 1
        self.crt_enabled = False
        self.settings_win = None
        self._settings_was_paused = False

        self.hud_dirty = False
        self.bg_photo = None
        self.bg_item = None
        self.crt_item = None
        self.last_shake_offset = (0, 0)
        self.menu_bg_photo = None
        self.menu_marchers = []
        self.menu_stars = []
        self.menu_anim_t = 0.0
        self.sim_time = 0.0
        self.portal_anim_t = 0.0
        self.last_tick = time.perf_counter()

        self._build_menu_ui()
        self._build_game_ui()
        self.show_menu()
        self._tick()
        self.root.after(1200, self._check_for_updates)

    def _check_for_updates(self):
        """Check GitHub in the background so startup remains responsive."""
        def fetch_latest():
            try:
                request = urllib.request.Request(
                    UPDATE_API_URL,
                    headers={"User-Agent": "DIH-Defense-Update-Checker"},
                )
                with urllib.request.urlopen(request, timeout=4) as response:
                    data = json.loads(response.read().decode("utf-8"))
                latest = str(data.get("tag_name", "")).strip()
                if latest and self._version_key(latest) > self._version_key(APP_VERSION):
                    self.root.after(0, lambda: self._show_update_popup(latest))
            except Exception:
                # Updating is optional; an offline player should never see an error.
                pass

        threading.Thread(target=fetch_latest, daemon=True).start()

    @staticmethod
    def _version_key(version):
        numbers = []
        for part in version.lstrip("vV").split("."):
            digits = "".join(char for char in part if char.isdigit())
            numbers.append(int(digits or 0))
        return tuple((numbers + [0, 0, 0])[:3])

    def _show_update_popup(self, latest_version):
        if not self.root.winfo_exists():
            return
        should_open = messagebox.askyesno(
            "DIH Defense update available",
            f"A newer version ({latest_version}) is available.\n\n"
            "Open the download page now?",
            parent=self.root,
        )
        if should_open:
            webbrowser.open(UPDATE_PAGE_URL)

    def _on_close(self):
        self.audio.stop_bgm()
        self.root.destroy()

    def _load_save(self):
        if os.path.exists(SAVE_FILE):
            try:
                with open(SAVE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.best_wave = int(data.get("best_wave", 0))
                    self.best_score = int(data.get("best_score", 0))
                    self.medals = data.get("medals", {})
                    self.achievements = data.get("achievements", [])
                    self.daily_streak = int(data.get("daily_streak", 0))
                    self.last_daily_date = data.get("last_daily_date", "")
                    loaded_stats = data.get("stats", {})
                    for k in self.stats:
                        self.stats[k] = int(loaded_stats.get(k, 0))
                    self.perks = set(data.get("perks", []))
                    self.custom_map = data.get("custom_map", None)
                    self.saved_run = data.get("saved_run", None)
                    self.audio.set_bgm_volume(int(data.get("bgm_volume", 100)))
            except Exception:
                pass

    def _save_records(self):
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "best_wave": self.best_wave,
                    "best_score": self.best_score,
                    "medals": self.medals,
                    "achievements": self.achievements,
                    "daily_streak": self.daily_streak,
                    "last_daily_date": self.last_daily_date,
                    "stats": self.stats,
                    "perks": sorted(self.perks),
                    "custom_map": self.custom_map,
                    "bgm_volume": self.audio.bgm_volume,
                    "saved_run": self.saved_run,
                }, f)
        except Exception:
            pass

    def _load_sprites(self):
        self.pil_tiles = {}
        self.sprites = {}
        self.stage_previews = []
        for stg in STAGES:
            preview = Image.new("RGBA", (92, 42), "#0b1728")
            draw = ImageDraw.Draw(preview)
            pts = [(x * 4 + 4, y * 4 + 3) for x, y in stg["waypoints"]]
            if len(pts) > 1:
                draw.line(pts, fill="#d7a85b", width=10, joint="curve")
                draw.line(pts, fill="#54b7cf", width=5, joint="curve")
            for x, y in pts:
                draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill="#e7f6f7", outline="#17344e")
            self.stage_previews.append(ImageTk.PhotoImage(preview))

        tile_names = [
            "tile_grass_1", "tile_grass_2", "tile_path", "tile_gold", "tile_shrine", "tile_rock",
            "spawn_portal_0", "spawn_portal_1", "bastion_keep_0", "bastion_keep_1", "crt_overlay",
        ]
        for name in tile_names:
            path = os.path.join(ASSETS_DIR, f"{name}.png")
            if os.path.exists(path):
                im = Image.open(path).convert("RGBA")
                self.pil_tiles[name] = im
                self.sprites[name] = ImageTk.PhotoImage(im)

        sprite_names = []
        for t_type in TOWER_DEFS:
            sprite_names.append(f"tower_base_{t_type}")
            for idx in range(16):
                sprite_names.append(f"turret_{t_type}_{idx}")

        for ename in ENEMY_DEFS:
            for f_idx in (0, 1):
                sprite_names.append(f"enemy_{ename}_{f_idx}")
                sprite_names.append(f"enemy_{ename}_{f_idx}_ice")

        for hname in HERO_DEFS:
            for f_idx in (0, 1):
                sprite_names.append(f"hero_{hname}_{f_idx}")

        for name in sprite_names:
            path = os.path.join(ASSETS_DIR, f"{name}.png")
            if os.path.exists(path):
                self.sprites[name] = ImageTk.PhotoImage(Image.open(path).convert("RGBA"))

        menu_bg_path = os.path.join(ASSETS_DIR, "menu_bg.png")
        if os.path.exists(menu_bg_path):
            self.menu_bg_photo = ImageTk.PhotoImage(Image.open(menu_bg_path).convert("RGBA"))

    # --- MAIN MENU UI ---
    def _build_menu_ui(self):
        mw, mh = CANVAS_W + 278, CANVAS_H + 74
        self.menu_frame = tk.Frame(self.root, bg=PAL_BG, width=mw, height=mh)
        self.menu_frame.pack_propagate(False)

        self.menu_canvas = tk.Canvas(self.menu_frame, width=mw, height=mh, bg=PAL_BG, highlightthickness=0)
        self.menu_canvas.pack(fill=tk.BOTH, expand=True)
        if self.menu_bg_photo:
            self.menu_canvas.create_image(0, 0, image=self.menu_bg_photo, anchor="nw", tags="mbg")

        random.seed(95)
        self.menu_stars = [
            (random.randint(20, mw - 20), random.randint(14, 155), random.choice([PAL_TEXT, PAL_GOLD, PAL_CYAN]), random.uniform(0, 6.28))
            for _ in range(36)
        ]
        self.menu_clouds = [
            {"x": random.randint(0, mw), "y": random.randint(24, 110), "w": random.randint(46, 86), "spd": random.uniform(8, 16)}
            for _ in range(5)
        ]
        march_types = ["scout", "soldier", "swarm", "necro", "tank", "knight", "bat", "boss"]
        self.menu_marchers = [
            {"type": mt, "x": -60 - i * 145, "speed": 50 if mt != "boss" else 40, "phase": i * 0.7}
            for i, mt in enumerate(march_types)
        ]

        menu_card = "#18233c"
        menu_well = "#0c1324"
        menu_btn = "#243356"

        box = tk.Frame(self.menu_canvas, bg=menu_card, relief=tk.RIDGE, bd=4, padx=18, pady=12)
        self.menu_box_window = self.menu_canvas.create_window(mw // 2, mh // 2 - 20, window=box, anchor="center")

        title_wrap = tk.Frame(box, bg=menu_well, relief=tk.SUNKEN, bd=2, padx=14, pady=6)
        title_wrap.pack(fill=tk.X, pady=(0, 6))
        tk.Label(title_wrap, text="DIH DEFENSE 1995", fg=PAL_GOLD, bg=menu_well, font=FONT_HERO).pack()
        tk.Label(title_wrap, text="16-BIT BASTION EDITION  •  TOWER DEFENSE", fg=PAL_CYAN, bg=menu_well, font=FONT_TITLE).pack()

        self.lbl_menu_hi = tk.Label(box, text="", fg=PAL_LIME, bg=menu_well, font=FONT_HUD, padx=12, pady=5, relief=tk.SUNKEN, bd=2)
        self.lbl_menu_hi.pack(fill=tk.X, pady=(0, 8))

        stg_frame = tk.LabelFrame(box, text=" SELECT STAGE ", bg=menu_card, fg=PAL_GOLD, font=FONT_TITLE, padx=8, pady=5, relief=tk.RIDGE, bd=2)
        stg_frame.pack(fill=tk.X, pady=(0, 6))

        self.stage_buttons = []
        for idx, stg in enumerate(STAGES):
            btn = tk.Button(
                stg_frame, text="", image=self.stage_previews[idx], compound=tk.RIGHT,
                bg=menu_well, fg=PAL_TEXT, activebackground="#2e4d8f", activeforeground="#ffffff",
                font=FONT_BTN, relief=tk.GROOVE, bd=2, anchor="w", justify=tk.LEFT, padx=10, pady=4,
                command=lambda i=idx: self._select_stage(i)
            )
            btn.pack(fill=tk.X, pady=2)
            self.stage_buttons.append(btn)

        opt_frame = tk.LabelFrame(box, text=" MODE, AUDIO & CUSTOMIZE ", bg=menu_card, fg=PAL_GOLD, font=FONT_TITLE, padx=8, pady=6, relief=tk.RIDGE, bd=2)
        opt_frame.pack(fill=tk.X, pady=(0, 8))

        row1 = tk.Frame(opt_frame, bg=menu_card)
        row1.pack(fill=tk.X, pady=(0, 4))

        self.btn_mode_endless = tk.Button(row1, text="MODE: STAGE", bg=menu_btn, fg=PAL_TEXT, font=FONT_BTN,
                                          relief=tk.RAISED, bd=2, padx=8, pady=3, command=self._toggle_menu_endless)
        self.btn_mode_endless.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_test_mode = tk.Button(row1, text="TEST: OFF", bg=menu_btn, fg=PAL_TEXT, font=FONT_BTN,
                                       relief=tk.RAISED, bd=2, padx=8, pady=3, command=self._toggle_test_mode)
        self.btn_test_mode.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_start_wave = tk.Button(row1, text="START W:1", bg=menu_btn, fg=PAL_GOLD, font=FONT_BTN,
                                        relief=tk.RAISED, bd=2, padx=8, pady=3, command=self._cycle_start_wave)
        self.btn_start_wave.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_menu_bgm = tk.Button(row1, text="BGM:ON", bg=menu_btn, fg=PAL_CYAN, font=FONT_BTN,
                                      relief=tk.RAISED, bd=2, padx=8, pady=3, command=self.toggle_bgm)
        self.btn_menu_bgm.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_menu_hero = tk.Button(row1, text="HERO: PALADIN", bg=menu_btn, fg=PAL_GOLD, font=FONT_BTN,
                                       relief=tk.RAISED, bd=2, padx=8, pady=3, command=self._toggle_menu_hero)
        self.btn_menu_hero.pack(side=tk.LEFT, expand=True, fill=tk.X)

        row2 = tk.Frame(opt_frame, bg=menu_card)
        row2.pack(fill=tk.X)

        self.btn_tech_tree = tk.Button(row2, text="TECH TREE", bg=menu_btn, fg=PAL_GOLD, font=FONT_BTN,
                                       relief=tk.RAISED, bd=2, padx=8, pady=3, command=self.show_tech_tree)
        self.btn_tech_tree.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_mutators = tk.Button(row2, text="MUTATORS:0", bg=menu_btn, fg=PAL_PINK, font=FONT_BTN,
                                      relief=tk.RAISED, bd=2, padx=8, pady=3, command=self.show_mutators)
        self.btn_mutators.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        tk.Button(row2, text="MAP EDITOR", bg=menu_btn, fg=PAL_LIME, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=8, pady=3, command=self.show_map_editor).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_play_custom = tk.Button(row2, text="PLAY CUSTOM", bg=menu_btn, fg=PAL_TEXT, font=FONT_BTN,
                                         relief=tk.RAISED, bd=2, padx=8, pady=3, command=lambda: self.launch_stage(custom=True))
        self.btn_play_custom.pack(side=tk.LEFT, expand=True, fill=tk.X)

        vol_row = tk.Frame(opt_frame, bg=menu_card)
        vol_row.pack(fill=tk.X, pady=(4, 0))
        tk.Label(vol_row, text="BGM VOL", fg=PAL_CYAN, bg=menu_card, font=FONT_BTN).pack(side=tk.LEFT, padx=(0, 6))
        self.scl_bgm_vol = tk.Scale(
            vol_row, from_=0, to=100, orient=tk.HORIZONTAL, showvalue=True,
            bg=menu_card, fg=PAL_TEXT, troughcolor=menu_well, highlightthickness=0,
            bd=0, sliderlength=14, font=FONT_SMALL,
            command=lambda v: (self.audio.set_bgm_volume(int(float(v))), self._save_records())
        )
        self.scl_bgm_vol.set(self.audio.bgm_volume)
        self.scl_bgm_vol.pack(side=tk.LEFT, fill=tk.X, expand=True)

        act_row = tk.Frame(box, bg=menu_card)
        act_row.pack(fill=tk.X)

        tk.Button(act_row, text="NEW GAME", bg=PAL_GREEN, fg=PAL_DARK, font=FONT_ACTION,
                  relief=tk.RAISED, bd=3, padx=14, pady=6, command=self.launch_stage).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        self.btn_resume_run = tk.Button(act_row, text="RESUME RUN", bg=PAL_BLUE, fg=PAL_DARK, font=FONT_ACTION,
                                        relief=tk.RAISED, bd=3, padx=12, pady=6, command=self.resume_saved_run)
        self.btn_resume_run.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))

        tk.Button(act_row, text="ALMANAC", bg=menu_btn, fg=PAL_CYAN, font=FONT_ACTION,
                  relief=tk.RAISED, bd=3, padx=10, pady=6, command=self.show_bestiary).pack(side=tk.LEFT, padx=(0, 4))

        self.btn_trophies = tk.Button(act_row, text="TROPHIES", bg=menu_btn, fg=PAL_GOLD, font=FONT_ACTION,
                                      relief=tk.RAISED, bd=3, padx=10, pady=6, command=self.show_achievements)
        self.btn_trophies.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_daily = tk.Button(act_row, text="DAILY", bg="#713f12", fg=PAL_GOLD, font=FONT_ACTION,
                                   relief=tk.RAISED, bd=3, padx=10, pady=6, command=self.launch_daily_challenge)
        self.btn_daily.pack(side=tk.LEFT, padx=(0, 4))

        tk.Button(act_row, text="QUIT", bg=PAL_RED, fg=PAL_TEXT, font=FONT_ACTION,
                  relief=tk.RAISED, bd=3, padx=14, pady=6, command=self._on_close).pack(side=tk.RIGHT)

        tk.Label(box, text="TIP: Build on Shrines (+25% RNG) & Gold Veins (+30%G) • Click Rocks (25G) to clear",
                 fg="#cbd5e1", bg=menu_card, font=FONT_SMALL).pack(pady=(6, 0))

    def show_bestiary(self):
        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — ALMANAC")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        wrap = tk.Frame(win, bg=PAL_PANEL, padx=12, pady=10, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tk.Label(wrap, text="TOWERS & LV.5 EVOLUTIONS", fg=PAL_GOLD, bg=PAL_PANEL, font=("Consolas", 11, "bold")).pack(anchor="w", pady=(0, 4))
        for t_type, td in TOWER_DEFS.items():
            evos = " | ".join(f"{e[1]} ({e[2]}G: {e[3]})" for e in EVO_DEFS[t_type])
            txt = f"{td['name']} ({td['cost']}G) - {td['desc']}\n  EVO: {evos}"
            tk.Label(wrap, text=txt, fg=td["color"], bg=PAL_DARK, font=("Consolas", 8, "bold"),
                     justify=tk.LEFT, anchor="w", padx=8, pady=4).pack(fill=tk.X, pady=1)

        tk.Label(wrap, text="ENEMIES & ABILITIES", fg=PAL_GOLD, bg=PAL_PANEL, font=("Consolas", 11, "bold")).pack(anchor="w", pady=(8, 4))
        for ed in ENEMY_DEFS.values():
            txt = f"{ed['name']:<8} HP:{ed['hp']:<4} SPD:{ed['speed']:<3} +{ed['reward']}G  | {ed['note']}"
            tk.Label(wrap, text=txt, fg=ed["color"], bg=PAL_DARK, font=("Consolas", 8, "bold"),
                     justify=tk.LEFT, anchor="w", padx=8, pady=3).pack(fill=tk.X, pady=1)

        tk.Label(wrap, text="HOTKEYS: [1-5] Build | [U] Upgrade | [Del] Sell | [Tab] Aim | [Q/W/E] Spells | [Spc] Wave/Early",
                 fg=PAL_LIME, bg=PAL_PANEL, font=("Consolas", 8, "bold")).pack(anchor="w", pady=(8, 4))
        tk.Button(wrap, text="CLOSE", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=14, pady=3, command=win.destroy).pack(pady=(4, 0))

    def show_settings(self):
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.lift()
            self.settings_win.focus_force()
            return

        self._settings_was_paused = self.paused
        if self.screen == "game" and not self.game_over and not self.paused:
            self._set_paused(True)

        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — SETTINGS")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        self.settings_win = win

        wrap = tk.Frame(win, bg=PAL_PANEL, padx=12, pady=10, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tk.Label(wrap, text="DISPLAY & AUDIO", fg=PAL_GOLD, bg=PAL_PANEL, font=("Consolas", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.btn_set_crt = tk.Button(wrap, font=FONT_BTN, relief=tk.RAISED, bd=2, pady=4, command=self.toggle_crt)
        self.btn_set_crt.pack(fill=tk.X, pady=2)
        self.btn_set_dmg = tk.Button(wrap, font=FONT_BTN, relief=tk.RAISED, bd=2, pady=4, command=self.toggle_dmg_numbers)
        self.btn_set_dmg.pack(fill=tk.X, pady=2)
        self.btn_set_bgm = tk.Button(wrap, font=FONT_BTN, relief=tk.RAISED, bd=2, pady=4, command=self.toggle_bgm)
        self.btn_set_bgm.pack(fill=tk.X, pady=2)
        self.btn_set_sfx = tk.Button(wrap, font=FONT_BTN, relief=tk.RAISED, bd=2, pady=4, command=self.toggle_mute)
        self.btn_set_sfx.pack(fill=tk.X, pady=2)

        tk.Label(wrap, text="HOTKEYS: [C] CRT  |  [D] DMG  |  [B] BGM  |  [M] SFX",
                 fg=PAL_LIME, bg=PAL_PANEL, font=("Consolas", 8, "bold")).pack(anchor="w", pady=(8, 4))
        tk.Button(wrap, text="CLOSE", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=14, pady=3, command=self._close_settings).pack(pady=(4, 0))

        win.protocol("WM_DELETE_WINDOW", self._close_settings)
        self._refresh_settings_controls()

    def _close_settings(self):
        win = self.settings_win
        self.settings_win = None
        if win is not None and win.winfo_exists():
            win.grab_release()
            win.destroy()
        if self.screen == "game" and not self.game_over and not self._settings_was_paused and self.paused:
            self._set_paused(False)

    def _earned_stars(self) -> int:
        medal_stars = sum(MEDAL_STARS.get(m, 0) for m in self.medals.values())
        ach_stars = sum(a["reward"] for a in ACHIEVEMENT_DEFS if a["id"] in self.achievements)
        return medal_stars + ach_stars

    def _spent_stars(self) -> int:
        return sum(p["cost"] for p in PERK_DEFS if p["id"] in self.perks)

    def _available_stars(self) -> int:
        return max(0, self._earned_stars() - self._spent_stars())

    def show_tech_tree(self):
        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — TECH TREE")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        wrap = tk.Frame(win, bg=PAL_PANEL, padx=14, pady=12, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        lbl_stars = tk.Label(wrap, text="", fg=PAL_GOLD, bg=PAL_DARK, font=FONT_HUD, padx=10, pady=5, relief=tk.SUNKEN, bd=2)
        lbl_stars.pack(fill=tk.X, pady=(0, 8))

        perk_btns = {}

        def refresh_tree():
            avail = self._available_stars()
            lbl_stars.config(text=f"STARS AVAILABLE: {avail}★  (EARNED: {self._earned_stars()}★ FROM MEDALS)")
            for p in PERK_DEFS:
                pid = p["id"]
                owned = pid in self.perks
                btn = perk_btns[pid]
                if owned:
                    btn.config(text=f"[UNLOCKED] {p['name']} — {p['desc']}", bg=PAL_GREEN, fg=PAL_DARK, state=tk.DISABLED)
                elif avail >= p["cost"]:
                    btn.config(text=f"[{p['cost']}★] {p['name']} — {p['desc']}", bg="#3b5dc9", fg=PAL_GOLD, state=tk.NORMAL)
                else:
                    btn.config(text=f"[{p['cost']}★] {p['name']} — {p['desc']}", bg=PAL_DARK, fg="#7b8aa8", state=tk.DISABLED)

        def buy_perk(pid, cost):
            if pid not in self.perks and self._available_stars() >= cost:
                self.perks.add(pid)
                self._save_records()
                self.audio.play("victory", 0.05)
                refresh_tree()
                self._refresh_menu()

        def reset_perks():
            self.perks.clear()
            self._save_records()
            refresh_tree()
            self._refresh_menu()

        for p in PERK_DEFS:
            b = tk.Button(wrap, text="", font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=10, pady=5,
                          command=lambda pid=p["id"], c=p["cost"]: buy_perk(pid, c))
            b.pack(fill=tk.X, pady=2)
            perk_btns[p["id"]] = b

        bot = tk.Frame(wrap, bg=PAL_PANEL)
        bot.pack(fill=tk.X, pady=(8, 0))
        tk.Button(bot, text="RESET PERKS", bg=PAL_PINK, fg=PAL_DARK, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=10, pady=3, command=reset_perks).pack(side=tk.LEFT)
        tk.Button(bot, text="CLOSE", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=14, pady=3, command=win.destroy).pack(side=tk.RIGHT)
        refresh_tree()

    def show_achievements(self):
        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — TROPHY HALL")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        wrap = tk.Frame(win, bg=PAL_PANEL, padx=14, pady=12, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        unlocked_cnt = sum(1 for a in ACHIEVEMENT_DEFS if a["id"] in self.achievements)
        earned_ach_stars = sum(a["reward"] for a in ACHIEVEMENT_DEFS if a["id"] in self.achievements)
        tk.Label(
            wrap,
            text=f"TROPHIES UNLOCKED: {unlocked_cnt}/{len(ACHIEVEMENT_DEFS)}   |   STARS EARNED: {earned_ach_stars}★",
            fg=PAL_GOLD, bg=PAL_DARK, font=FONT_HUD, padx=10, pady=5, relief=tk.SUNKEN, bd=2
        ).pack(fill=tk.X, pady=(0, 8))

        grid_frame = tk.Frame(wrap, bg=PAL_PANEL)
        grid_frame.pack(fill=tk.BOTH, expand=True)

        for idx, ach in enumerate(ACHIEVEMENT_DEFS):
            unlocked = ach["id"] in self.achievements
            stat_key = ach["stat"]
            if unlocked:
                prog_txt = "UNLOCKED"
            elif stat_key:
                cur = min(ach["target"], self.stats.get(stat_key, 0))
                prog_txt = f"{cur}/{ach['target']}"
            else:
                prog_txt = "LOCKED"

            fg_col = PAL_LIME if unlocked else "#94a3b8"
            bg_col = "#162d24" if unlocked else PAL_DARK
            txt = f"[{prog_txt}] {ach['name']} (+{ach['reward']}★)\n  {ach['desc']}"
            lbl = tk.Label(
                grid_frame, text=txt, fg=fg_col, bg=bg_col, font=("Consolas", 8, "bold"),
                justify=tk.LEFT, anchor="w", padx=8, pady=4, relief=tk.RIDGE, bd=1, width=44
            )
            lbl.grid(row=idx // 2, column=idx % 2, padx=3, pady=2, sticky="ew")

        tk.Button(wrap, text="CLOSE", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=14, pady=3, command=win.destroy).pack(pady=(8, 0))

    def show_mutators(self):
        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — WAVE MUTATORS")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        wrap = tk.Frame(win, bg=PAL_PANEL, padx=14, pady=12, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tk.Label(wrap, text="CHALLENGE MUTATORS (STACK FOR BONUS SCORE)", fg=PAL_GOLD, bg=PAL_PANEL, font=("Consolas", 10, "bold")).pack(anchor="w", pady=(0, 6))
        mut_btns = {}

        def refresh_muts():
            for m in MUTATOR_DEFS:
                mid = m["id"]
                on = mid in self.mutators
                mut_btns[mid].config(
                    text=f"[{'ON ' if on else 'OFF'}] {m['name']} — {m['desc']}",
                    bg=PAL_PINK if on else PAL_DARK,
                    fg=PAL_DARK if on else PAL_TEXT,
                )

        def toggle_mut(mid):
            if mid in self.mutators:
                self.mutators.remove(mid)
            else:
                self.mutators.add(mid)
            refresh_muts()
            self._refresh_menu()

        for m in MUTATOR_DEFS:
            b = tk.Button(wrap, text="", font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=10, pady=5,
                          command=lambda mid=m["id"]: toggle_mut(mid))
            b.pack(fill=tk.X, pady=2)
            mut_btns[m["id"]] = b

        tk.Button(wrap, text="CLOSE", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                  relief=tk.RAISED, bd=2, padx=14, pady=3, command=win.destroy).pack(pady=(8, 0))
        refresh_muts()

    def show_map_editor(self):
        win = tk.Toplevel(self.root)
        win.title("DIH DEFENSE — CUSTOM MAP EDITOR")
        win.configure(bg=PAL_BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        ed_tile = 32
        ed_w, ed_h = COLS * ed_tile, ROWS * ed_tile
        wrap = tk.Frame(win, bg=PAL_PANEL, padx=10, pady=10, relief=tk.RIDGE, bd=3)
        wrap.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        existing = self.custom_map or {}
        waypoints = [tuple(p) for p in existing.get("waypoints", [(0, 5), (19, 5)])]
        specials = {tuple(map(int, k.split(","))): v for k, v in existing.get("special_tiles", {}).items()}
        biome_var = tk.StringVar(value=existing.get("biome", "emerald"))
        tool_var = tk.StringVar(value="waypoint")

        ctrl = tk.Frame(wrap, bg=PAL_PANEL)
        ctrl.pack(fill=tk.X, pady=(0, 6))
        for val, lbl, col in (
            ("waypoint", "WAYPOINT", PAL_GOLD),
            ("shrine", "SHRINE", PAL_CYAN),
            ("gold", "GOLD VEIN", PAL_GOLD),
            ("rock", "ROCK", "#94b0c2"),
            ("erase", "ERASE", PAL_RED),
        ):
            tk.Radiobutton(ctrl, text=lbl, variable=tool_var, value=val, indicatoron=0,
                           bg=PAL_DARK, fg=col, selectcolor="#3b5dc9", font=FONT_BTN, padx=6, pady=2).pack(side=tk.LEFT, padx=2)

        for bname in ("emerald", "desert", "volcanic"):
            tk.Radiobutton(ctrl, text=bname.upper(), variable=biome_var, value=bname, indicatoron=0,
                           bg="#333c57", fg=PAL_TEXT, selectcolor=PAL_GREEN, font=FONT_BTN, padx=6, pady=2).pack(side=tk.RIGHT, padx=2)

        cv = tk.Canvas(wrap, width=ed_w, height=ed_h, bg=PAL_DARK, highlightthickness=1, highlightbackground=PAL_BORDER)
        cv.pack()
        lbl_info = tk.Label(wrap, text="Click to add waypoints in order (orthogonal segments auto-connect). Right-click removes last waypoint.",
                            fg=PAL_TEXT, bg=PAL_PANEL, font=("Consolas", 8))
        lbl_info.pack(pady=(4, 4))

        def draw_editor():
            cv.delete("all")
            path_set = set()
            for i in range(len(waypoints) - 1):
                c1, r1 = waypoints[i]
                c2, r2 = waypoints[i + 1]
                dc = 0 if c2 == c1 else (1 if c2 > c1 else -1)
                dr = 0 if r2 == r1 else (1 if r2 > r1 else -1)
                cc, rr = c1, r1
                path_set.add((cc, rr))
                steps = 0
                while (cc, rr) != (c2, r2) and steps < 64:
                    if cc != c2:
                        cc += dc
                    elif rr != r2:
                        rr += dr
                    path_set.add((cc, rr))
                    steps += 1

            bg_col = {"emerald": "#246c3c", "desert": "#a67c46", "volcanic": "#32303c"}[biome_var.get()]
            for r in range(ROWS):
                for c in range(COLS):
                    x1, y1 = c * ed_tile, r * ed_tile
                    fill = "#8c563c" if (c, r) in path_set else bg_col
                    cv.create_rectangle(x1, y1, x1 + ed_tile, y1 + ed_tile, fill=fill, outline="#1a1c2c")
                    sp = specials.get((c, r))
                    if sp and (c, r) not in path_set:
                        sc = {"shrine": PAL_CYAN, "gold": PAL_GOLD, "rock": "#94b0c2"}[sp]
                        cv.create_oval(x1 + 6, y1 + 6, x1 + ed_tile - 6, y1 + ed_tile - 6, fill=sc, outline=PAL_DARK)
            for idx, (wc, wr) in enumerate(waypoints):
                cx, cy = wc * ed_tile + ed_tile / 2, wr * ed_tile + ed_tile / 2
                col = PAL_LIME if idx == 0 else (PAL_RED if idx == len(waypoints) - 1 else PAL_GOLD)
                cv.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill=col, outline=PAL_DARK)
                cv.create_text(cx, cy, text=str(idx + 1), fill=PAL_DARK, font=("Consolas", 8, "bold"))

        def on_ed_click(ev):
            c, r = ev.x // ed_tile, ev.y // ed_tile
            if not (0 <= c < COLS and 0 <= r < ROWS):
                return
            t = tool_var.get()
            if t == "waypoint":
                if (c, r) not in waypoints:
                    if waypoints:
                        lc, lr = waypoints[-1]
                        if lc != c and lr != r:
                            waypoints.append((c, lr))
                    waypoints.append((c, r))
            elif t == "erase":
                specials.pop((c, r), None)
                if (c, r) in waypoints:
                    waypoints.remove((c, r))
            else:
                specials[(c, r)] = t
            draw_editor()

        def on_ed_rclick(_ev):
            if waypoints:
                waypoints.pop()
                draw_editor()

        def clear_ed():
            waypoints.clear()
            specials.clear()
            draw_editor()

        def save_and_play():
            if len(waypoints) < 2:
                lbl_info.config(text="Need at least 2 waypoints (Spawn & Keep)!", fg=PAL_RED)
                return
            self.custom_map = {
                "id": "custom",
                "name": "CUSTOM MAP",
                "stars": "★CUSTOM★",
                "biome": biome_var.get(),
                "desc": "Player-built custom battlefield.",
                "goal_wave": 15,
                "start_gold": 200,
                "waypoints": [list(p) for p in waypoints],
                "special_tiles": {f"{k[0]},{k[1]}": v for k, v in specials.items()},
            }
            self._save_records()
            self._refresh_menu()
            win.destroy()
            self.launch_stage(custom=True)

        cv.bind("<Button-1>", on_ed_click)
        cv.bind("<Button-3>", on_ed_rclick)
        bot = tk.Frame(wrap, bg=PAL_PANEL)
        bot.pack(fill=tk.X, pady=(6, 0))
        tk.Button(bot, text="CLEAR", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN, padx=10, pady=3, command=clear_ed).pack(side=tk.LEFT)
        tk.Button(bot, text="SAVE & PLAY", bg=PAL_GREEN, fg=PAL_DARK, font=FONT_BTN, padx=12, pady=3, command=save_and_play).pack(side=tk.RIGHT, padx=(4, 0))
        tk.Button(bot, text="CLOSE", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN, padx=10, pady=3, command=win.destroy).pack(side=tk.RIGHT)
        draw_editor()

    def _select_stage(self, idx):
        self.selected_stage_idx = idx
        self._refresh_menu()

    def _toggle_menu_endless(self):
        self.endless_mode = not self.endless_mode
        self._refresh_menu()

    def _toggle_menu_hero(self):
        self.selected_hero = "ranger" if self.selected_hero == "paladin" else "paladin"
        self._refresh_menu()

    def _toggle_test_mode(self):
        self.test_mode = not self.test_mode
        self._refresh_menu()

    def _cycle_start_wave(self):
        choices = [1, 5, 10, 15, 20]
        idx = (choices.index(self.test_start_wave) + 1) % len(choices)
        self.test_start_wave = choices[idx]
        self._refresh_menu()

    def _refresh_menu(self):
        medal_cnt = len(self.medals)
        self.lbl_menu_hi.config(
            text=f"BEST WAVE: {self.best_wave}  |  BEST SCORE: {self.best_score}  |  MEDALS: {medal_cnt}/{len(STAGES)}  |  STARS: {self._available_stars()}★"
        )
        for idx, btn in enumerate(self.stage_buttons):
            stg = STAGES[idx]
            medal = self.medals.get(str(stg["id"]))
            m_txt = f" [{medal} MEDAL]" if medal else ""
            stars = stg.get("stars", "")
            btn.config(text=f"{stg['name']} {stars} (GOAL: W{stg['goal_wave']}){m_txt}\n  {stg['desc']}")
            if idx == self.selected_stage_idx:
                btn.config(bg="#3b5dc9", fg=PAL_GOLD)
            else:
                btn.config(bg=PAL_DARK, fg=PAL_TEXT)

        self.btn_mode_endless.config(
            text="MODE: ENDLESS" if self.endless_mode else "MODE: STAGE",
            bg=PAL_BLUE if self.endless_mode else "#333c57",
            fg=PAL_DARK if self.endless_mode else PAL_TEXT
        )
        self.btn_test_mode.config(
            text="TEST: ON (9999G)" if self.test_mode else "TEST: OFF",
            bg=PAL_GOLD if self.test_mode else "#333c57",
            fg=PAL_DARK if self.test_mode else PAL_TEXT
        )
        self.btn_start_wave.config(text=f"START W:{self.test_start_wave}")
        self.btn_menu_bgm.config(text="BGM:OFF" if self.audio.bgm_muted else "BGM:ON")
        hdef = HERO_DEFS[self.selected_hero]
        self.btn_menu_hero.config(text=f"HERO: {hdef['title'].upper()}", fg=hdef["color"])
        self.btn_tech_tree.config(text=f"PERKS ({self._available_stars()}★)")
        unlocked_cnt = sum(1 for a in ACHIEVEMENT_DEFS if a["id"] in self.achievements)
        self.btn_trophies.config(text=f"TROPHIES {unlocked_cnt}/{len(ACHIEVEMENT_DEFS)}")
        today_str = datetime.date.today().isoformat()
        if self.last_daily_date == today_str:
            self.btn_daily.config(text=f"DAILY:DONE ({self.daily_streak}🔥)", bg=PAL_GREEN, fg=PAL_DARK)
        else:
            self.btn_daily.config(text=f"DAILY ({self.daily_streak}🔥)", bg="#713f12", fg=PAL_GOLD)
        self.btn_mutators.config(
            text=f"MUTATORS:{len(self.mutators)}",
            bg=PAL_PINK if self.mutators else "#333c57",
            fg=PAL_DARK if self.mutators else PAL_TEXT,
        )
        self.btn_play_custom.config(state=tk.NORMAL if self.custom_map else tk.DISABLED)

        if self.saved_run:
            sw = self.saved_run.get("wave", 0)
            tag = "CST" if self.saved_run.get("playing_custom") else f"S{self.saved_run.get('stage_idx', 0) + 1}"
            self.btn_resume_run.config(text=f"RESUME {tag} W{sw}", state=tk.NORMAL)
        else:
            self.btn_resume_run.config(text="NO SAVE", state=tk.DISABLED)

    def show_menu(self):
        self.screen = "menu"
        if self.settings_win is not None:
            self._close_settings()
        self.game_frame.pack_forget()
        self._refresh_menu()
        self.menu_frame.pack(fill=tk.BOTH, expand=True)
        self.audio.play_bgm("bgm_title")

    def launch_stage(self, custom: bool = False):
        self.playing_daily = False
        self.playing_custom = bool(custom and self.custom_map)
        self.menu_frame.pack_forget()
        self.game_frame.pack(fill=tk.BOTH, expand=True)
        self.screen = "game"
        self.reset_game()
        self.audio.play_bgm("bgm_battle")

    def launch_daily_challenge(self):
        today_str = datetime.date.today().isoformat()
        rng = random.Random(f"dih-daily-{today_str}")
        self.selected_stage_idx = rng.randrange(len(STAGES))
        self.playing_custom = False
        self.playing_daily = True
        self.endless_mode = False
        self.test_mode = False
        self.test_start_wave = 1
        mut_ids = [m["id"] for m in MUTATOR_DEFS]
        self.mutators = set(rng.sample(mut_ids, k=rng.choice([1, 2])))
        self.menu_frame.pack_forget()
        self.game_frame.pack(fill=tk.BOTH, expand=True)
        self.screen = "game"
        self.reset_game()
        self.banner_text = f"DAILY CHALLENGE ({today_str})"
        self.banner_timer = 3.0
        self.audio.play_bgm("bgm_battle")

    def save_and_exit_to_menu(self):
        if self.screen == "game" and not self.game_over:
            self.saved_run = {
                "stage_idx": self.selected_stage_idx,
                "playing_custom": self.playing_custom,
                "mutators": sorted(self.mutators),
                "endless_mode": self.endless_mode,
                "test_mode": self.test_mode,
                "hp": self.hp,
                "max_hp": self.max_hp,
                "gold": self.gold,
                "wave": self.wave,
                "score": self.score,
                "bastion_hp_lv": self.bastion_hp_lv,
                "castle_archer_lv": self.castle_archer_lv,
                "gold_mine_lv": self.gold_mine_lv,
                "sim_time": self.sim_time,
                "meteor_cd": self.meteor_cd,
                "nova_cd": self.nova_cd,
                "overcharge_cd": self.overcharge_cd,
                "overcharge_timer": self.overcharge_timer,
                "special_tiles": {f"{c},{r}": v for (c, r), v in self.special_tiles.items()},
                "towers": [
                    {
                        "type": t["type"], "col": t["col"], "row": t["row"],
                        "level": t["level"], "base_cost": t["base_cost"], "total_spent": t["total_spent"],
                        "damage": t["damage"], "range": t["range"], "fire_rate": t["fire_rate"],
                        "kills": t["kills"], "total_dmg": t["total_dmg"], "created_at": t["created_at"],
                        "target_mode": t["target_mode"], "bonus": t["bonus"], "evo": t["evo"],
                    }
                    for t in self.towers
                ],
            }
            self._save_records()
        self.show_menu()

    def resume_saved_run(self):
        sr = self.saved_run
        if not sr:
            return
        self.selected_stage_idx = sr.get("stage_idx", 0)
        self.playing_custom = bool(sr.get("playing_custom", False) and self.custom_map)
        self.mutators = set(sr.get("mutators", []))
        self.endless_mode = sr.get("endless_mode", False)
        self.test_mode = sr.get("test_mode", False)
        self.menu_frame.pack_forget()
        self.game_frame.pack(fill=tk.BOTH, expand=True)
        self.screen = "game"

        self.reset_game()
        self.hp = sr["hp"]
        self.max_hp = sr["max_hp"]
        self.gold = sr["gold"]
        self.wave = sr["wave"]
        self.score = sr["score"]
        self.bastion_hp_lv = sr["bastion_hp_lv"]
        self.castle_archer_lv = sr["castle_archer_lv"]
        self.gold_mine_lv = sr["gold_mine_lv"]
        self.sim_time = sr.get("sim_time", 0.0)
        self.meteor_cd = sr.get("meteor_cd", 0.0)
        self.nova_cd = sr.get("nova_cd", 0.0)
        self.overcharge_cd = sr.get("overcharge_cd", 0.0)
        self.overcharge_timer = sr.get("overcharge_timer", 0.0)
        self.special_tiles = {
            (int(k.split(",")[0]), int(k.split(",")[1])): v
            for k, v in sr.get("special_tiles", {}).items()
        }
        self._rebuild_map_cache()

        for td in sr.get("towers", []):
            col, row = td["col"], td["row"]
            rng = td["range"]
            tower = {
                "type": td["type"], "col": col, "row": row,
                "x": col * TILE + TILE / 2, "y": row * TILE + TILE / 2,
                "level": td["level"], "base_cost": td["base_cost"], "total_spent": td["total_spent"],
                "damage": td["damage"], "range": rng, "range_sq": rng * rng, "fire_rate": td["fire_rate"],
                "cooldown": 0.0, "angle": 0.0, "turret_idx": 0, "kills": td.get("kills", 0),
                "total_dmg": td.get("total_dmg", 0.0), "created_at": td.get("created_at", 0.0),
                "target_mode": td.get("target_mode", "First"), "flash": 0.0, "stun_timer": 0.0,
                "bonus": td.get("bonus"), "evo": td.get("evo"),
                "last_target_id": None, "meltdown_stacks": 0,
            }
            self.towers.append(tower)
            self._create_tower_items(tower)

        self.banner_text = f"RESUMED AT WAVE {self.wave}!"
        self.banner_timer = 2.5
        self.update_hud()
        self.update_wave_preview()
        self.audio.play_bgm("bgm_battle")

    # --- GAME UI ---
    def _build_game_ui(self):
        self.game_frame = tk.Frame(self.root, bg=PAL_BG)

        hud = tk.Frame(self.game_frame, bg=PAL_PANEL, padx=6, pady=6, relief=tk.RIDGE, bd=3)
        hud.pack(fill=tk.X, padx=8, pady=(8, 4))

        self.lbl_hp = tk.Label(hud, text="HP:20/20", fg=PAL_PINK, bg=PAL_DARK, font=FONT_HUD, padx=7, pady=3, relief=tk.SUNKEN, bd=2)
        self.lbl_hp.pack(side=tk.LEFT, padx=2)

        self.lbl_gold = tk.Label(hud, text="GOLD:150", fg=PAL_GOLD, bg=PAL_DARK, font=FONT_HUD, padx=7, pady=3, relief=tk.SUNKEN, bd=2)
        self.lbl_gold.pack(side=tk.LEFT, padx=2)

        self.lbl_wave = tk.Label(hud, text="W:0/10", fg=PAL_TEXT, bg=PAL_DARK, font=FONT_HUD, padx=7, pady=3, relief=tk.SUNKEN, bd=2)
        self.lbl_wave.pack(side=tk.LEFT, padx=2)

        self.lbl_score = tk.Label(hud, text="SCR:0", fg=PAL_CYAN, bg=PAL_DARK, font=FONT_HUD, padx=7, pady=3, relief=tk.SUNKEN, bd=2)
        self.lbl_score.pack(side=tk.LEFT, padx=2)

        self.lbl_stage = tk.Label(hud, text="STG 1", fg=PAL_LIME, bg=PAL_DARK, font=FONT_HUD, padx=7, pady=3, relief=tk.SUNKEN, bd=2)
        self.lbl_stage.pack(side=tk.LEFT, padx=2)

        self.btn_wave = tk.Button(hud, text="WAVE 1 [SPC]", bg=PAL_GREEN, fg=PAL_DARK, font=FONT_HUD,
                                  relief=tk.RAISED, bd=2, padx=9, pady=2, command=self.start_next_wave)
        self.btn_wave.pack(side=tk.RIGHT, padx=2)

        self.btn_menu = tk.Button(hud, text="SAVE&MENU", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                                  relief=tk.RAISED, bd=2, padx=7, pady=3, command=self.save_and_exit_to_menu)
        self.btn_menu.pack(side=tk.RIGHT, padx=2)

        self.btn_auto = tk.Button(hud, text="AUTO:OFF", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN,
                                  relief=tk.RAISED, bd=2, padx=6, pady=3, command=self.toggle_auto)
        self.btn_auto.pack(side=tk.RIGHT, padx=2)

        self.btn_speed = tk.Button(hud, text="1X", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN,
                                   relief=tk.RAISED, bd=2, padx=6, pady=3, command=self.toggle_speed)
        self.btn_speed.pack(side=tk.RIGHT, padx=2)

        self.btn_pause = tk.Button(hud, text="PAUSE", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN,
                                   relief=tk.RAISED, bd=2, padx=6, pady=3, command=self.toggle_pause)
        self.btn_pause.pack(side=tk.RIGHT, padx=2)

        self.btn_settings = tk.Button(hud, text="SETTINGS", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN,
                                      relief=tk.RAISED, bd=2, padx=6, pady=3, command=self.show_settings)
        self.btn_settings.pack(side=tk.RIGHT, padx=2)

        main = tk.Frame(self.game_frame, bg=PAL_BG)
        main.pack(padx=8, pady=(0, 8))

        map_frame = tk.Frame(main, bg=PAL_BORDER, bd=3, relief=tk.RIDGE)
        map_frame.pack(side=tk.LEFT)
        self.canvas = tk.Canvas(map_frame, width=CANVAS_W, height=CANVAS_H, bg=PAL_DARK, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Leave>", lambda e: setattr(self, "hover_tile", None))
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<Button-3>", self.on_canvas_right_click)

        self.root.bind("<Escape>", lambda e: self.cancel_selection())
        self.root.bind("<space>", lambda e: self.start_next_wave() if self.screen == "game" else None)
        self.root.bind("1", lambda e: self.select_build_type("archer") if self.screen == "game" else None)
        self.root.bind("2", lambda e: self.select_build_type("cannon") if self.screen == "game" else None)
        self.root.bind("3", lambda e: self.select_build_type("frost") if self.screen == "game" else None)
        self.root.bind("4", lambda e: self.select_build_type("sniper") if self.screen == "game" else None)
        self.root.bind("5", lambda e: self.select_build_type("alchemist") if self.screen == "game" else None)
        self.root.bind("u", lambda e: self.upgrade_selected() if self.screen == "game" else None)
        self.root.bind("<Delete>", lambda e: self.sell_selected() if self.screen == "game" else None)
        self.root.bind("<BackSpace>", lambda e: self.sell_selected() if self.screen == "game" else None)
        self.root.bind("<Tab>", lambda e: (self.cycle_target_mode(), "break")[1] if self.screen == "game" else None)
        self.root.bind("<Shift-Tab>", lambda e: (self.sync_target_mode(), "break")[1] if self.screen == "game" else None)
        self.root.bind("v", lambda e: self.start_move_selected() if self.screen == "game" else None)
        self.root.bind("h", lambda e: self.start_move_hero() if self.screen == "game" else None)
        self.root.bind("r", lambda e: self.cast_hero_skill() if self.screen == "game" else None)
        self.root.bind("q", lambda e: self.cast_meteor() if self.screen == "game" else None)
        self.root.bind("w", lambda e: self.cast_nova() if self.screen == "game" else None)
        self.root.bind("e", lambda e: self.cast_overcharge() if self.screen == "game" else None)
        self.root.bind("r", lambda e: self.cast_hero_rally() if self.screen == "game" else None)
        self.root.bind("p", lambda e: self.toggle_pause() if self.screen == "game" else None)
        self.root.bind("m", lambda e: self.toggle_mute())
        self.root.bind("b", lambda e: self.toggle_bgm())
        self.root.bind("c", lambda e: self.toggle_crt() if self.screen == "game" else None)
        self.root.bind("d", lambda e: self.toggle_dmg_numbers() if self.screen == "game" else None)

        sidebar = tk.Frame(main, bg=PAL_BG, width=254)
        sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(8, 0))
        sidebar.pack_propagate(False)

        shop_frame = tk.LabelFrame(sidebar, text=" [1-5] BUILD TOWERS ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=4, relief=tk.RIDGE, bd=3)
        shop_frame.pack(fill=tk.X, pady=(0, 4))

        self.shop_buttons = {}
        for idx, (t_type, d) in enumerate(TOWER_DEFS.items(), start=1):
            btn = tk.Button(
                shop_frame, text=f"[{idx}] {d['name']:<7} {d['cost']}G",
                bg=PAL_DARK, fg=d["color"], font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=8, pady=2,
                command=lambda k=t_type: self.select_build_type(k)
            )
            btn.pack(fill=tk.X, pady=1)
            self.shop_buttons[t_type] = btn

        castle_frame = tk.LabelFrame(sidebar, text=" BASTION KEEP ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=4, relief=tk.RIDGE, bd=3)
        castle_frame.pack(fill=tk.X, pady=(0, 4))

        self.btn_upg_hp = tk.Button(castle_frame, text="FORTIFY +10HP (60G)", bg=PAL_DARK, fg=PAL_PINK,
                                    font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=6, pady=2, command=self.upgrade_bastion_hp)
        self.btn_upg_hp.pack(fill=tk.X, pady=1)

        self.btn_upg_archers = tk.Button(castle_frame, text="KEEP BOWS Lv0 (80G)", bg=PAL_DARK, fg=PAL_BLUE,
                                         font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=6, pady=2, command=self.upgrade_castle_archers)
        self.btn_upg_archers.pack(fill=tk.X, pady=1)

        self.btn_upg_mine = tk.Button(castle_frame, text="GOLD MINE Lv0 (75G)", bg=PAL_DARK, fg=PAL_GOLD,
                                      font=FONT_BTN, relief=tk.RAISED, bd=2, anchor="w", padx=6, pady=2, command=self.upgrade_gold_mine)
        self.btn_upg_mine.pack(fill=tk.X, pady=1)

        hero_frame = tk.LabelFrame(sidebar, text=" [H/R] HERO COMMANDER ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=3, relief=tk.RIDGE, bd=3)
        hero_frame.pack(fill=tk.X, pady=(0, 4))

        self.lbl_hero_info = tk.Label(hero_frame, text="", bg=PAL_DARK, fg=PAL_GOLD, font=("Consolas", 8, "bold"),
                                      anchor="w", padx=6, pady=2)
        self.lbl_hero_info.pack(fill=tk.X, pady=(0, 2))

        h_btn_row = tk.Frame(hero_frame, bg=PAL_PANEL)
        h_btn_row.pack(fill=tk.X)
        self.btn_move_hero = tk.Button(h_btn_row, text="[H] MOVE", bg="#333c57", fg=PAL_CYAN, font=("Consolas", 8, "bold"),
                                       relief=tk.RAISED, bd=2, pady=2, command=self.start_move_hero)
        self.btn_move_hero.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        self.btn_hero_skill = tk.Button(h_btn_row, text="[R] SKILL", bg="#713f12", fg=PAL_GOLD, font=("Consolas", 8, "bold"),
                                        relief=tk.RAISED, bd=2, pady=2, command=self.cast_hero_skill)
        self.btn_hero_skill.pack(side=tk.LEFT, expand=True, fill=tk.X)

        skills_frame = tk.LabelFrame(sidebar, text=" [Q/W/E] SPELLS ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=4, relief=tk.RIDGE, bd=3)
        skills_frame.pack(fill=tk.X, pady=(0, 4))

        self.btn_meteor = tk.Button(skills_frame, text="[Q] METEOR (RDY)", bg="#7c2d12", fg=PAL_GOLD,
                                    font=FONT_BTN, relief=tk.RAISED, bd=2, pady=2, command=self.cast_meteor)
        self.btn_meteor.pack(fill=tk.X, pady=1)

        self.btn_nova = tk.Button(skills_frame, text="[W] FROST NOVA (RDY)", bg="#164e63", fg=PAL_CYAN,
                                  font=FONT_BTN, relief=tk.RAISED, bd=2, pady=2, command=self.cast_nova)
        self.btn_nova.pack(fill=tk.X, pady=1)

        self.btn_overcharge = tk.Button(skills_frame, text="[E] OVERCHARGE (RDY)", bg="#713f12", fg="#fee761",
                                        font=FONT_BTN, relief=tk.RAISED, bd=2, pady=2, command=self.cast_overcharge)
        self.btn_overcharge.pack(fill=tk.X, pady=1)

        self.btn_rally = tk.Button(skills_frame, text="[R] HERO RALLY (RDY)", bg="#1e3a5f", fg=PAL_GOLD,
                                   font=FONT_BTN, relief=tk.RAISED, bd=2, pady=2, command=self.cast_hero_rally)
        self.btn_rally.pack(fill=tk.X, pady=1)

        # Next Wave Preview
        preview_frame = tk.LabelFrame(sidebar, text=" NEXT WAVE INTEL ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=3, relief=tk.RIDGE, bd=3)
        preview_frame.pack(fill=tk.X, pady=(0, 4))
        self.lbl_wave_preview = tk.Label(preview_frame, text="", bg=PAL_DARK, fg=PAL_LIME, font=("Consolas", 8, "bold"),
                                         justify=tk.LEFT, anchor="w", padx=6, pady=3, wraplength=228)
        self.lbl_wave_preview.pack(fill=tk.X)
        self.lbl_combat_tip = tk.Label(preview_frame, text="", bg=PAL_DARK, fg=PAL_GOLD,
                                       font=("Consolas", 8), justify=tk.LEFT, anchor="w",
                                       padx=6, pady=2, wraplength=228)
        self.lbl_combat_tip.pack(fill=tk.X)

        # Tower Inspector (with DPS + Lv5 Evolutions)
        self.insp_frame = tk.LabelFrame(sidebar, text=" INSPECTOR ", bg=PAL_PANEL, fg=PAL_GOLD, font=FONT_TITLE, padx=6, pady=4, relief=tk.RIDGE, bd=3)
        self.lbl_insp = tk.Label(self.insp_frame, text="", bg=PAL_PANEL, fg=PAL_TEXT, justify=tk.LEFT, font=("Consolas", 8, "bold"))
        self.lbl_insp.pack(anchor="w", pady=(0, 3))

        self.btn_target = tk.Button(self.insp_frame, text="AIM: First", bg="#333c57", fg=PAL_TEXT, font=FONT_BTN,
                                    relief=tk.RAISED, bd=2, pady=2, command=self.cycle_target_mode)
        self.btn_target.pack(fill=tk.X, pady=1)

        self.btn_sync_aim = tk.Button(self.insp_frame, text="[SHF+TAB] SYNC AIM", bg="#333c57", fg=PAL_CYAN, font=FONT_BTN,
                                      relief=tk.RAISED, bd=2, pady=2, command=self.sync_target_mode)
        self.btn_sync_aim.pack(fill=tk.X, pady=1)

        self.btn_move = tk.Button(self.insp_frame, text="[V] MOVE (25G)", bg="#333c57", fg=PAL_GOLD, font=FONT_BTN,
                                  relief=tk.RAISED, bd=2, pady=2, command=self.start_move_selected)
        self.btn_move.pack(fill=tk.X, pady=1)

        self.btn_upgrade = tk.Button(self.insp_frame, text="UPGRADE", bg=PAL_BLUE, fg=PAL_DARK, font=FONT_BTN,
                                     relief=tk.RAISED, bd=2, pady=2, command=self.upgrade_selected)
        self.btn_upgrade.pack(fill=tk.X, pady=1)

        # Branching Evolution Buttons (visible when Lv >= 5 and evo is None)
        self.evo_frame = tk.Frame(self.insp_frame, bg=PAL_PANEL)
        self.btn_evo_1 = tk.Button(self.evo_frame, text="", bg="#713f12", fg=PAL_GOLD, font=("Consolas", 8, "bold"),
                                   relief=tk.RAISED, bd=2, pady=2, command=lambda: self.evolve_selected(0))
        self.btn_evo_1.pack(fill=tk.X, pady=1)
        self.btn_evo_2 = tk.Button(self.evo_frame, text="", bg="#581c87", fg=PAL_CYAN, font=("Consolas", 8, "bold"),
                                   relief=tk.RAISED, bd=2, pady=2, command=lambda: self.evolve_selected(1))
        self.btn_evo_2.pack(fill=tk.X, pady=1)

        self.btn_sell = tk.Button(self.insp_frame, text="SELL", bg=PAL_RED, fg=PAL_TEXT, font=FONT_BTN,
                                  relief=tk.RAISED, bd=2, pady=2, command=self.sell_selected)
        self.btn_sell.pack(fill=tk.X, pady=1)

    def _active_stage(self):
        if self.playing_custom and self.custom_map:
            return self.custom_map
        return STAGES[self.selected_stage_idx]

    def _get_biome_tile(self, name: str, biome: str) -> Image.Image:
        if biome == "emerald":
            return self.pil_tiles[name]
        key = (name, biome)
        if key in self.biome_tile_cache:
            return self.biome_tile_cache[key]
        src = self.pil_tiles[name].copy()
        px = src.load()
        w, h = src.size
        is_path = (name == "tile_path")
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                if biome == "desert":
                    if is_path:
                        px[x, y] = (min(255, int(r * 1.15 + 14)), min(255, int(g * 1.12 + 12)), max(0, int(b * 0.78)), a)
                    elif g > r + 10 and g > b + 5:
                        # Remap green grass -> warm canyon sand
                        px[x, y] = (min(255, int(g * 1.28 + 20)), min(255, int(g * 0.98 + 15)), min(255, int(b * 0.65 + 14)), a)
                elif biome == "volcanic":
                    if is_path:
                        px[x, y] = (min(255, int(r * 0.58 + 28)), int(g * 0.44), int(b * 0.48), a)
                    elif g > r + 10 and g > b + 5:
                        # Remap green grass -> dark basalt stone
                        lum = int(r * 0.25 + g * 0.32 + b * 0.28)
                        px[x, y] = (lum + 6, lum, lum + 10, a)
        self.biome_tile_cache[key] = src
        return src

    # --- MAP & CACHE ---
    def _build_stage_path(self):
        stg = self._active_stage()
        self.waypoints_grid = stg["waypoints"]
        self.path_tiles = set()
        for i in range(len(self.waypoints_grid) - 1):
            c1, r1 = self.waypoints_grid[i]
            c2, r2 = self.waypoints_grid[i + 1]
            dc = 0 if c2 == c1 else (1 if c2 > c1 else -1)
            dr = 0 if r2 == r1 else (1 if r2 > r1 else -1)
            c, r = c1, r1
            self.path_tiles.add((c, r))
            steps = 0
            while (c, r) != (c2, r2) and steps < COLS * ROWS:
                if c != c2:
                    c += 1 if c2 > c else -1
                elif r != r2:
                    r += 1 if r2 > r else -1
                self.path_tiles.add((c, r))
                steps += 1
        self.waypoints = [(c * TILE + TILE / 2, r * TILE + TILE / 2) for c, r in self.waypoints_grid]

    def _generate_map_features(self):
        self.tile_variant = {}
        self.special_tiles = {}
        rng = random.Random(f"dih-map-{datetime.date.today().isoformat()}") if self.playing_daily else random
        candidates = []
        for r in range(ROWS):
            for c in range(COLS):
                if (c, r) not in self.path_tiles:
                    self.tile_variant[(c, r)] = 1 if (c * 7 + r * 13) % 3 != 0 else 2
                    candidates.append((c, r))
        rng.shuffle(candidates)
        for pos in candidates[:3]:
            self.special_tiles[pos] = "shrine"
        for pos in candidates[3:6]:
            self.special_tiles[pos] = "gold"
        for pos in candidates[6:13]:
            self.special_tiles[pos] = "rock"
        for pos in candidates[13:16]:
            self.special_tiles[pos] = "ambient"

    def _rebuild_map_cache(self):
        biome = self._active_stage().get("biome", "emerald")
        bg = Image.new("RGBA", (CANVAS_W, CANVAS_H), (26, 28, 44, 255))
        for r in range(ROWS):
            for col in range(COLS):
                x1, y1 = col * TILE, r * TILE
                if (col, r) in self.path_tiles:
                    tile_im = self._get_biome_tile("tile_path", biome)
                else:
                    spec = self.special_tiles.get((col, r))
                    if spec == "gold":
                        tile_im = self._get_biome_tile("tile_gold", biome)
                    elif spec == "shrine":
                        tile_im = self._get_biome_tile("tile_shrine", biome)
                    elif spec == "rock":
                        tile_im = self._get_biome_tile("tile_rock", biome)
                    else:
                        v = self.tile_variant.get((col, r), 1)
                        tile_im = self._get_biome_tile(f"tile_grass_{v}", biome)
                bg.paste(tile_im, (x1, y1))

        # Autotiled road curb edges where path meets non-path tiles
        px = bg.load()
        if biome == "desert":
            curb, hi_curb = (82, 54, 34, 255), (146, 102, 62, 255)
        elif biome == "volcanic":
            curb, hi_curb = (20, 14, 18, 255), (124, 42, 42, 255)
        else:
            curb, hi_curb = (38, 25, 34, 255), (92, 56, 52, 255)
        for col, row in self.path_tiles:
            x0, y0 = col * TILE, row * TILE
            if (col, row - 1) not in self.path_tiles:
                for xx in range(x0, x0 + TILE):
                    for yy in range(y0, y0 + 3):
                        px[xx, yy] = curb if yy < y0 + 2 else hi_curb
            if (col, row + 1) not in self.path_tiles:
                for xx in range(x0, x0 + TILE):
                    for yy in range(y0 + TILE - 3, y0 + TILE):
                        px[xx, yy] = curb
            if (col - 1, row) not in self.path_tiles:
                for yy in range(y0, y0 + TILE):
                    for xx in range(x0, x0 + 3):
                        px[xx, yy] = curb if xx < x0 + 2 else hi_curb
            if (col + 1, row) not in self.path_tiles:
                for yy in range(y0, y0 + TILE):
                    for xx in range(x0 + TILE - 3, x0 + TILE):
                        px[xx, yy] = curb

        self.bg_photo = ImageTk.PhotoImage(bg)
        if self.bg_item is not None:
            self.canvas.itemconfig(self.bg_item, image=self.bg_photo)
        else:
            self.bg_item = self.canvas.create_image(0, 0, image=self.bg_photo, anchor="nw", tags="bg")
            self.canvas.tag_lower(self.bg_item)

    def _create_tower_items(self, t):
        c = self.canvas
        x, y = t["x"], t["y"]
        t["ring_id"] = c.create_rectangle(x - 21, y - 21, x + 21, y + 21, outline="", width=2, tags="tower")
        t["base_id"] = c.create_image(x, y, image=self.sprites[f"tower_base_{t['type']}"], tags="tower")
        t["tur_id"] = c.create_image(x, y, image=self.sprites[f"turret_{t['type']}_{t['turret_idx']}"], tags="tower")
        t["box_id"] = c.create_rectangle(x - 10, y + 11, x + 10, y + 22, fill=PAL_DARK, outline=PAL_BORDER, tags="tower")
        t["lbl_id"] = c.create_text(x, y + 16, text=f"{t['level']}", fill=PAL_GOLD, font=("Consolas", 8, "bold"), tags="tower")
        t["drawn_tur_idx"] = t["turret_idx"]
        self._refresh_tower_tier_ring(t)

    def _refresh_tower_tier_ring(self, t):
        col = ""
        if t["evo"]:
            col = PAL_GOLD if t["level"] >= 10 else PAL_CYAN
        elif t["level"] >= 5:
            col = PAL_LIME
        self.canvas.itemconfig(t["ring_id"], outline=col)

    def _remove_tower_items(self, t):
        for key in ("ring_id", "base_id", "tur_id", "box_id", "lbl_id"):
            if key in t:
                self.canvas.delete(t[key])

    def reset_game(self):
        stg = self._active_stage()
        self.canvas.delete("tower")
        self.canvas.delete("dyn")
        self.last_shake_offset = (0, 0)
        if self.bg_item is not None:
            self.canvas.coords(self.bg_item, 0, 0)
        self._build_stage_path()
        if self.playing_custom and self.custom_map and "special_tiles" in self.custom_map:
            self.tile_variant = {(c, r): (1 if (c * 7 + r * 13) % 3 != 0 else 2)
                                 for r in range(ROWS) for c in range(COLS) if (c, r) not in self.path_tiles}
            self.special_tiles = {
                (int(k.split(",")[0]), int(k.split(",")[1])): v
                for k, v in self.custom_map["special_tiles"].items()
                if (int(k.split(",")[0]), int(k.split(",")[1])) not in self.path_tiles
            }
        else:
            self._generate_map_features()
        self._rebuild_map_cache()

        bonus_hp = 5 if "bastion_armor" in self.perks else 0
        self.hp = 20 + bonus_hp
        self.max_hp = 20 + bonus_hp
        start_g = stg["start_gold"] + (25 if "start_gold" in self.perks else 0)
        self.gold = 9999 if self.test_mode else start_g
        self.wave = max(0, self.test_start_wave - 1)
        self.score = 0
        self.wave_kills = 0
        self.sim_time = 0.0
        self.speed = 1
        self.auto_wave = False
        self.paused = False
        self.game_over = False
        self.stage_victory = False
        self.wave_leaked = False

        self.bastion_hp_lv = 0
        self.castle_archer_lv = 1 if "fast_start" in self.perks else 0
        self.castle_archer_cd = 0.0
        self.gold_mine_lv = 0
        self.mine_timer = 0.0

        self.meteor_cd = 0.0
        self.nova_cd = 0.0
        self.overcharge_cd = 0.0
        self.overcharge_timer = 0.0
        self.hero_rally_timer = 0.0
        hx, hy = self.waypoints[-2] if len(self.waypoints) >= 2 else self.waypoints[-1]
        self.hero = {
            "x": float(hx), "y": float(hy), "tx": float(hx), "ty": float(hy),
            "level": 1, "xp": 0, "xp_next": 60, "damage": 28, "range": 95.0,
            "fire_rate": 1.6, "cooldown": 0.0, "skill_cd": 0.0, "kills": 0, "total_dmg": 0.0,
            "type": "hero", "evo": None, "bonus": None, "flash": 0.0,
        }

        mode_tag = "ENDLESS" if self.endless_mode else f"GOAL W{stg['goal_wave']}"
        self.banner_text = f"{stg['name']} ({mode_tag})"
        self.banner_timer = 3.0
        self.shake_timer = 0.0

        self.placing_type = None
        self.moving_tower = None
        self.moving_hero = False
        self.selected_tower = None
        hdef = HERO_DEFS[self.selected_hero]
        hx, hy = self.waypoints[-1]
        self.hero = {
            "type": self.selected_hero,
            "x": max(TILE / 2, hx - TILE), "y": hy,
            "tx": max(TILE / 2, hx - TILE), "ty": hy,
            "level": 1, "xp": 0, "xp_next": 60,
            "damage": hdef["damage"], "range": hdef["range"], "range_sq": hdef["range"] ** 2,
            "fire_rate": hdef["fire_rate"], "cooldown": 0.0,
            "skill_cd": 0.0, "move_cd": 0.0, "anim_t": 0.0,
            "kills": 0, "total_dmg": 0.0,
        }
        self.hover_tile = None
        self.towers = []
        self.enemies = []
        self.projectiles = []
        self.effects = []
        self.particles = []
        self.floating_texts = []
        self.spawn_queue = []
        self.spawn_timer = 0.0
        self.wave_active = False

        self.btn_speed.config(text="1X", bg="#333c57", fg=PAL_TEXT)
        self.btn_auto.config(text="AUTO:OFF", bg="#333c57", fg=PAL_TEXT)
        self.btn_pause.config(text="PAUSE", bg="#333c57", fg=PAL_TEXT)
        self.insp_frame.pack_forget()
        self.update_hud()
        self.update_wave_preview()

    def cancel_selection(self):
        self.placing_type = None
        self.moving_tower = None
        self.moving_hero = False
        self.selected_tower = None
        hdef = HERO_DEFS[self.selected_hero]
        hx, hy = self.waypoints[-1]
        self.hero = {
            "type": self.selected_hero,
            "x": max(TILE / 2, hx - TILE), "y": hy,
            "tx": max(TILE / 2, hx - TILE), "ty": hy,
            "level": 1, "xp": 0, "xp_next": 60,
            "damage": hdef["damage"], "range": hdef["range"], "range_sq": hdef["range"] ** 2,
            "fire_rate": hdef["fire_rate"], "cooldown": 0.0,
            "skill_cd": 0.0, "move_cd": 0.0, "anim_t": 0.0,
            "kills": 0, "total_dmg": 0.0,
        }
        self.insp_frame.pack_forget()
        self.hud_dirty = True

    def select_build_type(self, t_type):
        self.placing_type = None if self.placing_type == t_type else t_type
        self.moving_tower = None
        self.selected_tower = None
        self.insp_frame.pack_forget()
        self.hud_dirty = True

    def select_tower(self, tower):
        self.selected_tower = tower
        self.placing_type = None
        self.moving_tower = None
        if tower is None:
            self.insp_frame.pack_forget()
        else:
            self.insp_frame.pack(fill=tk.X, pady=(0, 4))
            self.refresh_inspector()
        self.hud_dirty = True

    def cycle_target_mode(self):
        t = self.selected_tower
        if not t:
            return
        idx = TARGET_MODES.index(t["target_mode"])
        t["target_mode"] = TARGET_MODES[(idx + 1) % len(TARGET_MODES)]
        self.refresh_inspector()

    def sync_target_mode(self):
        t = self.selected_tower
        if not t:
            return
        mode = t["target_mode"]
        count = 0
        for other in self.towers:
            if other["type"] == t["type"]:
                other["target_mode"] = mode
                count += 1
        self.floating_texts.append({"x": t["x"], "y": t["y"] - 22, "text": f"SYNCED {count}x {mode.upper()}", "color": PAL_CYAN, "life": 0.9})

    def get_move_cost(self, t) -> int:
        return 25

    def start_move_selected(self):
        t = self.selected_tower
        if not t or self.gold < self.get_move_cost(t):
            return
        self.moving_tower = t
        self.placing_type = None
        self.floating_texts.append({"x": t["x"], "y": t["y"] - 22, "text": "CLICK TILE TO MOVE", "color": PAL_GOLD, "life": 1.0})
        self.hud_dirty = True

    def get_upgrade_cost(self, t):
        return round(t["base_cost"] * 0.75 * (1.34 ** (t["level"] - 1)))

    def get_sell_value(self, t):
        return round(t["total_spent"] * 0.7)

    def _synergy_text(self, t):
        nearby = [o["type"] for o in self.towers if o is not t and
                  (o["x"] - t["x"]) ** 2 + (o["y"] - t["y"]) ** 2 <= 150 * 150]
        if t["type"] == "cannon" and "frost" in nearby:
            return "SYNERGY: FROST +20% vs slowed"
        if t["type"] == "archer" and "alchemist" in nearby:
            return "SYNERGY: ACID +15% vs poisoned"
        if t["type"] == "sniper" and "alchemist" in nearby:
            return "SYNERGY: POISON +20% beam damage"
        if t["type"] == "frost" and "cannon" in nearby:
            return "SYNERGY: CANNON +20% vs chilled"
        return "SYNERGY: Frost+Cannon or Acid+Archer"

    def _synergy_multiplier(self, source, enemy):
        if not source:
            return 1.0
        nearby = [o["type"] for o in self.towers if o is not source and
                  (o["x"] - source["x"]) ** 2 + (o["y"] - source["y"]) ** 2 <= 150 * 150]
        if ((source["type"] == "cannon" and "frost" in nearby) or
                (source["type"] == "frost" and "cannon" in nearby)):
            if enemy["slow_timer"] > 0:
                return 1.20
        if source["type"] == "archer" and "alchemist" in nearby and enemy["poison_timer"] > 0:
            return 1.15
        if source["type"] == "sniper" and "alchemist" in nearby and enemy["poison_timer"] > 0:
            return 1.20
        return 1.0

    def _unlock(self, key, label=None):
        if self.test_mode or key in self.achievements:
            return
        self.achievements.append(key)
        ach = next((a for a in ACHIEVEMENT_DEFS if a["id"] == key), None)
        if ach:
            self.banner_text = f"TROPHY: {ach['name']} (+{ach['reward']}★)"
        else:
            self.banner_text = f"ACHIEVEMENT UNLOCKED: {label or key}"
        self.banner_timer = 2.8
        self.audio.play("victory", 0.05)
        self._save_records()

    def _check_stat_achievements(self):
        if self.test_mode:
            return
        for ach in ACHIEVEMENT_DEFS:
            if ach["stat"] and ach["id"] not in self.achievements:
                if self.stats.get(ach["stat"], 0) >= ach["target"]:
                    self._unlock(ach["id"])

    def refresh_inspector(self):
        t = self.selected_tower
        if not t:
            return
        d = TOWER_DEFS[t["type"]]
        evo_tag = ""
        if t["evo"]:
            for eid, ename, _, _ in EVO_DEFS[t["type"]]:
                if eid == t["evo"]:
                    evo_tag = f" [{ename}]"
        bonus_txt = " +RNG" if t["bonus"] == "shrine" else (" +30%G" if t["bonus"] == "gold" else "")
        crit_pct = (40 if t["evo"] == "marksman" else min(35, 10 + t["level"] * 2)) if t["level"] >= 3 else 0
        if "crit_mastery" in self.perks:
            crit_pct += 6
        elapsed = max(1.0, self.sim_time - t["created_at"])
        dps = t["total_dmg"] / elapsed
        stun_txt = " [STUNNED]" if t["stun_timer"] > 0 else ""
        aura_txt = " [+22% SPD]" if self._is_beacon_buffed(t) else ""

        nxt_dmg = round(t["damage"] * 1.32)
        nxt_rng = round(min(420, t["range"] * 1.05))
        nxt_spd = min(8.5, t["fire_rate"] * 1.06)

        self.lbl_insp.config(
            text=(
                f"{d['name']} LV.{t['level']}{evo_tag}{bonus_txt}{aura_txt}{stun_txt}\n"
                f"DMG:{round(t['damage'])}->{nxt_dmg} RNG:{round(t['range'])}->{nxt_rng}\n"
                f"SPD:{t['fire_rate']:.2f}->{nxt_spd:.2f}/s CRIT:{crit_pct}%\n"
                f"KILLS:{t['kills']} DEALT:{round(t['total_dmg'])} DPS:{dps:.1f}/s"
            )
        )
        self.lbl_insp.config(text=self.lbl_insp.cget("text") + "\nNEXT UPGRADE: DMG +32% | RNG +5% | SPD +6%" + f"\n{self._synergy_text(t)}")
        self.btn_target.config(text=f"[TAB] AIM: {t['target_mode']}")
        upg_cost = self.get_upgrade_cost(t)
        self.btn_upgrade.config(
            text=f"[U] UPGRADE ({upg_cost}G)",
            state=tk.NORMAL if self.gold >= upg_cost else tk.DISABLED
        )

        if t["level"] >= 5 and t["evo"] is None:
            e1, e2 = EVO_DEFS[t["type"]]
            disc = 0.85 if "evo_discount" in self.perks else 1.0
            c1, c2 = round(e1[2] * disc), round(e2[2] * disc)
            self.btn_evo_1.config(text=f"EVO: {e1[1]} ({c1}G) {e1[3]}", state=tk.NORMAL if self.gold >= c1 else tk.DISABLED)
            self.btn_evo_2.config(text=f"EVO: {e2[1]} ({c2}G) {e2[3]}", state=tk.NORMAL if self.gold >= c2 else tk.DISABLED)
            self.evo_frame.pack(fill=tk.X, pady=1)
        else:
            self.evo_frame.pack_forget()

        move_cost = self.get_move_cost(t)
        self.btn_move.config(
            text=f"[V] MOVE ({move_cost}G)",
            bg=PAL_BLUE if self.moving_tower is t else "#333c57",
            fg=PAL_DARK if self.moving_tower is t else PAL_GOLD,
            state=tk.NORMAL if self.gold >= move_cost else tk.DISABLED,
        )

        if "nosell" in self.mutators:
            self.btn_sell.config(text="NO SELL MUTATOR", state=tk.DISABLED)
        else:
            self.btn_sell.config(text=f"[DEL] SELL (+{self.get_sell_value(t)}G)", state=tk.NORMAL)

    def _is_beacon_buffed(self, tower) -> bool:
        for other in self.towers:
            if other is not tower and other["evo"] == "beacon" and other["stun_timer"] <= 0:
                if (other["x"] - tower["x"]) ** 2 + (other["y"] - tower["y"]) ** 2 <= 140 * 140:
                    return True
        return False

    def evolve_selected(self, choice_idx: int):
        t = self.selected_tower
        if not t or t["level"] < 5 or t["evo"] is not None:
            return
        eid, ename, cost, _ = EVO_DEFS[t["type"]][choice_idx]
        if "evo_discount" in self.perks:
            cost = round(cost * 0.85)
        if self.gold < cost:
            return
        self.gold -= cost
        t["total_spent"] += cost
        t["evo"] = eid
        if not self.test_mode:
            self.stats["evolutions_unlocked"] += 1
            self._check_stat_achievements()
        if eid == "marksman":
            t["range"] = min(440, t["range"] * 1.45)
            t["range_sq"] = t["range"] * t["range"]
            t["damage"] *= 1.5
        elif eid == "flak":
            t["fire_rate"] = min(8.5, t["fire_rate"] * 1.9)
        elif eid == "mortar":
            t["damage"] *= 1.25
        elif eid == "permachill":
            t["range"] = min(380, t["range"] * 1.2)
            t["range_sq"] = t["range"] * t["range"]

        self._refresh_tower_tier_ring(t)
        self._spawn_particles(t["x"], t["y"], PAL_CYAN, 14)
        self.floating_texts.append({"x": t["x"], "y": t["y"] - 20, "text": ename + "!", "color": PAL_CYAN, "life": 1.0})
        self.audio.play("victory", 0.05)
        self.hud_dirty = True

    def upgrade_selected(self):
        t = self.selected_tower
        if not t:
            return
        cost = self.get_upgrade_cost(t)
        if self.gold < cost:
            return
        self.gold -= cost
        t["total_spent"] += cost
        t["level"] += 1
        t["damage"] *= 1.32
        t["range"] = min(420, t["range"] * 1.05)
        t["range_sq"] = t["range"] * t["range"]
        t["fire_rate"] = min(8.5, t["fire_rate"] * 1.06)
        self.canvas.itemconfig(t["lbl_id"], text=f"{t['level']}")
        self._refresh_tower_tier_ring(t)
        self._spawn_particles(t["x"], t["y"], PAL_GOLD, 8)
        self.audio.play("build", 0.05)
        self.hud_dirty = True

    def sell_selected(self):
        move_cost = self.get_move_cost(t)
        self.btn_move.config(
            text=f"[V] MOVE ({move_cost}G)",
            bg=PAL_BLUE if self.moving_tower is t else "#333c57",
            fg=PAL_DARK if self.moving_tower is t else PAL_GOLD,
            state=tk.NORMAL if self.gold >= move_cost else tk.DISABLED,
        )

        if "nosell" in self.mutators:
            return
        t = self.selected_tower
        if not t:
            return
        self.gold += self.get_sell_value(t)
        self._remove_tower_items(t)
        self.towers.remove(t)
        self.select_tower(None)
        self.hud_dirty = True

    def upgrade_bastion_hp(self):
        cost = 60 + self.bastion_hp_lv * 45
        if self.gold < cost:
            return
        self.gold -= cost
        self.bastion_hp_lv += 1
        self.max_hp += 10
        self.hp = min(self.max_hp, self.hp + 10)
        self.audio.play("build", 0.05)
        self.hud_dirty = True

    def upgrade_castle_archers(self):
        cost = 80 + self.castle_archer_lv * 65
        if self.gold < cost:
            return
        self.gold -= cost
        self.castle_archer_lv += 1
        self.audio.play("build", 0.05)
        self.hud_dirty = True

    def upgrade_gold_mine(self):
        cost = 75 + self.gold_mine_lv * 60
        if self.gold < cost:
            return
        self.gold -= cost
        self.gold_mine_lv += 1
        self.audio.play("build", 0.05)
        self.hud_dirty = True

    def cast_meteor(self):
        if self.game_over or self.paused or self.meteor_cd > 0:
            return
        cd_mult = 0.85 if "spell_cd" in self.perks else 1.0
        self.meteor_cd = 0.0 if self.test_mode else 18.0 * cd_mult
        self.shake_timer = 0.25
        self.audio.play("skill", 0.05)
        dmg = 130 + self.wave * 38
        for e in list(self.enemies):
            self._damage_enemy(e, dmg, None)
            self.effects.append({"kind": "ring", "x": e["x"], "y": e["y"], "r": 40, "color": PAL_PINK, "life": 0.28})
            self._spawn_particles(e["x"], e["y"], PAL_GOLD, 6)
        self.hud_dirty = True

    def cast_nova(self):
        if self.game_over or self.paused or self.nova_cd > 0:
            return
        cd_mult = 0.85 if "spell_cd" in self.perks else 1.0
        self.nova_cd = 0.0 if self.test_mode else 14.0 * cd_mult
        self.audio.play("frost", 0.05)
        for e in self.enemies:
            e["slow_factor"] = max(e["slow_factor"], 0.65)
            e["slow_timer"] = 3.5
            self.effects.append({"kind": "ring", "x": e["x"], "y": e["y"], "r": 32, "color": PAL_CYAN, "life": 0.28})
            self._spawn_particles(e["x"], e["y"], PAL_CYAN, 5)
        self.hud_dirty = True

    def cast_overcharge(self):
        if self.game_over or self.paused or self.overcharge_cd > 0:
            return
        cd_mult = 0.85 if "spell_cd" in self.perks else 1.0
        self.overcharge_cd = 0.0 if self.test_mode else 22.0 * cd_mult
        self.overcharge_timer = 6.0
        self.audio.play("skill", 0.05)
        for t in self.towers:
            self._spawn_particles(t["x"], t["y"], "#fee761", 6)
        self.hud_dirty = True

    def start_move_hero(self):
        if self.game_over or self.paused or self.hero["move_cd"] > 0:
            return
        self.moving_hero = not self.moving_hero
        self.placing_type = None
        self.moving_tower = None
        self.selected_tower = None
        self.insp_frame.pack_forget()
        self.hud_dirty = True

    def cast_hero_skill(self):
        if self.game_over or self.paused or self.hero["skill_cd"] > 0:
            return
        h = self.hero
        hdef = HERO_DEFS[h["type"]]
        cd_mult = 0.85 if "spell_cd" in self.perks else 1.0
        h["skill_cd"] = 0.0 if self.test_mode else hdef["active_cd"] * cd_mult
        self.audio.play("skill", 0.05)

        if h["type"] == "paladin":
            dmg = 110 + h["level"] * 25
            self.shake_timer = 0.2
            self.effects.append({"kind": "ring", "x": h["x"], "y": h["y"], "r": 125, "color": PAL_GOLD, "life": 0.3})
            self._spawn_particles(h["x"], h["y"], PAL_GOLD, 12)
            for e in list(self.enemies):
                if (e["x"] - h["x"]) ** 2 + (e["y"] - h["y"]) ** 2 <= 125 * 125:
                    self._damage_enemy(e, dmg, None, hero=h)
                    if e["type"] != "boss":
                        e["stun_timer"] = max(e["stun_timer"], 1.5)
            if self.hp < self.max_hp:
                self.hp = min(self.max_hp, self.hp + 1)
                self.floating_texts.append({"x": h["x"], "y": h["y"] - 22, "text": "+1 HP!", "color": PAL_LIME, "life": 0.8})
        else:
            # Ranger Arrow Storm: 8 rapid bolts
            in_rng = [e for e in self.enemies if (e["x"] - h["x"]) ** 2 + (e["y"] - h["y"]) ** 2 <= (h["range"] * 1.25) ** 2]
            if in_rng:
                for i in range(8):
                    tgt = in_rng[i % len(in_rng)]
                    self.projectiles.append({
                        "x": h["x"], "y": h["y"], "target": tgt,
                        "speed": 620, "damage": h["damage"] * 1.35,
                        "splash": 0, "slow": 0.0, "slow_dur": 0.0, "stun": 0.0, "shatter": False,
                        "color": PAL_CYAN, "source": None, "hero": h
                    })
                self._spawn_particles(h["x"], h["y"], PAL_CYAN, 10)
        self.hud_dirty = True

    def _grant_hero_xp(self, amount: int):
        h = self.hero
        h["xp"] += amount
        while h["xp"] >= h["xp_next"]:
            h["xp"] -= h["xp_next"]
            h["level"] += 1
            h["xp_next"] = round(h["xp_next"] * 1.35)
            h["damage"] *= 1.25
            h["fire_rate"] = min(5.0, h["fire_rate"] * 1.05)
            self._spawn_particles(h["x"], h["y"], PAL_GOLD, 12)
            self.floating_texts.append({"x": h["x"], "y": h["y"] - 22, "text": f"HERO LV.{h['level']}!", "color": PAL_GOLD, "life": 1.0})
            self.audio.play("victory", 0.05)

    def toggle_speed(self):
        self.speed = 1 if self.speed == 3 else self.speed + 1
        self.btn_speed.config(text=f"{self.speed}X", bg=PAL_BLUE if self.speed > 1 else "#333c57", fg=PAL_DARK if self.speed > 1 else PAL_TEXT)

    def toggle_auto(self):
        self.auto_wave = not self.auto_wave
        self.btn_auto.config(text=f"AUTO:{'ON' if self.auto_wave else 'OFF'}", bg=PAL_GREEN if self.auto_wave else "#333c57", fg=PAL_DARK if self.auto_wave else PAL_TEXT)

    def toggle_pause(self):
        if self.game_over:
            return
        self._set_paused(
            not self.paused,
            banner="PAUSED — P/SPACE TO RESUME | 1-5 BUILD | Q/W/E SPELLS" if not self.paused else "RESUMED",
        )

    def _set_paused(self, paused, banner=None):
        self.paused = paused
        self.btn_pause.config(
            text="RESUME" if paused else "PAUSE",
            bg=PAL_GOLD if paused else "#333c57",
            fg=PAL_DARK if paused else PAL_TEXT,
        )
        if banner is not None:
            self.banner_text = banner
            self.banner_timer = 1.5

    def toggle_mute(self):
        self.audio.sfx_muted = not self.audio.sfx_muted
        self._refresh_settings_controls()

    def toggle_bgm(self):
        self.audio.toggle_bgm()
        self._refresh_settings_controls()

    def toggle_crt(self):
        self.crt_enabled = not self.crt_enabled
        self._refresh_settings_controls()

    def toggle_dmg_numbers(self):
        self.show_dmg_numbers = not self.show_dmg_numbers
        self._refresh_settings_controls()

    def _refresh_settings_controls(self):
        bgm_txt = "BGM:OFF" if self.audio.bgm_muted else "BGM:ON"
        self.btn_menu_bgm.config(text=bgm_txt)
        try:
            settings_open = self.settings_win is not None and self.settings_win.winfo_exists()
        except tk.TclError:
            self.settings_win = None
            settings_open = False
        if not settings_open:
            return
        sfx_on = not self.audio.sfx_muted
        self.btn_set_sfx.config(text="SFX:ON" if sfx_on else "SFX:OFF", bg="#333c57", fg=PAL_TEXT)
        self.btn_set_bgm.config(text=bgm_txt, bg="#333c57", fg=PAL_CYAN if not self.audio.bgm_muted else PAL_TEXT)
        self.btn_set_crt.config(
            text="CRT:ON" if self.crt_enabled else "CRT:OFF",
            bg=PAL_PURPLE if self.crt_enabled else "#333c57",
            fg=PAL_DARK if self.crt_enabled else PAL_TEXT,
        )
        self.btn_set_dmg.config(
            text="DMG:ON" if self.show_dmg_numbers else "DMG:OFF",
            bg="#333c57" if self.show_dmg_numbers else PAL_DARK,
            fg=PAL_LIME if self.show_dmg_numbers else "#7b8aa8",
        )

    def _build_wave_composition(self, wave_num: int):
        hp_scale = 1.16 ** (wave_num - 1)
        count = 6 + min(42, wave_num * 2)
        queue = []
        if wave_num % 5 == 0:
            boss_name = BOSS_NAMES[((wave_num // 5) - 1) % len(BOSS_NAMES)]
            boss_count = 1 + (wave_num // 15)
            for _ in range(boss_count):
                queue.append(("boss", hp_scale * (1.35 if wave_num % 10 == 0 else 1.0), boss_name))

        for i in range(count):
            if wave_num == 1:
                t = "scout"
            elif wave_num >= 6 and i % 7 == 0:
                t = "knight"
            elif wave_num >= 4 and i % 6 == 0:
                t = "necro"
            elif wave_num >= 3 and i % 5 == 0:
                t = "bat"
            elif wave_num % 3 == 0 and i % 2 == 0:
                t = "swarm"
            elif wave_num >= 3 and i % 4 == 0:
                t = "tank"
            elif i % 2 == 0:
                t = "scout"
            else:
                t = "soldier"
            queue.append((t, hp_scale, None))
        return queue

    def update_hud(self):
        stg = self._active_stage()
        self.lbl_hp.config(text=f"HP:{self.hp}/{self.max_hp}")
        self.lbl_gold.config(text=f"GOLD:{self.gold}")
        wave_goal = "INF" if self.endless_mode else str(stg["goal_wave"])
        self.lbl_wave.config(text=f"W:{self.wave}/{wave_goal}")
        self.lbl_score.config(text=f"SCR:{self.score}")
        stg_tag = "CST" if self.playing_custom else f"STG {stg['id'] + 1}"
        self.lbl_stage.config(text=stg_tag + (" [TST]" if self.test_mode else ""))

        hp_cost = 60 + self.bastion_hp_lv * 45
        self.btn_upg_hp.config(text=f"FORTIFY +10HP ({hp_cost}G)")

        ca_cost = 80 + self.castle_archer_lv * 65
        self.btn_upg_archers.config(text=f"KEEP BOWS Lv{self.castle_archer_lv} ({ca_cost}G)")

        gm_cost = 75 + self.gold_mine_lv * 60
        self.btn_upg_mine.config(text=f"GOLD MINE Lv{self.gold_mine_lv} ({gm_cost}G)")

        self.btn_meteor.config(
            text=f"[Q] METEOR ({self.meteor_cd:.1f}S)" if self.meteor_cd > 0 else "[Q] METEOR (RDY)",
            state=tk.DISABLED if self.meteor_cd > 0 else tk.NORMAL
        )
        self.btn_nova.config(
            text=f"[W] NOVA ({self.nova_cd:.1f}S)" if self.nova_cd > 0 else "[W] FROST NOVA (RDY)",
            state=tk.DISABLED if self.nova_cd > 0 else tk.NORMAL
        )
        if self.overcharge_timer > 0:
            self.btn_overcharge.config(text=f"[E] HYPER! ({self.overcharge_timer:.1f}S)", state=tk.DISABLED)
        elif self.overcharge_cd > 0:
            self.btn_overcharge.config(text=f"[E] CHARGE ({self.overcharge_cd:.1f}S)", state=tk.DISABLED)
        else:
            self.btn_overcharge.config(text="[E] OVERCHARGE (RDY)", state=tk.NORMAL)

        if self.hero_rally_timer > 0:
            self.btn_rally.config(text=f"[R] RALLY! ({self.hero_rally_timer:.1f}S)", state=tk.DISABLED)
        elif self.hero["skill_cd"] > 0:
            self.btn_rally.config(text=f"[R] RALLY ({self.hero['skill_cd']:.1f}S)", state=tk.DISABLED)
        else:
            self.btn_rally.config(text="[R] HERO RALLY (RDY)", state=tk.NORMAL)

        for k, btn in self.shop_buttons.items():
            btn.config(bg="#3b5dc9" if self.placing_type == k else PAL_DARK)

        h = self.hero
        hdef = HERO_DEFS[h["type"]]
        self.lbl_hero_info.config(
            text=f"{hdef['name']} LV.{h['level']}  XP:{h['xp']}/{h['xp_next']}  DMG:{round(h['damage'])}",
            fg=hdef["color"]
        )
        if h["move_cd"] > 0:
            self.btn_move_hero.config(text=f"[H] MOVE ({h['move_cd']:.1f}S)", state=tk.DISABLED, bg="#333c57", fg=PAL_TEXT)
        elif self.moving_hero:
            self.btn_move_hero.config(text="CLICK MAP...", state=tk.NORMAL, bg=PAL_BLUE, fg=PAL_DARK)
        else:
            self.btn_move_hero.config(text="[H] MOVE", state=tk.NORMAL, bg="#333c57", fg=PAL_CYAN)

        if h["skill_cd"] > 0:
            self.btn_hero_skill.config(text=f"[R] ({h['skill_cd']:.1f}S)", state=tk.DISABLED)
        else:
            self.btn_hero_skill.config(text=f"[R] {hdef['active_name']}", state=tk.NORMAL)

        if self.selected_tower:
            self.refresh_inspector()
        self.hud_dirty = False

    def update_wave_preview(self):
        nxt = self.wave + 1
        q = self._build_wave_composition(nxt)
        counts = {}
        for etype, _, _ in q:
            counts[etype] = counts.get(etype, 0) + 1
        summary = ", ".join(f"{cnt}x {ENEMY_DEFS[et]['name']}" for et, cnt in counts.items())
        self.lbl_wave_preview.config(text=f"W{nxt}: {summary}")

        # Keep the next actionable decision visible beside the wave forecast.
        # The tips are deliberately tied to the upcoming threats, so this panel
        # remains useful after the early-game tutorial period.
        map_tip = [
            "MAP TIP: Use the central bends for high-value Cannon splash.",
            "MAP TIP: Twin loops reward Frost at the crossover turns.",
            "MAP TIP: Tight zigzags favor short-range towers and early upgrades.",
        ][self.selected_stage_idx]
        if "boss" in counts:
            tip = "TIP: Save METEOR for the Titan and use OVERCHARGE on your highest-DPS tower."
        elif "bat" in counts:
            tip = "TIP: Bats ignore normal Frost slow. Cover the route with Archer or Laser."
        elif "necro" in counts:
            tip = "TIP: Focus Necros early; their summoned Crawlers can overwhelm narrow turns."
        elif "tank" in counts:
            tip = "TIP: Cannon splash and Alchemist poison are efficient against Brutes."
        elif "scout" in counts or "swarm" in counts:
            tip = "TIP: Fast enemies reward short-range coverage and early wave placement."
        else:
            tip = "TIP: Click a tower to change its aim mode, upgrade it, or sell it."
        self.lbl_combat_tip.config(text=f"{map_tip}\n{tip}")

        if self.wave_active and self.spawn_queue:
            self.btn_wave.config(text=f"WAVE {self.wave}...", state=tk.DISABLED)
        elif self.wave_active:
            early_bonus = min(60, 10 + len(self.enemies) * 2 + self.wave)
            self.btn_wave.config(text=f"EARLY W{nxt} +{early_bonus}G", state=tk.NORMAL)
        else:
            self.btn_wave.config(text=f"WAVE {nxt} [SPC]", state=tk.NORMAL)

    def start_next_wave(self):
        if self.game_over or self.stage_victory or self.paused:
            return
        if self.wave_active and self.spawn_queue:
            return
        if self.wave_active and not self.spawn_queue:
            early_bonus = min(60, 10 + len(self.enemies) * 2 + self.wave)
            self.gold += early_bonus
            self.floating_texts.append({"x": CANVAS_W // 2, "y": 54, "text": f"EARLY SEND +{early_bonus}G!", "color": PAL_GOLD, "life": 1.1})
        self.wave += 1
        self.wave_leaked = False
        if self.wave > self.best_wave:
            self.best_wave = self.wave
            self._save_records()

        self.wave_active = True
        self.spawn_queue.extend(self._build_wave_composition(self.wave))

        if self.wave % 5 == 0:
            boss_name = self.spawn_queue[0][2]
            self.banner_text = f"WARNING! {boss_name} APPROACHING!"
            self.banner_timer = 3.2
            self.shake_timer = 0.22
            self.audio.play("boss", 0.1)
        elif self.wave % 3 == 0:
            self.banner_text = f"WAVE {self.wave} — ZOMBIE SWARM!"
            self.banner_timer = 2.4
            self.audio.play("wave", 0.1)
        else:
            self.banner_text = f"WAVE {self.wave} — HOLD THE LINE!"
            self.banner_timer = 2.0
            self.audio.play("wave", 0.1)

        self.spawn_timer = 0.0
        self.hud_dirty = True
        self.update_wave_preview()

    def on_mouse_move(self, event):
        col = event.x // TILE
        row = event.y // TILE
        if 0 <= col < COLS and 0 <= row < ROWS:
            self.hover_tile = (col, row)
        else:
            self.hover_tile = None

    def on_canvas_right_click(self, event):
        if self.placing_type or self.moving_tower or self.selected_tower:
            self.cancel_selection()
            return
        if not self.game_over and not self.stage_victory:
            self.hero["tx"] = max(20.0, min(CANVAS_W - 20.0, float(event.x)))
            self.hero["ty"] = max(20.0, min(CANVAS_H - 20.0, float(event.y)))
            self.effects.append({"kind": "ring", "x": self.hero["tx"], "y": self.hero["ty"], "r": 14, "color": PAL_GOLD, "life": 0.25})

    def cast_hero_rally(self):
        if self.game_over or self.paused or self.hero["skill_cd"] > 0:
            return
        cd_mult = 0.85 if "spell_cd" in self.perks else 1.0
        self.hero["skill_cd"] = 0.0 if self.test_mode else 12.0 * cd_mult
        self.hero_rally_timer = 4.0
        hx, hy = self.hero["x"], self.hero["y"]
        dmg = 60 + self.hero["level"] * 25
        for e in list(self.enemies):
            if (e["x"] - hx) ** 2 + (e["y"] - hy) ** 2 <= 110 * 110:
                self._damage_enemy(e, dmg, self.hero)
                if e["type"] != "boss":
                    e["stun_timer"] = max(e["stun_timer"], 1.0)
        self.effects.append({"kind": "ring", "x": hx, "y": hy, "r": 110, "color": PAL_GOLD, "life": 0.35})
        self._spawn_particles(hx, hy, PAL_GOLD, 10)
        self.floating_texts.append({"x": hx, "y": hy - 22, "text": "HERO RALLY!", "color": PAL_GOLD, "life": 0.9})
        self.audio.play("skill", 0.05)
        self.hud_dirty = True

    def on_canvas_click(self, event):
        if self.game_over:
            self.reset_game()
            return
        if self.stage_victory:
            self.stage_victory = False
            self.endless_mode = True
            self.banner_text = "ENDLESS MODE UNLOCKED!"
            self.banner_timer = 2.5
            self.hud_dirty = True
            self.update_wave_preview()
            return

        col = event.x // TILE
        row = event.y // TILE
        if not (0 <= col < COLS and 0 <= row < ROWS):
            return

        if self.moving_hero:
            if self.special_tiles.get((col, row)) == "rock":
                return
            self.hero["x"] = col * TILE + TILE / 2
            self.hero["y"] = row * TILE + TILE / 2
            self.hero["tx"] = self.hero["x"]
            self.hero["ty"] = self.hero["y"]
            self.hero["move_cd"] = 0.0 if self.test_mode else 4.0
            self.moving_hero = False
            self._spawn_particles(self.hero["x"], self.hero["y"], HERO_DEFS[self.hero["type"]]["color"], 10)
            self.audio.play("build", 0.05)
            self.hud_dirty = True
            return

        for t in self.towers:
            if t["col"] == col and t["row"] == row:
                self.select_tower(t)
                return

        if self.special_tiles.get((col, row)) == "rock":
            if self.gold >= 25:
                self.gold -= 25
                del self.special_tiles[(col, row)]
                self._rebuild_map_cache()
                cx, cy = col * TILE + TILE / 2, row * TILE + TILE / 2
                self._spawn_particles(cx, cy, "#94b0c2", 12)
                self.floating_texts.append({"x": cx, "y": cy - 10, "text": "CLEARED!", "color": PAL_LIME, "life": 0.7})
                self.audio.play("boom", 0.05)
                self.hud_dirty = True
            else:
                cx, cy = col * TILE + TILE / 2, row * TILE + TILE / 2
                self.floating_texts.append({"x": cx, "y": cy - 10, "text": "NEED 25G", "color": PAL_RED, "life": 0.7})
            return

        if self.moving_tower:
            mt = self.moving_tower
            if (col, row) in self.path_tiles or self.special_tiles.get((col, row)) in ("rock", "ambient"):
                return
            if any(t["col"] == col and t["row"] == row for t in self.towers):
                return
            cost = self.get_move_cost(mt)
            if self.gold < cost:
                self.moving_tower = None
                return
            self.gold -= cost
            nx, ny = col * TILE + TILE / 2, row * TILE + TILE / 2
            dx, dy = nx - mt["x"], ny - mt["y"]
            for key in ("ring_id", "base_id", "tur_id", "box_id", "lbl_id"):
                if key in mt:
                    self.canvas.move(mt[key], dx, dy)
            old_bonus = mt.get("bonus")
            new_bonus = self.special_tiles.get((col, row))
            if old_bonus == "shrine":
                mt["range"] /= 1.25
            if new_bonus == "shrine":
                mt["range"] *= 1.25
            mt["range_sq"] = mt["range"] * mt["range"]
            mt["col"], mt["row"] = col, row
            mt["x"], mt["y"] = nx, ny
            mt["bonus"] = new_bonus
            self.moving_tower = None
            self._spawn_particles(nx, ny, PAL_CYAN, 10)
            self.floating_texts.append({"x": nx, "y": ny - 18, "text": "MOVED!", "color": PAL_CYAN, "life": 0.7})
            self.audio.play("build", 0.05)
            self.select_tower(mt)
            self.hud_dirty = True
            return

        if self.placing_type:
            if (col, row) in self.path_tiles or self.special_tiles.get((col, row)) == "ambient":
                return
                return
            d = TOWER_DEFS[self.placing_type]
            if self.gold < d["cost"]:
                return
            self.gold -= d["cost"]
            bonus = self.special_tiles.get((col, row))
            rng = d["range"] * (1.25 if bonus == "shrine" else 1.0) * (1.08 if "tower_range" in self.perks else 1.0)
            tower = {
                "type": self.placing_type, "col": col, "row": row,
                "x": col * TILE + TILE / 2, "y": row * TILE + TILE / 2,
                "level": 1, "base_cost": d["cost"], "total_spent": d["cost"],
                "damage": d["damage"], "range": rng, "range_sq": rng * rng, "fire_rate": d["fire_rate"],
                "cooldown": 0.0, "angle": 0.0, "turret_idx": 0, "kills": 0, "total_dmg": 0.0,
                "created_at": self.sim_time, "target_mode": "First", "flash": 0.0,
                "stun_timer": 0.0, "bonus": bonus, "evo": None,
                "last_target_id": None, "meltdown_stacks": 0,
            }
            self.towers.append(tower)
            self._create_tower_items(tower)
            self._spawn_particles(tower["x"], tower["y"], d["color"], 8)
            self.audio.play("build", 0.05)
            self.select_tower(tower)
            self.hud_dirty = True
        else:
            self.select_tower(None)

    def _spawn_particles(self, x, y, color, count=6):
        if len(self.particles) > 60:
            return
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(45, 140)
            self.particles.append({
                "x": x, "y": y,
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "color": color, "life": random.uniform(0.18, 0.35), "size": random.randint(2, 4)
            })

    def _spawn_enemy(self, e_type, hp_scale, boss_name=None, pos=None, wp_index=1, dist_traveled=0.0):
        d = ENEMY_DEFS[e_type]
        sx, sy = pos if pos else self.waypoints[0]
        speed_scale = min(1.85, 1.0 + (self.wave - 1) * 0.015)
        if "armored" in self.mutators:
            hp_scale *= 1.35
        if "turbo" in self.mutators:
            speed_scale *= 1.30
        self.enemies.append({
            "id": random.randint(1, 10**9),
            "type": e_type, "boss_name": boss_name, "x": sx, "y": sy, "wp_index": wp_index,
            "hp": round(d["hp"] * hp_scale), "max_hp": round(d["hp"] * hp_scale),
            "speed": d["speed"] * speed_scale, "reward": d["reward"] + self.wave // 3,
            "color": d["color"], "radius": d["radius"],
            "shield": 4 if e_type == "knight" else 0,
            "max_shield": 4 if e_type == "knight" else 0,
            "slow_timer": 0.0, "slow_factor": 0.0, "shatter_mark": False,
            "poison_timer": 0.0, "poison_dps": 0.0, "poison_source": None,
            "stun_timer": 0.0, "haste_timer": 0.0, "hit_flash": 0.0,
            "ability_cd": 4.5 if e_type == "necro" else (6.0 if e_type == "boss" else 0.0),
            "walk_phase": random.uniform(0.0, 2.0),
            "dist_traveled": dist_traveled, "dead": False, "reached": False
        })

    def _damage_enemy(self, e, amount, source, hero=None):
        if e["dead"] or e["reached"]:
            return
        is_crit = False
        if source:
            if source.get("evo") == "marksman":
                crit_chance = 0.40
            elif source["level"] >= 3:
                crit_chance = min(0.35, 0.10 + source["level"] * 0.02)
            else:
                crit_chance = 0.0
            if "crit_mastery" in self.perks:
                crit_chance += 0.06
            if crit_chance > 0 and random.random() < crit_chance:
                amount *= 2.0
                is_crit = True

        # Ice Shatter bonus (+30% damage on slowed enemies)
        if e["slow_timer"] > 0 and e["shatter_mark"]:
            amount *= 1.30
        amount *= self._synergy_multiplier(source, e)

        # Shielded Knight absorbs 70% of first 4 hits
        if e["shield"] > 0:
            e["shield"] -= 1
            amount *= 0.30
            self.floating_texts.append({"x": e["x"], "y": e["y"] - 20, "text": "BLOCK!", "color": PAL_CYAN, "life": 0.4})

        e["hp"] -= amount
        e["hit_flash"] = 0.08
        if source:
            source["total_dmg"] += amount
        if hero:
            hero["total_dmg"] += amount

        if is_crit:
            self.floating_texts.append({"x": e["x"], "y": e["y"] - 18, "text": "CRIT!", "color": PAL_PINK, "life": 0.5})
        elif self.show_dmg_numbers and amount >= 1:
            self.floating_texts.append({"x": e["x"] + random.randint(-6, 6), "y": e["y"] - 12,
                                        "text": str(round(amount)), "color": "#f4f4f4", "life": 0.35})

        if e["hp"] <= 0 and not e["dead"]:
            e["dead"] = True
            gold_gain = e["reward"]
            if source and source.get("bonus") == "gold":
                gold_gain = round(gold_gain * 1.3)
            if "bounty" in self.perks:
                gold_gain = round(gold_gain * 1.1)
            mut_mult = 1.0 + sum(m["mult"] for m in MUTATOR_DEFS if m["id"] in self.mutators)
            self.gold += gold_gain
            self.score += round(gold_gain * 2 * mut_mult)
            self.wave_kills += 1
            if not self.test_mode:
                self.stats["total_kills"] += 1
                if e["type"] == "boss":
                    self.stats["bosses_slain"] += 1
                self._check_stat_achievements()
            if len(self.towers) >= 5:
                self._unlock("full_battery")
            if self.score >= 5000:
                self._unlock("high_roller")
            if self.score >= 25000:
                self._unlock("arcade_legend")
                self._unlock("high_roller", "HIGH ROLLER — 5000 score")
            if self.score > self.best_score:
                self.best_score = self.score
            if source:
                source["kills"] += 1
            if hero:
                hero["kills"] += 1
                self._grant_hero_xp(10)
            self._spawn_particles(e["x"], e["y"], e["color"], 6)
            self.floating_texts.append({"x": e["x"], "y": e["y"] - 10, "text": f"+{gold_gain}G", "color": PAL_GOLD, "life": 0.65})
            self.hud_dirty = True

    def _pick_targets(self, t, max_count: int = 1):
        tx, ty, r_sq = t["x"], t["y"], t["range_sq"]
        in_range = []
        for e in self.enemies:
            dx = e["x"] - tx
            dy = e["y"] - ty
            d_sq = dx * dx + dy * dy
            if d_sq <= r_sq:
                in_range.append((d_sq, e))
        if not in_range:
            return []
        mode = t["target_mode"]
        if mode == "First":
            in_range.sort(key=lambda it: it[1]["dist_traveled"], reverse=True)
        elif mode == "Last":
            in_range.sort(key=lambda it: it[1]["dist_traveled"])
        elif mode == "Air First":
            in_range.sort(key=lambda it: (it[1]["type"] == "bat", it[1]["dist_traveled"]), reverse=True)
        elif mode == "Strongest":
            in_range.sort(key=lambda it: it[1]["hp"], reverse=True)
        elif mode == "Weakest":
            in_range.sort(key=lambda it: it[1]["hp"])
        else:
            in_range.sort(key=lambda it: it[0])
        return [it[1] for it in in_range[:max_count]]

    def _update(self, dt):
        if self.screen != "game" or self.game_over or self.stage_victory or self.paused:
            return
        sim_dt = dt * self.speed
        self.sim_time += sim_dt
        self.portal_anim_t += dt

        if self.banner_timer > 0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        cd_ticked = False
        if self.meteor_cd > 0:
            self.meteor_cd = max(0.0, self.meteor_cd - sim_dt)
            cd_ticked = True
        if self.nova_cd > 0:
            self.nova_cd = max(0.0, self.nova_cd - sim_dt)
            cd_ticked = True
        if self.overcharge_cd > 0:
            self.overcharge_cd = max(0.0, self.overcharge_cd - sim_dt)
            cd_ticked = True
        if self.overcharge_timer > 0:
            self.overcharge_timer = max(0.0, self.overcharge_timer - sim_dt)
            cd_ticked = True
        if self.hero_rally_timer > 0:
            self.hero_rally_timer = max(0.0, self.hero_rally_timer - sim_dt)
            cd_ticked = True
        if self.hero["skill_cd"] > 0:
            self.hero["skill_cd"] = max(0.0, self.hero["skill_cd"] - sim_dt)
            cd_ticked = True

        # Hero movement & combat
        h = self.hero
        if h.get("flash", 0.0) > 0:
            h["flash"] = max(0.0, h["flash"] - sim_dt)
        hdx, hdy = h["tx"] - h["x"], h["ty"] - h["y"]
        hdist = math.hypot(hdx, hdy)
        if hdist > 2.0:
            hstep = min(hdist, 145.0 * sim_dt)
            h["x"] += (hdx / hdist) * hstep
            h["y"] += (hdy / hdist) * hstep
        h["cooldown"] = max(0.0, h["cooldown"] - sim_dt)
        if h["cooldown"] <= 0 and self.enemies:
            r_sq = h["range"] * h["range"]
            in_r = [e for e in self.enemies if (e["x"] - h["x"]) ** 2 + (e["y"] - h["y"]) ** 2 <= r_sq]
            if in_r:
                tgt = max(in_r, key=lambda e: e["dist_traveled"])
                h["cooldown"] = 1.0 / h["fire_rate"]
                h["flash"] = 0.08
                prev_kills = h["kills"]
                self._damage_enemy(tgt, h["damage"], h)
                self.effects.append({"kind": "beam", "x1": h["x"], "y1": h["y"], "x2": tgt["x"], "y2": tgt["y"], "color": PAL_GOLD, "life": 0.10})
                if h["kills"] > prev_kills:
                    h["xp"] += 15 * (h["kills"] - prev_kills)
                    while h["xp"] >= h["xp_next"]:
                        h["xp"] -= h["xp_next"]
                        h["level"] += 1
                        h["xp_next"] = round(h["xp_next"] * 1.4)
                        h["damage"] += 8
                        self.floating_texts.append({"x": h["x"], "y": h["y"] - 22, "text": f"HERO LV.{h['level']}!", "color": PAL_CYAN, "life": 1.0})

        h = self.hero
        h["anim_t"] += dt
        if h["skill_cd"] > 0:
            h["skill_cd"] = max(0.0, h["skill_cd"] - sim_dt)
            cd_ticked = True
        if h["move_cd"] > 0:
            h["move_cd"] = max(0.0, h["move_cd"] - sim_dt)
            cd_ticked = True
        h["cooldown"] = max(0.0, h["cooldown"] - sim_dt)
        if h["cooldown"] <= 0 and self.enemies:
            hr_sq = h["range_sq"]
            in_rng = [e for e in self.enemies if (e["x"] - h["x"]) ** 2 + (e["y"] - h["y"]) ** 2 <= hr_sq]
            if in_rng:
                in_rng.sort(key=lambda e: e["dist_traveled"], reverse=True)
                h["cooldown"] = 1.0 / h["fire_rate"]
                if h["type"] == "paladin":
                    for tgt in in_rng[:3]:
                        self._damage_enemy(tgt, h["damage"], None, hero=h)
                    self.effects.append({"kind": "ring", "x": h["x"], "y": h["y"], "r": h["range"] * 0.7, "color": PAL_GOLD, "life": 0.16})
                    self.audio.play("shoot", 0.14)
                else:
                    self.projectiles.append({
                        "x": h["x"], "y": h["y"], "target": in_rng[0],
                        "speed": 560, "damage": h["damage"],
                        "splash": 0, "slow": 0.0, "slow_dur": 0.0, "stun": 0.0, "shatter": False,
                        "color": PAL_LIME, "source": None, "hero": h
                    })
                    self.audio.play("shoot", 0.14)

        if self.gold_mine_lv > 0 and self.wave_active:
            self.mine_timer += sim_dt
            if self.mine_timer >= 2.0:
                self.mine_timer -= 2.0
                mine_gain = self.gold_mine_lv * 4
                if "mine_efficiency" in self.perks:
                    mine_gain = round(mine_gain * 1.25)
                self.gold += mine_gain
                self.hud_dirty = True

        if self.castle_archer_lv > 0 and self.enemies:
            self.castle_archer_cd = max(0.0, self.castle_archer_cd - sim_dt)
            if self.castle_archer_cd <= 0:
                self.castle_archer_cd = max(0.22, 1.1 - self.castle_archer_lv * 0.06)
                target = max(self.enemies, key=lambda e: e["dist_traveled"])
                ex, ey = self.waypoints[-1]
                self.projectiles.append({
                    "x": ex, "y": ey, "target": target,
                    "speed": 550, "damage": 18 + self.castle_archer_lv * 14,
                    "splash": 0, "slow": 0.0, "slow_dur": 0.0, "stun": 0.0, "shatter": False,
                    "color": PAL_PINK, "source": None
                })
                self.audio.play("shoot", 0.14)

        if self.wave_active and self.spawn_queue:
            self.spawn_timer -= sim_dt
            if self.spawn_timer <= 0:
                e_type, hp_scale, b_name = self.spawn_queue.pop(0)
                self._spawn_enemy(e_type, hp_scale, b_name)
                self.spawn_timer = 0.25 if e_type == "swarm" else max(0.32, 0.72 - self.wave * 0.01)
                if not self.spawn_queue:
                    self.update_wave_preview()

        wps = self.waypoints
        num_wps = len(wps)
        summoned = []
        for e in self.enemies:
            if e["hit_flash"] > 0:
                e["hit_flash"] = max(0.0, e["hit_flash"] - sim_dt)
            if e["stun_timer"] > 0:
                e["stun_timer"] = max(0.0, e["stun_timer"] - sim_dt)
            if e["haste_timer"] > 0:
                e["haste_timer"] = max(0.0, e["haste_timer"] - sim_dt)
            if e["slow_timer"] > 0:
                e["slow_timer"] -= sim_dt
                if e["slow_timer"] <= 0:
                    e["slow_factor"] = 0.0
                    e["shatter_mark"] = False
            if e["poison_timer"] > 0:
                e["poison_timer"] -= sim_dt
                p_dmg = e["poison_dps"] * sim_dt
                if e["shield"] > 0 and random.random() < sim_dt * 1.4:
                    e["shield"] -= 1
                e["hp"] -= p_dmg
                if e["poison_source"]:
                    e["poison_source"]["total_dmg"] += p_dmg
                if e["hp"] <= 0 and not e["dead"]:
                    self._damage_enemy(e, 1, e["poison_source"])
                if e["poison_timer"] <= 0:
                    e["poison_dps"] = 0.0
                    e["poison_source"] = None

            # Enemy special abilities
            if e["type"] == "necro" and e["stun_timer"] <= 0:
                e["ability_cd"] -= sim_dt
                if e["ability_cd"] <= 0:
                    e["ability_cd"] = 4.8
                    hp_s = 1.12 ** max(0, self.wave - 1)
                    for _ in range(2):
                        summoned.append(("swarm", hp_s, None, (e["x"], e["y"]), e["wp_index"], e["dist_traveled"]))
                    self._spawn_particles(e["x"], e["y"], PAL_PURPLE, 8)
                    self.floating_texts.append({"x": e["x"], "y": e["y"] - 18, "text": "SUMMON!", "color": PAL_PURPLE, "life": 0.6})

            elif e["type"] == "boss" and e["stun_timer"] <= 0:
                e["ability_cd"] -= sim_dt
                if e["ability_cd"] <= 0:
                    e["ability_cd"] = 6.5
                    # Boss War Cry: haste nearby zombies + stun nearest tower
                    for other in self.enemies:
                        if other is not e and (other["x"] - e["x"]) ** 2 + (other["y"] - e["y"]) ** 2 <= 160 * 160:
                            other["haste_timer"] = 2.5
                    if self.towers:
                        nt = min(self.towers, key=lambda tw: (tw["x"] - e["x"]) ** 2 + (tw["y"] - e["y"]) ** 2)
                        nt["stun_timer"] = 1.5
                        self.floating_texts.append({"x": nt["x"], "y": nt["y"] - 18, "text": "STUNNED!", "color": PAL_RED, "life": 0.9})
                    self.effects.append({"kind": "ring", "x": e["x"], "y": e["y"], "r": 140, "color": PAL_PURPLE, "life": 0.3})
                    self.floating_texts.append({"x": e["x"], "y": e["y"] - 24, "text": "WAR CRY!", "color": PAL_RED, "life": 0.8})

            if e["stun_timer"] > 0 or e["wp_index"] >= num_wps:
                continue

            tx, ty = wps[e["wp_index"]]
            dx, dy = tx - e["x"], ty - e["y"]
            dist = math.hypot(dx, dy)
            haste_mult = 1.4 if e["haste_timer"] > 0 else 1.0
            eff_speed = e["speed"] * haste_mult * (1.0 - e["slow_factor"])
            move = eff_speed * sim_dt
            e["walk_phase"] += eff_speed * sim_dt * 0.11

            if dist <= move:
                e["x"], e["y"] = tx, ty
                e["dist_traveled"] += dist
                e["wp_index"] += 1
                if e["wp_index"] >= num_wps:
                    e["reached"] = True
                    self.wave_leaked = True
                    self.hp = max(0, self.hp - (5 if e["type"] == "boss" else 1))
                    self.shake_timer = 0.15
                    self.audio.play("hurt", 0.1)
                    self.hud_dirty = True
                    if self.hp <= 0:
                        self.game_over = True
                        self.saved_run = None
                        self._save_records()
            else:
                e["x"] += (dx / dist) * move
                e["y"] += (dy / dist) * move
                e["dist_traveled"] += move

        for args in summoned:
            self._spawn_enemy(*args)

        self.enemies = [e for e in self.enemies if not e["dead"] and not e["reached"]]

        rate_mult = 1.75 if self.overcharge_timer > 0 else 1.0
        for t in self.towers:
            if t["stun_timer"] > 0:
                t["stun_timer"] = max(0.0, t["stun_timer"] - sim_dt)
                continue
            if t["flash"] > 0:
                t["flash"] = max(0.0, t["flash"] - sim_dt)
            t["cooldown"] = max(0.0, t["cooldown"] - sim_dt)
            if t["cooldown"] > 0:
                continue

            max_t = 3 if t["evo"] == "multishot" else 1
            targets = self._pick_targets(t, max_t)
            if targets:
                primary = targets[0]
                ang = math.atan2(primary["y"] - t["y"], primary["x"] - t["x"])
                t["angle"] = ang
                t["turret_idx"] = round((ang % math.tau) / math.tau * 16) % 16
                rally_mult = 1.25 if (self.hero_rally_timer > 0 and (t["x"] - self.hero["x"]) ** 2 + (t["y"] - self.hero["y"]) ** 2 <= 150 * 150) else 1.0
                t_rate_mult = rate_mult * (1.22 if self._is_beacon_buffed(t) else 1.0) * rally_mult
                t["cooldown"] = 1.0 / (t["fire_rate"] * t_rate_mult)
                t["flash"] = 0.07
                d = TOWER_DEFS[t["type"]]

                if t["type"] == "sniper":
                    dmg = t["damage"]
                    if t["evo"] == "meltdown":
                        if t["last_target_id"] == primary["id"]:
                            t["meltdown_stacks"] = min(6, t["meltdown_stacks"] + 1)
                        else:
                            t["last_target_id"] = primary["id"]
                            t["meltdown_stacks"] = 0
                        dmg *= (1.0 + 0.25 * t["meltdown_stacks"])
                    self._damage_enemy(primary, dmg, t)
                    self.effects.append({"kind": "beam", "x1": t["x"], "y1": t["y"], "x2": primary["x"], "y2": primary["y"], "color": d["color"], "life": 0.14})
                    self._spawn_particles(primary["x"], primary["y"], d["color"], 4)

                    if t["evo"] == "chain":
                        prev = primary
                        hit_ids = {primary["id"]}
                        for _ in range(2):
                            nxt = None
                            best_d = 120 * 120
                            for ce in self.enemies:
                                if ce["id"] not in hit_ids and not ce["dead"]:
                                    cd = (ce["x"] - prev["x"]) ** 2 + (ce["y"] - prev["y"]) ** 2
                                    if cd <= best_d:
                                        best_d = cd
                                        nxt = ce
                            if nxt:
                                hit_ids.add(nxt["id"])
                                self._damage_enemy(nxt, dmg * 0.6, t)
                                self.effects.append({"kind": "beam", "x1": prev["x"], "y1": prev["y"], "x2": nxt["x"], "y2": nxt["y"], "color": PAL_CYAN, "life": 0.14})
                                prev = nxt
                    self.audio.play("laser", 0.14)
                else:
                    sp = d["splash"]
                    sl = d["slow"]
                    sl_dur = 2.0
                    stun_dur = 0.0
                    shatter = (t["evo"] == "shatter")
                    p_dps = d.get("poison_dps", 0.0) * (1.0 + 0.25 * (t["level"] - 1)) if t["type"] == "alchemist" else 0.0
                    p_dur = d.get("poison_dur", 0.0) if t["type"] == "alchemist" else 0.0
                    if t["evo"] == "mortar":
                        sp = round(sp * 1.45)
                        stun_dur = 0.6
                    elif t["evo"] == "permachill":
                        sp = round(sp * 1.35)
                        sl = 0.65
                        sl_dur = 3.2
                    elif t["evo"] == "plague":
                        sp = round(sp * 1.45)
                        p_dps *= 2.0
                        p_dur = 5.5

                    for tgt in targets:
                        self.projectiles.append({
                            "x": t["x"], "y": t["y"], "target": tgt,
                            "speed": d["proj_speed"], "damage": t["damage"],
                            "splash": sp, "slow": sl, "slow_dur": sl_dur, "stun": stun_dur,
                            "poison_dps": p_dps, "poison_dur": p_dur,
                            "shatter": shatter, "hits_bats": (t["evo"] == "permachill"),
                            "color": d["color"], "source": t
                        })
                    self.audio.play("shoot" if t["type"] == "archer" else "frost", 0.15)

        active_proj = []
        for p in self.projectiles:
            tgt = p["target"]
            if tgt["dead"] or tgt["reached"]:
                continue
            dx, dy = tgt["x"] - p["x"], tgt["y"] - p["y"]
            dist = math.hypot(dx, dy)
            step = p["speed"] * sim_dt
            if dist <= step:
                sp = p["splash"]
                if sp > 0:
                    sp_sq = sp * sp
                    tx, ty = tgt["x"], tgt["y"]
                    for e in self.enemies:
                        ex_d = e["x"] - tx
                        ey_d = e["y"] - ty
                        if ex_d * ex_d + ey_d * ey_d <= sp_sq:
                            self._damage_enemy(e, p["damage"], p["source"])
                            if p["stun"] > 0 and e["type"] != "boss":
                                e["stun_timer"] = max(e["stun_timer"], p["stun"])
                            if p["slow"] > 0:
                                if e["type"] != "bat" or p.get("hits_bats"):
                                    e["slow_factor"] = max(e["slow_factor"], p["slow"])
                                    e["slow_timer"] = max(e["slow_timer"], p["slow_dur"])
                                    if p["shatter"]:
                                        e["shatter_mark"] = True
                            if p.get("poison_dps", 0.0) > 0:
                                e["poison_dps"] = max(e["poison_dps"], p["poison_dps"])
                                e["poison_timer"] = max(e["poison_timer"], p["poison_dur"])
                                e["poison_source"] = p["source"]
                    self.effects.append({"kind": "ring", "x": tx, "y": ty, "r": sp, "color": p["color"], "life": 0.22})
                    self._spawn_particles(tx, ty, p["color"], 6)
                    if p["slow"] == 0:
                        self.audio.play("boom", 0.12)
                else:
                    self._damage_enemy(tgt, p["damage"], p["source"], hero=p.get("hero"))
            else:
                p["x"] += (dx / dist) * step
                p["y"] += (dy / dist) * step
                active_proj.append(p)
        self.projectiles = active_proj

        self.effects = [ef for ef in self.effects if (ef.__setitem__("life", ef["life"] - sim_dt) or True) and ef["life"] > 0][-30:]
        for pt in self.particles:
            pt["x"] += pt["vx"] * sim_dt
            pt["y"] += pt["vy"] * sim_dt
            pt["life"] -= sim_dt
        self.particles = [pt for pt in self.particles if pt["life"] > 0][-40:]

        for ft in self.floating_texts:
            ft["y"] -= 24 * sim_dt
            ft["life"] -= sim_dt
        self.floating_texts = [ft for ft in self.floating_texts if ft["life"] > 0][-20:]

        if self.wave_active and not self.spawn_queue and not self.enemies:
            self.wave_active = False
            self._grant_hero_xp(25)
            wave_bonus = 25 + self.wave * 6 + self.gold_mine_lv * 10
            if "mine_efficiency" in self.perks:
                wave_bonus = round(wave_bonus * 1.25)
            if not self.wave_leaked:
                wave_bonus += max(5, round(wave_bonus * 0.2))
                self.banner_text = f"PERFECT WAVE! +{wave_bonus}G"
                self.banner_timer = 2.0
                if not self.test_mode:
                    self.stats["perfect_waves"] += 1
                    self._check_stat_achievements()
            if self.wave >= 25:
                self._unlock("endless_survivor")
            self.gold += wave_bonus
            if self.wave >= 10:
                self._unlock("hold_the_line", "HOLD THE LINE — wave 10 survived")
            self.hud_dirty = True
            self.update_wave_preview()

            stg = self._active_stage()
            goal = stg["goal_wave"]
            if not self.endless_mode and self.wave >= goal and not self.game_over:
                self.stage_victory = True
                if self.playing_daily and not self.test_mode:
                    today = datetime.date.today()
                    today_str = today.isoformat()
                    yesterday_str = (today - datetime.timedelta(days=1)).isoformat()
                    if self.last_daily_date != today_str:
                        self.daily_streak = self.daily_streak + 1 if self.last_daily_date == yesterday_str else 1
                        self.last_daily_date = today_str
                        self.banner_text = f"DAILY CLEARED! STREAK: {self.daily_streak}!"
                        self.banner_timer = 3.2
                self._unlock("stage_clear", "ROAD WARDEN — a stage cleared")
                medal = "GOLD" if self.hp >= 18 else ("SILVER" if self.hp >= 10 else "BRONZE")
                if not self.playing_custom:
                    rank = {"BRONZE": 1, "SILVER": 2, "GOLD": 3}
                    prev = self.medals.get(str(stg["id"]))
                    if not prev or rank[medal] > rank.get(prev, 0):
                        self.medals[str(stg["id"])] = medal
                self._save_records()
                self.audio.play("victory", 0.1)
            elif self.auto_wave and not self.game_over:
                self.start_next_wave()
        elif cd_ticked and int((self.meteor_cd + self.nova_cd + self.overcharge_cd + self.overcharge_timer) * 10) % 2 == 0:
            self.hud_dirty = True

        if self.hud_dirty:
            self.update_hud()

    def _draw_menu_bg(self, dt):
        mc = self.menu_canvas
        mc.delete("mdyn")
        self.menu_anim_t += dt
        mw = CANVAS_W + 278

        # Sci-fi command-deck backdrop: deep space, a soft nebula, and a
        # metallic defense platform along the lower edge.
        mc.create_rectangle(0, 0, mw, 650, fill="#071326", outline="", tags="mdyn")
        for cx, cy, rx, ry, col in (
            (180, 210, 260, 120, "#102d55"),
            (1060, 170, 300, 150, "#211c52"),
            (720, 360, 360, 110, "#123d59"),
        ):
            mc.create_oval(cx - rx, cy - ry, cx + rx, cy + ry, fill=col, outline="", tags="mdyn")
        # Horizon glow and the industrial deck.
        mc.create_rectangle(0, 505, mw, 650, fill="#0a1727", outline="", tags="mdyn")
        mc.create_rectangle(0, 520, mw, 650, fill="#263847", outline="#6b8791", width=2, tags="mdyn")
        mc.create_rectangle(0, 536, mw, 552, fill="#0d1a28", outline="#9a8b62", width=2, tags="mdyn")
        for x in range(8, mw, 40):
            mc.create_rectangle(x, 558, x + 27, 570, fill="#4d5d65", outline="#111d2b", tags="mdyn")
            mc.create_rectangle(x + 5, 562, x + 20, 566, fill="#d3a548", outline="", tags="mdyn")
        mc.create_rectangle(0, 606, mw, 650, fill="#121f2d", outline="#73858a", width=2, tags="mdyn")
        # Corner defense turrets and station lights frame the menu.
        for tx in (52, mw - 52):
            mc.create_rectangle(tx - 18, 470, tx + 18, 520, fill="#263b4d", outline="#91a6ae", width=2, tags="mdyn")
            mc.create_rectangle(tx - 30, 512, tx + 30, 520, fill="#101b29", outline="#d3a548", width=2, tags="mdyn")
            mc.create_line(tx, 468, tx, 443, fill="#9fd8e3", width=3, tags="mdyn")
            mc.create_oval(tx - 4, 438, tx + 4, 446, fill="#ef6f61", outline="", tags="mdyn")

        # The original widget menu remains the active interface; this keeps
        # its readability while using the updated sci-fi backdrop and cards.

        for sx, sy, scol, phase in self.menu_stars:
            if math.sin(self.menu_anim_t * 2.5 + phase) > -0.2:
                mc.create_rectangle(sx, sy, sx + 3, sy + 3, fill=scol, outline="", tags="mdyn")

        for cl in self.menu_clouds:
            cl["x"] += cl["spd"] * dt
            if cl["x"] > mw + 40:
                cl["x"] = -cl["w"] - 20
            cx, cy, cw = cl["x"], cl["y"], cl["w"]
            mc.create_rectangle(cx, cy, cx + cw, cy + 10, fill="#3b3363", outline="", tags="mdyn")
            mc.create_rectangle(cx + 10, cy - 6, cx + cw - 12, cy + 2, fill="#4e417d", outline="", tags="mdyn")

        # Flickering torchlight glow on battlements
        if int(self.menu_anim_t * 7) % 2 == 0:
            for tx, ty in ((76, 222), (244, 222)):
                mc.create_oval(tx - 6, ty - 6, tx + 6, ty + 6, fill="#ffcd75", outline="", tags="mdyn")

        for m in self.menu_marchers:
            m["x"] += m["speed"] * dt
            m["phase"] += m["speed"] * dt * 0.11
            if m["x"] > mw + 60:
                m["x"] = -60
            frame = int(m["phase"]) % 2
            bob = -2 if frame == 1 else 0
            spr_key = f"enemy_{m['type']}_{frame}"
            if spr_key in self.sprites:
                mc.create_oval(m["x"] - 14, 574, m["x"] + 14, 582, fill="#0e101c", outline="", tags="mdyn")
                mc.create_image(m["x"], 566 + bob, image=self.sprites[spr_key], tags="mdyn")

    def _draw(self):
        if self.screen != "game":
            return
        c = self.canvas
        c.delete("dyn")

        ox = random.randint(-4, 4) if self.shake_timer > 0 else 0
        oy = random.randint(-4, 4) if self.shake_timer > 0 else 0

        if (ox, oy) != self.last_shake_offset:
            dx = ox - self.last_shake_offset[0]
            dy = oy - self.last_shake_offset[1]
            if self.bg_item is not None:
                c.move(self.bg_item, dx, dy)
            c.move("tower", dx, dy)
            self.last_shake_offset = (ox, oy)

        # Animated ambient tiles (water / oasis / lava)
        biome = self._active_stage().get("biome", "emerald")
        amb_phase = self.portal_anim_t * 3.0
        for (acol, arow), asp in self.special_tiles.items():
            if asp != "ambient":
                continue
            ax0, ay0 = acol * TILE + ox, arow * TILE + oy
            if biome == "volcanic":
                base_c, rip_c = "#b13e53", "#ffcd75"
            elif biome == "desert":
                base_c, rip_c = "#2b9eb3", "#73eff7"
            else:
                base_c, rip_c = "#245b9a", "#73eff7"
            c.create_rectangle(ax0 + 4, ay0 + 4, ax0 + TILE - 4, ay0 + TILE - 4, fill=base_c, outline=PAL_DARK, width=2, tags="dyn")
            rw = 8 + int(4 * math.sin(amb_phase + acol + arow))
            c.create_oval(ax0 + TILE / 2 - rw, ay0 + TILE / 2 - 4, ax0 + TILE / 2 + rw, ay0 + TILE / 2 + 4, outline=rip_c, width=1, tags="dyn")

        # Placement grid overlay when building or moving
        if self.placing_type or self.moving_tower:
            for col in range(COLS):
                for row in range(ROWS):
                    if (col, row) not in self.path_tiles and self.special_tiles.get((col, row)) not in ("rock", "ambient"):
                        c.create_rectangle(col * TILE + ox, row * TILE + oy, (col + 1) * TILE + ox, (row + 1) * TILE + oy,
                                           outline="#2e4a44", width=1, tags="dyn")

        # Animated Portal & Bastion Keep
        pf = int(self.portal_anim_t * 3.0) % 2
        sx, sy = self.waypoints[0]
        c.create_image(sx + ox, sy + oy, image=self.sprites[f"spawn_portal_{pf}"], tags="dyn")
        ex, ey = self.waypoints[-1]
        c.create_image(ex + ox, ey + oy, image=self.sprites[f"bastion_keep_{pf}"], tags="dyn")

        # Hover preview & special tile tooltips
        if self.hover_tile:
            col, row = self.hover_tile
            cx, cy = col * TILE + TILE / 2 + ox, row * TILE + TILE / 2 + oy
            spec = self.special_tiles.get((col, row))
            if spec and not self.placing_type and not any(t["col"] == col and t["row"] == row for t in self.towers):
                tip_map = {
                    "rock": ("CLEAR 25G", PAL_GOLD),
                    "shrine": ("SHRINE: +25% RNG", PAL_CYAN),
                    "gold": ("GOLD VEIN: +30%G", PAL_GOLD),
                }
                tip_txt, tip_col = tip_map[spec]
                c.create_rectangle(col * TILE + ox, row * TILE + oy, (col + 1) * TILE + ox, (row + 1) * TILE + oy,
                                   outline=tip_col, width=2, tags="dyn")
                ty_tip = cy - 30 if row > 0 else cy + 30
                c.create_rectangle(cx - 64, ty_tip - 8, cx + 64, ty_tip + 8, fill=PAL_DARK, outline=tip_col, tags="dyn")
                c.create_text(cx, ty_tip, text=tip_txt, fill=tip_col, font=("Consolas", 8, "bold"), tags="dyn")
            elif self.placing_type or self.moving_tower:
                if self.moving_tower:
                    mt = self.moving_tower
                    occ = any(t["col"] == col and t["row"] == row for t in self.towers)
                    blocked = (col, row) in self.path_tiles or spec in ("rock", "ambient")
                    ok = not occ and not blocked and self.gold >= self.get_move_cost(mt)
                    base_rng = mt["range"] / (1.25 if mt.get("bonus") == "shrine" else 1.0)
                    rng = base_rng * (1.25 if spec == "shrine" else 1.0)
                else:
                    d = TOWER_DEFS[self.placing_type]
                    occ = any(t["col"] == col and t["row"] == row for t in self.towers)
                    blocked = (col, row) in self.path_tiles or spec in ("rock", "ambient")
                    ok = not occ and not blocked and self.gold >= d["cost"]
                    rng = d["range"] * (1.25 if spec == "shrine" else 1.0)
                c.create_rectangle(col * TILE + ox, row * TILE + oy, (col + 1) * TILE + ox, (row + 1) * TILE + oy,
                                   outline=PAL_CYAN if ok else PAL_RED, width=2, tags="dyn")
                c.create_oval(cx - rng, cy - rng, cx + rng, cy + rng,
                              outline=PAL_CYAN if ok else PAL_RED, dash=(4, 4), tags="dyn")

        if self.selected_tower:
            t = self.selected_tower
            r = t["range"]
            c.create_oval(t["x"] - r + ox, t["y"] - r + oy, t["x"] + r + ox, t["y"] + r + oy, outline="#ffffff", dash=(4, 4), width=2, tags="dyn")

        # Hero Commander rendering
        h = self.hero
        hdef = HERO_DEFS[h["type"]]
        hf = int(h["anim_t"] * 3.0) % 2
        hx, hy = h["x"] + ox, h["y"] + oy
        if self.moving_hero:
            hr = h["range"]
            c.create_oval(hx - hr, hy - hr, hx + hr, hy + hr, outline=hdef["color"], dash=(4, 4), width=2, tags="dyn")
        c.create_oval(hx - 18, hy - 18, hx + 18, hy + 18, outline=hdef["color"], width=2, tags="dyn")
        hspr = f"hero_{h['type']}_{hf}"
        if hspr in self.sprites:
            c.create_image(hx, hy, image=self.sprites[hspr], tags="dyn")
        c.create_rectangle(hx - 12, hy + 12, hx + 12, hy + 22, fill=PAL_DARK, outline=hdef["color"], tags="dyn")
        c.create_text(hx, hy + 17, text=f"H{h['level']}", fill=hdef["color"], font=("Consolas", 7, "bold"), tags="dyn")

        for t in self.towers:
            if t["drawn_tur_idx"] != t["turret_idx"]:
                c.itemconfig(t["tur_id"], image=self.sprites[f"turret_{t['type']}_{t['turret_idx']}"])
                t["drawn_tur_idx"] = t["turret_idx"]
            x, y = t["x"] + ox, t["y"] + oy
            if t["stun_timer"] > 0:
                c.create_rectangle(x - 22, y - 22, x + 22, y + 22, outline=PAL_RED, width=2, tags="dyn")
            elif self.overcharge_timer > 0:
                c.create_rectangle(x - 23, y - 23, x + 23, y + 23, outline="#fee761", width=2, tags="dyn")
            if t["evo"] == "beacon":
                c.create_oval(x - 140, y - 140, x + 140, y + 140, outline=PAL_LIME, dash=(3, 5), tags="dyn")
            if t["flash"] > 0:
                fx = x + math.cos(t["angle"]) * 20
                fy = y + math.sin(t["angle"]) * 20
                c.create_oval(fx - 4, fy - 4, fx + 4, fy + 4, fill="#ffffff", outline=PAL_GOLD, tags="dyn")

        active_boss = None
        for e in self.enemies:
            if e["type"] == "boss":
                active_boss = e
            rad = e["radius"]
            frame = int(e["walk_phase"]) % 2
            bob = -2 if frame == 1 else 0
            ex_pos, ey_pos = e["x"] + ox, e["y"] + oy + bob
            c.create_oval(e["x"] + ox - rad * 0.8, e["y"] + oy + rad * 0.45,
                          e["x"] + ox + rad * 0.8, e["y"] + oy + rad * 0.95,
                          fill="#10121e", outline="", tags="dyn")
            if e["hit_flash"] > 0:
                c.create_oval(ex_pos - rad, ey_pos - rad, ex_pos + rad, ey_pos + rad, fill="#ffffff", outline=PAL_DARK, width=2, tags="dyn")
            else:
                spr_key = f"enemy_{e['type']}_{frame}{'_ice' if e['slow_timer'] > 0 else ''}"
                c.create_image(ex_pos, ey_pos, image=self.sprites[spr_key], tags="dyn")

            bw = rad * 2.2
            bx = ex_pos - bw / 2
            by = ey_pos - rad - 9
            c.create_rectangle(bx, by, bx + bw, by + 4, fill=PAL_DARK, outline="", tags="dyn")
            c.create_rectangle(bx, by, bx + bw * max(0.0, e["hp"] / e["max_hp"]), by + 4, fill=PAL_LIME, outline="", tags="dyn")
            if e["shield"] > 0:
                c.create_rectangle(bx, by - 4, bx + bw * (e["shield"] / e["max_shield"]), by - 1, fill=PAL_CYAN, outline="", tags="dyn")
            if e["poison_timer"] > 0:
                c.create_oval(ex_pos - rad - 2, ey_pos - rad - 2, ex_pos + rad + 2, ey_pos + rad + 2, outline=PAL_LIME, width=1, tags="dyn")

        for p in self.projectiles:
            px, py = p["x"] + ox, p["y"] + oy
            src = p.get("source")
            t_type = src["type"] if src else "archer"
            if t_type == "cannon":
                c.create_oval(px - 5, py - 5, px + 5, py + 5, fill=PAL_DARK, outline=p["color"], width=2, tags="dyn")
                c.create_oval(px - 2, py - 2, px + 2, py + 2, fill=PAL_GOLD, outline="", tags="dyn")
            elif t_type == "frost":
                c.create_polygon(px, py - 5, px + 5, py, px, py + 5, px - 5, py, fill=p["color"], outline="#ffffff", tags="dyn")
            elif t_type == "alchemist":
                c.create_oval(px - 4, py - 4, px + 4, py + 4, fill=PAL_LIME, outline="#ffffff", tags="dyn")
            else:
                tgt = p["target"]
                ang = math.atan2(tgt["y"] - p["y"], tgt["x"] - p["x"])
                dx_a, dy_a = math.cos(ang) * 7, math.sin(ang) * 7
                c.create_line(px - dx_a, py - dy_a, px + dx_a, py + dy_a, fill=p["color"], width=2, tags="dyn")
                c.create_rectangle(px + dx_a - 1, py + dy_a - 1, px + dx_a + 1, py + dy_a + 1, fill="#ffffff", outline="", tags="dyn")

        for pt in self.particles:
            sz = pt["size"]
            c.create_rectangle(pt["x"] - sz + ox, pt["y"] - sz + oy, pt["x"] + sz + ox, pt["y"] + sz + oy, fill=pt["color"], outline="", tags="dyn")

        for ef in self.effects:
            if ef["kind"] == "beam":
                c.create_line(ef["x1"] + ox, ef["y1"] + oy, ef["x2"] + ox, ef["y2"] + oy, fill=ef["color"], width=5, tags="dyn")
                c.create_line(ef["x1"] + ox, ef["y1"] + oy, ef["x2"] + ox, ef["y2"] + oy, fill="#ffffff", width=2, tags="dyn")
            elif ef["kind"] == "ring":
                r = ef["r"]
                c.create_oval(ef["x"] - r + ox, ef["y"] - r + oy, ef["x"] + r + ox, ef["y"] + r + oy, outline=ef["color"], width=2, tags="dyn")

        for ft in self.floating_texts[-25:]:
            c.create_text(ft["x"] + ox, ft["y"] + oy, text=ft["text"], fill=ft.get("color", PAL_GOLD), font=("Consolas", 10, "bold"), tags="dyn")

        if self.crt_enabled and "crt_overlay" in self.sprites:
            c.create_image(0, 0, image=self.sprites["crt_overlay"], anchor="nw", tags="dyn")

        # Hero Commander
        h = self.hero
        hx, hy = h["x"] + ox, h["y"] + oy
        if self.hero_rally_timer > 0:
            c.create_oval(hx - 150, hy - 150, hx + 150, hy + 150, outline=PAL_GOLD, dash=(4, 4), tags="dyn")
        c.create_oval(hx - 13, hy + 6, hx + 13, hy + 14, fill="#0e101c", outline="", tags="dyn")
        c.create_oval(hx - 12, hy - 12, hx + 12, hy + 12, fill="#2e4d8f", outline=PAL_GOLD, width=2, tags="dyn")
        c.create_rectangle(hx - 5, hy - 5, hx + 5, hy + 5, fill=PAL_CYAN if h.get("flash", 0.0) > 0 else PAL_GOLD, outline="", tags="dyn")
        c.create_text(hx, hy - 19, text=f"H.LV{h['level']}", fill=PAL_GOLD, font=("Consolas", 8, "bold"), tags="dyn")

        # Screen-edge danger pulse when HP <= 5 or enemy near Keep
        kx, ky = self.waypoints[-1]
        near_keep = any((e["x"] - kx) ** 2 + (e["y"] - ky) ** 2 <= (TILE * 2) ** 2 for e in self.enemies)
        if (self.hp <= 5 or near_keep) and not self.game_over:
            pulse = (math.sin(self.portal_anim_t * 6.0) + 1.0) * 0.5
            if pulse > 0.25:
                pw = 3 + int(pulse * 4)
                c.create_rectangle(2, 2, CANVAS_W - 2, CANVAS_H - 2, outline=PAL_RED, width=pw, tags="dyn")

        if active_boss:
            bx1, by1, bx2, by2 = CANVAS_W / 2 - 210, 12, CANVAS_W / 2 + 210, 34
            c.create_rectangle(bx1, by1, bx2, by2, fill=PAL_DARK, outline=PAL_GOLD, width=2, tags="dyn")
            ratio = max(0.0, active_boss["hp"] / active_boss["max_hp"])
            c.create_rectangle(bx1 + 3, by1 + 3, bx1 + 3 + (bx2 - bx1 - 6) * ratio, by2 - 3, fill=PAL_RED, outline="", tags="dyn")
            c.create_text(CANVAS_W / 2, (by1 + by2) / 2,
                          text=f"{active_boss['boss_name']}  {active_boss['hp']}/{active_boss['max_hp']}",
                          fill=PAL_TEXT, font=("Consolas", 9, "bold"), tags="dyn")

        if self.banner_timer > 0:
            c.create_rectangle(CANVAS_W / 2 - 220, 46, CANVAS_W / 2 + 220, 76, fill=PAL_PANEL, outline=PAL_GOLD, width=2, tags="dyn")
            c.create_text(CANVAS_W / 2, 61, text=self.banner_text, fill=PAL_GOLD, font=("Consolas", 11, "bold"), tags="dyn")

        if self.paused and not self.game_over and not self.stage_victory:
            c.create_rectangle(CANVAS_W / 2 - 140, CANVAS_H / 2 - 40, CANVAS_W / 2 + 140, CANVAS_H / 2 + 40,
                               fill=PAL_PANEL, outline=PAL_GOLD, width=3, tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2, text="PAUSED [P]", fill=PAL_GOLD, font=("Consolas", 20, "bold"), tags="dyn")

        if self.stage_victory:
            medal = self.medals.get(str(self._active_stage()["id"]), "GOLD" if self.hp >= 18 else ("SILVER" if self.hp >= 10 else "BRONZE"))
            c.create_rectangle(CANVAS_W / 2 - 260, CANVAS_H / 2 - 125, CANVAS_W / 2 + 260, CANVAS_H / 2 + 125,
                               fill=PAL_PANEL, outline=PAL_LIME, width=3, tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 - 78, text="STAGE CLEARED!", fill=PAL_LIME, font=("Consolas", 24, "bold"), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 - 38, text=f"{medal} MEDAL  |  SCORE: {self.score}  |  HP: {self.hp}/{self.max_hp}",
                          fill=PAL_GOLD, font=("Consolas", 10, "bold"), tags="dyn")
            mvp_txt, brk_txt = self._build_damage_summary()
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 2, text=mvp_txt, fill=PAL_CYAN, font=("Consolas", 9, "bold"), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 26, text=brk_txt, fill=PAL_TEXT, font=("Consolas", 8), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 72, text="CLICK MAP TO CONTINUE IN ENDLESS MODE (OR SAVE&MENU)",
                          fill=PAL_TEXT, font=("Consolas", 9, "bold"), tags="dyn")

        if self.game_over:
            c.create_rectangle(CANVAS_W / 2 - 255, CANVAS_H / 2 - 120, CANVAS_W / 2 + 255, CANVAS_H / 2 + 120,
                               fill=PAL_PANEL, outline=PAL_GOLD, width=3, tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 - 72, text="GAME OVER", fill=PAL_RED, font=("Consolas", 26, "bold"), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 - 32, text=f"WAVE: {self.wave} (BEST: {self.best_wave})  SCORE: {self.score}",
                          fill=PAL_TEXT, font=("Consolas", 11, "bold"), tags="dyn")
            mvp_txt, brk_txt = self._build_damage_summary()
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 6, text=mvp_txt, fill=PAL_CYAN, font=("Consolas", 9, "bold"), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 28, text=brk_txt, fill=PAL_TEXT, font=("Consolas", 8), tags="dyn")
            c.create_text(CANVAS_W / 2, CANVAS_H / 2 + 72, text="CLICK ANYWHERE TO INSERT COIN & RESTART",
                          fill=PAL_GOLD, font=("Consolas", 10, "bold"), tags="dyn")

    def _build_damage_summary(self):
        if not self.towers:
            return "MVP: NONE", "NO TOWERS DEPLOYED"
        mvp = max(self.towers, key=lambda t: t["total_dmg"])
        mvp_name = TOWER_DEFS[mvp["type"]]["name"]
        mvp_txt = f"MVP: {mvp_name} LV.{mvp['level']} ({round(mvp['total_dmg']):,} DMG, {mvp['kills']} KILLS)"
        by_type = {}
        for t in self.towers:
            by_type[t["type"]] = by_type.get(t["type"], 0.0) + t["total_dmg"]
        brk_txt = " | ".join(f"{TOWER_DEFS[k]['name']}:{round(v):,}" for k, v in sorted(by_type.items(), key=lambda x: -x[1]))
        return mvp_txt, brk_txt

    def _tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last_tick)
        self.last_tick = now
        try:
            if self.screen == "menu":
                self._draw_menu_bg(dt)
                self.root.after(33, self._tick)
            else:
                self._update(dt)
                self._draw()
                elapsed_ms = int((time.perf_counter() - now) * 1000)
                self.root.after(max(4, 22 - elapsed_ms), self._tick)
        except Exception as exc:
            try:
                with open(os.path.join(BASE_DIR, "crash.log"), "a", encoding="utf-8") as f:
                    import traceback
                    f.write(traceback.format_exc() + "\n")
            except Exception:
                pass
            self.root.after(33, self._tick)


if __name__ == "__main__":
    root = tk.Tk()
    app = DihDefenseApp(root)
    root.mainloop()
