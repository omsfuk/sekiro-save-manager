"""Application configuration management."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


def get_project_root() -> Path:
    """Return the workspace / application root directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_default_data_dir() -> Path:
    """Return the default data directory (<project_root>/data)."""
    return get_project_root() / "data"


@dataclass
class AppConfig:
    """Persistent user configuration for the Sekiro Save Manager."""

    save_file_path: str = ""
    backup_dir: str = ""
    hotkey_quick_save: str = "F11"
    hotkey_quick_load: str = "Ctrl+F9"
    hotkey_quick_load_enabled: bool = False
    hotkey_tagged_save: str = "Ctrl+F6"
    hotkeys_enabled: bool = True
    auto_watch_enabled: bool = False
    auto_watch_debounce_sec: float = 2.0
    max_auto_backups: int = 30
    sound_enabled: bool = True
    osd_enabled: bool = True
    sync_bak_on_restore: bool = True
    minimize_to_tray: bool = True

    def __post_init__(self) -> None:
        if not self.backup_dir:
            self.backup_dir = str(get_default_data_dir() / "snapshots")

    @classmethod
    def default_config_path(cls) -> Path:
        return get_default_data_dir() / "config.json"

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "AppConfig":
        cfg_path = Path(path) if path else cls.default_config_path()
        if not cfg_path.exists():
            cfg = cls()
            return cfg
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls()
            valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self, path: Optional[Path] = None) -> Path:
        cfg_path = Path(path) if path else self.default_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return cfg_path
