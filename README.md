# Start Forge

Build any Kenshi start you can think of, then pick it from New Game.

[![Python 3](https://img.shields.io/badge/python-3-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Kenshi 1.0.68](https://img.shields.io/badge/Kenshi-1.0.68-orange)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-lightgrey)

![Start Forge](docs/banner.png)

Kenshi ships with 13 starts. Start Forge lets you write your own: who is in your squad, where you wake up, what you carry, who likes you and who wants you dead. Fill in the builder window, click **Build mod**, and your start appears in **New Game** next to the vanilla ones.

Start Forge never changes vanilla starts. Every start it makes is a new entry.

If you'd rather not build one yet, 77 ready-made starts are included. They are listed under [Presets](#presets).

## What you can set
Every option is optional. Leave one blank and the start you copied keeps its own value.

| Option | Notes |
|---|---|
| Copy a vanilla start | Any of the 13 live vanilla starts. Default: Wanderer. |
| Starting cats | Any amount |
| Location | Same as the copied start, one or more towns (several = random pick), a random location, or map coordinates |
| Leader | Any character template |
| Extra generic members | A fixed number, or a random range like 4-6. By default they copy the leader. |
| Named recruits | Beep, Ruka, Hamut, ... any character |
| Animals | Pack beasts, garru, bonedogs, goats, and more; adult or baby |
| Gear | Any weapon, armour, item, crossbow or backpack, with quantity, given to the leader. Optional weapon maker for quality. |
| Faction relations | -100 (hostile) to +100 (allied) per faction |
| Side with a faction | +100 with that faction, and its friends and enemies become yours |
| Relation with every faction | One value for all factions, for a "hated by everyone" or "neutral with everyone" start |
| Research | Techs already researched at the start, or everything |
| Starting stats | Combat, ranged, stealth, strength, unarmed |
| Bounty | Amount, random spread, chance, and which factions hold it |
| Injuries | Health change per body part |
| Slave / starving | Start as a slave; start with the squad starved |

## Screenshots
The builder window:

![Builder window](docs/builder.png)

Start Forge entries in Kenshi's New Game list:

![New Game list](docs/newgame.png)

A themed start in game:

![In game](docs/ingame.png)

## Download
- **GitHub:** [latest release](https://github.com/TheLastMemeLeft/kenshi-start-forge/releases/latest). The zip holds the preset pack as a ready-to-use mod. Unzip it into `Kenshi\mods\`, tick **StartForge** in the launcher's Mods tab, and pick a start in New Game.
- **Nexus Mods:** [Start Forge - Custom Game Starts](https://www.nexusmods.com/kenshi/mods/2360)
- **Steam Workshop:** [Start Forge - Custom Game Starts](https://steamcommunity.com/sharedfiles/filedetails/?id=3860180030). Subscribe and the preset pack installs itself.

To make your own starts, get the source (the green **Code** button, then **Download ZIP**) and follow [Install](#install).

## Install
1. Install [Python 3](https://www.python.org/downloads/), which includes the window toolkit. There are no other dependencies.
2. Double-click **`Start Forge.bat`**. It finds your Kenshi install by itself, or asks you for the folder.
3. Make your starts and click **Build mod**. Then **close Kenshi** and click **Install to Kenshi...**.
4. In the Kenshi launcher, open **Mods** and tick **StartForge**.
5. Click **New Game** and pick your start.

To skip the window, use the command line:
```
python -I cli.py                  # build presets + my_starts.json into dist/
python -I cli.py --no-presets     # only your own starts
python -I cli.py --list character ruka
```
Your starts are saved in `my_starts.json`. Presets live in `presets/*.json`, in the same format; see the docstring at the top of `startforge/builder.py`.

## How it works
- The tool reads Kenshi's own data files read-only and writes a small `StartForge.mod` containing only new records:
  - a game start
  - a squad template
  - a geared copy of the leader, when you add gear
- New records point at vanilla records by ID. No game data is copied into the mod.
- `startforge/kmod.py` reads and writes Kenshi's `.mod`/`.base` format. It reproduces all four base files byte for byte.
- Records the game has marked `REMOVED` are hidden from the pickers.
- `python -I tests/test_all.py` checks:
  - the format round-trip
  - all 77 presets
  - faction, stat, bounty, injury and slave options
  - custom starts and coordinate starts
  - error messages
  - the window's form
  - that nothing is written into the game folder

## Known limits
- You can't be a member of another faction. Kenshi always puts the start squad in the player's own faction; game starts have no faction setting, and a faction set on the character is ignored. "Side with a faction" is the closest thing: full alliance, the faction's enemies, and (with a leader such as Paladin) its uniform and gear.
- In-game options aren't possible with a data mod. Kenshi's dialogue effects can't give items or teleport you, so choices are made in the builder before you play.
- Unique characters won't spawn twice. If one already exists, Kenshi spawns that character's "unique replacement" (or nobody) instead.
- Recruits added this way skip their usual recruit dialogue or quest.
- Built against Kenshi 1.0.68. If other mods change the vanilla starts you copy, load Start Forge after them.

## For developers
```
app.py                  builder window (tkinter)
cli.py                  command-line build
Start Forge.bat         double-click launcher for app.py
startforge/builder.py   turns start specs into mod records
startforge/gamedata.py  read-only view of the installed game's data
startforge/kmod.py      reader/writer for Kenshi's .mod/.base format
startforge/project.py   loads presets and my_starts.json, writes the mod
presets/                the 77 preset starts, as JSON
tests/test_all.py       self-test
docs/                   images for this README
```
Run the tests with:
```
python -I tests/test_all.py
```
The tests read the game's own files, so they need a local Kenshi install. They write only to a temp folder.

## Presets
The preset pack is 77 starts made with the same builder. Use them as they are, or copy one into **My starts** and change it.

- **[Theme]** (11): Shek Warband, Hive Exiles, Trader Caravan, Holy Nation Outlaws, Cannibal Hunters with Beasts, Dog Pack, Ninja Clan, Bounty Hunter Crew, Mercenary Company, Tech Hunter Expedition, Homesteaders
- **[Recruit]** (13): Wanderer plus a famous recruit (Beep, Ruka, Hamut, Agnu, Burn, Ghost, Griffin, Kang, Shryke, Lumi), Beep with extras, and a "Dream Team"
- **[Anywhere]** (30): the Wanderer start in 29 different towns, plus a random location
- **[Faction]** (9): Holy Nation Paladin, Holy Nation Patrol, United Cities Samurai, Shek Kingdom Warrior, Tech Hunter, Anti-Slaver, Flotsam Ninja, Dust Bandit, Mercenary
- **[Scenario]** (14): Wanted with a Bonedog, Bandit Chief, Retired Bandit, Banished Hivers, Bounty Hunter in Mongrel, Thirty Nobodies, Left for Dead, Hated by Everyone, Head Start, Martial Artist, Noble on the Run, Silver Tongue, Pacifist Cult, Escaped Slave

## License
MIT for the code. Kenshi and its characters belong to Lo-Fi Games; this is an unofficial fan tool.
