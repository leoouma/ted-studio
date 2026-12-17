<img src="docs/icon.png" width="96" align="right" alt="TED Studio icon">

# TED Studio

A light desktop app for creating and editing PES 2021 team files (`.ted`), built on the same
rules used for the Kenyan Premier League 2026/27 files. Python (tkinter) runs the interface;
a small Rust module (`tedfast`) does the file masking and season-wide ID scans natively.

## Screenshots

| | |
|---|---|
| ![Squad editor](docs/screenshots/1_squad_editor.png) | ![Player attributes](docs/screenshots/2_player_attributes.png) |
| **Squad editor**: players, ratings, estimated game OVR, nationality and faces | **Player attributes**: stats, positions, skills and playing style |
| ![Lineup preview](docs/screenshots/3_lineup.png) | ![Kits and 3D preview](docs/screenshots/4_kits_3d.png) |
| **Lineup preview** from the formation in the file | **Kits**: import PNG kits and preview them in 3D |
| ![Team and badge](docs/screenshots/5_team_and_badge.png) | ![Batch build](docs/screenshots/6_batch_build.png) |
| **Team & set pieces** with the club badge | **Batch build** a whole season from a roster file |

## Start it
Double-click **TED Studio.exe**. It finds your Python 3 (python.org install, 3.8 or newer, which
includes tkinter) and opens TED Studio without a console window; if Python is missing it says so.
Run **Create desktop shortcut.bat** once to get a "TED Studio" shortcut with the app icon on your
desktop. `TedStudio.pyw` still works too. The status bar says whether the Rust engine is active; if
it can't load, the app falls back to pure Python and works the same, just slower on scans.

Excel rosters (`.xlsx`) also need `pip install openpyxl`; CSV works out of the box.

`TED Studio.exe` is a tiny Rust launcher (source in `rust/launcher`, rebuild with
`build_launcher.bat`); the app itself is the Python code in `tedstudio/`.

## What it does
- **Season sidebar**: opens a season folder (one folder per team) and lists every `.ted`.
- **Squad editor**: name, shirt name, number, position, rating, age, height, weight, player ID;
  add, duplicate, remove, reorder, sort. Ratings are the average of the stats that matter for the
  player's position, the same measure the builder uses.
- **Import roster**: replace a squad from a CSV/Excel roster (Player Name, Position, Jersey,
  optional Team Name). Returning players keep their IDs and records; others reuse IDs freed from
  the squad, then get new IDs that don't clash with the rest of the season. Squads over 40 are trimmed.
- **Ratings**: set GK/DEF/MID/FWD targets, a team OVR (whole-squad average) and a max rating;
  fixed ratings per player (e.g. ALPHA CHRIS ONYANGO = 75).
- **Lineup preview**: pitch view of the starting XI, captain and set-piece takers that will be saved.
- **Validation**: duplicate shirt numbers, numbers outside 1-99, 40-player cap, duplicate or
  clashing player IDs across the season, missing goalkeepers/positions, empty names.
- **Batch build season**: rebuilds every team from its base club in the reference season plus the
  roster file, writes the ID registry and copies the `.ced` competition files. Settings live in
  `teams_config.json` (copy `teams_config.example.json` to start; paths are relative to the folder that holds TedStudio). Its output is byte-identical
  to the 2026/27 files already in the season folder.
- Saving keeps a one-time `.bak` copy of the file it replaces.

### Added in v1.1 (ideas borrowed from TED Tool v1.0)
- **Faces**: shows which players share a face with team-mates (players copied from a template look
  like twins in game) and gives each one a real, unused face from the reference season or any donor
  folder. A player whose name matches a donor gets that exact face. The batch build can do this for
  every new player ("Give new players their own faces").
- **Full attributes** (double-click a player, or "Stats, skills & positions…"): all 25 stats with a
  shift-all button, A/B/C position proficiency, the 41 skill cards and 7 COM styles, playing style,
  form, injury resistance, weak foot usage/accuracy and reputation.
- **Nationality, stronger foot and skin tone** in the player panel (TEditor country list).
- **Estimated game OVR** column: PES calculates OVR itself; this is TED Tool's weighted estimate (±2-3).
- **Team & set pieces** tab: stadium and coach names, captain and every set-piece taker.
- **Lineup preview** now uses the formation's real pitch positions from the file.
- **Paste a squad** (Tools menu or Import roster): a table copied from Excel or a web page, or lines
  like "10 John Doe CF 24". Rosters may also carry Age, Height, Weight, Nationality and Foot columns.
- **Tools menu**: export a team as JSON, decrypt a .ted for hex editing and encrypt it back.
- Batch build follows the current builder rules (hand-checked ID matches, hand-entered real player details,
  smart shirt names) and still reproduces the 2026/27 files byte for byte when faces are left off.

### Added in v1.2 (ideas borrowed from Okarin Kit Editor 0.7.4)
- **Kits tab**: the team's 5 kit slots (home, away, third, goalkeeper…) with their PNG, colours and
  collar. **Import team kits…** takes several PNGs at once and files them by name (p1/home,
  p2/away, p3/third, g1/gk); each PNG is copied next to the .ted as "<Team> p1.png" and the slot is
  pointed at it. Shirt, shorts and sock colours are read from the PNG (click a swatch to change one).
  **Add slot** creates a new player or goalkeeper kit; **Remove** empties a slot.
- **3D preview**: the kit texture on a 3D player model (PES 2021 kit layout: shirt, sleeves, collar,
  shorts, socks). Drag to turn, wheel to zoom, Front/Back/Side/¾ views, short/long/goalkeeper sleeves,
  tight fit, Spin, and Save image. The 2D view shows the flat texture.
- The 3D model is **not shipped** with TED Studio (it comes from the CometKIT previewer, whose terms are
  unknown). On first use TED Studio looks for `Okarin-Kit-Editor-*.zip` (or its folder) next to the
  TedStudio folder, in Downloads and on the Desktop, and copies `pes_kit.glb` into `TedStudio/models/`.
  Or click **3D model…** and pick the zip or any .glb that uses the PES kit layout.
- Rendering is done by the Rust module (about 30 ms a frame); without it a flat-shaded Python preview
  is used.
- Validation warns when a kit names a PNG that is not in the team folder.

### Added in v1.5
- **Tooltips**: hover over any button, tab, checkbox, stat chip, the badge or the kit controls to see
  what it does (texts in `tedstudio/tooltips.py`).

### Added in v1.4
- **TED Studio.exe** starts the app (no console window, finds your Python, explains if it's missing);
  **Create desktop shortcut.bat** puts a TED Studio shortcut on the desktop.
- New **app icon** (window, taskbar, dialogs and the exe).
- **Magical Kenya** and **Made in Kenya** logos at the bottom right; the status bar now always stays
  visible on small screens.

### Added in v1.3
- **Nationality from a roster CSV**: Import roster reads a Nationality (or Country) column with ISO codes
  (KEN, GHA, COD, COG, CIV…), FIFA codes (RSA, ZIM, TAN…) or country names. The preview lists each
  player's country. Tick **Only update nationalities** to keep the squad and just set countries
  (players matched by name). **Tools → Update nationalities for the whole season…** does every team in
  the season folder at once (saves each changed file, with a one-time .bak; the open team is left for
  you to save).
- **Team badge**: the club logo shows next to the team name and, larger, on the Team & set pieces tab.
  If the .ted names an emblem file that isn't in the team folder, the likeliest logo PNG there is shown
  and **Use this file** points the .ted at it; **Change badge…** copies a new PNG in. Validation warns
  about a missing badge file.

## Rust module
Source is in `rust/tedfast` (PyO3, stable ABI, works with any Python 3.8+). The shipped
`tedstudio/native/tedfast.pyd` is prebuilt for 64-bit Windows. To rebuild, install Rust and
run `build_rust.bat`.

## Files
- `tedstudio/tedcore.py`: .ted format (mask/unmask, players, lineup, validation, roster reading)
- `tedstudio/batch.py`: season batch builder, single-team import and re-rating
- `tedstudio/fields.py`: extra fields, nationalities, OVR estimate and faces
- `tedstudio/kits.py`: kit slots, PNG textures, 3D model loading and rendering
- `tedstudio/kitsui.py`: the Kits tab
- `tedstudio/tooltips.py`: hover tooltips (texts in one table, easy to edit)
- `tedstudio/app.py`: the interface
- `tedstudio/assets/`: the app icon (`icon.ico` for Windows, PNGs for the window); `tools/make_icon.py` redraws it

## Not included in this repository
- Game data (.ted/.ced files, rosters, kit and badge PNGs) and the season settings file `teams_config.json`.
- The 3D kit model: TED Studio extracts `pes_kit.glb` from your own Okarin Kit Editor download at run time.
- The PDF user guide (built by `docs-src/build_guide.py` from screenshots).

TED Studio is an unofficial fan tool and is not affiliated with Konami.
