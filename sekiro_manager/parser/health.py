"""Save-file health diagnosis built on the reverse-engineered record chain.

Every check here rests on a fact verified against real Sekiro saves (see
``docs/SEKIRO_SL2_FORMAT.md``). The module is deliberately pure -- it only inspects a
``SaveFileAnalysis`` and returns a list of findings, so it is trivially unit-testable and
has no UI dependency.

Two kinds of finding are produced:

``warn``
    Something is structurally suspicious and the user should look at it before trusting
    or editing the save.

``info``
    Not a defect, but a fact worth surfacing -- most importantly that Records 1015/1016
    hold *transient* entity snapshots and must not be hand-edited.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .slot_parser import SaveFileAnalysis, SlotData

# Records whose contents are a snapshot of "what was around the player at save time".
# Verified by diffing two real saves 215 seconds apart: only the slot being played changed,
# and its entity lists gained/lost entries independently of progress.
TRANSIENT_RECORDS = (1015, 1016)

# Record 1003's gaitem entry type nibbles.
GAITEM_TYPE_ARMOR = 0x10000000

# Outfit param ids that every character owns whether or not they are equipped.
OUTFIT_KNOWN_IDS = frozenset(
    {100000, 101000, 102000, 103000, 112000, 122000, 131000, 141000, 153000,
     400000, 401000, 402000, 403000, 431000}
)


@dataclass
class HealthFinding:
    """One diagnosis result."""

    level: str  # "warn" | "info" | "ok"
    code: str
    title: str
    detail: str
    slot_index: Optional[int] = None  # 0-based; None means whole-save

    @property
    def slot_label(self) -> str:
        return f"槽位 {self.slot_index + 1}" if self.slot_index is not None else "整档"

    @property
    def is_problem(self) -> bool:
        return self.level == "warn"


@dataclass
class HealthReport:
    findings: List[HealthFinding] = field(default_factory=list)

    @property
    def problems(self) -> List[HealthFinding]:
        return [f for f in self.findings if f.level == "warn"]

    @property
    def is_healthy(self) -> bool:
        return not self.problems

    @property
    def summary(self) -> str:
        if self.is_healthy:
            return f"未发现结构性异常（{len(self.findings)} 项检查通过）"
        return f"发现 {len(self.problems)} 项可疑情况，共 {len(self.findings)} 项检查"


def _populated(slot: SlotData) -> bool:
    return bool(slot.is_active or slot.has_residual_data)


def diagnose_save(analysis: SaveFileAnalysis) -> HealthReport:
    """Run every structural health check over a parsed save."""
    report = HealthReport()

    if not analysis.slots:
        report.findings.append(
            HealthFinding("warn", "no_slots", "无法读取任何槽位", "存档中没有任何可解析的角色槽位。")
        )
        return report

    populated = [s for s in analysis.slots if _populated(s)]

    # --- 1. MD5 integrity -------------------------------------------------------------
    bad_md5 = [s for s in analysis.slots if s.has_record_chain and not s.md5_valid]
    if bad_md5:
        for slot in bad_md5:
            report.findings.append(
                HealthFinding(
                    "warn",
                    "md5_invalid",
                    "分块 MD5 校验失败",
                    "该槽位所在 BND4 分块的存储 MD5 与实际内容不符，存档可能被外部工具改过"
                    "或写入时中断。可使用「一键修复全部 MD5 校验和」重建校验值。",
                    slot.slot_index,
                )
            )
    else:
        report.findings.append(
            HealthFinding("ok", "md5_ok", "MD5 校验", "全部含记录链的槽位分块校验一致。")
        )

    # --- 2. Record chain completeness ------------------------------------------------
    for slot in populated:
        chain_len = len(slot.record_chain.order) if slot.record_chain else 0
        if slot.has_record_chain and chain_len < 18:
            report.findings.append(
                HealthFinding(
                    "warn",
                    "chain_short",
                    "记录链不完整",
                    f"仅解析到 {chain_len} 条记录（正常存档为 19 条），"
                    "该槽位可能被截断或不是本版本游戏写入的。",
                    slot.slot_index,
                )
            )

    # --- 3. Transient records present but slot inactive (structural oddity) ----------
    for slot in analysis.slots:
        if slot.has_record_chain and not slot.is_active:
            stray = slot.entity_ref_count + slot.entity_state_count
            if stray:
                report.findings.append(
                    HealthFinding(
                        "info",
                        "inactive_with_entities",
                        "未激活槽位仍存有实体快照",
                        f"该槽位未标记为激活，但 Record 1015/1016 中仍有 {stray} 条实体记录。"
                        "这属于正常残留（游戏不会主动清理），不代表存档损坏。",
                        slot.slot_index,
                    )
                )

    # --- 4. 1015/1016 are transient -- warn against editing them ---------------------
    transient_slots = [
        s for s in populated if (s.entity_ref_count or s.entity_state_count)
    ]
    if transient_slots:
        report.findings.append(
            HealthFinding(
                "info",
                "transient_records",
                "Record 1015 / 1016 是瞬态数据（请勿手工编辑）",
                "这两条记录保存的是「存档那一刻玩家周围存活的实体快照」，"
                "不是游戏进度。经实测：同一角色两次保存间隔 215 秒，"
                "只有正在游玩的槽位这两条记录发生变化。手工改写它们等于伪造当前场景，"
                "极易导致载入后崩溃或实体异常。修改后如需保留请先备份。",
            )
        )

    # --- 5. Outfit counter sanity (Record 1003 +0x0C) --------------------------------
    for slot in populated:
        entries = slot.gaitem_entries
        if not entries:
            continue
        bad_values = [
            e for e in entries
            if e.type_mask == GAITEM_TYPE_ARMOR and e.outfit_value > 9
        ]
        if bad_values:
            report.findings.append(
                HealthFinding(
                    "warn",
                    "outfit_value_out_of_range",
                    "装束计数字段超出已知取值范围",
                    "Record 1003 装束条目的 +0x0C 在真实存档中取值范围为 0..9，"
                    f"该槽位出现 {len(bad_values)} 个越界值，可能是外部修改所致。",
                    slot.slot_index,
                )
            )
        # head and leg always share the same counter -- 9/9 real slots, zero exceptions.
        by_pid = {e.param_id: e.outfit_value for e in entries if e.type_mask == GAITEM_TYPE_ARMOR}
        if 100000 in by_pid and 103000 in by_pid and by_pid[100000] != by_pid[103000]:
            report.findings.append(
                HealthFinding(
                    "info",
                    "outfit_head_leg_mismatch",
                    "装束计数：头部与腿部不一致",
                    "真实存档中头部(100000)与腿部(103000)的装束计数始终相同（9/9 零反例）。"
                    f"该槽位为 {by_pid[100000]} / {by_pid[103000]}，语义尚未确认，仅作提示。",
                    slot.slot_index,
                )
            )

    # --- 6. Equipped handles must resolve through the gaitem table -------------------
    for slot in populated:
        handles = slot.equipped_handles or {}
        if not handles or not slot.gaitem_entries:
            continue
        known = {e.instance_id for e in slot.gaitem_entries}
        unresolved = [
            h for h in list(handles.get("weapons", [])) + list(handles.get("armor", []))
            if h and h not in known
        ]
        # The first armour handle legitimately overlaps the gaitem table tail on real
        # saves (a known boundary effect), so only flag a majority failure.
        if len(unresolved) >= 3:
            report.findings.append(
                HealthFinding(
                    "warn",
                    "handles_unresolved",
                    "装备句柄无法解析到实例",
                    f"当前装备的 {len(unresolved)} 个实例句柄在 Record 1003 的装备实例表中找不到"
                    "对应条目，装备数据可能已损坏。",
                    slot.slot_index,
                )
            )

    # --- 7. Streamed scene set sanity (Record 1014) ----------------------------------
    for slot in populated:
        rows = slot.area_catalogue_rows
        if not rows:
            continue
        streamed = [r for r in rows if r.is_streamed]
        # Real saves always stream at least the player's own area.
        if slot.map_hex and not any(r.map_id == slot.map_hex for r in streamed):
            report.findings.append(
                HealthFinding(
                    "info",
                    "scene_player_area_missing",
                    "玩家所在区域不在已加载场景集合中",
                    f"存档记录的所在区域为 0x{slot.map_hex:08X}，但 Record 1014 的已加载"
                    "场景集合中没有它。通常无害（保存瞬间可能正在切换区域）。",
                    slot.slot_index,
                )
            )
        unknown_maps = [r for r in rows if not r.area_name]
        if len(unknown_maps) > len(rows) // 2:
            report.findings.append(
                HealthFinding(
                    "info",
                    "catalogue_mostly_unknown",
                    "区域目录含较多未知地图 ID",
                    f"{len(rows)} 个目录条目中有 {len(unknown_maps)} 个无法映射到已知区域名，"
                    "可能是 MOD 或版本差异导致的额外区域。",
                    slot.slot_index,
                )
            )

    if report.is_healthy:
        report.findings.append(
            HealthFinding("ok", "no_problems", "结构体检通过", "未发现需要处理的结构性问题。")
        )
    return report
