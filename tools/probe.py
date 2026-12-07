"""Read-only probe of an MLB The Show 26 install (Switch 1.0.20 dump): a report for tool makers.

Reads MLB The Show 26 (PC recomp) game files and writes a report of:
  - every table and field in the FRONTEND/STATS databases (LE90 format)
  - every team row in D_TEAM_PROF (all fields)
  - the ballpark folders under NSW/STADIUMS
  - which data files mention ballpark folder names (to find the team -> park link)

Read-only: it never writes to the game folder.

Usage:  python probe.py "<your game folder>"
Output: probe_report\\ next to this script.
"""
import csv
import os
import struct
import sys


def find_romfs(root):
    for cand in (root, os.path.join(root, 'romfs'), os.path.join(root, 'game', 'romfs'),
                 os.path.join(root, 'MLBTS', 'game', 'romfs')):
        if os.path.isdir(os.path.join(cand, 'FRONTEND', 'STATS')):
            return cand
    sys.exit(f'Could not find game/romfs/FRONTEND/STATS under {root}')


class LE90:
    """Minimal reader for the game's LE90 stats databases."""

    def __init__(self, data):
        d = self.d = data
        if d[:4] != b'LE90' or d[8:14] != b'[DESC]':
            raise ValueError('not an LE90 database')
        o = 14
        self.desc = {}
        while d[o:o + 6] != b'[DATA]':
            name = self._name(o)
            _size, nf = struct.unpack_from('<II', d, o + 16)
            o += 24
            fields = []
            for _ in range(nf):
                fn = d[o:o + 22].split(b'\0')[0].decode('latin1')
                fid, ftype, count, size, _ = struct.unpack_from('<5H', d, o + 22)
                fields.append((fn, fid, ftype, count, size))
                o += 32
            self.desc[name] = fields
            if o >= len(d):
                raise ValueError('[DATA] missing')
        o += 6
        self.tables, self.counts, self._kids = {}, {}, {}
        while o < len(d) and self._name(o) in self.desc:
            name = self._name(o)
            recs, o = self._table(o, top=True)
            self.tables.setdefault(name, recs)

    def _name(self, o):
        return self.d[o:o + 16].split(b'\0')[0].decode('latin1', 'replace')

    def _table(self, o, top):
        name = self._name(o)
        n, = struct.unpack_from('<I', self.d, o + 16)
        o += 20
        self.counts[name] = self.counts.get(name, 0) + n
        recs = []
        for _ in range(n):
            rec = {}
            for fn, _fid, _t, _c, size in self.desc[name]:
                rec[fn] = self.d[o:o + size]
                o += size
            if top:
                allowed = self._kids.get(name)
                seen = set()
                while o < len(self.d) and self._name(o) in self.desc:
                    kn = self._name(o)
                    if (allowed is not None and kn not in allowed) or kn == name or kn in seen:
                        break
                    seen.add(kn)
                    _, o = self._table(o, top=False)
                self._kids.setdefault(name, seen)
            recs.append(rec)
        return recs, o


def show(raw):
    """Best guess at a readable value: text if it looks like text, else an int."""
    t = raw.split(b'\0')[0]
    if len(raw) > 4 and t and all(32 <= c < 127 for c in t):
        return t.decode('latin1')
    if len(raw) in (1, 2, 4, 8):
        return int.from_bytes(raw, 'little')
    return raw.hex()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    romfs = find_romfs(sys.argv[1])
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'probe_report')
    os.makedirs(out, exist_ok=True)
    stats = os.path.join(romfs, 'FRONTEND', 'STATS')

    # 1. Every LE90 database in STATS: tables and fields.
    with open(os.path.join(out, 'tables.txt'), 'w', encoding='utf-8') as rep:
        for fn in sorted(os.listdir(stats)):
            p = os.path.join(stats, fn)
            if not os.path.isfile(p):
                continue
            with open(p, 'rb') as f:
                data = f.read()
            if data[:4] != b'LE90':
                rep.write(f'## {fn}  ({len(data)} bytes, not LE90, starts {data[:8]!r})\n\n')
                continue
            try:
                db = LE90(data)
            except Exception as e:  # keep going, report it
                rep.write(f'## {fn}  LE90 but failed to read: {e}\n\n')
                continue
            rep.write(f'## {fn}\n')
            for t, fields in db.desc.items():
                rep.write(f'  {t}  ({db.counts.get(t, 0)} rows)\n')
                for name, fid, ftype, count, size in fields:
                    rep.write(f'      {name:<24} id={fid:<5} type={ftype:<3} count={count:<4} size={size}\n')
            rep.write('\n')

            # 2. Full dump of the team table.
            if 'D_TEAM_PROF' in db.tables:
                rows = db.tables['D_TEAM_PROF']
                cols = [f[0] for f in db.desc['D_TEAM_PROF']]
                with open(os.path.join(out, f'teams_{fn}.csv'), 'w', newline='', encoding='utf-8') as c:
                    w = csv.writer(c)
                    w.writerow(['INDEX'] + cols)
                    for i, r in enumerate(rows):
                        w.writerow([i] + [show(r[k]) for k in cols])

    # 3. Ballpark folders.
    parks_dir = os.path.join(romfs, 'NSW', 'STADIUMS')
    parks = sorted(d for d in os.listdir(parks_dir) if os.path.isdir(os.path.join(parks_dir, d))) \
        if os.path.isdir(parks_dir) else []
    with open(os.path.join(out, 'parks.txt'), 'w', encoding='utf-8') as rep:
        rep.write('\n'.join(parks) + '\n')

    # 4. Small data files that mention park folder names (likely the team -> park link).
    keys = [p.encode() for p in parks if len(p) >= 4 and p not in ('PROPS', 'COMMON', 'SHARED')]
    hits = []
    for base in ('FRONTEND', 'CROSS', 'BOOT'):
        top = os.path.join(romfs, base)
        for dp, _dn, files in os.walk(top):
            for fn in files:
                p = os.path.join(dp, fn)
                try:
                    if os.path.getsize(p) > 8 * 1024 * 1024:
                        continue
                    with open(p, 'rb') as f:
                        data = f.read().upper()
                except OSError:
                    continue
                found = sorted({k.decode() for k in keys if k in data})
                if found:
                    hits.append((os.path.relpath(p, romfs), len(found), ', '.join(found[:12])))
    hits.sort(key=lambda h: -h[1])
    with open(os.path.join(out, 'park_mentions.txt'), 'w', encoding='utf-8') as rep:
        for path, n, which in hits:
            rep.write(f'{n:4}  {path}  [{which}]\n')

    print(f'Done. Send me the files in {out}')


if __name__ == '__main__':
    main()
