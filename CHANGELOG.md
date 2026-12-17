# Changelog

All releases of TED Studio, newest first. Downloads are on the
[Releases page](https://github.com/leoouma/ted-studio/releases).

- [1.5](#15) · [1.4](#14) · [1.3](#13) · [1.2](#12) · [1.1](#11) · [1.0](#10)

---

## 1.5

**Tooltips**

- Hover over any button, tab, checkbox, stat chip, the team badge or a kit control to see what it does.
- All tooltip texts live in `tedstudio/tooltips.py`, so they are easy to change.

## 1.4

**Launcher, icon and Kenya logos**

- `TED Studio.exe` starts the app with no console window. It finds Python by itself and explains what to do if Python is missing.
- `Create desktop shortcut.bat` puts a TED Studio shortcut on the desktop.
- New app icon (green pitch tile, white jersey, rounded T) on the window, taskbar, dialogs and the exe.
- Magical Kenya and Made in Kenya logos at the bottom right of the window.
- The status bar now stays visible on small screens.

## 1.3

**Nationalities and team badge**

- Import a roster CSV with a nationality column: ISO or FIFA codes and country names are all understood, with a preview before saving.
- "Only update nationalities" option in Import roster.
- Tools → *Update nationalities for the whole season…* updates every team at once and keeps a `.bak` of each changed file.
- The team badge shows in the header and on the Team tab, with *Use this file* and *Change badge…*.
- Validation warns when a team's badge image is missing.

## 1.2

**Kits and 3D preview** (ideas from Okarin Kit Editor 0.7.4)

- New Kits tab with the team's 5 kit slots: *Import team kits* by file name, colours from the PNG, *Add slot* and *Remove*.
- 3D kit preview: drag to rotate, wheel to zoom, preset views, short/long sleeves, tight fit, *Spin* and *Save image*; plus a flat 2D view.
- The 3D model is not shipped. It is extracted from your own Okarin zip into `TedStudio/models`.
- Rust renderer (about 30 ms a frame) with a Python fallback.
- Validation warns about missing kit PNGs.

## 1.1

**Player and team detail** (ideas from TED Tool v1.0)

- Faces: give each player a distinct face.
- Full attributes dialog with every stat, position rating, skill and COM style.
- Nationality, foot and skin in the player panel; estimated in-game OVR.
- Team & set pieces tab: stadium, coach and set-piece takers.
- Lineup preview uses the real placements from the file.
- Paste a squad straight from a spreadsheet.
- Tools menu: JSON export, decrypt and encrypt.
- Batch build follows the builder rules and stays byte-identical when faces are off.

## 1.0

**First release**

- Season sidebar with every team in the season folder.
- Squad editor for names, shirt names, numbers, positions, ages and ratings.
- Import a roster from CSV or Excel.
- Ratings tools that hit a target team OVR.
- Lineup preview and validation checks.
- Batch build of a whole season, byte-identical to the 2026/27 files.
- A `.bak` copy on every save.
- Rust `tedfast` module for fast masking, checks and scans, with a pure-Python fallback.
