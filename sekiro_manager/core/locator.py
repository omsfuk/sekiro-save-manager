"""Locate Sekiro save files (%APPDATA%\\Sekiro\\<SteamID>\\S0000.sl2) and detect game process."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as _wt
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import psutil


@dataclass
class SaveLocation:
    steam_id: str
    sl2_path: Path
    bak_path: Optional[Path]
    mtime: float
    size: int

    @property
    def display_label(self) -> str:
        return f"SteamID {self.steam_id} — {self.sl2_path}"


def get_sekiro_appdata_root() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Sekiro"
    return Path.home() / "AppData" / "Roaming" / "Sekiro"


def discover_sekiro_saves(base_dir: Optional[Path] = None) -> List[SaveLocation]:
    """Scan %APPDATA%\\Sekiro\\<SteamID>\\S0000.sl2 and return matches sorted by mtime desc."""
    root = Path(base_dir) if base_dir else get_sekiro_appdata_root()
    if not root.exists() or not root.is_dir():
        return []

    found: List[SaveLocation] = []
    try:
        for child in root.iterdir():
            if not child.is_dir():
                continue
            sl2 = child / "S0000.sl2"
            if not sl2.exists() or not sl2.is_file():
                continue
            bak = child / "S0000.sl2.bak"
            bak_path = bak if bak.exists() and bak.is_file() else None
            try:
                stat = sl2.stat()
                mtime = stat.st_mtime
                size = stat.st_size
            except OSError:
                mtime = 0.0
                size = 0
            found.append(
                SaveLocation(
                    steam_id=child.name,
                    sl2_path=sl2,
                    bak_path=bak_path,
                    mtime=mtime,
                    size=size,
                )
            )
    except OSError:
        return []

    found.sort(key=lambda item: item.mtime, reverse=True)
    return found


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", _wt.DWORD),
        ("cntUsage", _wt.DWORD),
        ("th32ProcessID", _wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", _wt.DWORD),
        ("cntThreads", _wt.DWORD),
        ("th32ParentProcessID", _wt.DWORD),
        ("pcPriClassBase", _wt.LONG),
        ("dwFlags", _wt.DWORD),
        ("szExeFile", _wt.WCHAR * 260),
    ]


_WIN32_APIS: Optional[Tuple[object, object]] = None


def _get_win32_apis() -> Tuple[object, object]:
    """Lazily bind and cache kernel32 / user32 with explicit 64-bit handle signatures."""
    global _WIN32_APIS
    if _WIN32_APIS is not None:
        return _WIN32_APIS
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32 = ctypes.WinDLL("user32", use_last_error=True)

    k32.CreateToolhelp32Snapshot.argtypes = [_wt.DWORD, _wt.DWORD]
    k32.CreateToolhelp32Snapshot.restype = _wt.HANDLE
    k32.Process32FirstW.argtypes = [_wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32FirstW.restype = _wt.BOOL
    k32.Process32NextW.argtypes = [_wt.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    k32.Process32NextW.restype = _wt.BOOL
    k32.OpenProcess.argtypes = [_wt.DWORD, _wt.BOOL, _wt.DWORD]
    k32.OpenProcess.restype = _wt.HANDLE
    k32.QueryFullProcessImageNameW.argtypes = [_wt.HANDLE, _wt.DWORD, _wt.LPWSTR, ctypes.POINTER(_wt.DWORD)]
    k32.QueryFullProcessImageNameW.restype = _wt.BOOL
    k32.CloseHandle.argtypes = [_wt.HANDLE]
    k32.CloseHandle.restype = _wt.BOOL

    u32.FindWindowW.argtypes = [_wt.LPCWSTR, _wt.LPCWSTR]
    u32.FindWindowW.restype = _wt.HWND
    u32.GetWindowThreadProcessId.argtypes = [_wt.HWND, ctypes.POINTER(_wt.DWORD)]
    u32.GetWindowThreadProcessId.restype = _wt.DWORD

    _WIN32_APIS = (k32, u32)
    return _WIN32_APIS


def _find_sekiro_via_win32() -> Tuple[bool, Optional[int], str]:
    """Fast native Win32 snapshot scan with explicit 64-bit handle signatures."""
    if sys.platform != "win32":
        return False, None, "non-win32"
    try:
        TH32CS_SNAPPROCESS = 0x00000002
        k32, _u32 = _get_win32_apis()

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        invalid = ctypes.c_void_p(-1).value
        if not snap or snap == invalid:
            return False, None, f"CreateToolhelp32Snapshot failed err={ctypes.get_last_error()}"

        count = 0
        try:
            pe = _PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            if not ok:
                return False, None, f"Process32FirstW failed err={ctypes.get_last_error()}"
            while ok:
                count += 1
                name = (pe.szExeFile or "").lower()
                if name in ("sekiro.exe", "sekiro"):
                    return True, int(pe.th32ProcessID), f"found after {count} procs"
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k32.CloseHandle(snap)
        return False, None, f"not found in {count} procs"
    except Exception as exc:
        return False, None, f"exc={exc!r}"


def _find_sekiro_via_window() -> Tuple[bool, Optional[int], str]:
    """Detect active Sekiro game window and verify its owning image path."""
    if sys.platform != "win32":
        return False, None, "non-win32"
    try:
        k32, u32 = _get_win32_apis()

        hwnd = u32.FindWindowW(None, "Sekiro") or u32.FindWindowW(None, "SEKIRO")
        if not hwnd:
            return False, None, "no Sekiro window"
        pid = _wt.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return False, None, "window pid=0"

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        hproc = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not hproc:
            return False, None, f"OpenProcess err={ctypes.get_last_error()} pid={pid.value}"
        try:
            buf = ctypes.create_unicode_buffer(520)
            size = _wt.DWORD(len(buf))
            if k32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
                exe_name = Path(buf.value).name.lower()
                if exe_name in ("sekiro.exe", "sekiro"):
                    return True, int(pid.value), f"window matched {exe_name}"
                return False, None, f"window owner={exe_name}"
            return False, None, f"QueryFullProcessImageNameW err={ctypes.get_last_error()}"
        finally:
            k32.CloseHandle(hproc)
    except Exception as exc:
        return False, None, f"exc={exc!r}"


def _find_sekiro_via_psutil() -> Tuple[bool, Optional[int], str]:
    count = 0
    errors = 0
    try:
        for proc in psutil.process_iter(["name", "pid"]):
            count += 1
            try:
                name = (proc.info.get("name") or "").lower()
                if name in ("sekiro.exe", "sekiro"):
                    return True, proc.info.get("pid"), f"found after {count} procs"
            except (psutil.Error, OSError):
                errors += 1
                continue
        return False, None, f"not found in {count} procs (err={errors})"
    except Exception as exc:
        return False, None, f"exc={exc!r}"


def diagnose_sekiro_detection() -> str:
    """Return multi-method diagnostic summary for live game process detection."""
    w32 = _find_sekiro_via_win32()
    psu = _find_sekiro_via_psutil()
    wnd = _find_sekiro_via_window()
    return f"toolhelp={w32} | psutil={psu} | window={wnd}"


def is_sekiro_running() -> Tuple[bool, Optional[int]]:
    """Detect whether sekiro.exe is currently running."""
    running, pid, _ = _find_sekiro_via_win32()
    if running:
        return True, pid
    running, pid, _ = _find_sekiro_via_psutil()
    if running:
        return True, pid
    running, pid, _ = _find_sekiro_via_window()
    if running:
        return True, pid
    return False, None
