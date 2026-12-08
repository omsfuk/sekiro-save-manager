"""Locate Sekiro save files (%APPDATA%\\Sekiro\\<SteamID>\\S0000.sl2) and detect game process."""

from __future__ import annotations

import os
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


def is_sekiro_running() -> Tuple[bool, Optional[int]]:
    """Detect whether sekiro.exe is currently running via psutil."""
    try:
        for proc in psutil.process_iter(["name", "pid"]):
            name = (proc.info.get("name") or "").lower()
            if name == "sekiro.exe" or name == "sekiro":
                return True, proc.info.get("pid")
    except Exception:
        pass
    return False, None
