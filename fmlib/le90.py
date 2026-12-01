"""Reader/patcher for LE90 databases, the format used by MLB The Show 26's stats files
(FRONTEND/STATS/*.BIN) and by the databases inside a franchise save.

Layout of one database:
    b"LE90", u32, b"[DESC]", struct definitions..., b"[DATA]", table blocks...
Struct definition: char[16] name, u32 length, u32 field count, then 32-byte field records:
    char[22] name, u16 index, u16 element size, u16 count, u16 total size, u16 0
Table block: char[16] struct name, u32 row count, rows. A row is its fields packed in
definition order, followed by the row's child table blocks (same layout, nested).

Every table has a fixed size, so edits are always patched in place.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

TEXT_HINTS = ("NAME", "CITY", "TEXT", "MESSAGE", "HEADLINE", "TITLE", "STR")


@dataclass
class Field:
    name: str
    index: int
    elem: int
    count: int
    size: int
    offset: int = 0

    @property
    def is_text(self) -> bool:
        return self.elem == 1 and self.count > 1 and any(h in self.name for h in TEXT_HINTS)

    def decode(self, b: bytes):
        if self.is_text:
            return b.split(b"\0")[0].decode("latin-1")
        if self.count == 1:
            return int.from_bytes(b, "little")
        return [int.from_bytes(b[i * self.elem:(i + 1) * self.elem], "little") for i in range(self.count)]


@dataclass
class Struct:
    name: str
    fields: list[Field]
    row_size: int = 0
    by_name: dict[str, Field] = field(default_factory=dict)

    def __post_init__(self):
        off = 0
        for f in self.fields:
            f.offset = off
            off += f.size
            self.by_name[f.name] = f
        self.row_size = off


@dataclass
class Table:
    name: str
    offset: int            # header offset in the raw buffer
    rows: list[dict]
    row_offsets: list[int]
    children: list[dict]   # per row: child struct name -> Table
    end: int


class LE90File:
    """One buffer holding one or more LE90 databases (a stats .BIN, or a whole unpacked save)."""

    def __init__(self, raw: bytes | bytearray):
        self.raw = bytearray(raw)
        self.structs: dict[str, Struct] = {}
        self.parts: list[tuple[int, int]] = []        # (data start, end) per database
        self._kids: dict[str, list[str]] = {}
        starts = [m.start() - 8 for m in re.finditer(rb"\[DESC\]", self.raw)
                  if self.raw[m.start() - 8:m.start() - 4] == b"LE90"]
        if not starts:
            raise ValueError("no LE90 database found")
        for i, base in enumerate(starts):
            data = self._read_desc(base)
            self.parts.append((data, starts[i + 1] if i + 1 < len(starts) else len(self.raw)))
        self._headers = {n.encode("latin-1").ljust(16, b"\0") for n in self.structs}

    # schema
    def _read_desc(self, base: int) -> int:
        d, p = self.raw, base + 14
        while d[p:p + 6] != b"[DATA]":
            name = d[p:p + 16].split(b"\0")[0].decode("latin-1")
            _len, n = struct.unpack_from("<II", d, p + 16)
            p += 24
            fields = []
            for _ in range(n):
                fn = d[p:p + 22].split(b"\0")[0].decode("latin-1")
                idx, elem, cnt, size, _ = struct.unpack_from("<5H", d, p + 22)
                fields.append(Field(fn, idx, elem, cnt, size))
                p += 32
            self.structs.setdefault(name, Struct(name, fields))
            if p >= len(d):
                raise ValueError("[DATA] marker missing")
        return p + 6

    def schema(self) -> str:
        out = []
        for s in self.structs.values():
            out.append(f"{s.name}  ({len(s.fields)} fields, {s.row_size} bytes/row)")
            out += [f"    +{f.offset:<5} {f.name:<24} {f.elem}B" + (f" x {f.count}" if f.count > 1 else "")
                    for f in s.fields]
        return "\n".join(out)

    # locating
    def _name_at(self, p: int) -> str:
        return self.raw[p:p + 16].split(b"\0")[0].decode("latin-1", "replace")

    def _is_header(self, p: int) -> bool:
        return bytes(self.raw[p:p + 16]) in self._headers

    def blocks(self, name: str) -> list[tuple[int, int]]:
        """(offset, row count) of every block of this table inside a data area."""
        key = re.escape(name.encode("latin-1").ljust(16, b"\0"))
        out = []
        for m in re.finditer(key, self.raw):
            if any(a <= m.start() < b for a, b in self.parts):
                out.append((m.start(), struct.unpack_from("<I", self.raw, m.start() + 16)[0]))
        return out

    def table(self, name: str) -> Table:
        """The block of this table with the most rows (the league-wide copy)."""
        found = self.blocks(name)
        if not found:
            raise KeyError(name)
        return self.read(max(found, key=lambda b: b[1])[0])

    # reading
    def read(self, off: int) -> Table:
        name = self._name_at(off)
        st = self.structs[name]
        n = struct.unpack_from("<I", self.raw, off + 16)[0]
        p = off + 20
        rows, offs, kids = [], [], []
        for r in range(n):
            offs.append(p)
            rows.append({f.name: f.decode(bytes(self.raw[p + f.offset:p + f.offset + f.size])) for f in st.fields})
            p += st.row_size
            ch = {}
            known = self._kids.get(name)
            if known is None:
                if r < n - 1:   # learn children from a row that isn't the last
                    seen = []
                    while self._is_header(p) and self._name_at(p) not in seen:
                        t = self.read(p)
                        ch[t.name], p = t, t.end
                        seen.append(t.name)
                    self._kids[name] = seen
            else:
                for cn in known:
                    if self._name_at(p) != cn:
                        break
                    t = self.read(p)
                    ch[cn], p = t, t.end
            kids.append(ch)
        return Table(name, off, rows, offs, kids, p)

    # patching
    def patch(self, t: Table, row: int, field_name: str, value) -> None:
        f = self.structs[t.name].by_name[field_name]
        o = t.row_offsets[row] + f.offset
        if isinstance(value, str):
            b = value.encode("latin-1")[:f.size - 1]
            value = b + b"\0" * (f.size - len(b))
        elif isinstance(value, int):
            value = value.to_bytes(f.size, "little")
        if len(value) != f.size:
            raise ValueError(f"{field_name}: need {f.size} bytes")
        self.raw[o:o + f.size] = value
        t.rows[row][field_name] = f.decode(bytes(value))
