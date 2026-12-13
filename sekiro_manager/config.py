"""Application configuration management."""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

_log = logging.getLogger(__name__)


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
    hotkey_quick_save: str = "F10"
    hotkey_quick_load: str = "Shift+F9"
    hotkey_quick_load_enabled: bool = True
    quick_load_confirm_double_press: bool = True
    anchored_snapshot_id: str = ""
    hotkey_tagged_save: str = "Ctrl+F6"
    hotkeys_enabled: bool = True
    auto_watch_enabled: bool = False
    auto_watch_debounce_sec: float = 2.0
    max_auto_backups: int = 30
    sound_enabled: bool = True
    osd_enabled: bool = True
    sync_bak_on_restore: bool = True
    minimize_to_tray: bool = True
    # Restoring a snapshot can optionally save a "restore-point" copy of the current save first.
    # Defaulting to False avoids flooding the snapshot list during repeated boss retries.
    backup_before_restore: bool = False
    # Last save slot the user was inspecting. Players normally stay on one character for a
    # long stretch, so reopening the app on that slot saves a click every time.
    # Keyed by save path hash so switching between different saves does not jump to an
    # unrelated slot.
    last_slot_index: int = -1
    last_slot_save_key: str = ""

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
        except Exception as exc:
            _log.warning("Failed to load config %s, falling back to defaults: %s", cfg_path, exc)
            return cls()

    def save(self, path: Optional[Path] = None) -> Path:
        cfg_path = Path(path) if path else self.default_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = cfg_path.with_name(f".{cfg_path.name}.{uuid.uuid4().hex[:8]}.tmp")
        tmp_path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, cfg_path)
        return cfg_path
