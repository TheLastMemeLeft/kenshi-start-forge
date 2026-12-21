"""Start Forge: desktop builder for custom Kenshi game starts (tkinter, no installs).

Double-click "Start Forge.bat" or run:  python -I app.py
"""
import copy, os, sys, threading, tkinter as tk
from tkinter import ttk, messagebox, filedialog
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from startforge import gamedata, project

DIFFICULTIES = ["Easy", "Default", "Normal", "Hard", "Harder", "Very Hard", "Dodgy"]
STYLES = ["RPG", "Action RPG", "Real-time strategy", "Trading RPG", "Wanted Criminal"]
STATS = ("combat", "ranged", "stealth", "strength", "unarmed", "randomise")
BODY_PARTS = ["Head", "Chest", "Stomach", "Left Arm", "Right Arm", "Left Leg", "Right Leg"]


class Search(ttk.Combobox):
    """Combobox that filters its list as you type."""
    def __init__(self, master, values=(), **kw):
        super().__init__(master, **kw)
        self.all = list(values)
        self["values"] = self.all
        self.bind("<KeyRelease>", self._filter)

    def set_values(self, values):
        self.all = list(values); self["values"] = self.all

    def _filter(self, e):
        if e.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        t = self.get().lower()
        self["values"] = [v for v in self.all if t in v.lower()][:300] if t else self.all


class ListEditor(ttk.Frame):
    """Picker + optional number/check fields + Add/Remove + list."""
    def __init__(self, master, label, fields=(), height=5):
        super().__init__(master)
        self.fields = fields  # [(key, label, kind, default)] kind: int|bool
        ttk.Label(self, text=label).grid(row=0, column=0, sticky="w")
        row = ttk.Frame(self); row.grid(row=1, column=0, sticky="ew")
        self.pick = Search(row, width=34); self.pick.pack(side="left")
        self.vars = {}
        for key, lab, kind, default in fields:
            ttk.Label(row, text=lab).pack(side="left", padx=(6, 1))
            if kind == "bool":
                v = tk.BooleanVar(value=default); ttk.Checkbutton(row, variable=v).pack(side="left")
            else:
                v = tk.StringVar(value=str(default))
                ttk.Spinbox(row, from_=-100000, to=1000000, textvariable=v, width=7).pack(side="left")
            self.vars[key] = (v, kind)
        ttk.Button(row, text="Add", command=self.add).pack(side="left", padx=4)
        ttk.Button(row, text="Remove", command=self.remove).pack(side="left")
        self.box = tk.Listbox(self, height=height, width=70)
        self.box.grid(row=2, column=0, sticky="ew", pady=(2, 6))
        self.items = []

    def _label(self, it):
        extra = [f"{k}={it[k]}" for k, *_ in self.fields if k in it]
        return it["name"] + ("   (" + ", ".join(extra) + ")" if extra else "")

    def add(self):
        name = self.pick.get().strip()
        if not name:
            return
        if name not in self.pick.all:
            messagebox.showerror("Start Forge", f"{name!r} isn't in the list. Pick from the dropdown.")
            return
        it = {"name": name}
        for k, (v, kind) in self.vars.items():
            it[k] = bool(v.get()) if kind == "bool" else int(v.get() or 0)
        self.items.append(it); self.box.insert("end", self._label(it))

    def remove(self):
        for i in reversed(self.box.curselection()):
            self.box.delete(i); del self.items[i]

    def set(self, items):
        self.items = list(items); self.box.delete(0, "end")
        for it in self.items:
            self.box.insert("end", self._label(it))


class App:
    def __init__(self, root):
        self.root, self.db = root, None
        root.title("Start Forge - custom Kenshi starts")
        root.geometry("1100x720")
        self.status = tk.StringVar(value="Loading game data...")
        self.my = project.load_my_starts()
        self.cur = None
        self._build_ui()
        threading.Thread(target=self._load, daemon=True).start()

    # ---------- layout
    def _build_ui(self):
        r = self.root
        left = ttk.Frame(r, padding=8); left.pack(side="left", fill="y")
        ttk.Label(left, text="My starts", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.lst = tk.Listbox(left, width=34, height=18, exportselection=False)
        self.lst.pack(fill="y"); self.lst.bind("<<ListboxSelect>>", self.select)
        b = ttk.Frame(left); b.pack(fill="x", pady=4)
        for t, c in (("New", self.new), ("Duplicate", self.dup), ("Delete", self.delete)):
            ttk.Button(b, text=t, command=c).pack(side="left", expand=True, fill="x")
        ttk.Label(left, text="Preset pack (read-only)", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 0))
        self.pre = tk.Listbox(left, width=34, height=12, exportselection=False); self.pre.pack(fill="y")
        ttk.Button(left, text="Copy preset to My starts", command=self.copy_preset).pack(fill="x", pady=4)
        self.inc = tk.BooleanVar(value=True)
        ttk.Checkbutton(left, text="Include preset pack in the mod", variable=self.inc).pack(anchor="w")

        right = ttk.Frame(r, padding=8); right.pack(side="left", fill="both", expand=True)
        nb = ttk.Notebook(right); nb.pack(fill="both", expand=True)
        g, loc, sq, gear, world, adv = (ttk.Frame(nb, padding=10) for _ in range(6))
        for f, t in ((g, "General"), (loc, "Location"), (sq, "Squad"), (gear, "Animals & gear"),
                     (world, "Relations & research"), (adv, "Character & factions")):
            nb.add(f, text=t)

        self.v = {k: tk.StringVar() for k in ("name", "base", "money", "difficulty", "style",
                                               "x", "z", "leader", "ex_min", "ex_max", "ex_as", "maker",
                                               "ally", "rel_all", "b_amount", "b_fuzz", "b_chance")
                  + tuple("st_" + k for k in STATS)}
        def row(parent, i, label, widget):
            ttk.Label(parent, text=label).grid(row=i, column=0, sticky="nw", pady=3, padx=(0, 8))
            widget.grid(row=i, column=1, sticky="w", pady=3)
            return widget
        row(g, 0, "Name (shown in New Game)", ttk.Entry(g, textvariable=self.v["name"], width=50))
        self.base = row(g, 1, "Copy this vanilla start", Search(g, textvariable=self.v["base"], width=40))
        row(g, 2, "Starting cats", ttk.Spinbox(g, from_=0, to=10000000, textvariable=self.v["money"], width=12))
        row(g, 3, "Difficulty label", ttk.Combobox(g, values=DIFFICULTIES, textvariable=self.v["difficulty"], width=20))
        row(g, 4, "Play style label", ttk.Combobox(g, values=STYLES, textvariable=self.v["style"], width=20))
        self.desc = row(g, 5, "Description", tk.Text(g, width=60, height=6, wrap="word"))
        ttk.Label(g, text="Blank fields keep the vanilla start's value. A summary of your rules is added "
                          "to the description automatically.", foreground="#555").grid(row=6, column=1, sticky="w")

        self.locmode = tk.StringVar(value="base")
        for i, (val, txt) in enumerate((("base", "Same as the copied start"), ("towns", "Town(s) below (several = random pick)"),
                                        ("random", "Random location"), ("pos", "Map coordinates"))):
            ttk.Radiobutton(loc, text=txt, value=val, variable=self.locmode).grid(row=i, column=0, sticky="w", columnspan=2)
        self.towns = ListEditor(loc, "Towns"); self.towns.grid(row=4, column=0, columnspan=4, sticky="w", pady=6)
        row(loc, 5, "X", ttk.Entry(loc, textvariable=self.v["x"], width=10))
        row(loc, 6, "Z", ttk.Entry(loc, textvariable=self.v["z"], width=10))

        self.leader = row(sq, 0, "Leader (blank = start's own)", Search(sq, textvariable=self.v["leader"], width=40))
        fr = ttk.Frame(sq)
        ttk.Spinbox(fr, from_=0, to=255, textvariable=self.v["ex_min"], width=5).pack(side="left")
        ttk.Label(fr, text=" to ").pack(side="left")
        ttk.Spinbox(fr, from_=0, to=255, textvariable=self.v["ex_max"], width=5).pack(side="left")
        ttk.Label(fr, text="  (same number = fixed; different = random range)").pack(side="left")
        row(sq, 1, "Extra generic members", fr)
        self.ex_as = row(sq, 2, "Extras are copies of (blank = leader)", Search(sq, textvariable=self.v["ex_as"], width=40))
        self.recruits = ListEditor(sq, "Named recruits (e.g. Beep, Ruka)", height=7)
        self.recruits.grid(row=3, column=0, columnspan=2, sticky="w", pady=8)

        self.animals = ListEditor(gear, "Animals", [("count", "count", "int", 1), ("baby", "baby", "bool", False)])
        self.animals.grid(row=0, column=0, columnspan=2, sticky="w")
        self.gear = ListEditor(gear, "Leader's gear (weapons, armour, items, backpacks)", [("qty", "qty", "int", 1)], height=7)
        self.gear.grid(row=1, column=0, columnspan=2, sticky="w")
        self.maker = row(gear, 2, "Weapon maker (quality)", Search(gear, textvariable=self.v["maker"], width=30))

        self.rel = ListEditor(world, "Faction relations (-100 hostile ... +100 allied)", [("value", "value", "int", 50)], height=7)
        self.rel.grid(row=0, column=0, sticky="w")
        self.res = ListEditor(world, "Already researched", height=7); self.res.grid(row=1, column=0, sticky="w")
        self.res_all = tk.BooleanVar()
        ttk.Checkbutton(world, text="Everything researched", variable=self.res_all).grid(row=2, column=0, sticky="w")

        self.ally = row(adv, 0, "Side with a faction", Search(adv, textvariable=self.v["ally"], width=40))
        ttk.Label(adv, text="+100 with it, and its friends and enemies become yours. You still play your own squad.",
                  foreground="#555").grid(row=1, column=1, sticky="w")
        row(adv, 2, "Relation with every faction", ttk.Spinbox(adv, from_=-100, to=100, textvariable=self.v["rel_all"], width=6))
        fr = ttk.Frame(adv)
        for k in STATS:
            ttk.Label(fr, text=k).pack(side="left", padx=(0, 2))
            ttk.Spinbox(fr, from_=0, to=100, textvariable=self.v["st_" + k], width=4).pack(side="left", padx=(0, 8))
        row(adv, 3, "Starting stats (blank = keep)", fr)
        fr = ttk.Frame(adv)
        for k, lab, w in (("b_amount", "cats", 8), ("b_fuzz", "+/-", 7), ("b_chance", "chance %", 4)):
            ttk.Label(fr, text=lab).pack(side="left", padx=(0, 2))
            ttk.Spinbox(fr, from_=0, to=1000000, textvariable=self.v[k], width=w).pack(side="left", padx=(0, 8))
        row(adv, 4, "Bounty", fr)
        self.b_fac = ListEditor(adv, "Bounty is held by", height=3)
        self.b_fac.grid(row=5, column=0, columnspan=2, sticky="w")
        self.inj = ListEditor(adv, "Injuries (negative = damage)", [("value", "health", "int", -50)], height=3)
        self.inj.grid(row=6, column=0, columnspan=2, sticky="w")
        self.slave, self.starve = tk.BooleanVar(), tk.BooleanVar()
        ttk.Checkbutton(adv, text="Start as a slave", variable=self.slave).grid(row=7, column=0, sticky="w")
        ttk.Checkbutton(adv, text="Squad starts starving", variable=self.starve).grid(row=7, column=1, sticky="w")
        ttk.Label(adv, text="Stats, bounty, injuries and slave status apply to the leader and to extras that copy the leader.",
                  foreground="#555").grid(row=8, column=0, columnspan=2, sticky="w")

        bar = ttk.Frame(right); bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="Save start", command=self.save).pack(side="left")
        ttk.Button(bar, text="Build mod", command=self.build).pack(side="left", padx=6)
        ttk.Button(bar, text="Install to Kenshi...", command=self.install).pack(side="left")
        ttk.Label(bar, textvariable=self.status, foreground="#245").pack(side="left", padx=12)

    # ---------- data
    def _load(self):
        try:
            k = gamedata.find_kenshi()
            if not k:
                self.root.after(0, self._ask_dir); return
            db = gamedata.GameDB(k)
            ch = {kind: db.choices(kind) for kind in ("start", "town", "character", "animal", "gear",
                                                        "faction", "research", "weapon maker")}
            self.root.after(0, lambda: self._ready(db, ch))
        except Exception as e:
            self.root.after(0, lambda: self.status.set(f"Could not read game data: {e}"))

    def _ask_dir(self):
        d = filedialog.askdirectory(title="Pick your Kenshi folder (has data\\gamedata.base)")
        if d:
            gamedata.DEFAULT_PATHS.insert(0, d)
            threading.Thread(target=self._load, daemon=True).start()

    def _ready(self, db, ch):
        self.db = db
        self.base.set_values(ch["start"]); self.towns.pick.set_values(ch["town"])
        self.leader.set_values(ch["character"]); self.ex_as.set_values(ch["character"])
        self.recruits.pick.set_values(ch["character"]); self.animals.pick.set_values(ch["animal"])
        self.gear.pick.set_values(ch["gear"]); self.rel.pick.set_values(ch["faction"])
        self.res.pick.set_values(ch["research"]); self.maker.set_values(ch["weapon maker"])
        self.ally.set_values(ch["faction"]); self.b_fac.pick.set_values(ch["faction"])
        self.inj.pick.set_values(BODY_PARTS)
        self.presets = [s for p in project.load_presets().values() for s in p]
        for s in self.presets:
            self.pre.insert("end", s["name"])
        self.refresh()
        if not self.my:
            self.new()
        self.status.set(f"Ready. Kenshi: {db.dir}")

    def refresh(self):
        self.lst.delete(0, "end")
        for s in self.my:
            self.lst.insert("end", s["name"])

    # ---------- spec <-> form
    def to_form(self, s):
        for k in self.v:
            self.v[k].set("")
        self.v["name"].set(s.get("name", "")); self.v["base"].set(s.get("base", ""))
        self.v["money"].set(str(s["money"]) if "money" in s else "")
        self.v["difficulty"].set(s.get("difficulty", "")); self.v["style"].set(s.get("style", ""))
        self.desc.delete("1.0", "end"); self.desc.insert("1.0", s.get("description", ""))
        towns = s.get("towns") or []
        if s.get("position"):
            self.locmode.set("pos"); self.v["x"].set(s["position"]["x"]); self.v["z"].set(s["position"]["z"])
        elif towns == ["random"]:
            self.locmode.set("random")
        elif towns:
            self.locmode.set("towns")
        else:
            self.locmode.set("base")
        self.towns.set([{"name": t} for t in towns if t != "random"])
        self.v["leader"].set(s.get("leader", ""))
        ex = s.get("extras") or {}
        lo = ex.get("min", ex.get("count", "")); hi = ex.get("max", lo)
        self.v["ex_min"].set(lo); self.v["ex_max"].set(hi); self.v["ex_as"].set(ex.get("as", ""))
        self.recruits.set([{"name": r} for r in s.get("recruits", [])])
        self.animals.set([{"name": a["animal"], "count": a.get("count", 1), "baby": a.get("baby", False)}
                          for a in s.get("animals", [])])
        self.gear.set([{"name": g["item"], "qty": g.get("qty", 1)} for g in s.get("gear", [])])
        self.v["maker"].set(s.get("weapon_maker", ""))
        self.rel.set([{"name": f, "value": v} for f, v in (s.get("relations") or {}).items()])
        everything = [t.lower() for t in s.get("research", [])] == ["all"]
        self.res_all.set(everything)
        self.res.set([] if everything else [{"name": t} for t in s.get("research", [])])
        self.v["ally"].set(s.get("ally", ""))
        self.v["rel_all"].set(str(s["relations_all"]) if "relations_all" in s else "")
        for k in STATS:
            self.v["st_" + k].set(str((s.get("stats") or {}).get(k, "")))
        b = s.get("bounty") or {}
        for k in ("amount", "fuzz", "chance"):
            self.v["b_" + k].set(str(b.get(k, "")))
        self.b_fac.set([{"name": f} for f in b.get("factions", [])])
        self.inj.set([{"name": p, "value": v} for p, v in (s.get("injuries") or {}).items()])
        self.slave.set(bool(s.get("slave"))); self.starve.set(bool(s.get("malnourished")))
        self._race = s.get("race")  # presets only; preserved but not editable

    def from_form(self):
        v = {k: x.get().strip() for k, x in self.v.items()}
        if not v["name"]:
            raise ValueError("Give the start a name.")
        s = {"name": v["name"]}
        for k in ("base", "difficulty", "style", "leader"):
            if v[k]: s[k] = v[k]
        if v["money"]: s["money"] = int(v["money"])
        d = self.desc.get("1.0", "end").strip()
        if d: s["description"] = d
        mode = self.locmode.get()
        if mode == "towns":
            if not self.towns.items: raise ValueError("Add at least one town, or pick another location option.")
            s["towns"] = [t["name"] for t in self.towns.items]
        elif mode == "random":
            s["towns"] = ["random"]
        elif mode == "pos":
            s["position"] = {"x": int(v["x"]), "z": int(v["z"])}
        lo = int(v["ex_min"] or 0); hi = int(v["ex_max"] or lo)
        if hi < lo: lo, hi = hi, lo
        if hi:
            s["extras"] = {"count": lo} if lo == hi else {"min": lo, "max": hi}
            if v["ex_as"]: s["extras"]["as"] = v["ex_as"]
        if self.recruits.items: s["recruits"] = [r["name"] for r in self.recruits.items]
        if self.animals.items:
            s["animals"] = [{"animal": a["name"], "count": a["count"], **({"baby": True} if a["baby"] else {})}
                            for a in self.animals.items]
        if self.gear.items: s["gear"] = [{"item": g["name"], "qty": g["qty"]} for g in self.gear.items]
        if v["maker"]: s["weapon_maker"] = v["maker"]
        if self.rel.items: s["relations"] = {r["name"]: r["value"] for r in self.rel.items}
        if self.res_all.get(): s["research"] = ["all"]
        elif self.res.items: s["research"] = [t["name"] for t in self.res.items]
        if v["ally"]: s["ally"] = v["ally"]
        if v["rel_all"]: s["relations_all"] = int(v["rel_all"])
        st = {k: int(v["st_" + k]) for k in STATS if v["st_" + k]}
        if st: s["stats"] = st
        if v["b_amount"] or self.b_fac.items:
            if not self.b_fac.items: raise ValueError("Pick at least one faction that holds the bounty.")
            s["bounty"] = {"amount": int(v["b_amount"] or 0), "fuzz": int(v["b_fuzz"] or 0),
                           "chance": int(v["b_chance"] or 100), "factions": [f["name"] for f in self.b_fac.items]}
        if self.inj.items: s["injuries"] = {i["name"]: i["value"] for i in self.inj.items}
        if self.slave.get(): s["slave"] = True
        if self.starve.get(): s["malnourished"] = True
        if getattr(self, "_race", None): s["race"] = self._race
        return s

    # ---------- actions
    def select(self, _=None):
        sel = self.lst.curselection()
        if sel:
            self.cur = sel[0]; self.to_form(self.my[self.cur])

    def new(self):
        self.my.append({"name": f"My start {len(self.my) + 1}"}); self.refresh()
        self.lst.selection_clear(0, "end"); self.lst.selection_set("end"); self.select()

    def dup(self):
        if self.cur is None: return
        s = copy.deepcopy(self.my[self.cur]); s["name"] += " (copy)"
        self.my.append(s); self.refresh(); self.lst.selection_set("end"); self.select()

    def delete(self):
        if self.cur is None: return
        if messagebox.askyesno("Start Forge", f"Delete {self.my[self.cur]['name']!r}?"):
            del self.my[self.cur]; self.cur = None; project.save_my_starts(self.my); self.refresh()

    def copy_preset(self):
        sel = self.pre.curselection()
        if not sel: return
        s = copy.deepcopy(self.presets[sel[0]]); s["name"] = s["name"].split("] ", 1)[-1] + " (mine)"
        self.my.append(s); self.refresh(); self.lst.selection_set("end"); self.select()

    def save(self):
        if self.cur is None:
            return False
        try:
            s = self.from_form()
            if self.db:  # check names now, so mistakes show up here rather than at build time
                from startforge.builder import Builder
                Builder(self.db, "Check").add_start(s)
        except (ValueError, KeyError) as e:
            messagebox.showerror("Start Forge", str(e)); return False
        self.my[self.cur] = s; project.save_my_starts(self.my)
        self.refresh(); self.lst.selection_set(self.cur)
        self.status.set(f"Saved {s['name']!r}"); return True

    def build(self):
        if not self.db:
            return None
        if self.cur is not None and not self.save():
            return None
        specs = (self.presets if self.inc.get() else []) + self.my
        try:
            path, n, problems = project.build(self.db, specs)
        except ValueError as e:
            messagebox.showerror("Start Forge", str(e)); return None
        if problems:
            messagebox.showwarning("Start Forge", "Built, but with problems:\n" + "\n".join(problems[:15]))
        self.status.set(f"Built {n} starts -> {path}")
        return path

    def install(self):
        path = self.build()
        if not path:
            return
        dest = os.path.join(self.db.dir, "mods", project.MOD)
        if not messagebox.askyesno("Install Start Forge",
                                   f"Copy the mod to\n{dest}\n\nClose Kenshi first. Then tick 'StartForge' "
                                   "in the launcher's Mods tab. Continue?"):
            return
        project.install(self.db, path)
        self.status.set(f"Installed to {dest}")


if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
