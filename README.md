<img src="docs/icon.png" width="96" align="right" alt="TED Studio icon">

# TED Studio

A light Windows app for creating and editing **PES 2021 team files** (`.ted`). It edits squads,
ratings, lineups, faces, kits and badges, and can rebuild a whole league season from a roster
spreadsheet. It was built for the Kenyan Premier League 2026/27 option files.

It also converts kits and badges between PNG, DDS and FTEX, and runs in **English, Spanish, French
and Portuguese**, in light or dark colours.

Python (tkinter) runs the interface; a small Rust module does the heavy lifting (file masking,
season-wide ID scans, texture compression and the 3D kit preview).

**Latest version: 1.6** · [Download](https://github.com/leoouma/ted-studio/releases/latest) ·
[User guide (PDF)](docs/TED-Studio-User-Guide.pdf) · [Changelog](CHANGELOG.md)

## Contents
- [Screenshots](#screenshots)
- [Install and start](#install-and-start)
- [User guide](#user-guide)
- [Features](#features)
- [Building from source](#building-from-source)
- [Project layout](#project-layout)
- [Not included](#not-included)
- [Credits](#credits)

## Screenshots

| | |
|---|---|
| ![Squad editor](docs/screenshots/1_squad_editor.png) | ![Player attributes](docs/screenshots/2_player_attributes.png) |
| **Squad editor**: players, ratings, estimated game OVR, nationality and faces | **Player attributes**: stats, positions, skills and playing style |
| ![Lineup preview](docs/screenshots/3_lineup.png) | ![Kits and 3D preview](docs/screenshots/4_kits_3d.png) |
| **Lineup preview** from the formation in the file | **Kits**: import PNG kits and preview them in 3D |
| ![Team and badge](docs/screenshots/5_team_and_badge.png) | ![Batch build](docs/screenshots/6_batch_build.png) |
| **Team & set pieces** with the club badge | **Batch build** a whole season from a roster file |
| ![Texture converter](docs/screenshots/7_texture_converter.png) | ![Dark mode](docs/screenshots/8_dark_mode.png) |
| **Texture converter**: PNG, DDS and FTEX, one file or a whole folder | **Dark mode** |
| ![Spanish](docs/screenshots/9_spanish.png) | |
| **Four languages**: English, Español, Français, Português | |

## Install and start
1. Install **Python 3.8 or newer** (64-bit) from [python.org](https://www.python.org/downloads/).
   It includes tkinter; nothing else is required.
2. Download `TedStudio-<version>-win64.zip` from the
   [latest release](https://github.com/leoouma/ted-studio/releases/latest) and unzip it.
3. Double-click **TED Studio.exe**. It finds your Python and opens the app without a console window
   (if Python is missing it tells you). Run **Create desktop shortcut.bat** once for a desktop icon.

Optional: `pip install openpyxl` to read Excel (`.xlsx`) rosters; CSV works out of the box.
The status bar shows whether the Rust engine is active; without it everything still works, just
slower on season-wide scans, and the kit preview uses a simpler renderer.

## User guide
The [TED Studio User Guide (PDF, 35 pages)](docs/TED-Studio-User-Guide.pdf) walks through every
screen and button with screenshots: installing, the squad editor, ratings, faces, kits and the
3D preview, badges and nationalities, the texture converter, languages and dark mode,
batch-building a season, workflows and troubleshooting.
It is rebuilt with `docs-src/build_guide.py`.

## Features

### Squads and players
- **Season sidebar**: open a season folder (one sub-folder per team) and pick a team.
- **Squad editor**: name, shirt name, number, position, rating, age, height, weight, nationality,
  stronger foot, skin tone and player ID; add, duplicate, remove, reorder and sort players.
- **Full attributes** (double-click a player): all 25 stats with shift-all, A/B/C position ratings,
  the 41 skill cards and 7 COM styles, playing style, form, injury resistance, weak foot and reputation.
- **Estimated game OVR** next to TED Studio's own position-based rating.
- **Faces**: spots players who share a face with team-mates and gives each a real, unused face from
  the reference season or any donor folder.

### Rosters and nationalities
- **Import roster**: replace a squad from a CSV/Excel file or pasted text (Player Name, Position,
  Jersey; optional Team Name, Nationality, Age, Height, Weight, Foot). Returning players keep their
  IDs; new ones get IDs that don't clash with the rest of the season. Squads over 40 are trimmed.
- **Nationalities**: ISO codes (KEN, GHA, COD…), FIFA codes (RSA, ZIM…) or country names.
  *Only update nationalities* sets countries without touching the squad;
  *Tools → Update nationalities for the whole season* does every team at once.
- **Paste a squad**: a table copied from Excel or a web page, or lines like `10 John Doe CF 24`.

### Ratings and lineups
- **Ratings**: GK/DEF/MID/FWD targets, a team OVR (whole-squad average), a league maximum and fixed
  ratings for named players.
- **Lineup preview**: the starting XI on the pitch using the formation in the file, plus captain and
  set-piece takers (picked automatically on save, or set by hand on the Team tab).

### Club, kits and badge
- **Team & set pieces**: stadium, coach, captain and every set-piece taker.
- **Team badge**: shown in the header and on the Team tab; *Change badge…* or *Use this file* fixes
  a badge the .ted can't find.
- **Kits**: the team's 5 kit slots with PNG, colours and collar. *Import team kits…* files several
  PNGs at once by name (p1/home, p2/away, p3/third, g1/gk) and reads the kit colours from them.
- **3D kit preview**: the kit on a 3D player; drag to turn, wheel to zoom, preset views, sleeve
  types, spin and save image. The model is taken from your own Okarin Kit Editor download
  (see [Not included](#not-included)).

### Textures
- **Texture converter** (*Textures…* in the top bar, *Tools*, or *To FTEX / DDS…* on the Kits tab):
  PNG, JPG, TGA and BMP to DDS or FTEX, and DDS or FTEX back to PNG. Add single files or a folder,
  preview them, and convert them side by side.
- **DDS formats**: DXT5/BC3 (default, keeps transparency), DXT1/BC1, BC1 with 1-bit alpha, DXT3/BC2,
  BC4, BC5, uncompressed RGBA and normal-map variants (BC3n, BC1n). Reads BC7 too.
- **FTEX**: Diffuse, Material, Normal or Cube texture types (Auto picks Normal for `_nrm` files);
  mipmaps; alpha kept, made opaque or taken from a PNG mask; optional DDS copy; a conversion log.
- Kits and badges can be imported from DDS or FTEX as well as PNG.
- Command line: `python -m tedstudio.texconv --help`.

### Season building and checks
- **Batch build season**: rebuilds every team from its base club in the reference season plus the
  roster file, writes the player-ID registry and copies the `.ced` competition files. Settings are
  in `teams_config.json` (copy `teams_config.example.json` to start; paths are relative to the
  folder that holds TedStudio).
- **Validation**: duplicate or out-of-range shirt numbers, the 40-player cap, duplicate or
  clashing player IDs across the season, missing positions or names, missing kit and badge files.
- **Tools menu**: export a team as JSON, decrypt a .ted for hex editing and encrypt it back.

### Comfort
- **Languages**: English, Español, Français and Português (the *EN* button at the top), including
  country, skill, stat and playing-style names. Texts live in `tedstudio/locale/*.json`.
- **Dark mode**: the ☾ / ☀ button. Switching language or colours keeps the open team and unsaved edits.
- **Tooltips** on every button, tab, checkbox and stat chip.
- Saving keeps a one-time `.bak` copy of the file it replaces.

## Building from source
- **App**: plain Python; run `TedStudio.pyw` from a clone.
- **Rust speed module** (`rust/tedfast`, PyO3, stable ABI for Python 3.8+): install Rust from
  [rustup.rs](https://rustup.rs) and run `build_rust.bat`. It writes `tedstudio/native/tedfast.pyd`.
- **Launcher** (`rust/launcher`): run `build_launcher.bat` to rebuild `TED Studio.exe`.
- **Icon**: `python tools/make_icon.py <name>` redraws the PNG and `.ico`.

## Project layout
| Path | What it is |
|---|---|
| `tedstudio/app.py` | the interface |
| `tedstudio/tedcore.py` | .ted format: masking, players, lineup, validation, roster reading |
| `tedstudio/batch.py` | season builder, single-team import, re-rating, nationality matching |
| `tedstudio/fields.py` | extra player fields, countries, OVR estimate, faces |
| `tedstudio/kits.py`, `kitsui.py` | kit slots, PNG textures, 3D model and the Kits tab |
| `tedstudio/texconv.py`, `texui.py` | texture engine (PNG/DDS/FTEX) and the converter window |
| `tedstudio/i18n.py`, `locale/` | translations: es, fr and pt catalogs |
| `tedstudio/tooltips.py` | hover tooltips (all texts in one table) |
| `tedstudio/assets/` | app icon and the Kenya logos |
| `rust/tedfast/`, `rust/launcher/` | Rust speed module and the exe launcher |
| `tools/`, `docs-src/` | icon generator and the PDF guide builder |
| `docs/` | user guide PDF, screenshots and icon |

## Not included
- Game data (.ted/.ced files, rosters, kit and badge PNGs) and your own `teams_config.json`.
- The 3D kit model: TED Studio extracts `pes_kit.glb` from your own Okarin Kit Editor download
  (zip or folder next to TedStudio, in Downloads or on the Desktop), or pick it with *3D model…*.

## Credits
- Extra player fields and the OVR estimate follow the TEditor layout shipped with TED Tool v1.0.
- The kit preview follows the PES 2021 kit layout used by Okarin Kit Editor 0.7.4 (no code or model included).
- The texture converter's options follow PES Texture Converter 2.0.1 by Maker Dreamer, and the FTEX format
  follows [FtexTool](https://github.com/Atvaark/FtexTool) by Atvaark (MIT). No code or binaries from either are included.
- Rust crates: [PyO3](https://pyo3.rs), [texpresso](https://crates.io/crates/texpresso),
  [bcdec_rs](https://crates.io/crates/bcdec_rs), [image](https://crates.io/crates/image).
- Country names in Spanish, French and Portuguese come from the iso-codes project (via pycountry).

TED Studio is an unofficial fan tool and is not affiliated with Konami.
