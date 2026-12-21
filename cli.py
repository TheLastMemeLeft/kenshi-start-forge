"""Command-line build: python -I cli.py [--kenshi DIR] [--no-presets] [--out DIR] [--list KIND [filter]]"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from startforge import gamedata, project


def main():
    p = argparse.ArgumentParser(description="Build StartForge.mod (never installs).")
    p.add_argument("--kenshi", default=gamedata.find_kenshi())
    p.add_argument("--no-presets", action="store_true")
    p.add_argument("--out")
    p.add_argument("--list", nargs="+", metavar=("KIND", "FILTER"),
                   help="kinds: " + ", ".join(list(gamedata.T) + ["gear"]))
    a = p.parse_args()
    if not a.kenshi:
        sys.exit("Kenshi not found; pass --kenshi")
    db = gamedata.GameDB(a.kenshi)
    if a.list:
        flt = " ".join(a.list[1:]).lower()
        for c in db.choices(a.list[0]):
            if flt in c.lower():
                print(c)
        return
    specs = [] if a.no_presets else [s for pack in project.load_presets().values() for s in pack]
    specs += project.load_my_starts()
    path, n, problems = project.build(db, specs, a.out)
    print(f"built {n} starts -> {path}")
    for x in problems:
        print("PROBLEM:", x)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
