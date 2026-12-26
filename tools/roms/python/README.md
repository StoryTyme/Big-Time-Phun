# ROM tools in Python (Linux, macOS, Windows)

> **No warranty.** These tools are shared free, as they are, in the hope that
> they are useful, but with no warranty of any kind. They are careful by design:
> they never change your original files, and **Plan** shows what would happen
> before anything does. Still, nobody can promise software is bug-free, so keep
> a backup of anything you would hate to lose. Using them is up to you, at your
> own risk. Found a problem? See [Reporting a bug](../README.md#reporting-a-bug).

`romtools` is the Python version of the PowerShell scripts one folder up, and **the
preferred version from now on**: it is much faster, especially on big sets, and runs
on Windows, Linux and macOS. New features come here first; after version 1.20.0,
the PowerShell version catches up at major milestones only (important fixes still come to both right away).

It applies the same rules, uses the same names and writes the same reports, so a
collection built with one version can be updated with the other. The databases (`dat`, `dat-seed`), the exceptions file,
`sources.txt`, the reports and the window's `gui-settings.json` are shared too (your own files are in your user
profile: see "Your own files" in the main README).

## What you need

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
- **git**, only for *Check for updates*.
- **chdman**, only to export disc games as `.chd` (else they are unpacked as folders) (MAME tools: `sudo apt install mame-tools`).

## Starting

From `tools/roms/python`:

```sh
./romtools.py gui                       # the window
./romtools.py --help                    # every command
./romtools.py update --plan --drop-all  # a dry run of everything, changing nothing
./romtools.py update --drop-all         # the real run
```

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
| The finished collection | none: you choose it | none: you choose it | the window's **Target** (remembered), `--target`, or `ROM_TARGET` |
| Your game sets (built-in source folders) | none | none | `ROM_SETS`, or the window's **Game sets folder** |
| Games you acquire | `Acquired ROMs` in your game sets folder, if any | the same | `--acquired-path` (remembered; several: repeat it, or separate with `;`) |
| Homebrew downloads | `Homebrew Downloads` in your game sets folder | the same | `ROM_SETS` |
| Temporary unpacking | `%LOCALAPPDATA%\romtools\workspace` | `~/.cache/romtools/staging` | `--workspace`, or the window's **Workspace** |

No drive is ever assumed. A command that needs the collection and has none stops
and says how to choose one, without creating anything; a whole drive (`E:\`, `/`)
is refused as a target. Every run starts by naming the target and its drive
(removable or internal, label, free space). The game sets and acquired folders
are only read, never created.

Remembered settings use the same names as the PowerShell scripts (`ROM_TARGET`,
`ROM_ACQUIRED`, `ROM_WORKSPACE`, `ROM_SETS`, `ROM_DAT_PATH`, `ROM_KEEP_TITLES`, `ROM_EXTRA_DATS`).
On Windows they are user environment variables, shared with PowerShell. Elsewhere
they are saved in `~/.config/romtools/settings.json`. An environment variable you
set yourself always wins.

## Telling it where your sets are

The PowerShell scripts (in `tools/roms/powershell`) list their Windows folders in a table. On other systems, start
with one of these:

- **Sort a folder of games:** `./romtools.py sort-sources --path ~/Downloads/roms`. Any
  systems, any layout. Games are hard-linked into `<folder>/_rom-workspace/<system>`,
  so they take no extra space, and the folders are added to `sources.txt`.
  `update --scan <folder>` does the same as its first step.
- **Or edit `sources.txt`** (in `~/.config/romtools` on Linux, `~/Library/Application Support/romtools` on macOS,
  `%LOCALAPPDATA%\romtools` on Windows): one `<system> <folder>` per line, e.g.
  `SNES /mnt/media/sets/snes`. Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS LYNX PS1 PS2 PSP SAT DC PCECD.

## Faster repeat runs

`clean-roms` saves the checksums of every file it had to read in
`reports/fingerprints.tsv` in your user folder (shared with the PowerShell version). Later
runs read only new or changed files, so a repeat dry run takes seconds.
`--no-cache` reads everything again. The main README's
[Fingerprints](../README.md#fingerprints-faster-repeat-runs) section has the details.

Builds read and zip several games at once (`--threads N`, `max` or `auto`;
the window's **Work on at once**), and `--keep-unpacked` keeps unpacked sets
for the next build. A full build that took 61 minutes takes 22, and 9 with the
sets kept. `--fast-zip` zips disc games faster, for bigger zips. The PowerShell version doesn't have these speed-ups (yet). See
[Faster builds](../README.md#faster-builds-python-only).

Archive sets (one big zip, 7z or rar) are unpacked into the workspace first, so
put the workspace on a fast drive: the window's **Steps** tab,
`update --workspace C:\rom-workspace` for one run, or the `ROM_WORKSPACE`
environment variable for every command. On a micro SD card, moving only the workspace to an NVMe SSD
cut a cold dry run of every cartridge system from 34 to 20 minutes, and moving
the sets there too cut it to 8. The figures are in the main README's
[Storage speed](../README.md#storage-speed-put-the-workspace-on-a-fast-drive)
section.

## Commands

| Command | PowerShell script |
|---|---|
| `gui` | `Start-RomGui.ps1` |
| `update` | `Update-Collection.ps1` |
| `clean-roms` | `Clean-Roms.ps1` |
| `clean-discs` | `Clean-Discs.ps1` |
| `clean-arcade` | `Clean-Arcade.ps1` |
| `sort-sources` | `Sort-Sources.ps1` |
| `import-links` | `Import-Links.ps1` |
| `find-missing` | `Find-MissingGames.ps1` |
| `free-homebrew` | `Get-FreeHomebrew.ps1` |
| `cover-art` | `Get-CoverArt.ps1` |
| `export` | `Export-Roms.ps1` |
| `top-games` (experimental, needs internet: see the main README's [Top games](../README.md#top-games-experimental)) | `Get-TopGames.ps1` |
| `wipe` | `Remove-Collection.ps1` |
| `host` (this computer as the server for your own devices: see the main README's [Hosting your collection](../README.md#hosting-your-collection)) | `Host-Collection.ps1` |
| `remote` (your own servers over SFTP: see the main README's [Your own servers](../README.md#your-own-servers-sftp)) | `Sync-Remote.ps1` |
| `dat-seed` | `Update-DatSeed.ps1` |

Options are the PowerShell switches in lower case with dashes. For example,
`-DropAll -Only NES,SNES -Plan` becomes `--drop-all --only NES,SNES --plan`, and
`-RegionOrder Europe,USA` becomes `--region-order Europe,USA`. The main
[README](../README.md) explains what each option does. `./romtools.py <command> --help`
lists the options of one command.

`export --device` takes `Onion`, `Pocket`, `MustardOS`, `BananaOS`, `AmberELEC`,
`Knulli`, `RetroArch`, `RetroPie`, `Batocera` or `Generic`
(fits the folders already on a card or front end: it asks the first time and saves a
profile; `--profile-name NAME`, `--save-profile NAME` and `--no-prompt` skip the
question; see the main README's [Generic export](../README.md#generic-export)).
RetroArch gets ready playlists and box art (`--destination` is RetroArch's
folder; add `--retroarch-path /storage/emulated/0/RetroArch` when filling a card
for another device); RetroPie and Batocera get their own `roms/<system>` folder
names. `--save-device NAME` saves an export's settings as a device, and
`--device-profile NAME` (also for `update`) exports to it again with its own game
picks; `--list-devices` lists them (see the main README's
[Saved devices](../README.md#saved-devices)). Details: the main README's
[Export-Roms](../README.md#export-romsps1) section.
