"""Windows global hotkey support that keeps working in exclusive-fullscreen games.

Why this does not use ``RegisterHotKey``
----------------------------------------
``RegisterHotKey`` is routed through the *focused window's* message queue. When a DirectX
application runs in exclusive fullscreen (Sekiro's default display mode) it owns the display
and the system does not deliver ``WM_HOTKEY`` to other threads -- the hotkey is registered
successfully yet never fires. That is exactly the reported symptom: "registered fine, F11
does nothing while playing fullscreen".

The only mechanism that reliably sees keystrokes regardless of what owns the screen is a
low-level keyboard hook (``WH_KEYBOARD_LL``), which the OS calls before the input is
dispatched to any window. That is what this module uses.

Two rules make a low-level hook usable in a GUI app:

1. The hook procedure must live in a module that outlives the hook, otherwise the OS can
   call into freed memory and crash the process. The procedure and the ``WINFUNCTYPE``
   object are therefore kept as module-level / instance-level strong references.
2. The hook must be installed and pumped on a thread that runs a message loop. A dedicated
   thread is used so the GUI never blocks, and callbacks are marshalled back with a Qt
   signal (queued connection).

The hook deliberately never swallows input: it returns ``CallNextHookEx`` for every event,
so the game still receives the keys it cares about.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import io
import math
import struct
import threading
import wave
from typing import Dict, List, Optional, Set, Tuple

from PyQt5.QtCore import QObject, pyqtSignal

# --- Win32 constants ---------------------------------------------------------------
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Virtual-key codes we care about.
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5

_MODIFIER_VK = {
    VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN,
    VK_LSHIFT, VK_RSHIFT, VK_LCONTROL, VK_RCONTROL, VK_LMENU, VK_RMENU,
}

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
    """Parse a combo string like 'Ctrl+F6' into (modifiers, virtual_key)."""
    parts = [p.strip().upper() for p in combo.split("+") if p.strip()]
    if not parts:
        raise ValueError("快捷键不能为空。")

    mods = 0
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


def format_hotkey(mods: int, vk: int) -> str:
    """Render (modifiers, vk) back into a human readable combo string."""
    names: List[str] = []
    if mods & MOD_CONTROL:
        names.append("Ctrl")
    if mods & MOD_ALT:
        names.append("Alt")
    if mods & MOD_SHIFT:
        names.append("Shift")
    if mods & MOD_WIN:
        names.append("Win")
    key = next((k for k, v in _VK_MAP.items() if v == vk), f"0x{vk:02X}")
    names.append(key)
    return "+".join(names)


# --- Feedback chime ----------------------------------------------------------------
_SOUND_PROFILES: Dict[str, Tuple[Tuple[float, float, float], ...]] = {
    "save": ((587.33, 0.0, 0.22), (880.0, 0.085, 0.30)),
    "load": ((880.0, 0.0, 0.20), (659.25, 0.09, 0.28)),
    "arm": ((523.25, 0.0, 0.14),),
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
                elif kind == "arm":
                    winsound.Beep(523, 85)
                elif kind == "error":
                    winsound.Beep(330, 180)
                else:
                    winsound.Beep(660, 80)
            except Exception:
                pass

    t = threading.Thread(target=_play, daemon=True)
    t.start()


# --- Low-level keyboard hook -------------------------------------------------------
class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", ctypes.wintypes.DWORD),
        ("scanCode", ctypes.wintypes.DWORD),
        ("flags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


# The hook procedure type. Keeping this at module scope means the callback object is never
# garbage collected while the hook is alive (a classic cause of hard crashes).
HOOKPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM
)
_CallNextHookEx = ctypes.windll.user32.CallNextHookEx
_CallNextHookEx.restype = ctypes.c_ssize_t
_CallNextHookEx.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.wintypes.WPARAM,
    ctypes.wintypes.LPARAM,
]
_CallNextHookEx_ref = _CallNextHookEx  # keep a module-level reference


class _KeyboardHookThread(threading.Thread):
    """Installs WH_KEYBOARD_LL and pumps its message loop on a private thread."""

    def __init__(self, on_combo) -> None:
        super().__init__(daemon=True, name="sekiro-kbd-hook")
        self._on_combo = on_combo
        self._thread_id: Optional[int] = None
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._hook: Optional[int] = None

        self._lock = threading.Lock()
        # combo -> action, plus a lookup keyed by (mods, vk)
        self._bindings: Dict[Tuple[int, int], str] = {}
        # Modifier state as observed from the hook stream.
        self._mods_down: Set[int] = set()
        # Suppress auto-repeat: only fire on the first keydown of a combo.
        self._fired_for_vk: Set[int] = set()

        self._proc = HOOKPROC(self._hook_proc)  # strong ref, see module docstring

    # --- properties -----------------------------------------------------------------
    @property
    def thread_id(self) -> Optional[int]:
        return self._thread_id

    # --- hook procedure (runs on the hook thread) ------------------------------------
    def _hook_proc(self, n_code, w_param, l_param):
        try:
            if n_code == 0:  # HC_ACTION
                info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = int(info.vkCode)
                msg = int(w_param)
                if vk in _MODIFIER_VK:
                    if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        self._mods_down.add(vk)
                    else:
                        self._mods_down.discard(vk)
                elif msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    self._maybe_fire(vk)
                else:
                    self._fired_for_vk.discard(vk)
        except Exception:
            pass
        # Never swallow input: the game must still receive everything.
        return _CallNextHookEx_ref(None, n_code, w_param, l_param)

    def _current_mods(self) -> int:
        mods = 0
        for vk in self._mods_down:
            if vk in (VK_CONTROL, VK_LCONTROL, VK_RCONTROL):
                mods |= MOD_CONTROL
            elif vk in (VK_MENU, VK_LMENU, VK_RMENU):
                mods |= MOD_ALT
            elif vk in (VK_SHIFT, VK_LSHIFT, VK_RSHIFT):
                mods |= MOD_SHIFT
            elif vk in (VK_LWIN, VK_RWIN):
                mods |= MOD_WIN
        return mods

    def _maybe_fire(self, vk: int) -> None:
        if vk in self._fired_for_vk:
            return
        mods = self._current_mods()
        with self._lock:
            action = self._bindings.get((mods, vk))
        if action is None:
            return
        self._fired_for_vk.add(vk)
        try:
            self._on_combo(action)
        except Exception:
            pass

    # --- lifecycle -------------------------------------------------------------------
    def run(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._thread_id = int(kernel32.GetCurrentThreadId())

        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, HOOKPROC, ctypes.c_void_p, ctypes.wintypes.DWORD
        ]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM
        ]

        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        self._ready.set()

        msg = ctypes.wintypes.MSG()
        while not self._stop.is_set():
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret in (0, -1):
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            try:
                user32.UnhookWindowsHookEx(ctypes.c_void_p(self._hook))
            except Exception:
                pass
            self._hook = None

    # --- public API -------------------------------------------------------------------
    def start_hook(self) -> bool:
        self.start()
        self._ready.wait(timeout=3.0)
        return bool(self._hook)

    def set_bindings(self, bindings: Dict[Tuple[int, int], str]) -> None:
        with self._lock:
            self._bindings = dict(bindings)

    def stop(self) -> None:
        self._stop.set()
        tid = self._thread_id
        if tid:
            try:
                ctypes.WinDLL("user32", use_last_error=True).PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass


class GlobalHotkeyManager(QObject):
    """Watches for configured key combos system-wide and emits triggered(action).

    Uses a low-level keyboard hook rather than RegisterHotKey so that hotkeys keep working
    while a DirectX game is in exclusive fullscreen. Registration cannot fail because there
    is nothing to reserve -- the hook observes keys instead of claiming them.
    """

    triggered = pyqtSignal(str)

    def __init__(self, app=None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._app = app
        self._hook: Optional[_KeyboardHookThread] = None
        # action -> original combo string (for status display)
        self._action_combos: Dict[str, str] = {}
        # action -> (mods, vk)
        self._action_binding: Dict[str, Tuple[int, int]] = {}
        self._fallback_combos: Dict[str, str] = {}

        try:
            self._hook = _KeyboardHookThread(self._on_combo_from_hook)
            self._hook.start_hook()
        except Exception:
            self._hook = None

    # --- hook thread callback ----------------------------------------------------------
    def _on_combo_from_hook(self, action: str) -> None:
        # Runs on the hook thread; a queued connection delivers this to the GUI thread.
        self.triggered.emit(action)

    # Backwards-compatible alias used by older callers/tests.
    def _handle_hotkey_id(self, hotkey_id) -> None:
        pass

    @property
    def is_active(self) -> bool:
        """True when the keyboard hook is installed and can observe keystrokes."""
        return self._hook is not None and self._hook._hook is not None

    # --- configuration -----------------------------------------------------------------
    def register_actions(self, action_combos: Dict[str, str]) -> Dict[str, Tuple[bool, str]]:
        """Apply {action_name: combo_str}.

        Nothing can fail here -- a low-level hook observes keys instead of reserving them,
        so a combo held by another program is still detected. Invalid combos are reported.
        """
        results: Dict[str, Tuple[bool, str]] = {}
        bindings: Dict[Tuple[int, int], str] = {}
        new_action_binding: Dict[str, Tuple[int, int]] = {}
        new_action_combos: Dict[str, str] = {}

        if self._hook is None:
            return {
                action: (False, "无法安装键盘钩子（当前系统不支持）")
                for action in action_combos
            }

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
            bindings[(mods, vk)] = action
            new_action_binding[action] = (mods, vk)
            new_action_combos[action] = combo_clean
            results[action] = (True, f"已启用 {combo_clean}")

        self._hook.set_bindings(bindings)
        self._action_binding = new_action_binding
        self._action_combos = new_action_combos
        self._fallback_combos = {}
        return results

    def unregister_all(self) -> None:
        if self._hook is not None:
            self._hook.set_bindings({})
        self._action_binding.clear()
        self._action_combos.clear()
        self._fallback_combos.clear()

    def shutdown(self) -> None:
        if self._hook is not None:
            try:
                self._hook.set_bindings({})
                self._hook.stop()
            except Exception:
                pass
            self._hook = None
        self._action_binding.clear()
        self._action_combos.clear()
