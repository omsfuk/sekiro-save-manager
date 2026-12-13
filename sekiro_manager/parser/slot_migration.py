"""Move a character slot to a different slot index.

Use case: a player trims their save down to one character, but that character sits in slot 5,
so the game's load menu shows it awkwardly far down. This module relocates it to slot 1.

What has to move together (verified against real saves)
-------------------------------------------------------
A character is not just its 0x100000-byte payload. Three things are bound to the slot index:

1. **The slot block itself** -- ``0x100010`` bytes at ``0x300 + index * 0x100010`` (a 16-byte
   MD5 followed by the 1 MB payload).
2. **The USER_DATA010 summary row** -- a ``0x218``-byte record at
   ``summary_base + index * 0x218`` holding playtime, sen, map and the equipment preview that
   the game's load menu reads. Moving the payload without this makes the menu show the wrong
   character preview.
3. **The USER_DATA010 active flag** -- one byte per slot at ``+0xD4``.

Everything is re-MD5'd afterwards, because each slot block starts with a digest of its own
payload.

Safety model
------------
The function never invents data: the destination block is written from the source block, and
if the destination held a different active character that character is moved to the source
index instead (a swap) so nothing is destroyed. Callers should still take a backup first.
"""

from __future__ import annotations

import struct
from typing import Dict, List, Optional, Tuple

from .bnd4 import SEKIRO_FIRST_SLOT_OFFSET, SEKIRO_SLOT_COUNT, SEKIRO_SLOT_STRIDE
from .slot_parser import (
    OFFSET_UD10_ACTIVE_FLAGS,
    OFFSET_UD10_SUMMARY_BASE,
    UD10_SUMMARY_STRIDE,
    _match_entry,
    parse_save_file,
    recalculate_all_md5,
)

UD10_SUMMARY_SIZE = UD10_SUMMARY_STRIDE


def slot_block_offset(index: int) -> int:
    """Byte offset of the 0x100010-byte slot block for a 0-based slot index."""
    return SEKIRO_FIRST_SLOT_OFFSET + index * SEKIRO_SLOT_STRIDE


def _copy_block(buf: bytearray, src_index: int, dst_index: int) -> None:
    """Copy a whole slot block (MD5 header + payload) from one index to another."""
    if src_index == dst_index:
        return
    src = slot_block_offset(src_index)
    dst = slot_block_offset(dst_index)
    buf[dst : dst + SEKIRO_SLOT_STRIDE] = buf[src : src + SEKIRO_SLOT_STRIDE]


def _copy_summary_row(buf: bytearray, ud10_off: int, src_index: int, dst_index: int) -> None:
    """Copy one USER_DATA010 summary row so the load menu shows the right preview."""
    if src_index == dst_index:
        return
    src = ud10_off + OFFSET_UD10_SUMMARY_BASE + src_index * UD10_SUMMARY_SIZE
    dst = ud10_off + OFFSET_UD10_SUMMARY_BASE + dst_index * UD10_SUMMARY_SIZE
    buf[dst : dst + UD10_SUMMARY_SIZE] = buf[src : src + UD10_SUMMARY_SIZE]


def _zero_slot_block(buf: bytearray, index: int) -> None:
    """Blank a slot block the way the game does when a character is deleted."""
    off = slot_block_offset(index)
    buf[off : off + SEKIRO_SLOT_STRIDE] = b"\x00" * SEKIRO_SLOT_STRIDE


def _zero_summary_row(buf: bytearray, ud10_off: int, index: int) -> None:
    off = ud10_off + OFFSET_UD10_SUMMARY_BASE + index * UD10_SUMMARY_SIZE
    buf[off : off + UD10_SUMMARY_SIZE] = b"\x00" * UD10_SUMMARY_SIZE


def move_slot(data: bytes, source_index: int, target_index: int) -> Tuple[bytes, Dict]:
    """Move the character in ``source_index`` to ``target_index`` (both 0-based).

    If the target already holds a different active character, the two are **swapped** so no
    character is lost. Emptying the source afterwards is left to the game: the source block
    is overwritten by the old target data on a swap, or blanked when moving into a free slot.

    Returns ``(new_bytes, report)``.
    """
    if not (0 <= source_index < SEKIRO_SLOT_COUNT):
        raise ValueError(f"源槽位超出范围: {source_index}")
    if not (0 <= target_index < SEKIRO_SLOT_COUNT):
        raise ValueError(f"目标槽位超出范围: {target_index}")
    if source_index == target_index:
        raise ValueError("源槽位与目标槽位相同。")

    analysis = parse_save_file(data)
    buf = bytearray(data)

    by_index = {s.slot_index: s for s in analysis.slots}
    src = by_index.get(source_index)
    dst = by_index.get(target_index)
    if src is None or not (src.is_active or src.has_residual_data):
        raise ValueError(f"源槽位 {source_index + 1} 没有可迁移的角色数据。")

    ud10 = _match_entry(analysis.archive.entries, 10)
    if ud10 is None:
        raise ValueError("存档中找不到 USER_DATA010 摘要区。")

    src_active = src.is_active
    dst_active = bool(dst and dst.is_active)
    swap = dst_active

    # --- 1. summary rows (do this before the slot blocks; independent regions) --------
    if swap:
        # Real swap: stage the target row, then write both directions.
        tgt_off = ud10.payload_offset + OFFSET_UD10_SUMMARY_BASE + target_index * UD10_SUMMARY_SIZE
        src_off = ud10.payload_offset + OFFSET_UD10_SUMMARY_BASE + source_index * UD10_SUMMARY_SIZE
        tmp = bytes(buf[tgt_off : tgt_off + UD10_SUMMARY_SIZE])
        _copy_summary_row(buf, ud10.payload_offset, source_index, target_index)
        buf[src_off : src_off + UD10_SUMMARY_SIZE] = tmp
    else:
        _copy_summary_row(buf, ud10.payload_offset, source_index, target_index)
        _zero_summary_row(buf, ud10.payload_offset, source_index)

    # --- 2. slot blocks ---------------------------------------------------------------
    if swap:
        src_off = slot_block_offset(source_index)
        dst_off = slot_block_offset(target_index)
        tmp_block = bytes(buf[dst_off : dst_off + SEKIRO_SLOT_STRIDE])
        _copy_block(buf, source_index, target_index)
        buf[src_off : src_off + SEKIRO_SLOT_STRIDE] = tmp_block
    else:
        _copy_block(buf, source_index, target_index)
        _zero_slot_block(buf, source_index)

    # --- 3. active flags --------------------------------------------------------------
    flags_off = ud10.payload_offset + OFFSET_UD10_ACTIVE_FLAGS
    if swap:
        a = buf[flags_off + source_index]
        buf[flags_off + source_index] = buf[flags_off + target_index]
        buf[flags_off + target_index] = a
    else:
        buf[flags_off + target_index] = 1 if src_active else 0
        buf[flags_off + source_index] = 0

    # --- 4. re-sign every block -------------------------------------------------------
    fixed, md5_count = recalculate_all_md5(bytes(buf))

    report = {
        "source_index": source_index,
        "target_index": target_index,
        "mode": "swap" if swap else "move",
        "source_was_active": src_active,
        "target_was_active": dst_active,
        "source_character": src.area_name or "",
        "target_character": (dst.area_name if dst else "") or "",
        "source_attack_power": src.attack_power,
        "md5_updated_count": md5_count,
    }
    return fixed, report


def compact_to_first(data: bytes, keep_index: int) -> Tuple[bytes, Dict]:
    """Convenience wrapper: move the only kept character into slot 1 (index 0).

    Intended for the "I deleted everything except one character" case.
    """
    return move_slot(data, keep_index, 0)
