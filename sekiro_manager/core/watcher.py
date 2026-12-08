"""Debounced file watcher for S0000.sl2 using watchdog."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer


class _SaveEventHandler(FileSystemEventHandler):
    def __init__(self, target_name: str, callback) -> None:
        super().__init__()
        self.target_name = target_name.lower()
        self.callback = callback

    def _matches(self, path_str: str) -> bool:
        return Path(path_str).name.lower() == self.target_name

    def on_modified(self, event) -> None:
        if not event.is_directory and self._matches(event.src_path):
            self.callback(event.src_path)

    def on_created(self, event) -> None:
        if not event.is_directory and self._matches(event.src_path):
            self.callback(event.src_path)

    def on_moved(self, event) -> None:
        if not event.is_directory and self._matches(event.dest_path):
            self.callback(event.dest_path)


class SaveFileWatcher(QObject):
    """Watches the directory of S0000.sl2 and emits save_modified(path) after debounce."""

    save_modified = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._observer: Optional[Observer] = None
        self._target_path: Optional[Path] = None
        self._debounce_sec: float = 2.0
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()
        self._suppress_until: float = 0.0

    @property
    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()

    def suppress_for(self, seconds: float = 3.0) -> None:
        with self._lock:
            self._suppress_until = max(self._suppress_until, time.monotonic() + seconds)
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def start(self, target_sl2: Path | str, debounce_sec: float = 2.0) -> bool:
        self.stop()
        target = Path(target_sl2)
        if not target.parent.exists():
            return False

        self._target_path = target
        self._debounce_sec = max(0.3, float(debounce_sec))

        handler = _SaveEventHandler(target.name, self._on_fs_event)
        observer = Observer()
        observer.schedule(handler, str(target.parent), recursive=False)
        observer.daemon = True
        observer.start()
        self._observer = observer
        return True

    def stop(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=1.5)
            except Exception:
                pass
            self._observer = None

    def _on_fs_event(self, path_str: str) -> None:
        now = time.monotonic()
        with self._lock:
            if now < self._suppress_until:
                return
            if self._timer is not None:
                self._timer.cancel()
            timer = threading.Timer(self._debounce_sec, self._fire, args=(path_str,))
            timer.daemon = True
            self._timer = timer
            timer.start()

    def _fire(self, path_str: str) -> None:
        with self._lock:
            self._timer = None
            if time.monotonic() < self._suppress_until:
                return
        self.save_modified.emit(path_str)
