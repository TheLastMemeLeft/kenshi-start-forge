"""Read-only view of the installed game's data: merged records and name lookup."""
import copy, os
from . import kmod

BASE_FILES = ("gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod")  # game load order

# Record type ids (from the game's own data; see README).
T = {"character": 1, "weapon": 2, "armour": 3, "item": 4, "race": 7, "faction": 10,
     "town": 13, "research": 21, "container": 46, "weapon maker": 51, "squad": 52,
     "start": 64, "animal": 76, "crossbow": 107}
GEAR_TYPES = ("weapon", "armour", "item", "crossbow", "container")

DEFAULT_PATHS = [
    r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi",
    r"C:\Program Files\Steam\steamapps\common\Kenshi",
    r"D:\SteamLibrary\steamapps\common\Kenshi",
    r"C:\GOG Games\Kenshi",
]


def find_kenshi():
    for p in DEFAULT_PATHS:
        if os.path.isfile(os.path.join(p, "data", "gamedata.base")):
            return p
    return None


class GameDB:
    def __init__(self, kenshi_dir):
        self.dir = kenshi_dir
        data = os.path.join(kenshi_dir, "data")
        self.raw = {}
        for f in BASE_FILES:
            for r in kmod.read_file(open(os.path.join(data, f), "rb").read())["records"]:
                self.raw.setdefault(r["sid"], []).append(r)
        self.type = {sid: l[0]["type"] for sid, l in self.raw.items()}
        self.type_all = dict(self.type)  # includes retired records (for validation)
        # Records the game has retired (bool REMOVED = true in the latest version).
        for sid, l in self.raw.items():
            flag = None
            for r in l:
                flag = dict(r["bool"]).get("REMOVED", flag)
            if flag == b"":
                del self.type[sid]
        self._merged = {}

    def get(self, sid):
        """Record with all base-game changes applied (fields by key, refs by target)."""
        if sid not in self._merged:
            l = self.raw[sid]
            out = copy.deepcopy(l[0])
            for ch in l[1:]:
                for sec in ("bool", "float", "int", "vec3", "vec4", "str", "file"):
                    d = dict(out[sec]); d.update(dict(ch[sec])); out[sec] = sorted(d.items())
                cats = {n: {x[0]: x for x in refs} for n, refs in out["refs"]}
                for n, refs in ch["refs"]:
                    cats.setdefault(n, {}).update({x[0]: x for x in refs})
                out["refs"] = [(n, list(v.values())) for n, v in sorted(cats.items())]
                out["name"] = ch["name"] or out["name"]
            self._merged[sid] = out
        return copy.deepcopy(self._merged[sid])

    def name(self, sid):
        return self.raw[sid][-1]["name"]

    def all(self, kind):
        t = T[kind]
        return [sid for sid, tt in self.type.items() if tt == t]  # excludes REMOVED

    def choices(self, kind, hide_overrides=True):
        """Display labels for a picker. Duplicate names get their string ID appended."""
        kinds = GEAR_TYPES if kind == "gear" else (kind,)
        sids = [s for k in kinds for s in self.all(k)]
        names = {}
        for s in sids:
            n = self.name(s)
            if hide_overrides and ("(override" in n or n.startswith("_") or not n.strip()):
                continue
            names.setdefault(n, []).append(s)
        out = []
        for n, ss in names.items():
            out += [n] if len(ss) == 1 else [f"{n} [{s}]" for s in ss]
        return sorted(out, key=str.lower)

    def resolve(self, kind, key):
        """Name, 'Name [sid]' label, or sid -> sid. Raises ValueError with suggestions."""
        kinds = GEAR_TYPES if kind == "gear" else (kind,)
        types = {T[k] for k in kinds}
        if key.endswith("]") and " [" in key:
            inner = key.rsplit(" [", 1)[1][:-1]
            if inner in self.type and self.type[inner] in types:  # "Name [sid]" picker label
                key = inner
        if key in self.type and self.type[key] in types:
            return key
        hits = [s for s, t in self.type.items() if t in types and self.name(s).lower() == key.lower()]
        if len(hits) > 1:
            plain = [s for s in hits if "(override" not in self.name(s)]
            # Prefer the record a vanilla game start already uses (e.g. towns).
            used = {x[0] for s in self.all("start") for _, refs in self.get(s)["refs"] for x in refs}
            pref = [s for s in hits if s in used] or plain
            if len(pref) == 1:
                return pref[0]
            # Otherwise take the one the game itself references most (the live one).
            cnt = self.ref_counts()
            ranked = sorted(pref or hits, key=lambda s: -cnt.get(s, 0))
            if cnt.get(ranked[0], 0) > cnt.get(ranked[1], 0):
                return ranked[0]
            raise ValueError(f"Several {kind}s named {key!r}; pick one of {hits}")
        if hits:
            return hits[0]
        close = sorted({self.name(s) for s, t in self.type.items()
                        if t in types and key.lower() in self.name(s).lower()})[:10]
        raise ValueError(f"No {kind} named {key!r}." + (f" Close: {close}" if close else ""))

    def ref_counts(self):
        if not hasattr(self, "_refcnt"):
            c = {}
            for l in self.raw.values():
                for r in l:
                    for _, refs in r["refs"]:
                        for x in refs:
                            c[x[0]] = c.get(x[0], 0) + 1
            self._refcnt = c
        return self._refcnt

    def gear_kind(self, sid):
        t = self.type[sid]
        return next(k for k in GEAR_TYPES if T[k] == t)
