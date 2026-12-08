"""BND4 container parser and MD5 checksum verifier/recalculator for FromSoftware .sl2 files."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


SEKIRO_SLOT_COUNT = 10
SEKIRO_FIRST_SLOT_OFFSET = 0x300
SEKIRO_SLOT_STRIDE = 0x100010  # 16-byte MD5 + 1MB (0x100000) slot payload
SEKIRO_USER_DATA10_OFFSET = SEKIRO_FIRST_SLOT_OFFSET + SEKIRO_SLOT_COUNT * SEKIRO_SLOT_STRIDE  # 0xA003A0


class BND4ParseError(ValueError):
    """Raised when a file is not a valid BND4 container."""


@dataclass
class BND4Header:
    magic: str
    flag1: bool
    flag2: bool
    endianness: str  # "<" or ">"
    endian_raw: int
    file_count: int
    header_size: int
    timestamp: str
    entry_header_size: int
    data_start_offset: int
    unicode_flag: bool
    format_flags: int
    extended: int


@dataclass
class BND4Entry:
    index: int
    name: str
    entry_id: int
    flags: int
    data_offset: int
    compressed_size: int
    uncompressed_size: int
    stored_md5: bytes = b""
    computed_md5: bytes = b""
    md5_valid: bool = False
    payload_offset: int = 0
    payload_size: int = 0

    @property
    def stored_md5_hex(self) -> str:
        return self.stored_md5.hex()

    @property
    def computed_md5_hex(self) -> str:
        return self.computed_md5.hex()


@dataclass
class BND4Archive:
    header: BND4Header
    entries: List[BND4Entry] = field(default_factory=list)
    used_fallback_layout: bool = False
    raw_size: int = 0

    @property
    def all_md5_valid(self) -> bool:
        checked = [e for e in self.entries if e.compressed_size >= 0x10]
        return bool(checked) and all(e.md5_valid for e in checked)


def _read_cstr(data: bytes, offset: int, unicode_flag: bool) -> str:
    if offset <= 0 or offset >= len(data):
        return ""
    if unicode_flag:
        end = offset
        while end + 1 < len(data):
            if data[end] == 0 and data[end + 1] == 0:
                break
            end += 2
        try:
            return data[offset:end].decode("utf-16-le", errors="replace")
        except Exception:
            return ""
    end = data.find(b"\x00", offset)
    if end == -1:
        end = min(len(data), offset + 128)
    try:
        return data[offset:end].decode("shift_jis", errors="replace")
    except Exception:
        return ""


def _compute_entry_md5(data: bytes, entry: BND4Entry) -> None:
    if entry.compressed_size >= 0x10 and entry.data_offset + entry.compressed_size <= len(data):
        block = data[entry.data_offset : entry.data_offset + entry.compressed_size]
        entry.stored_md5 = block[:16]
        entry.computed_md5 = hashlib.md5(block[16:]).digest()
        entry.md5_valid = entry.stored_md5 == entry.computed_md5
        entry.payload_offset = entry.data_offset + 16
        entry.payload_size = entry.compressed_size - 16
    else:
        entry.stored_md5 = b""
        entry.computed_md5 = b""
        entry.md5_valid = False
        entry.payload_offset = entry.data_offset
        entry.payload_size = max(0, entry.compressed_size)


def _try_parse_entries(
    data: bytes,
    header: BND4Header,
    layout_mode: str,
) -> Optional[List[BND4Entry]]:
    """Parse entry table under a specific layout mode and verify offset sanity."""
    entries: List[BND4Entry] = []
    e = header.endianness
    ehs = header.entry_header_size
    base = header.header_size
    total_len = len(data)

    for idx in range(header.file_count):
        pos = base + idx * ehs
        if pos + ehs > total_len:
            return None

        flags = data[pos]
        if layout_mode == "0x20_sekiro_u32off":
            comp_size, data_off, name_off = struct.unpack_from(f"{e}qII", data, pos + 8)
            uncomp_size = comp_size
            entry_id = idx
            if comp_size <= 0 or name_off >= data_off:
                return None
        elif layout_mode == "0x24_comp_u32off":
            comp_size, uncomp_size, data_off, entry_id, name_off = struct.unpack_from(
                f"{e}qqIiI", data, pos + 8
            )
        elif layout_mode == "0x20_longoff_id":
            comp_size, data_off, entry_id, name_off = struct.unpack_from(
                f"{e}qqIi", data, pos + 8
            )
            uncomp_size = comp_size
        elif layout_mode == "0x20_comp_u32off_noid":
            comp_size, uncomp_size, data_off, name_off = struct.unpack_from(
                f"{e}qqII", data, pos + 8
            )
            entry_id = idx
        elif layout_mode == "0x18_compact":
            comp_size, data_off, entry_id, name_off = struct.unpack_from(
                f"{e}qIII", data, pos + 8
            )
            uncomp_size = comp_size
        else:
            return None

        if comp_size < 0 or data_off < 0 or data_off + comp_size > total_len:
            return None
        if data_off < header.header_size:
            return None

        name = _read_cstr(data, name_off, header.unicode_flag)
        if not name:
            name = f"USER_DATA{idx:02d}"

        entry = BND4Entry(
            index=idx,
            name=name,
            entry_id=entry_id,
            flags=flags,
            data_offset=data_off,
            compressed_size=comp_size,
            uncompressed_size=uncomp_size,
        )
        _compute_entry_md5(data, entry)
        entries.append(entry)

    return entries


def _build_sekiro_fallback_entries(data: bytes) -> List[BND4Entry]:
    entries: List[BND4Entry] = []
    total_len = len(data)
    for idx in range(SEKIRO_SLOT_COUNT):
        off = SEKIRO_FIRST_SLOT_OFFSET + idx * SEKIRO_SLOT_STRIDE
        if off + SEKIRO_SLOT_STRIDE > total_len:
            break
        entry = BND4Entry(
            index=idx,
            name=f"USER_DATA{idx:02d}",
            entry_id=idx,
            flags=0x40,
            data_offset=off,
            compressed_size=SEKIRO_SLOT_STRIDE,
            uncompressed_size=SEKIRO_SLOT_STRIDE,
        )
        _compute_entry_md5(data, entry)
        entries.append(entry)

    if SEKIRO_USER_DATA10_OFFSET < total_len:
        if total_len >= SEKIRO_USER_DATA10_OFFSET + 0x60010 + 0x100020:
            ud10_size = 0x60010
        else:
            ud10_size = total_len - SEKIRO_USER_DATA10_OFFSET
        entry10 = BND4Entry(
            index=10,
            name="USER_DATA010",
            entry_id=10,
            flags=0x50,
            data_offset=SEKIRO_USER_DATA10_OFFSET,
            compressed_size=ud10_size,
            uncompressed_size=ud10_size,
        )
        _compute_entry_md5(data, entry10)
        entries.append(entry10)

        ud11_off = SEKIRO_USER_DATA10_OFFSET + ud10_size
        if ud11_off < total_len:
            ud11_size = total_len - ud11_off
            entry11 = BND4Entry(
                index=11,
                name="USER_DATA011",
                entry_id=11,
                flags=0x50,
                data_offset=ud11_off,
                compressed_size=ud11_size,
                uncompressed_size=ud11_size,
            )
            _compute_entry_md5(data, entry11)
            entries.append(entry11)

    return entries


def parse_bnd4(data: bytes) -> BND4Archive:
    """Parse a BND4 container (such as Sekiro S0000.sl2) and verify MD5 blocks."""
    if len(data) < 0x40:
        raise BND4ParseError(f"文件过小 ({len(data)} 字节)，不是有效的 BND4 存档文件。")

    magic_bytes = data[0:4]
    if magic_bytes != b"BND4":
        raise BND4ParseError(f"魔数不匹配: 期望 BND4，实际为 {magic_bytes!r}。")

    flag1 = bool(data[4])
    flag2 = bool(data[5])
    endian_raw_le = struct.unpack_from("<I", data, 0x08)[0]
    if endian_raw_le == 0x00000100:
        endianness = ">"
        endian_raw = struct.unpack_from(">I", data, 0x08)[0]
    else:
        endianness = "<"
        endian_raw = endian_raw_le

    file_count = struct.unpack_from(f"{endianness}i", data, 0x0C)[0]
    header_size = struct.unpack_from(f"{endianness}q", data, 0x10)[0]
    timestamp = data[0x18:0x20].split(b"\x00", 1)[0].decode("ascii", errors="replace")
    entry_header_size = struct.unpack_from(f"{endianness}q", data, 0x20)[0]
    data_start_offset = struct.unpack_from(f"{endianness}q", data, 0x28)[0]
    unicode_flag = bool(data[0x30])
    format_flags = data[0x31]
    extended = data[0x32]

    if file_count < 0 or file_count > 1024:
        raise BND4ParseError(f"异常的文件条目数量: {file_count}")
    if header_size < 0x40 or header_size > len(data):
        header_size = 0x40

    header = BND4Header(
        magic="BND4",
        flag1=flag1,
        flag2=flag2,
        endianness=endianness,
        endian_raw=endian_raw,
        file_count=file_count,
        header_size=header_size,
        timestamp=timestamp,
        entry_header_size=entry_header_size,
        data_start_offset=data_start_offset,
        unicode_flag=unicode_flag,
        format_flags=format_flags,
        extended=extended,
    )

    candidate_modes: List[str] = []
    if entry_header_size == 0x24:
        candidate_modes = ["0x24_comp_u32off"]
    elif entry_header_size == 0x20:
        candidate_modes = ["0x20_sekiro_u32off", "0x20_comp_u32off_noid", "0x20_longoff_id"]
    elif entry_header_size == 0x18:
        candidate_modes = ["0x18_compact"]
    else:
        candidate_modes = ["0x20_sekiro_u32off", "0x24_comp_u32off", "0x20_longoff_id", "0x20_comp_u32off_noid"]

    parsed_entries: Optional[List[BND4Entry]] = None
    for mode in candidate_modes:
        attempt = _try_parse_entries(data, header, mode)
        if attempt is not None and len(attempt) == file_count:
            parsed_entries = attempt
            break

    used_fallback = False
    if parsed_entries is None:
        if len(data) >= SEKIRO_USER_DATA10_OFFSET:
            parsed_entries = _build_sekiro_fallback_entries(data)
            used_fallback = True
        else:
            raise BND4ParseError(
                f"无法解析 BND4 条目表 (entry_header_size=0x{entry_header_size:X}, file_count={file_count})。"
            )

    return BND4Archive(
        header=header,
        entries=parsed_entries,
        used_fallback_layout=used_fallback,
        raw_size=len(data),
    )


def recalculate_all_md5(data: bytes) -> Tuple[bytes, int]:
    """Recalculate and write MD5 checksums for every USER_DATA block in a .sl2 buffer."""
    archive = parse_bnd4(data)
    buf = bytearray(data)
    updated = 0
    for entry in archive.entries:
        if entry.compressed_size < 0x10:
            continue
        if entry.data_offset + entry.compressed_size > len(buf):
            continue
        payload = buf[entry.data_offset + 16 : entry.data_offset + entry.compressed_size]
        digest = hashlib.md5(payload).digest()
        buf[entry.data_offset : entry.data_offset + 16] = digest
        updated += 1
    return bytes(buf), updated
