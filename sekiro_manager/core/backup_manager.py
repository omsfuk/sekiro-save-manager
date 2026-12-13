"""Snapshot backup, indexing, deduplication, pruning, and atomic restore manager."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sekiro_manager.parser import parse_save_file

_log = logging.getLogger(__name__)


@dataclass
class SnapshotRecord:
    id: str
    name: str
    created_at: str
    source: str  # "hotkey" | "manual" | "auto" | "pre_restore" | "import"
    tag: str
    note: str
    pinned: bool
    filename: str
    bak_filename: str
    sha256: str
    file_size: int
    summary: Dict = field(default_factory=dict)
    map_name: str = ""
    boss_id: str = ""
    boss_kind: str = ""  # "boss" | "elite" | ""
    boss_name: str = ""

    @property
    def display_time(self) -> str:
        try:
            dt = datetime.fromisoformat(self.created_at)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return self.created_at


def _compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _atomic_copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.{uuid.uuid4().hex[:8]}.tmp")
    shutil.copy2(src, tmp_path)
    os.replace(tmp_path, dest)


def _atomic_write_bytes(data: bytes, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp_path.write_bytes(data)
    os.replace(tmp_path, dest)


class BackupManager:
    """Manages snapshot storage, index.json persistence, pruning, and atomic restore."""

    def __init__(self, backup_dir: Path | str, max_auto_backups: int = 30) -> None:
        self.backup_dir = Path(backup_dir)
        self.max_auto_backups = max(1, int(max_auto_backups))
        self.index_path = self.backup_dir / "index.json"
        self.records: List[SnapshotRecord] = []
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.load_index()

    def set_backup_dir(self, new_dir: Path | str) -> None:
        self.backup_dir = Path(new_dir)
        self.index_path = self.backup_dir / "index.json"
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.load_index()

    def load_index(self) -> None:
        if not self.index_path.exists():
            self.records = []
            return
        try:
            raw = json.loads(self.index_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                self.records = []
                return
            valid_fields = {f.name for f in SnapshotRecord.__dataclass_fields__.values()}
            loaded: List[SnapshotRecord] = []
            for entry in raw:
                if isinstance(entry, dict):
                    filtered = {k: v for k, v in entry.items() if k in valid_fields}
                    loaded.append(SnapshotRecord(**filtered))
            # Keep newest first by created_at
            loaded.sort(key=lambda r: r.created_at, reverse=True)
            self.records = loaded
        except Exception as exc:
            _log.warning("Failed to load snapshot index %s: %s", self.index_path, exc)
            self.records = []

    def save_index(self) -> None:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.index_path.with_suffix(".json.tmp")
        payload = json.dumps(
            [asdict(r) for r in self.records],
            ensure_ascii=False,
            indent=2,
        )
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, self.index_path)

    def get_snapshot_path(self, record: SnapshotRecord) -> Path:
        return self.backup_dir / record.filename

    def get_snapshot_bak_path(self, record: SnapshotRecord) -> Optional[Path]:
        if not record.bak_filename:
            return None
        p = self.backup_dir / record.bak_filename
        return p if p.exists() else None

    def get_by_id(self, snapshot_id: str) -> Optional[SnapshotRecord]:
        return next((r for r in self.records if r.id == snapshot_id), None)

    def get_latest_restorable(self) -> Optional[SnapshotRecord]:
        for rec in self.records:
            if self.get_snapshot_path(rec).exists():
                return rec
        return None

    def create_snapshot(
        self,
        source_sl2: Path | str,
        name: str = "",
        source: str = "manual",
        tag: str = "手动快照",
        note: str = "",
        pinned: bool = False,
        deduplicate: bool = False,
        map_name: str = "",
        boss_id: str = "",
        boss_kind: str = "",
        boss_name: str = "",
    ) -> Tuple[Optional[SnapshotRecord], str]:
        src = Path(source_sl2)
        if not src.exists() or not src.is_file():
            return None, f"未找到存档文件：{src}"

        # Single disk read for SHA256, snapshot copy, and metadata parsing.
        raw_bytes = src.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        if deduplicate and self.records:
            latest = self.records[0]
            if latest.sha256 == sha256 and self.get_snapshot_path(latest).exists():
                return None, "存档内容未发生变化，已跳过重复备份。"

        now = datetime.now()
        snap_id = f"{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        filename = f"{snap_id}.sl2"
        dest_sl2 = self.backup_dir / filename
        _atomic_write_bytes(raw_bytes, dest_sl2)

        bak_src = src.with_name(src.name + ".bak")
        bak_filename = ""
        if bak_src.exists() and bak_src.is_file():
            bak_filename = f"{snap_id}.sl2.bak"
            _atomic_copy(bak_src, self.backup_dir / bak_filename)

        summary: Dict = {}
        try:
            analysis = parse_save_file(raw_bytes)
            summary = analysis.to_summary_dict()
        except Exception as exc:
            _log.warning("Failed to parse save metadata for %s: %s", src.name, exc)
            summary = {"parse_error": str(exc)}

        if not name:
            prefix_map = {
                "hotkey": "快速备份",
                "auto": "自动备份",
                "pre_restore": "恢复前保护",
                "import": "外部导入",
                "manual": "快速备份",
            }
            prefix = prefix_map.get(source, "存档备份")
            idol_name = (summary.get("idol_name") or "").strip()
            area = (summary.get("area_name") or "").strip()
            atk = summary.get("attack_power")
            ng = summary.get("ng_label")
            if idol_name:
                if area and area != "未知区域" and idol_name not in area and area not in idol_name:
                    name = f"{area} · {idol_name}"
                else:
                    name = idol_name
            elif area and area != "未知区域":
                name = f"{area} · {prefix}"
            elif atk is not None and ng:
                name = f"{prefix} [{ng} · 攻{atk}]"
            else:
                name = f"{prefix} {now.strftime('%H:%M:%S')}"

        record = SnapshotRecord(
            id=snap_id,
            name=name,
            created_at=now.isoformat(timespec="seconds"),
            source=source,
            tag=tag,
            note=note,
            pinned=pinned,
            filename=filename,
            bak_filename=bak_filename,
            sha256=sha256,
            file_size=len(raw_bytes),
            summary=summary,
            map_name=map_name.strip(),
            boss_id=boss_id.strip(),
            boss_kind=boss_kind.strip(),
            boss_name=boss_name.strip(),
        )

        self.records.insert(0, record)
        if source == "auto":
            self._prune_auto_backups()
        self.save_index()
        return record, f"已创建备份：{record.name}"

    def _prune_auto_backups(self) -> int:
        auto_unpinned = [r for r in self.records if r.source == "auto" and not r.pinned]
        if len(auto_unpinned) <= self.max_auto_backups:
            return 0
        to_remove = auto_unpinned[self.max_auto_backups :]
        remove_ids = {r.id for r in to_remove}
        for rec in to_remove:
            self._remove_files_for_record(rec)
        self.records = [r for r in self.records if r.id not in remove_ids]
        return len(to_remove)

    def _remove_files_for_record(self, rec: SnapshotRecord) -> None:
        sl2_path = self.get_snapshot_path(rec)
        if sl2_path.exists():
            try:
                sl2_path.unlink()
            except OSError as exc:
                _log.warning("Failed to remove snapshot file %s: %s", sl2_path, exc)
        if rec.bak_filename:
            bak_path = self.backup_dir / rec.bak_filename
            if bak_path.exists():
                try:
                    bak_path.unlink()
                except OSError as exc:
                    _log.warning("Failed to remove snapshot bak %s: %s", bak_path, exc)

    def restore_snapshot(
        self,
        snapshot_id: str,
        target_sl2: Path | str,
        sync_bak: bool = True,
        create_pre_backup: bool = True,
    ) -> Tuple[bool, str, Optional[SnapshotRecord]]:
        rec = self.get_by_id(snapshot_id)
        if rec is None:
            return False, "未找到指定的快照记录。", None

        snap_path = self.get_snapshot_path(rec)
        if not snap_path.exists():
            return False, f"快照文件缺失：{snap_path}", None

        target = Path(target_sl2)
        pre_backup: Optional[SnapshotRecord] = None
        if create_pre_backup and target.exists() and target.is_file():
            current_hash = _compute_sha256(target)
            if current_hash != rec.sha256:
                pre_backup, _ = self.create_snapshot(
                    target,
                    name=f"恢复前自动保护 ({datetime.now().strftime('%H:%M:%S')})",
                    source="pre_restore",
                    tag="恢复前备份",
                    note=f"在恢复快照「{rec.name}」前自动保存的当前存档",
                    pinned=False,
                    deduplicate=True,
                )

        try:
            _atomic_copy(snap_path, target)
            if sync_bak:
                bak_target = target.with_name(target.name + ".bak")
                snap_bak = self.get_snapshot_bak_path(rec)
                _atomic_copy(snap_bak if snap_bak else snap_path, bak_target)
        except OSError as exc:
            return False, f"写回存档失败：{exc}", pre_backup

        return True, f"已成功恢复快照「{rec.name}」到 {target.name}", pre_backup

    def update_snapshot(
        self,
        snapshot_id: str,
        name: Optional[str] = None,
        tag: Optional[str] = None,
        note: Optional[str] = None,
        pinned: Optional[bool] = None,
        map_name: Optional[str] = None,
        boss_id: Optional[str] = None,
        boss_kind: Optional[str] = None,
        boss_name: Optional[str] = None,
    ) -> Optional[SnapshotRecord]:
        rec = self.get_by_id(snapshot_id)
        if rec is None:
            return None
        if name is not None:
            rec.name = name.strip() or rec.name
        if tag is not None:
            rec.tag = tag.strip() or rec.tag
        if note is not None:
            rec.note = note
        if pinned is not None:
            rec.pinned = pinned
        if map_name is not None:
            rec.map_name = map_name.strip()
        if boss_id is not None:
            rec.boss_id = boss_id.strip()
        if boss_kind is not None:
            rec.boss_kind = boss_kind.strip()
        if boss_name is not None:
            rec.boss_name = boss_name.strip()
        self.save_index()
        return rec

    def delete_snapshot(self, snapshot_id: str) -> bool:
        rec = self.get_by_id(snapshot_id)
        if rec is None:
            return False
        self._remove_files_for_record(rec)
        self.records = [r for r in self.records if r.id != snapshot_id]
        self.save_index()
        return True

    def import_external_save(
        self,
        src_path: Path | str,
        name: str = "",
        tag: str = "外部导入",
        note: str = "",
    ) -> Tuple[Optional[SnapshotRecord], str]:
        src = Path(src_path)
        if not src.exists():
            return None, f"导入失败，文件不存在：{src}"
        try:
            parse_save_file(src)
        except Exception as exc:
            return None, f"导入文件不是有效的只狼 .sl2 存档：{exc}"

        display_name = name.strip() or f"导入: {src.stem}"
        return self.create_snapshot(
            src,
            name=display_name,
            source="import",
            tag=tag,
            note=note or f"从 {src} 导入",
            pinned=False,
            deduplicate=False,
        )

    def export_snapshot(self, snapshot_id: str, dest_path: Path | str) -> Tuple[bool, str]:
        rec = self.get_by_id(snapshot_id)
        if rec is None:
            return False, "未找到快照记录。"
        snap_path = self.get_snapshot_path(rec)
        if not snap_path.exists():
            return False, "快照文件已丢失。"
        dest = Path(dest_path)
        try:
            _atomic_copy(snap_path, dest)
            return True, f"已导出至：{dest}"
        except OSError as exc:
            return False, f"导出失败：{exc}"
