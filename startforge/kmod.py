"""Minimal reader/writer for Kenshi data files (.mod v17, .base v16).

Format reverse-engineered from the game's own data and verified by
byte-identical round-trips of gamedata.base, Newwworld.mod, rebirth.mod
and Dialogue.mod (Kenshi 1.0.68).
"""
import struct


class R:
    def __init__(self, b):
        self.b, self.p = b, 0

    def i(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]; self.p += 4; return v

    def f(self):
        v = struct.unpack_from("<f", self.b, self.p)[0]; self.p += 4; return v

    def raw(self, n):
        v = self.b[self.p:self.p + n]; self.p += n; return v

    def s(self):
        n = self.i(); return self.raw(n).decode("utf-8", "surrogateescape")


class W:
    def __init__(self):
        self.out = bytearray()

    def i(self, v): self.out += struct.pack("<i", v)
    def f(self, v): self.out += struct.pack("<f", v)
    def raw(self, b): self.out += b

    def s(self, v):
        b = v.encode("utf-8", "surrogateescape"); self.i(len(b)); self.out += b


# Raw float bits are kept (not decoded) so round-trips are exact.
def _rf(r, n): return r.raw(4 * n)


def read_record(r, ver):
    rec = {"unk": r.i(), "type": r.i(), "id": r.i(), "name": r.s(), "sid": r.s(), "flags": r.i()}
    rec["bool"] = [(r.s(), r.raw(1)) for _ in range(r.i())]
    rec["float"] = [(r.s(), _rf(r, 1)) for _ in range(r.i())]
    rec["int"] = [(r.s(), r.i()) for _ in range(r.i())]
    rec["vec3"] = [(r.s(), _rf(r, 3)) for _ in range(r.i())]
    rec["vec4"] = [(r.s(), _rf(r, 4)) for _ in range(r.i())]
    rec["str"] = [(r.s(), r.s()) for _ in range(r.i())]
    rec["file"] = [(r.s(), r.s()) for _ in range(r.i())]
    cats = []
    for _ in range(r.i()):
        name = r.s()
        cats.append((name, [(r.s(), r.i(), r.i(), r.i()) for _ in range(r.i())]))
    rec["refs"] = cats
    inst = []
    for _ in range(r.i()):
        iid, tgt, pos = r.s(), r.s(), _rf(r, 7)
        inst.append((iid, tgt, pos, [r.s() for _ in range(r.i())]))
    rec["inst"] = inst
    return rec


def write_record(w, rec):
    for k in ("unk", "type", "id"): w.i(rec[k])
    w.s(rec["name"]); w.s(rec["sid"]); w.i(rec["flags"])
    for sec, put in (("bool", w.raw), ("float", w.raw), ("int", w.i),
                     ("vec3", w.raw), ("vec4", w.raw), ("str", w.s), ("file", w.s)):
        w.i(len(rec[sec]))
        for k, v in rec[sec]:
            w.s(k); put(v)
    w.i(len(rec["refs"]))
    for name, refs in rec["refs"]:
        w.s(name); w.i(len(refs))
        for sid, a, b, c in refs:
            w.s(sid); w.i(a); w.i(b); w.i(c)
    w.i(len(rec["inst"]))
    for iid, tgt, pos, states in rec["inst"]:
        w.s(iid); w.s(tgt); w.raw(pos); w.i(len(states))
        for st in states: w.s(st)


def read_file(b):
    r = R(b)
    m = {"ver": r.i()}
    if m["ver"] == 17:
        hlen = r.i()
        m["header"] = r.raw(hlen)  # version, author, description, deps, refs, flags
    else:  # v16: version int + author, description, dependencies, references
        start = r.p; r.i()
        for _ in range(4): r.s()
        m["header"] = b[start:r.p]
    m["info"] = r.i()
    m["records"] = [read_record(r, m["ver"]) for _ in range(r.i())]
    m["tail"] = r.raw(len(b) - r.p)
    return m


def write_file(m):
    w = W(); w.i(m["ver"])
    if m["ver"] == 17:
        w.i(len(m["header"])); w.raw(m["header"])
    else:
        w.raw(m["header"])
    w.i(m["info"]); w.i(len(m["records"]))
    for rec in m["records"]: write_record(w, rec)
    w.raw(m["tail"])
    return bytes(w.out)


def make_header(version=1, author="", desc="", deps="", refs=""):
    w = W(); w.i(version); w.s(author); w.s(desc); w.s(deps); w.s(refs)
    return bytes(w.out)
