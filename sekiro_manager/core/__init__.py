"""Core services for save discovery, backup management, file watching, and global hotkeys."""

from .backup_manager import BackupManager, SnapshotRecord
from .hotkeys import GlobalHotkeyManager, build_feedback_wav, play_feedback_sound
from .locator import SaveLocation, discover_sekiro_saves, is_sekiro_running
from .watcher import SaveFileWatcher

__all__ = [
    "BackupManager",
    "GlobalHotkeyManager",
    "SaveFileWatcher",
    "SaveLocation",
    "SnapshotRecord",
    "build_feedback_wav",
    "discover_sekiro_saves",
    "is_sekiro_running",
    "play_feedback_sound",
]
