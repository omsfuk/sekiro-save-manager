"""Sekiro: Shadows Die Twice (v1.06) Record 1000 Event Flag bitfield reader and writer."""

from __future__ import annotations

import struct
from typing import Dict, Optional, Tuple

EVENT_FLAG_RECORD_ID = 1000
EVENT_FLAG_RECORD_VERSION = 101
EVENT_FLAG_SECTION_SIZE = 0x33E10
EVENT_FLAG_BUFFER_OFFSET = 0x34
EVENT_FLAG_BUFFER_SIZE = 0x33E00

BANK_CATEGORY_BASES: Dict[int, int] = {
    0: 0,
    1: 1,
    2: 34,
    5: 67,
    6: 100,
    7: 133,
}

WORLD_BLOCK_CATEGORIES: Dict[Tuple[int, int], int] = {
    (10, 0): 1,
    (11, 0): 2,
    (11, 1): 3,
    (11, 2): 4,
    (12, 0): 5,
    (12, 1): 6,
    (13, 0): 7,
    (15, 0): 8,
    (15, 1): 9,
    (17, 0): 10,
    (17, 99): 11,
    (20, 0): 12,
    (25, 0): 13,
    (25, 1): 14,
    (70, 0): 15,
    (71, 1): 16,
    (73, 0): 17,
    (80, 0): 18,
    (85, 0): 19,
    (89, 0): 20,
}


def resolve_event_flag_bit(flag_id: int) -> Optional[Tuple[int, int]]:
    """Resolve an event flag ID to (payload_word_offset, uint32_bit_mask) or None."""
    if flag_id <= 0:
        return None

    bank = (flag_id // 10_000_000) % 10
    area = (flag_id // 100_000) % 100
    block = (flag_id // 10_000) % 10
    thousands = (flag_id // 1_000) % 10
    local = flag_id % 1000

    bank_base = BANK_CATEGORY_BASES.get(bank)
    if bank_base is None:
        return None

    if area >= 90 or (area == 0 and block == 0):
        world_cat = 0
    else:
        world_cat = WORLD_BLOCK_CATEGORIES.get((area, block))
        if world_cat is None:
            return None

    page_index = (bank_base + world_cat) * 10 + thousands
    word_offset = EVENT_FLAG_BUFFER_OFFSET + page_index * 0x80 + (local >> 5) * 4
    if word_offset + 4 > EVENT_FLAG_BUFFER_OFFSET + EVENT_FLAG_BUFFER_SIZE:
        return None

    bit_mask = 1 << (31 - (local & 31))
    return word_offset, bit_mask


class EventFlagTable:
    """Read-only accessor for the serialized Record 1000 event flag buffer inside a slot payload."""

    def __init__(self, payload: bytes) -> None:
        self._payload = payload
        self.has_valid_header = False
        if len(payload) >= EVENT_FLAG_BUFFER_OFFSET + EVENT_FLAG_BUFFER_SIZE:
            rec_id = struct.unpack_from("<I", payload, 0x04)[0]
            buf_size = struct.unpack_from("<I", payload, 0x30)[0]
            self.has_valid_header = (
                rec_id == EVENT_FLAG_RECORD_ID and buf_size == EVENT_FLAG_BUFFER_SIZE
            )

    def get(self, flag_id: int) -> Optional[bool]:
        """Return True/False if the flag is mapped and readable, or None otherwise."""
        if not self.has_valid_header:
            return None
        resolved = resolve_event_flag_bit(flag_id)
        if resolved is None:
            return None
        word_offset, bit_mask = resolved
        word = struct.unpack_from("<I", self._payload, word_offset)[0]
        return bool(word & bit_mask)

    def is_set(self, flag_id: int) -> bool:
        """Return True only when the flag header is valid and the bit is set."""
        return self.get(flag_id) is True


def init_event_flag_header(buf: bytearray, payload_offset: int) -> None:
    """Initialize the Record 1000 event flag header inside a mutable save buffer."""
    struct.pack_into(
        "<IIII",
        buf,
        payload_offset,
        0xFFFFFFFF,
        EVENT_FLAG_RECORD_ID,
        EVENT_FLAG_RECORD_VERSION,
        EVENT_FLAG_SECTION_SIZE,
    )
    struct.pack_into("<I", buf, payload_offset + 0x30, EVENT_FLAG_BUFFER_SIZE)


def set_event_flag(
    buf: bytearray,
    payload_offset: int,
    flag_id: int,
    value: bool = True,
) -> bool:
    """Set or clear a mapped event flag bit inside a mutable slot payload buffer."""
    resolved = resolve_event_flag_bit(flag_id)
    if resolved is None:
        return False
    word_offset, bit_mask = resolved
    abs_offset = payload_offset + word_offset
    if abs_offset + 4 > len(buf):
        return False
    word = struct.unpack_from("<I", buf, abs_offset)[0]
    if value:
        word |= bit_mask
    else:
        word &= ~bit_mask
    struct.pack_into("<I", buf, abs_offset, word)
    return True
