"""Load preset packs and user starts, build the mod file. Never writes into the game folder."""
import json, os, shutil
from .builder import Builder, validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESETS = os.path.join(ROOT, "presets")
MY_STARTS = os.path.join(ROOT, "my_starts.json")
MOD = "StartForge"


def load_presets():
    packs = {}
    for f in sorted(os.listdir(PRESETS)):
        if not f.endswith(".json"):
            continue
        data = json.load(open(os.path.join(PRESETS, f), encoding="utf-8"))
        if isinstance(data, dict):  # "anywhere" style: one start per town
            specs = [dict(data.get("template", {}), name=f"[Anywhere] {t}", towns=[t]) for t in data["towns"]]
            if data.get("random"):
                specs.append(dict(data.get("template", {}), name="[Anywhere] Random location", towns=["random"]))
            data = specs
        packs[f[:-5]] = data
    return packs


def load_my_starts():
    if os.path.exists(MY_STARTS):
        return json.load(open(MY_STARTS, encoding="utf-8"))
    return []


def save_my_starts(specs):
    tmp = MY_STARTS + ".tmp"
    json.dump(specs, open(tmp, "w", encoding="utf-8"), indent=2)
    os.replace(tmp, MY_STARTS)


def build(db, specs, out_dir=None):
    """Returns (path, n_starts, problems). Raises ValueError on a bad spec."""
    b = Builder(db, MOD)
    seen = set()
    for s in specs:
        if s["name"] in seen:
            raise ValueError(f"Two starts are named {s['name']!r}")
        seen.add(s["name"])
        try:
            b.add_start(s)
        except ValueError as e:
            raise ValueError(f"{s['name']}: {e}") from None
    data = b.mod_bytes()
    n, problems = validate(db, data)
    out_dir = out_dir or os.path.join(ROOT, "dist")
    os.makedirs(os.path.join(out_dir, MOD), exist_ok=True)
    path = os.path.join(out_dir, MOD, MOD + ".mod")
    open(path, "wb").write(data)
    return path, n, problems


def install(db, built_path):
    """Copy the built mod into <Kenshi>/mods/StartForge/. Only called when the user clicks Install."""
    dest = os.path.join(db.dir, "mods", MOD)
    os.makedirs(dest, exist_ok=True)
    shutil.copy2(built_path, os.path.join(dest, MOD + ".mod"))
    return dest
