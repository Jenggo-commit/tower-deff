import ctypes
import os
import sys
import time

try:
    import winsound
except ImportError:
    winsound = None

from game_defs import SFX_DIR


class RetroAudio:
    """Windows-native retro SFX/BGM player with safe cross-platform fallback."""

    def __init__(self):
        self.sfx_muted = False
        self.bgm_muted = False
        self.bgm_volume = 100
        self.current_bgm = None
        self._last_played = {}
        self._mci = None
        if sys.platform == "win32" and hasattr(ctypes, "windll"):
            try:
                self._mci = ctypes.windll.winmm.mciSendStringW
            except Exception:
                self._mci = None

    def _mci_cmd(self, cmd: str):
        if not self._mci:
            return
        try:
            self._mci(cmd, None, 0, 0)
        except Exception:
            pass

    def play(self, name: str, min_interval: float = 0.06):
        if self.sfx_muted or winsound is None:
            return
        now = time.perf_counter()
        if now - self._last_played.get(name, 0.0) < min_interval:
            return
        path = os.path.join(SFX_DIR, f"{name}.wav")
        if os.path.exists(path):
            self._last_played[name] = now
            try:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass

    def play_bgm(self, track: str):
        if self.bgm_muted:
            self.stop_bgm()
            self.current_bgm = track
            return
        if self.current_bgm == track:
            return
        self.stop_bgm()
        self.current_bgm = track
        path = os.path.join(SFX_DIR, f"{track}.wav")
        if os.path.exists(path) and self._mci:
            self._mci_cmd(f'open "{path}" type waveaudio alias bgm')
            self._mci_cmd("play bgm repeat")
            self._mci_cmd(f"setaudio bgm volume to {self.bgm_volume * 10}")

    def set_bgm_volume(self, vol: int):
        self.bgm_volume = max(0, min(100, int(vol)))
        if self._mci and not self.bgm_muted:
            self._mci_cmd(f"setaudio bgm volume to {self.bgm_volume * 10}")

    def stop_bgm(self):
        self._mci_cmd("stop bgm")
        self._mci_cmd("close bgm")

    def toggle_bgm(self) -> bool:
        self.bgm_muted = not self.bgm_muted
        if self.bgm_muted:
            self.stop_bgm()
        else:
            t = self.current_bgm
            self.current_bgm = None
            if t:
                self.play_bgm(t)
        return self.bgm_muted
