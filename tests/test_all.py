"""Self-test: python -I tests/test_all.py   (reads game data, writes only to a temp folder)"""
import os, sys, tempfile, tkinter as tk
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from startforge import gamedata, kmod, project, builder

tmp = tempfile.mkdtemp(prefix="startforge-test-")
project.MY_STARTS = os.path.join(tmp, "my_starts.json")
project.ROOT = tmp  # the GUI build below writes to ROOT/dist; keep it out of the project
ok = True
def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg); ok &= bool(cond)

db = gamedata.GameDB(gamedata.find_kenshi())
def installed():
    """State of the installed copy of the mod, if there is one (it may be there from normal use)."""
    f = os.path.join(db.dir, "mods", project.MOD, project.MOD + ".mod")
    return (os.path.getmtime(f), os.path.getsize(f)) if os.path.exists(f) else None
before = installed()
data = os.path.join(db.dir, "data")
for f in gamedata.BASE_FILES:
    b = open(os.path.join(data, f), "rb").read()
    check(kmod.write_file(kmod.read_file(b)) == b, f"round-trip {f}")

presets = [s for p in project.load_presets().values() for s in p]
path, n, problems = project.build(db, presets, tmp)
check(n == len(presets), f"built {n}/{len(presets)} preset starts")
check(not problems, f"no reference problems ({len(problems)})")

custom = {"name": "T Custom", "base": "Nobodies", "money": 5000, "towns": ["Squin", "Stack"],
          "relations": {"United Cities": -50}, "research": ["Beds"], "leader": "Wanderer",
          "extras": {"min": 1, "max": 3, "as": "Wanderer"}, "recruits": ["Beep"],
          "animals": [{"animal": "Bonedog", "count": 1, "baby": True}],
          "gear": [{"item": "Katana", "qty": 2}, {"item": "Large Backpack"}, {"item": "Chainmail"}],
          "weapon_maker": "Edgewalkers"}
pos = {"name": "T Coords", "position": {"x": -10000, "z": 20000}}
path, n, problems = project.build(db, [custom, pos], tmp)
check(n == 2 and not problems, "custom + coordinate starts build cleanly")
m = kmod.read_file(open(path, "rb").read())
st = [r for r in m["records"] if r["type"] == 64]
check(dict(st[1]["bool"]).get("force start pos") == b"\x01" and "town" not in dict(st[1]["refs"]), "coordinates replace town")
check(dict(st[0]["int"])["money"] == 5000 and len(dict(st[0]["refs"])["town"]) == 2, "money and town list set")

adv = {"name": "T Advanced", "ally": "The Holy Nation", "relations_all": -20, "relations": {"Shek Kingdom": 10},
       "research": ["all"], "stats": {"combat": 40, "strength": 30},
       "bounty": {"amount": 8000, "fuzz": 2000, "chance": 100, "factions": ["United Cities"]},
       "injuries": {"Left Arm": -150}, "slave": True, "malnourished": True, "extras": {"count": 2},
       "gear": [{"item": "Katana", "qty": 1}]}
path, n, problems = project.build(db, [adv], tmp)
check(n == 1 and not problems, "character and faction options build cleanly")
recs = kmod.read_file(open(path, "rb").read())["records"]
st = [r for r in recs if r["type"] == 64][0]
rel = {db.name(x[0]): x[1] for x in dict(st["refs"])["faction relations"]}
check(rel["The Holy Nation"] == 100 and rel["Flotsam Ninjas"] == -100 and rel["Shek Kingdom"] == 10
      and rel["Tech Hunters"] == -20 and "Nameless" not in rel, "ally copies the faction's relations; explicit ones win")
check(len(dict(st["refs"])["research"]) >= len(db.all("research")), "research 'all' lists every tech")
sq = [r for r in recs if r["type"] == 52][0]
chars = [r for r in recs if r["type"] == 1]
check(dict(sq["bool"])["malnourished"] == b"\x01" and len(chars) == 2, "starving squad; leader and extras copies")
check(all(dict(c["int"])["combat stats"] == 40 and dict(c["int"])["slave"] == 1
          and dict(c["int"])["bounty amount"] == 8000 and "starting health" in dict(c["refs"])
          and "bounty factions" in dict(c["refs"]) for c in chars), "stats, slave, bounty and injuries on leader and extras")
check(sum("weapons" in dict(c["refs"]) and any(db.name(x[0]) == "Katana" for x in dict(c["refs"])["weapons"])
          for c in chars) == 1, "gear goes to the leader only")

try:
    project.build(db, [{"name": "bad", "recruits": ["Nobody Named This"]}], tmp); check(False, "bad name rejected")
except ValueError as e:
    check("No character" in str(e), "bad name rejected with a clear error")

# GUI: load, round-trip every preset through the form, build
import app
root = tk.Tk(); root.withdraw()
a = app.App(root)
a._load_sync = True
k = gamedata.find_kenshi()
ch = {kind: db.choices(kind) for kind in ("start", "town", "character", "animal", "gear", "faction", "research", "weapon maker")}
a._ready(db, ch)
bad = []
for s in presets:
    a.to_form(s)
    back = a.from_form()
    if back != s:
        bad.append((s["name"], {k: (s.get(k), back.get(k)) for k in set(s) | set(back) if s.get(k) != back.get(k)}))
check(not bad, f"GUI form round-trips all {len(presets)} presets" + (f": {bad[:2]}" if bad else ""))
a.my = [custom]; a.refresh(); a.lst.selection_set(0); a.select()
check(a.save(), "GUI save validates and writes my_starts.json")
a.inc.set(True)
built = a.build()
check(built and os.path.exists(built), "GUI build writes the mod")
check(installed() == before, "nothing written into the game folder")
root.destroy()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
