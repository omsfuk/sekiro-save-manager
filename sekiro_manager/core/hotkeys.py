"""Windows system-wide global hotkey listener using Win32 RegisterHotKey and QAbstractNativeEventFilter."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import io
import math
import struct
import threading
import wave
from typing import Dict, Optional, Tuple

from PyQt5.QtCore import QAbstractNativeEventFilter, QObject, pyqtSignal

WM_HOTKEY = 0x0312

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODIFIER_MAP = {
    "ALT": MOD_ALT,
    "CTRL": MOD_CONTROL,
    "CONTROL": MOD_CONTROL,
    "SHIFT": MOD_SHIFT,
    "WIN": MOD_WIN,
    "META": MOD_WIN,
}

_VK_MAP: Dict[str, int] = {
    **{f"F{i}": 0x6F + i for i in range(1, 25)},
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(d): ord(str(d)) for d in range(0, 10)},
    **{f"NUMPAD{d}": 0x60 + d for d in range(0, 10)},
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "BACKSPACE": 0x08,
    "INSERT": 0x2D,
    "INS": 0x2D,
    "DELETE": 0x2E,
    "DEL": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PGUP": 0x21,
    "PAGEDOWN": 0x22,
    "PGDN": 0x22,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "PAUSE": 0x13,
    "SCROLLLOCK": 0x91,
    "PRINTSCREEN": 0x2C,
}


def parse_hotkey_combo(combo: str) -> Tuple[int, int]:
    """Parse a combo string like 'Ctrl+F5' into Win32 (modifiers, virtual_key)."""
    parts = [p.strip().upper() for p in combo.split("+") if p.strip()]
    if not parts:
        raise ValueError("快捷键不能为空。")

    mods = MOD_NOREPEAT
    vk: Optional[int] = None
    for part in parts:
        if part in _MODIFIER_MAP:
            mods |= _MODIFIER_MAP[part]
        elif part in _VK_MAP:
            if vk is not None:
                raise ValueError(f"快捷键「{combo}」包含多个主键。")
            vk = _VK_MAP[part]
        else:
            raise ValueError(f"无法识别的按键：{part}")

    if vk is None:
        raise ValueError(f"快捷键「{combo}」缺少主按键（如 F5 / S）。")
    return mods, vk


_SOUND_PROFILES: Dict[str, Tuple[Tuple[float, float, float], ...]] = {
    "save": ((587.33, 0.0, 0.22), (880.0, 0.085, 0.30)),
    "load": ((880.0, 0.0, 0.20), (659.25, 0.09, 0.28)),
    "error": ((220.0, 0.0, 0.14), (174.61, 0.11, 0.18)),
    "info": ((659.25, 0.0, 0.18),),
}
_WAV_CACHE: Dict[str, bytes] = {}


def _build_chime_wav(
    notes: Tuple[Tuple[float, float, float], ...],
    sample_rate: int = 22050,
) -> bytes:
    """Synthesize a gentle Japanese bell/chime PCM WAV buffer in memory."""
    total_dur = max(start + dur for _freq, start, dur in notes) + 0.02
    total_samples = max(1, int(total_dur * sample_rate))
    buf = [0.0] * total_samples

    attack = 0.006
    for freq, start_sec, dur_sec in notes:
        s_idx = int(start_sec * sample_rate)
        n_samples = int(dur_sec * sample_rate)
        for i in range(n_samples):
            idx = s_idx + i
            if idx >= total_samples:
                break
            t = i / sample_rate
            env = (t / attack) if t < attack else math.exp(-(t - attack) * 9.0)
            tone = (
                0.70 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                + 0.08 * math.sin(2.0 * math.pi * (freq * 3.0) * t)
            )
            buf[idx] += 0.35 * env * tone

    pcm = bytearray(total_samples * 2)
    for idx, sample in enumerate(buf):
        clamped = max(-0.98, min(0.98, sample))
        struct.pack_into("<h", pcm, idx * 2, int(clamped * 32767))

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return out.getvalue()


def build_feedback_wav(kind: str = "save") -> bytes:
    """Return cached PCM WAV bytes for the requested feedback sound profile."""
    profile_key = kind if kind in _SOUND_PROFILES else "info"
    if profile_key not in _WAV_CACHE:
        _WAV_CACHE[profile_key] = _build_chime_wav(_SOUND_PROFILES[profile_key])
    return _WAV_CACHE[profile_key]


def play_feedback_sound(kind: str = "save") -> None:
    """Play a gentle asynchronous Windows chime via PlaySound (or fallback Beep)."""
    wav_bytes = build_feedback_wav(kind)

    def _play() -> None:
        try:
            import winsound

            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
        except Exception:
            try:
                import winsound

                if kind == "save":
                    winsound.Beep(880, 90)
                    winsound.Beep(1175, 110)
                elif kind == "load":
                    winsound.Beep(784, 90)
                    winsound.Beep(1046, 130)
                elif kind == "error":
                    winsound.Beep(330, 180)
                else:
                    winsound.Beep(660, 80)
            except Exception:
                pass

    t = threading.Thread(target=_play, daemon=True)
    t.start()


class _WinHotkeyEventFilter(QAbstractNativeEventFilter):
    def __init__(self, on_hotkey_id) -> None:
        super().__init__()
        self._on_hotkey_id = on_hotkey_id

    def nativeEventFilter(self, eventType, message):
        try:
            if eventType == b"windows_generic_MSG" and message is not None:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    self._on_hotkey_id(int(msg.wParam))
                    return True, 0
        except Exception:
            pass
        return False, 0


class GlobalHotkeyManager(QObject):
    """Registers Win32 global hotkeys and emits triggered(action_name)."""

    triggered = pyqtSignal(str)

    def __init__(self, app=None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._app = app
        self._user32 = getattr(ctypes, "windll", None)
        self._user32 = self._user32.user32 if self._user32 is not None else None
        self._id_to_action: Dict[int, str] = {}
        self._next_id = 1001
        self._filter = _WinHotkeyEventFilter(self._handle_hotkey_id)
        if self._app is not None:
            self._app.installNativeEventFilter(self._filter)

    def _handle_hotkey_id(self, hotkey_id: int) -> None:
        action = self._id_to_action.get(hotkey_id)
        if action:
            self.triggered.emit(action)

    def unregister_all(self) -> None:
        if self._user32 is not None:
            for hk_id in list(self._id_to_action.keys()):
                try:
                    self._user32.UnregisterHotKey(None, hk_id)
                except Exception:
                    pass
        self._id_to_action.clear()

    def register_actions(self, action_combos: Dict[str, str]) -> Dict[str, Tuple[bool, str]]:
        """Unregister previous hotkeys and register {action_name: combo_str}."""
        self.unregister_all()
        results: Dict[str, Tuple[bool, str]] = {}
        for action, combo in action_combos.items():
            combo_clean = (combo or "").strip()
            if not combo_clean:
                results[action] = (False, "未设置快捷键")
                continue
            try:
                mods, vk = parse_hotkey_combo(combo_clean)
            except ValueError as exc:
                results[action] = (False, str(exc))
                continue

            if self._user32 is None:
                results[action] = (False, "当前系统不支持 Win32 RegisterHotKey")
                continue

            hk_id = self._next_id
            self._next_id += 1
            ok = bool(self._user32.RegisterHotKey(None, hk_id, mods, vk))
            if ok:
                self._id_to_action[hk_id] = action
                results[action] = (True, f"已注册 {combo_clean}")
            else:
                err = ctypes.GetLastError()
                results[action] = (
                    False,
                    f"注册「{combo_clean}」失败 (错误码 {err}，可能被其他程序占用)",
                )
        return results

    def shutdown(self) -> None:
        self.unregister_all()
        if self._app is not None:
            try:
                self._app.removeNativeEventFilter(self._filter)
            except Exception:
                pass
