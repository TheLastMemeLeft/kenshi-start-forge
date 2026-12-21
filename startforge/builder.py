"""Turn start specs (dicts) into a Kenshi .mod file.

Spec keys (all optional except name):
  name         text shown in the New Game list
  base         vanilla start to copy (default "Wanderer")
  description  replaces the base description (a summary line is always appended)
  difficulty, style   labels on the New Game screen
  money        starting cats
  towns        list of towns (several = random pick); [] = keep base; ["random"] = anywhere
  position     {"x": .., "z": ..} start at map coordinates instead of a town
  relations    {faction: -100..100}
  relations_all  one value for every faction; "relations" and "ally" win over it
  ally         faction to side with: +100 with it, and its own friends and enemies become yours
  research     [tech names] already researched, or ["all"]
  leader       character template for the leader (default: the base start's own)
  extras       {"count": N} or {"min": a, "max": b}; optional "as": character template
  recruits     [named characters] e.g. ["Beep", "Ruka"]
  animals      [{"animal": "Pack Beast", "count": 1, "baby": false}]
  gear         [{"item": "Katana", "qty": 1}]  given to the leader
  weapon_maker weapon quality source for the leader's weapons, e.g. "Edgewalkers"
  race         force the whole squad to this race (presets only; not in the GUI)
  stats        {"combat": 40, "ranged": 0, "stealth": 0, "strength": 0, "unarmed": 0, "randomise": 3}
  bounty       {"amount": 5000, "fuzz": 0, "chance": 100, "factions": ["United Cities"]}
  injuries     {"Left Arm": -150}  health change per body part (Head, Chest, Stomach, arms, legs)
  slave        true: start as a slave
  malnourished true: the squad starts starved
stats, bounty, injuries and slave apply to the leader and to extras that copy the leader.
"""
import copy
from . import kmod

NEW = 0x10
DEFAULT_BASE = "Wanderer"
DEFAULT_SQUAD = "45550-gamedata.base"   # "startoff- Wanderer squad", used as a field template
PLAYER_FACTION = "204-gamedata.base"    # "Nameless", the player's own faction
LIMB = 16                               # record type of body parts
TWEAKS = ("stats", "bounty", "injuries", "slave")
STAT_FIELDS = {"combat": "combat stats", "ranged": "ranged stats", "stealth": "stealth stats",
               "strength": "strength", "unarmed": "unarmed stats", "randomise": "stats randomise"}


class Builder:
    def __init__(self, db, mod_name="StartForge"):
        self.db, self.mod, self.n, self.records = db, mod_name, 1, []
        self.own = {}  # sid -> record, for records made here

    def _get(self, sid):
        return copy.deepcopy(self.own[sid]) if sid in self.own else self.db.get(sid)

    def _name(self, sid):
        return self.own[sid]["name"] if sid in self.own else self.db.name(sid)

    def _new(self, rec, name):
        rec.update(sid=f"{self.n}-{self.mod}.mod", name=name, flags=NEW, id=0, inst=[])
        self.n += 1
        w = kmod.W(); rec["unk"] = 0; kmod.write_record(w, rec)
        rec["unk"] = len(w.out)  # current FCS stores each record's byte length here
        self.records.append(rec)
        self.own[rec["sid"]] = rec
        return rec["sid"]

    @staticmethod
    def _set(rec, sec, key, val):
        d = dict(rec[sec]); d[key] = val; rec[sec] = sorted(d.items())

    @staticmethod
    def _refs(rec):
        return {n: list(v) for n, v in rec["refs"]}

    def add_start(self, spec):
        db = self.db
        start = db.get(db.resolve("start", spec.get("base") or DEFAULT_BASE))
        base_name = start["name"]
        refs = self._refs(start)
        summary = []

        # --- squad: clone the base start's squad template, or build one from direct refs
        sq_refs = refs.get("squad", [])
        tmpl = [x for x in sq_refs if db.type.get(x[0]) == 52]
        if tmpl:
            squad = db.get(tmpl[0][0])
            other_squads = [x for x in sq_refs if x is not tmpl[0]]
        else:
            # Older starts list characters directly; wrap them in a real squad template.
            squad = db.get(DEFAULT_SQUAD)
            s_refs = self._refs(squad)
            s_refs.pop("leader", None)
            s_refs["squad"] = [(x[0], max(x[1], 1), 0, 0) for x in sq_refs if db.type.get(x[0]) == 1]
            squad["refs"] = sorted(s_refs.items())
            other_squads = [x for x in sq_refs if db.type.get(x[0]) not in (1,)]
        s_refs = self._refs(squad)

        # leader (optionally replaced, optionally geared)
        lead = s_refs.get("leader", [])
        members = s_refs.get("squad", [])
        if spec.get("leader"):
            sid = db.resolve("character", spec["leader"])
            lead = [(sid, 1, 0, 0)]
            summary.append(f"leader {db.name(sid)}")
        main_sid = (lead or members or [(None,)])[0][0]
        if main_sid and any(spec.get(k) for k in TWEAKS):
            tweaked = self._tweak_character(main_sid, spec, summary)
            if lead:
                lead = [(tweaked,) + lead[0][1:]] + lead[1:]
            else:
                members = [(tweaked,) + tuple(x[1:]) if x[0] == main_sid else x for x in members]
            main_sid = tweaked
        gear = spec.get("gear") or []
        if (gear or spec.get("weapon_maker")) and main_sid:
            geared = self._gear_character(main_sid, gear, spec.get("weapon_maker"))
            if lead:
                lead = [(geared,) + lead[0][1:]] + lead[1:]
            else:
                members = [(geared, 1, 0, 0)] + [
                    (x[0], x[1] - 1, x[2], x[3]) if x[0] == main_sid else x for x in members]
                members = [x for x in members if x[1] > 0]
            summary.append("gear: " + ", ".join(f"{g.get('qty', 1)} x {g['item']}" for g in gear))
        if lead:
            s_refs["leader"] = lead

        mem = {x[0]: list(x) for x in members}
        ex = spec.get("extras") or {}
        lo = int(ex.get("min", ex.get("count", 0)) or 0)
        hi = int(ex.get("max", lo) or lo)
        if hi > 0:
            sid = db.resolve("character", ex["as"]) if ex.get("as") else main_sid
            if not sid:
                raise ValueError(f"{spec['name']}: no character to copy for extras; set extras.as")
            if lo == hi:
                old = mem.get(sid, [sid, 0, 0, 0])
                mem[sid] = [sid, old[1] + lo, 0, old[3]]       # val1 = 0 means a fixed count
                summary.append(f"{lo} extra {self._name(sid)}")
            else:
                key = sid
                if key in mem:  # keep the existing fixed members, add a random group via squad2
                    s_refs.setdefault("squad2", []).append((sid, lo, hi, 0))
                else:
                    mem[sid] = [sid, lo, hi, 0]
                summary.append(f"{lo}-{hi} extra {self._name(sid)}")
        for r in spec.get("recruits") or []:
            sid = db.resolve("character", r)
            mem[sid] = [sid, 1, 0, 0]
            summary.append(db.name(sid))
        s_refs["squad"] = [tuple(v) for v in mem.values()]

        for a in spec.get("animals") or []:
            sid = db.resolve("animal", a["animal"])
            c = int(a.get("count", 1))
            s_refs.setdefault("animals", []).append((sid, c, c, 0 if a.get("baby") else 100))
            summary.append(f"{c} x {db.name(sid)}")
        if spec.get("race"):
            s_refs["race override"] = [(db.resolve("race", spec["race"]), 100, 0, 0)]
            summary.append(f"all {spec['race']}")
        squad["refs"] = sorted((k, v) for k, v in s_refs.items() if v)
        self._set(squad, "bool", "dont multiply", b"\x01")
        if spec.get("malnourished"):
            self._set(squad, "bool", "malnourished", b"\x01")
            summary.append("starving")
        squad_sid = self._new(squad, f"startforge squad- {spec['name']}".lower())

        # --- start record
        refs["squad"] = [(squad_sid, 0, 0, 0)] + other_squads
        if spec.get("towns"):
            towns = [t for t in spec["towns"] if t.lower() != "random"]
            refs["town"] = [(db.resolve("town", t), 0, 0, 0) for t in towns]
            summary.append("starts in " + (", ".join(towns) if towns else "a random place"))
        if spec.get("position"):
            refs.pop("town", None)
            self._set(start, "bool", "force start pos", b"\x01")
            self._set(start, "int", "start pos X", int(spec["position"]["x"]))
            self._set(start, "int", "start pos Z", int(spec["position"]["z"]))
            summary.append(f"starts at map {spec['position']['x']}, {spec['position']['z']}")
        clamp = lambda v: max(-100, min(100, int(v)))
        rel = {x[0]: x for x in refs.get("faction relations", [])}
        if spec.get("relations_all") not in (None, ""):
            v = clamp(spec["relations_all"])
            for sid in db.all("faction"):
                if sid != PLAYER_FACTION and dict(db.get(sid)["bool"]).get("not real") != b"\x01":
                    rel[sid] = (sid, v, 0, 0)
            summary.append(f"all factions {v:+d}")
        if spec.get("ally"):
            ally = db.resolve("faction", spec["ally"])
            for x in dict(db.get(ally)["refs"]).get("relations", []):
                if x[0] != PLAYER_FACTION and x[0] in db.type:
                    rel[x[0]] = (x[0], clamp(x[1]), 0, 0)
            rel[ally] = (ally, 100, 0, 0)
            summary.append(f"allied with {db.name(ally)}")
        for f, v in (spec.get("relations") or {}).items():
            sid = db.resolve("faction", f)
            rel[sid] = (sid, clamp(v), 0, 0)
            summary.append(f"{db.name(sid)} {int(v):+d}")
        if rel:
            refs["faction relations"] = list(rel.values())
        if spec.get("research"):
            have = {x[0]: x for x in refs.get("research", [])}
            if [t.lower() for t in spec["research"]] == ["all"]:
                for sid in db.all("research"):
                    have[sid] = (sid, 0, 0, 0)
                summary.append("all techs researched")
            else:
                for t in spec["research"]:
                    sid = db.resolve("research", t)
                    have[sid] = (sid, 0, 0, 0)
                summary.append(f"{len(spec['research'])} techs researched")
            refs["research"] = list(have.values())
        start["refs"] = sorted((k, v) for k, v in refs.items() if v)
        if "money" in spec:
            self._set(start, "int", "money", int(spec["money"]))
        for k in ("difficulty", "style"):
            if spec.get(k):
                self._set(start, "str", k, spec[k])
        desc = spec.get("description") or dict(start["str"]).get("description", "")
        tail = f"Based on {base_name}." + (" " + "; ".join(summary) + "." if summary else "")
        self._set(start, "str", "description", (desc + "\n\n" + tail).strip())
        return self._new(start, spec["name"])

    def _tweak_character(self, sid, spec, summary):
        """Copy of a character with custom stats, bounty, injuries or slave status."""
        db = self.db
        ch = db.get(sid)
        refs = self._refs(ch)
        st = spec.get("stats") or {}
        for key, field in STAT_FIELDS.items():
            if st.get(key) not in (None, ""):
                self._set(ch, "int", field, int(st[key]))
        if st:
            refs.pop("stats", None)  # a stats record would override the numbers above
            summary.append("stats: " + ", ".join(f"{k} {st[k]}" for k in STAT_FIELDS if st.get(k) not in (None, "")))
        b = spec.get("bounty") or {}
        if b:
            amount = int(b.get("amount", 0))
            self._set(ch, "int", "bounty amount", amount)
            self._set(ch, "int", "bounty amount fuzz", int(b.get("fuzz", 0)))
            self._set(ch, "int", "bounty chance", int(b.get("chance", 100)))
            names = b.get("factions") or []
            if not names:
                raise ValueError(f"{spec['name']}: a bounty needs at least one faction")
            sids = [db.resolve("faction", f) for f in names]
            refs["bounty factions"] = [(x, 0, 0, 0) for x in sids]
            summary.append(f"bounty c.{amount} ({', '.join(db.name(x) for x in sids)})")
        inj = spec.get("injuries") or {}
        if inj:
            parts = {db.name(x).lower(): x for x, t in db.type.items() if t == LIMB}
            out = []
            for part, v in inj.items():
                if part.lower() not in parts:
                    raise ValueError(f"No body part named {part!r}. Use one of: "
                                     + ", ".join(sorted(db.name(x) for x in parts.values())))
                out.append((parts[part.lower()], int(v), 0, 0))
            refs["starting health"] = out
            summary.append("injured: " + ", ".join(f"{k} {int(v):+d}" for k, v in inj.items()))
        if spec.get("slave"):
            self._set(ch, "int", "slave", 1)
            summary.append("starts as a slave")
        ch["refs"] = sorted(refs.items())
        return self._new(ch, ch["name"])

    def _gear_character(self, sid, gear, maker):
        db = self.db
        ch = self._get(sid)
        refs = self._refs(ch)
        for g in gear:
            it = db.resolve("gear", g["item"])
            q = int(g.get("qty", 1))
            kind = db.gear_kind(it)
            if kind == "weapon":
                for i in range(q):
                    refs.setdefault("weapons", []).append((it, 1, 0 if i == 0 else 1, 100))
            elif kind == "armour":
                refs.setdefault("clothing", []).append((it, q, 100, 0))
            elif kind == "crossbow":
                refs.setdefault("crossbows", []).append((it, q, 100, 0))
            elif kind == "container":
                refs["backpack"] = [(it, 1, 100, 0)]
            else:
                refs.setdefault("inventory", []).append((it, q, 0, 0))
        if maker:
            refs["weapon level"] = [(db.resolve("weapon maker", maker), 100, 0, 0)]
        ch["refs"] = sorted(refs.items())
        return self._new(ch, ch["name"])

    def mod_bytes(self, description="Custom game starts made with Start Forge."):
        m = {"ver": 17,
             "header": kmod.make_header(1, "", description, "gamedata.base,Newwworld.mod,Dialogue.mod,rebirth.mod", ""),
             "info": self.n, "records": self.records, "tail": b""}
        b = kmod.write_file(m)
        assert kmod.write_file(kmod.read_file(b)) == b
        return b


def validate(db, mod_bytes):
    """Static checks: every reference resolves to a base or in-mod record of a sensible type."""
    m = kmod.read_file(mod_bytes)
    own = {r["sid"]: r["type"] for r in m["records"]}
    problems = []
    expect = {"squad": (52, 1), "town": (13,), "faction relations": (10,), "research": (21,),
              "leader": (1,), "animals": (76,), "race override": (7,), "weapons": (2,),
              "clothing": (3,), "inventory": (4,), "crossbows": (107,), "backpack": (46,),
              "weapon level": (51,), "squad2": (1,), "bounty factions": (10,),
              "starting health": (LIMB,)}
    for r in m["records"]:
        w = kmod.W(); kmod.write_record(w, r)
        if r["unk"] != len(w.out):
            problems.append(f"{r['name']}: size field wrong")
        for cat, refs in r["refs"]:
            for x in refs:
                t = own.get(x[0], db.type_all.get(x[0]))
                if t is None:
                    problems.append(f"{r['name']}: {cat} -> missing {x[0]}")
                elif cat in expect and r["type"] in (1, 52, 64) and t not in expect[cat]:
                    problems.append(f"{r['name']}: {cat} -> {x[0]} has type {t}")
    starts = sum(1 for r in m["records"] if r["type"] == 64)
    return starts, problems
