# Python: what you need, and where things go

[Guide](../README.md) › **Python**

The tools are written in Python, for Windows, Linux and macOS. This page has what is particular to that; the [guide](../README.md) explains what everything does, and
[Commands and options](../docs/commands.md) lists every command.

## What you need

Nothing, with the `-windows` or `-linux` download: batteries included. This list is for the other zips, a git copy, macOS and ARM boards.

- **Python 3.8 or newer.** It uses only the standard library.
  - Windows: install it from [python.org/downloads](https://www.python.org/downloads/)
    and tick **"Add python.exe to PATH"** on the installer's first screen (the default
    options include tkinter, for the window). Or: `winget install Python.Python.3.14`.
  - Most Linux distributions and macOS already have Python 3 (`python3 --version`).
- **7-Zip**, to unpack `.7z` and `.rar` sets (`.zip` is read without it):
  - Debian/Ubuntu: `sudo apt install 7zip` (older releases: `p7zip-full`)
  - Fedora: `sudo dnf install p7zip p7zip-plugins`
  - Arch: `sudo pacman -S 7zip`
  - macOS: `brew install sevenzip`
  - Windows: [7-zip.org](https://www.7-zip.org), or `winget install 7zip.7zip`
- **tkinter**, only for the window:
  - Debian/Ubuntu: `sudo apt install python3-tk`
  - Fedora: `sudo dnf install python3-tkinter`
  - macOS: `brew install python-tk`
- **git**, only for *Check for updates* in a copy made with git. A copy from a zip doesn't need it.
- **chdman**, only to export disc games as `.chd` (else they are unpacked as folders) (MAME tools: `sudo apt install mame-tools`).

## macOS

1. In a terminal, with [Homebrew](https://brew.sh): `brew install python-tk sevenzip`
2. [Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) the plain zip (no `-windows` or `-linux` in its name) and unzip it.
3. In a terminal in that folder: `"./Start ROM Utilities.sh"`
4. To host, push or pull: press **Get rclone** on the **Servers** tab, once.

There is no download with everything in it for macOS: Apple only lets an app open without warnings when it comes from a paid developer account, and we
have no Mac to test one on. If you try it, [tell us how it went](https://github.com/StoryTyme/Big-Time-Phun/issues/new).

## Starting

From `tools/roms/python`:

```sh
./romtools.py gui                       # the window
./romtools.py --help                    # every command
./romtools.py update --plan --drop-all  # a dry run of everything, changing nothing
./romtools.py update --drop-all         # the real run
```

`Start ROM Utilities.sh` (Linux, macOS) and `Start ROM Utilities.cmd` (Windows), one folder up, open the window too.

To open the window without a terminal, double-click `romtools-gui.pyw`. On Windows
it opens without a console window.

On Windows, use `python romtools.py ...`. `python -m romtools ...` also works from
this folder.

To add the window to your applications menu (Linux) or desktop (Windows), run
`./romtools.py gui --create-shortcut`.

The window plays `../assets/music.mp3` on a loop; **Mute** turns it off and is
remembered. Windows needs nothing extra; macOS uses `afplay`; Linux uses
`ffplay`, `mpv`, `mpg123` or `cvlc` if one is installed, else it stays quiet.

## Where things go

| | Windows | Linux / macOS | Change it with |
|---|---|---|---|
| The finished collection | none: you choose it | none: you choose it | the window's **Your collection** (remembered), `--target`, or `ROM_TARGET` |
| The folders you build from (built-in source folders) | none | none | `ROM_SETS`, or the window's **Main folder to build from** |
| Games you got | `Acquired ROMs` in your main folder to build from, if any | the same | `--acquired-path` (remembered; several: repeat it, or separate with `;`) |
| Homebrew downloads | `Homebrew Downloads` in your main folder to build from | the same | `ROM_SETS` |
| Temporary unpacking | `%LOCALAPPDATA%\romtools\workspace` | `~/.cache/romtools/staging` | `--workspace`, or the window's **Temporary folder** (Settings tab) |

No drive is ever assumed. A command that needs the collection and has none stops
and says how to choose one, without creating anything; a whole drive (`E:\`, `/`)
is refused. Every run starts by naming your collection and its drive
(removable or internal, label, free space). The folders you build from and those with games you got
are only read, never created.

Settings are remembered under these names (`ROM_TARGET`,
`ROM_ACQUIRED`, `ROM_WORKSPACE`, `ROM_SETS`, `ROM_DAT_PATH`, `ROM_KEEP_TITLES`, `ROM_EXTRA_DATS`).
On Windows they are user environment variables. Elsewhere
they are saved in `~/.config/romtools/settings.json`. An environment variable you
set yourself always wins.

## Telling it where your games are

Start with one of these:

- **Sort a folder of games:** `./romtools.py sort-sources --path ~/Downloads/roms`. Any
  systems, any layout. Games are hard-linked into `<folder>/_rom-workspace/<system>`,
  so they take no extra space, and the folders are added to `sources.txt`.
  `update --scan <folder>` does the same as its first step.
- **Or edit `sources.txt`** (in `~/.config/romtools` on Linux, `~/Library/Application Support/romtools` on macOS,
  `%LOCALAPPDATA%\romtools` on Windows): one `<system> <folder>` per line, e.g.
  `SNES /mnt/media/sets/snes`. Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS LYNX PS1 PS2 PSP SAT DC PCECD SCD MSX 3DO JAGUAR AMIGA NGCD GC.

## Making it faster

`--threads` sets how many games are worked on at once (`auto`, a number, or `max`), `--keep-unpacked` keeps unpacked sets for
the next build, and `--workspace` puts the temporary folder on a fast drive. See [Speed](../docs/speed.md).

---

Shared free, as is, with no warranty: see [the guide](../README.md#no-warranty). Found a problem? [Tell us](../docs/help.md).
