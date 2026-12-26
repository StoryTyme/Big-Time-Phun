# ROM tools

> **No warranty.** These tools are shared free, as they are, in the hope that
> they are useful, but with no warranty of any kind. They are careful by design:
> they never change your original files, and **Plan** shows what would happen
> before anything does. Still, nobody can promise software is bug-free, so keep
> a backup of anything you would hate to lose. Using them is up to you, at your
> own risk. Found a problem? See [Reporting a bug](#reporting-a-bug).

Tools for tidying emulator ROM collections and copying them to handheld
devices, in two versions: **Python** (preferred, faster, any system; see
[Use the Python version if you can](#use-the-python-version-if-you-can)) and the
original Windows PowerShell scripts (`powershell.exe`, not `pwsh`). Each one
lists its folders in a `$Systems` table near the top; edit that for your own
drives.

```
tools/roms/
  powershell/   the scripts below, and Start-RomGui.cmd: run them from here
  python/       the same tools in Python (Linux, macOS, Windows)
  assets/ dat/ dat-seed/                                           shared by both
  START HERE.txt  the quick start, for people given the tools as a zip
```

Your own files (settings, sources file, exceptions, saved devices, reports, logs) are
kept in your user profile, not here: see [Your own files](#your-own-files).

The two versions share the databases, reports, settings and exceptions, so a
collection built with one can be updated with the other. Every example below
is given both ways: PowerShell (run in `tools\roms\powershell`) and Python (run
in `tools\roms\python`; on Linux and macOS use `python3` instead of `py`).

| PowerShell | Python | What it does |
|---|---|---|
| `Start-RomGui.ps1` | `gui` | **A window for all of it**: pick folders to scan, the target, every rule and step with check boxes, then Plan, Run or Wipe. See [The window](#the-window). |
| `Update-Collection.ps1` | `update` | **Runs everything below in order** with the same rules: imports links (if given), builds every system not built yet, adds new discs, fetches free homebrew, cover art and missing lists, adds games you marked X, and copies to a device (if asked). Each script still works on its own. |
| `Clean-Roms.ps1` | `clean-roms` | Copies each ROM set (NES, SNES, Game Boy, GBC, GBA, Mega Drive/Genesis/32X, Nintendo 64, TurboGrafx-16/SuperGrafx, WonderSwan Color, Nintendo DS, Nintendo 3DS, Atari Lynx, Atari 2600, Game Gear, Master System, SG-1000, Atari 7800, ColecoVision, Intellivision, Channel F, Pokemon Mini, Commodore 64) into `<target>\<system>` (the collection folder you choose): one version per game (USA, else Japan, else PAL), plain names, fan hacks in `Hacks`, ROMs zipped, and a `_cleanup report.csv` saying what happened to every file. Originals are never changed. |
| `Clean-Discs.ps1` | `clean-discs` | The same for disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD) into `<target>\PlayStation`, `PlayStation 2`, `PlayStation Portable`, `Saturn`, `Dreamcast` and `TurboGrafx-CD`: one `.zip` per game holding all its files and discs. See [Disc systems](#disc-systems-playstation-playstation-2-psp-saturn-dreamcast-turbografx-cd). |
| `Clean-Arcade.ps1` | `clean-arcade` | Builds the arcade games from your MAME sets (any MAME version) into `<target>\Arcade\FBNeo` and `Arcade\MAME 2003-Plus`, for the two arcade emulators handhelds and RetroArch run, BIOS sets and sound samples included. See [Arcade](#arcade-finalburn-neo-and-mame-2003-plus). |
| `Sort-Sources.ps1` | `sort-sources` | Sorts any folder of games (any systems, any layout) into `<folder>\_rom-workspace\<system>` with hard links (no extra space, your files untouched), and records those folders as sources. |
| `Remove-Collection.ps1` | `wipe` | Wipes a collection to start fresh: deletes only what these scripts made (the games in each `_cleanup report.csv`, their art, our CSVs), shows what would go and asks first. |
| `Import-Links.ps1` | `import-links` | Downloads the files at links you give (on the command line or in a file), works out which system each belongs to, and adds them with the same rules and naming. Only for files you have the right to download. |
| `Add-RomHacks.ps1` | `add-hacks` | Patches your own copies of games with ROM hacks (`.ips`, `.ups`, `.bps`, `.xdelta`, `.aps`, `.ppf`, `.rup`, `.bdf`, loose or in a `.zip`/`.7z`/`.rar`), cartridge and disc games alike, and puts each in its system's folder, named after the hack. Finds the game each hack was made for by itself. See [Adding ROM hacks](#adding-rom-hacks). |
| `Get-CoverArt.ps1` | `cover-art` | Downloads box art into `Cover Art` inside each curated folder, named like the game. Running it again fetches only what is missing. |
| `Find-MissingGames.ps1` | `find-missing` | Writes `_missing games.csv` in each curated folder: released games you have no version of. Adds games you mark as acquired. It downloads no games. |
| `Get-FreeHomebrew.ps1` | `free-homebrew` | Downloads missing homebrew (GB, GBC, GBA, NES) that its authors share for free on [Homebrew Hub](https://hh.gbdev.io): originals to `Homebrew Downloads\<system>` in your game sets folder, which `Clean-Roms.ps1` also reads, and a named copy into the curated folder. |
| `Export-Roms.ps1` | `export` | Copies the curated collection to a device's SD card in the folders that device expects (OnionOS, MustardOS or Analogue Pocket), or for RetroArch (with ready playlists and box art), RetroPie or Batocera, or fits whatever folders are already on a card or front end (Generic). |
| `Sync-Remote.ps1` | `remote` | Pushes the collection to **your own** server, NAS or handheld over SFTP (with [rclone](https://rclone.org)): sends only the games it doesn't have yet, lists the rest as "already on the server", and never deletes or overwrites there unless you mirror on purpose, with your mirror password. Also pulls the games you are missing, lets you choose games from its full list, and connects to a host's message board. See [Your own servers (SFTP)](#your-own-servers-sftp). |
| `Host-Collection.ps1` | `host` | Makes this computer the server for **your own** devices over SFTP: they read the collection and can't change it, and the games they send are added when it is missing them. Off until you start it. See [Hosting your collection](#hosting-your-collection). |
| `Get-TopGames.ps1` | `top-games` | **Experimental; needs internet.** Builds a *separate* collection of only the best-rated games of each system (top 25 to 500, or any number), from your sets, using community and critic ratings. Only for a folder you don't mind having cleared and rebuilt. See [Top games (experimental)](#top-games-experimental). |
| `Update-DatSeed.ps1` | `dat-seed` | Refreshes the copy of the game databases (and top-games' LaunchBox ratings) shipped with the tools (`dat-seed`), used when there is no internet. `-InstallHook` makes every `git push` check it first. For whoever publishes updates. |
| `RomDats.ps1` | `common.py` | Shared helper: the game databases, the category rules and the exceptions. Not run on its own. |

Full help for any script: `Get-Help .\Clean-Roms.ps1 -Full` (in `powershell.exe`),
or `py romtools.py clean-roms --help`.


## Use the Python version if you can

**The Python version (`python/`) is the preferred one from now on.** It is much
faster than the PowerShell scripts, especially on big sets, and it runs on
Windows, Linux and macOS, and only it has the [faster builds](#faster-builds-python-only)
(several games read and zipped at once). New features come there first.
After version 1.20.0, the PowerShell version catches up at major milestones only;
fixes for anything that could lose or damage files, security fixes and changes to
the files both versions share still come to both right away. The
[changelog](CHANGELOG.md) says which features are Python only for now. Both versions
share the same files, so you can switch at any time without rebuilding anything.

**Windows: getting Python**

1. Install Python 3 (3.8 or newer), either way:
   - From [python.org/downloads](https://www.python.org/downloads/): run the
     installer and tick **"Add python.exe to PATH"** on its first screen. Keep
     the default options; they include the window's toolkit (tcl/tk).
   - Or in a terminal: `winget install Python.Python.3.14`
2. Install [7-Zip](https://www.7-zip.org) (or `winget install 7zip.7zip`) for
   `.7z` and `.rar` sets.
3. Open the window: double-click `python\romtools-gui.pyw`. Or from a terminal
   in `tools\roms\python`: `py romtools.py gui`, or `py romtools.py --help` for
   every command.

The Python commands take the same options as the scripts below, in lower case
with dashes: `Update-Collection.ps1 -DropAll -Plan` is
`py romtools.py update --drop-all --plan`. See [python/README.md](python/README.md).

## Quick start

**First, choose where your collection goes.** The tools never assume a drive:
until you choose a collection folder (the *target*), nothing is built and the
window's **Plan** and **Run** stay greyed out.

- In the window: **Collection** tab, **Target**, **Browse...**. It is remembered,
  and the command line uses it too.
- On the command line: `-Target "E:\Curated ROMs"` (Python: `--target`), or set
  the `ROM_TARGET` environment variable. A command that needs a target and has
  none stops and says so, without creating anything.
- Choose a **folder**, not a whole drive: `E:\` is refused, `E:\Curated ROMs` is fine.
- Every run starts by saying where it writes and what that drive is, so a wrong
  pick is easy to spot: `Target: E:\Curated ROMs on drive E: 'ROMS' (removable, 73 GB free of 120 GB)`.
  The window shows the same under the Target box.

Your **game sets folder** and **acquired folder** (below) are only read: the
tools never create them.

The whole workflow in one command:

```powershell
cd tools\roms\powershell
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll -Plan   # dry run: changes nothing
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll         # build / update everything
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll -ExportTo F:\ -Device Onion
```

```sh
cd tools/roms/python
py romtools.py update --target "E:\Curated ROMs" --drop-all --plan      # dry run: changes nothing
py romtools.py update --target "E:\Curated ROMs" --drop-all             # build / update everything
py romtools.py update --target "E:\Curated ROMs" --drop-all --export-to F:\ --device Onion
```

Once the window has saved a target, `-Target` can be left out.

Options: `-Only` (any systems), `-Url`/`-UrlFile` (import links first),
`-ExportTo` with `-Device Onion|Pocket|MustardOS|BananaOS|AmberELEC|Knulli|RetroArch|RetroPie|Batocera|Generic` (and `-RetroArchPath`; for Generic `-ProfileName`,
`-SaveProfile`, `-NoPrompt`), `-NoBuild`, `-NoHomebrew`, `-NoArt` (no cover art at all: none fetched or copied),
`-NoMissing`, `-NoHacks` (export), plus every rule and database switch below.
In Python they are the same in lower case with dashes (`--only`, `--url-file`,
`--export-to`, `--no-build`...), here and in every table below.
A failed step is reported at the end and the others still run.
`Get-Help .\Update-Collection.ps1 -Full` explains each step.

Each run of `Update-Collection.ps1` first asks whether to check for updates
(`git pull` in the folder you opened the tools from). If that can't be done
(git not installed, not signed in to GitHub, no network, local changes in the
way) it says why and carries on. `-CheckUpdates` / `-NoUpdateCheck` answer
the question in advance.

`-Target <folder>` says where the collection is (a folder already holding one
is added to; a whole drive is refused), and
`-Scan <folders>` sorts folders of mixed games in first (Sort-Sources). The
individual scripts use the target the window saved, or the `ROM_TARGET`
environment variable, and stop if there is none. `ROM_WORKSPACE` (or the
window's **Workspace** box) sets the temporary unpacking folder; by default it
is `romtools\workspace` in your own app data folder (`%LOCALAPPDATA%`; Linux and
macOS: `~/.cache/romtools`), never another drive.

**Your game sets in another folder?** The scripts' built-in source folders
(`NES COMPLETE (U) [!] ROMSET`, `PCERen`, `Playstation` and so on), `Homebrew
Downloads` and the default `Acquired ROMs` are all looked for in one folder,
your **game sets folder**. There is none until you set one: set the **game sets
folder** on the window's **Settings** tab, or the `ROM_SETS` environment variable (for example
`setx ROM_SETS "C:\Users\you\Downloads\ROM dump"`). Other folders go in
`sources.txt` (in [your own files](#your-own-files)), one `<system> <folder>` per line.

Or step by step, each script on its own:

```powershell
cd tools\roms\powershell
powershell -ExecutionPolicy Bypass -File .\Clean-Roms.ps1              # dry run: writes the reports
powershell -ExecutionPolicy Bypass -File .\Clean-Roms.ps1 -Mode Copy   # builds the target (ROM_TARGET, or the window's)
powershell -ExecutionPolicy Bypass -File .\Get-FreeHomebrew.ps1
powershell -ExecutionPolicy Bypass -File .\Get-CoverArt.ps1
powershell -ExecutionPolicy Bypass -File .\Find-MissingGames.ps1
powershell -ExecutionPolicy Bypass -File .\Export-Roms.ps1 -Destination F:\ -Device Onion -Plan
```

```sh
cd tools/roms/python
py romtools.py clean-roms --drop-all                # dry run: writes the reports
py romtools.py clean-roms --drop-all --mode copy    # builds the target (ROM_TARGET, or the window's)
py romtools.py free-homebrew --drop-all
py romtools.py cover-art
py romtools.py find-missing --drop-all
py romtools.py export --destination F:\ --device Onion --plan
```

Use the same `-Drop`, `-KeepTitle` and `-RegionOrder` switches on every run and
every script, or the scripts will disagree about what belongs in the collection.
If your collection is built with `-DropAll`, add it to every run:
`Find-MissingGames.ps1 -DropAll`, `Clean-Roms.ps1 -DropAll` and so on.

## Your own files

Your choices and lists are kept in your user profile, so they stay put when you
unzip a newer version into a new folder, or keep two copies of the tools:

| System | Folder |
|---|---|
| Windows | `%LOCALAPPDATA%\romtools` (e.g. `C:\Users\you\AppData\Local\romtools`) |
| macOS | `~/Library/Application Support/romtools` |
| Linux | `~/.config/romtools` (`$XDG_CONFIG_HOME`), logs in `~/.local/state/romtools/logs` |

In it:

- `gui-settings.json`: the window's choices. **Reset window settings...** on
  the Settings tab puts them back to the defaults; your old ones are kept as
  `gui-settings.bak.json` (rename it back to undo).
- `sources.txt`: the folders the builds read besides the built-in ones,
  including your [sorted folders](#sorting-any-folder-of-games).
- `keep-titles.txt` (your exceptions) and `extra-dats.txt` (extra databases).
- `devices.json` (saved devices) and `export-profiles.json` (Generic profiles).
- `custom-picture.png` (the window's picture, if you picked one).
- `host` (the settings and key of [your hosted collection](#hosting-your-collection))
- `remotes.json` (your [servers](#your-own-servers-sftp)), `known_hosts`
  (their keys), `mirror-password.json` (a salted hash of your mirror password,
  never the password) and `bin` (rclone, if the tools downloaded it).
- `reports`: what each plan would do (`<system>.csv`), and the saved
  [fingerprints](#fingerprints-faster-repeat-runs). On Linux they are beside the logs.
- `logs` (see [Logs](#logs)).

Both versions use the same folder, on the same computer. It is per computer on
purpose: most choices name drives and folders of that computer.

- **Updating from 1.13 or older:** the first run moves these files from
  `tools/roms` into that folder, once (each is copied and checked before the
  old one goes), and says so. If the folder already has one of them, that one
  is used and the old copy is renamed `<name>.old`.
- **Somewhere else:** set `ROM_USER_DIR` to a folder of your choice.
- **Portable (a copy on a USB stick):** put an empty file named `portable.txt`
  in `tools/roms`, and everything stays in `tools/roms` as before.
- The databases (`dat`) and the temporary folder stay where they were: they are
  big, and the tools make them again when needed.
- **Updating from 1.19 or older:** the reports were in `tools/roms/reports`. The
  first run copies them to your user folder and leaves the old ones, which you
  can delete.

### Opening the tools from another computer

You can share the tools' folder on your network and start the window from another
PC, for example with a shortcut. The tools then run on that PC, with its own
settings, saved devices, reports and logs; only the program and the databases are
shared. Pick the target there by the path that PC sees (a network path or its own
drive letter).

Only one PC at a time changes a collection. While a run does, a small file named
`_collection in use.lock` is in the collection's folder, and a run on another PC
stops and says which PC is working on it. Games your devices send to a hosted
collection wait their turn. The file goes away by itself when the run ends, also
when it is stopped or the PC is switched off (a network drive may take a few
minutes to notice). Both PCs need version 1.20.0 or newer. Plans and exports change
nothing in the collection, so they never wait.

## Options

### Shared by Clean-Roms, Find-MissingGames, Get-FreeHomebrew and Get-CoverArt

| Option | What it does |
|---|---|
| `-Only <systems>` | Do these systems only, e.g. `-Only NES,SNES`. Names: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64, PCE (TurboGrafx-16 / PC Engine, SuperGrafx included), WSC (WonderSwan Color, WonderSwan included), NDS (Nintendo DS), 3DS (Nintendo 3DS), LYNX (Atari Lynx), A2600 (Atari 2600), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket and Color), PS1, PS2, PSP, SAT (Saturn), DC and PCECD (TurboGrafx-CD) (Find-MissingGames, Get-CoverArt; built by Clean-Discs), ARCADE (Get-CoverArt; built by Clean-Arcade) (Get-FreeHomebrew: GB, GBC, GBA, NES). Default: all. |
| `-Region <region>` | Your preferred region. Default: USA (World and Canada releases count as USA). Any No-Intro region works: `Japan`, `Europe` (or `PAL`), `Germany`, `France`, `Korea`... The rest follow USA, Japan, Europe (for a European country: Europe, USA, Japan). The region is left out of names when it is your first choice. |
| `-RegionOrder <list>` | The whole order, e.g. `-RegionOrder Europe,USA,Japan`. With `-Region`, the region given goes first and this list follows. |
| `-OnlyRegions` | Leave out games released in none of the regions of your order (window: **Leave out games from regions I didn't tick**, Regions tab). Off by default: the order only says which release you prefer, and a game that exists only elsewhere is kept. Games on your exceptions list stay, and so do hacks, translations into English and games of no known region. The games left out are in the missing-games (skipped) list, and with `-DeleteLeftOut` a run also deletes those already in the collection. Arcade games are not affected. For one device only: `-LeaveOut regions`. |
| `-ExtraDat "SYS=link-or-path"` | Use another game database too (Logiqx XML `.dat`, or a zip of them), for a system named as in `-Only`. Links are downloaded and refreshed like the others. Added to your extra-databases file, so it applies to every later run. They never override No-Intro or Redump; they only identify what those don't know. |
| `-ExtraDatFile <path>` | That file: one `SYS link-or-path` per line. Default: `extra-dats.txt` in [your own files](#your-own-files). A path you give is remembered (`ROM_EXTRA_DATS`). |
| `-DatPath <folder>` | Where the downloaded game databases are kept (No-Intro, genres, Homebrew Hub index). Remembered for later runs of every script, as the user environment variable `ROM_DAT_PATH`. The first time, databases already downloaded are copied there. Default: the remembered folder, else `tools\roms\dat`. |
| `-MaxAgeDays <n>` | Download the No-Intro and genre databases again once they are older than this. Default: 30. The Homebrew Hub index is always refreshed after 7 days. |
| `-RefreshDats` | Download all the databases again now, whatever their age. |

### What counts as part of the collection

Nothing is left out for its kind unless you ask. Build the collection your way,
one kind at a time, with the `-Drop` switches below. They work in Clean-Roms,
Find-MissingGames and Get-FreeHomebrew (`-DropMultiPacks`: not Get-FreeHomebrew).

| Option | Leaves out |
|---|---|
| `-DropBoard` | Board, card and casino games: chess, mahjong, shogi, poker, pachinko, solitaire... |
| `-DropPuzzle` | Puzzle games: Tetris-style, sudoku, picross, crosswords... |
| `-DropQuiz` | Quiz and trivia games: Jeopardy!, Wheel of Fortune... |
| `-DropRacing` | Racing games. Kart and combat racers (Mario Kart, F-Zero, Biker Mice from Mars, Rock n' Roll Racing, Road Rash...) stay even then. |
| `-DropEducational` | Learning games. Art tools (Mario Paint, Art Alive...), Rex Ronan and Bronkie stay even then. |
| `-DropSports` | Sports games, fishing and hunting included. Arcade, fantasy and character sports stay even then: Mario Tennis and Golf, NFL Blitz, NBA Jam, Mutant League, Speedball 2, Punch-Out!!, the Kunio-kun games, Captain Tsubasa, Backyard Sports... (`Sports.Keep` in `RomDats.ps1`). |
| `-DropHardware` | Games that need an accessory to play: a light gun (Zapper, Super Scope, Menacer), Power Pad or Family Trainer mat, R.O.B., microphone (Hey You, Pikachu!, karaoke), camera (EyeToy), buzzers (Buzz!), the Miracle Piano or a DS guitar grip. Found by the Lightgun Shooter genre and a list of titles (`Hardware` in `RomDats.ps1`). Light-gun games that also play with a controller (Operation Wolf, T2 - The Arcade Game, and Super Mario Bros. + Duck Hunt for Mario) stay. Paddle, driving-controller, tilt and solar-sensor games stay too: emulators stand in for those with the controls you have. |
| `-DropMultiPacks` | Multi-game carts ("2 Games in 1 - A + B") when you have A and B on their own, and unlicensed or pirate N-in-1 multicarts ("52-in-1", "Super 11-In-1", and games split out of them, such as "PowerJoy 84-in-1 Split Game 07"). A dump No-Intro doesn't know counts when its name marks it pirate or unlicensed, or gives no region official carts were sold in. Official compilations ("The Atari Collection", "6-Pak") and homebrew ones stay. |
| `-DropAll` | All of the above. |

Always left out, whatever the switches: programs that are not games, such as
cheat cartridges (Game Genie, Action Replay), utilities and test carts (No-Intro
marks them `(Program)`; an older dump with the same title as one counts too), and
BIOS files. Put a title in your exceptions (below) to keep one.

And to keep particular games whatever the switches:

| Option | What it does |
|---|---|
| `-KeepTitle "A","B"` | Your own exceptions: these games are never left out for their kind (including multi-packs and sports). Matched as whole words, case ignored, so `"Tetris"` also keeps Tetris 2. Each title is added to your exceptions file, so it applies to every later run of every script. |
| `-KeepTitleFile <path>` | Your exceptions file. One title per line, `#` for notes. Created on the first run; edit it by hand or with `-KeepTitle`. Default: `keep-titles.txt` in [your own files](#your-own-files). A path you give is remembered (user environment variable `ROM_KEEP_TITLES`). |

The genres come from the [libretro database](https://github.com/libretro/libretro-database).
The genre lists, title words and exceptions are in `RomDats.ps1` (`$Categories`
and `$NotBoardWords`). Add a name to `$NotBoardWords` to keep a game the rules
would drop, or better, use `-KeepTitle` (above), which keeps your list out of
the scripts.

### Clean-Roms.ps1

| Option | What it does |
|---|---|
| `-Mode Plan` | Default. Dry run: writes `reports\<system>.csv` saying what would be kept, renamed or dropped, and why. Copies nothing. |
| `-Mode Copy` | Builds `<target>\<system>`. Refuses to write into a system folder that already exists: rename or delete it first. |
| `-Source <path>` | Read ROMs from this folder or archive too, this run only, for the one system given with `-Only`: `-Only N64 -Source "E:\My N64 set"`. To read it every time, add it to that system's `Sources` in `$Systems`. |
| `-Mode Add` | Adds the games marked X in **Manually Acquired** to the existing folders. Normally run for you by Find-MissingGames. |
| `-ListFound` | With `-Mode Add`: write `_found games.csv`, the missing games your sets hold, even when none is marked. Find-MissingGames uses it with `-SearchAllSources` for the **Where** column. |
| `-AddSource <path>` | With `-Mode Add` and one system: add every game in this folder that the collection doesn't have yet (hacks included), and remember the folder as a source. Import-Links uses it. |
| `-DropHacks` | Leave out fan hacks. (Kept by default, in a `Hacks` subfolder.) |
| `-DropTranslations` | Leave out English fan translations and keep the original Japanese game instead. |
| `-DropPrototypes` | Leave out prototypes, betas and demos, even when no released version exists. |
| `-DropUnlicensed` | Leave out unlicensed games. |
| `-DropHomebrew` | Leave out homebrew, including the Homebrew Hub downloads. |
| `-NoZip` | Copy unzipped ROMs as they are instead of zipping them. Messy zips (several files, chip dumps) are still rewritten as clean zips. |
| `-DeleteLeftOut` | With `-Mode Add`: also delete the games already in the folder that the rules now leave out (a category you ticked since, a new exception, a program), and swap a game for a better version of it when one turns up. Its cover art goes too, and the folder's report is updated. Off by default; `-Mode Plan` with it lists what would go (`would delete ...`). Games whose source files are gone are never deleted. Clean-Discs, Clean-Arcade and Update-Collection take it too; in the window it is **Delete left-out games from the target** on the Rules tab. |
| plus | `-Only`, `-Region`, `-RegionOrder`, `-OnlyRegions`, the `-Drop` category switches, `-KeepTitle`, `-KeepTitleFile`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`, `-ExtraDat`, `-ExtraDatFile`. |

Which copy of a game is kept: one that No-Intro lists as it is always beats a
hack, overdump, bad or pirate dump of the same game, whatever its region; then
your region order decides.

### Find-MissingGames.ps1

| Option | What it does |
|---|---|
| `-Region`, `-RegionOrder` | Which release each missing-games row names. Passed on when adding games. |
| `-OnlyRegions` | Games released in none of your regions are not missing: they go to the skipped list. Passed on when adding games. |
| `-DropUnlicensed` | Leave unlicensed games off the lists. |
| `-DropHomebrew` | Leave homebrew off the lists. |
| `-NoAdd` | Only write the lists. Don't add games marked X. |
| `-NoZip` | When adding games, copy unzipped ROMs as they are. |
| plus | `-Only`, the `-Drop` category switches, `-KeepTitle`, `-KeepTitleFile`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

### Get-FreeHomebrew.ps1

| Option | What it does |
|---|---|
| `-Plan` | List what would be downloaded. Download nothing. |
| plus | `-Only`, the `-Drop` category switches (no `-DropMultiPacks`), `-KeepTitle`, `-KeepTitleFile`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

### Get-CoverArt.ps1

| Option | What it does |
|---|---|
| `-Parallel <n>` | How many pictures to download at once. Default: 8. |
| plus | `-Only`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

### Export-Roms.ps1

| Option | What it does |
|---|---|
| `-Destination <path>` | Required. The root of the SD card or drive, e.g. `E:\`. Or `server:NAME`, to copy [over Wi-Fi](#exporting-over-wi-fi). |
| `-Device Onion` | OnionOS. Writes `Roms\FC`, `SFC`, `GB`, `GBC`, `GBA`, `MD`, `THIRTYTWOX` (32X games split out of Mega Drive), `PCE`, `SGFX` (SuperGrafx games split out of TurboGrafx-16), `WS` (WonderSwan and Color), `NDS` (Nintendo DS, DraStic), `LYNX` (Atari Lynx), `ATARI` (Atari 2600), `GG` (Game Gear), `MS` (Master System), `SEGASGONE` (SG-1000), `SEVENTYEIGHTHUNDRED` (Atari 7800), `COLECO`, `INTELLIVISION`, `FAIRCHILD` (Channel F), `POKE` (Pokemon Mini), `COMMODORE` (Commodore 64), `VB` (Virtual Boy), `NGP` (Neo Geo Pocket), `FBNEO` and `ARCADE` (MAME 2003-Plus; see [Arcade](#arcade-finalburn-neo-and-mame-2003-plus)), `PS` and `PCECD` (TurboGrafx-CD; put `syscard3.pce` in Onion's `BIOS` folder). Nintendo 64 is skipped: Onion has no N64 emulator. ROMs stay zipped. Cover art goes to `Roms\<system>\Imgs\<game>.png`. PlayStation games are unpacked (see [Disc games](#disc-games-on-a-device)), as Onion cannot read zipped PlayStation games. |
| `-Device Pocket` | Analogue Pocket. Writes `Assets\nes`, `snes`, `gb`, `gbc`, `gba`, `genesis`, `32x`, `pce` (agg23's PC Engine core), `wonderswan` (agg23's WonderSwan core), `gg`, `sms`, `sg1000`, `lynx`, `2600`, `7800`, `coleco`, `intv`, `channel_f`, `poke_mini`, `c64` (cartridges), `virtualboy`, `ngpc`, `n64`, `nds`, `pcecd` (TurboGrafx-CD) and `playstation`, each `\common`, the folders the community cores read. ROMs are unzipped, because the cores load plain files. Mega Drive `.smd` dumps are converted to `.bin`, PC Engine copier headers are removed, and SuperGrafx games get the `.sgx` extension the core needs. Nintendo 64 games are written in the `.z64` byte order. PlayStation and TurboGrafx-CD: see [Disc games on the Analogue Pocket](#disc-games-on-the-analogue-pocket). Nintendo 3DS, PlayStation 2, PSP, Saturn, Dreamcast, arcade games and cover art are skipped. Install the cores and their BIOS files yourself: the GBA core's `gba_bios.bin` (in `Assets\gba\common`), the WonderSwan core's `bw.rom` and `color.rom` (in `Assets\wonderswan\common`; it needs both) the Lynx core's `lynxboot.img` (in `Assets\lynx\common`), the Intellivision core's `exec.bin` and `grom.bin` (in `Assets\intv\common`), the Channel F core's `cfbios.bin` (in `Assets\channel_f\common`) and the ColecoVision core's `coleco.bin` (in `Assets\coleco\Spiritualized.Coleco`). Nintendo DS needs `bios9.bin`, `bios7.bin` and `firmware.bin` (in `Assets\nds\common`). The export says which files of the DS, PlayStation and TurboGrafx-CD cores are missing. The 7800 core's `7800bios.bin`, the Neo Geo Pocket core's `boot0.rom`/`boot1.rom`, the 32X core's `32X_G_BIOS.BIN`, `32X_M_BIOS.BIN`, `32X_S_BIOS.BIN` and the 2600 core's `supercharger.bin` are optional. Games a device's emulator can't load (SC-3000 `.sc` files, for the Pocket, Onion and MustardOS) are left out for it, with a warning naming them. |
| `-Device RetroArch` | RetroArch on any computer, phone or handheld. `-Destination` is RetroArch's own folder (the one holding `playlists` and `thumbnails`). Games go to `roms\<system>`, named as RetroArch names its playlists (`roms\Nintendo - Game Boy`), with a ready playlist per system in `playlists`, so there is nothing to scan, and box art in `thumbnails\<system>\Named_Boxarts`. Each game's core is picked the first time it starts; to skip that, set a default core per playlist in **Settings → Playlists → Manage Playlists**. Entries you added to those playlists yourself are kept. ROMs stay zipped (RetroArch unzips for cores that need it); disc games are unpacked. |
| `-RetroArchPath <path>` | With RetroArch: the folder as RetroArch will see it, when that differs from `-Destination`, because playlists hold full paths. For example, filling an Android phone's card from this PC: `-Destination F:\RetroArch -RetroArchPath /storage/emulated/0/RetroArch`. Default: `-Destination`. |
| `-Device RetroPie` | RetroPie: `-Destination` is the folder holding `roms` (the Pi's home folder, or its `\\retropie` share). Games go to `roms\nes`, `snes`, `gb`, `gbc`, `gba`, `megadrive`, `sega32x`, `n64`, `pcengine` (SuperGrafx too), `wonderswancolor`, `nds`, `3ds`, `atarilynx`, `atari2600`, `gamegear`, `c64`, `virtualboy`, `ngpc`, `fba` (FinalBurn Neo), `mame-libretro` (MAME 2003-Plus), `psx`, `ps2`, `psp`, `saturn` and `dreamcast` (TurboGrafx-CD games go into `pcengine` with the HuCards, as RetroPie wants); RetroPie finds them on its next start. No art: use its scraper. |
| `-Device Batocera` | Batocera: `-Destination` is the `userdata` share or partition. Games go to `roms\nes` ... as for RetroPie, with `supergrafx`, `wswanc`, `lynx`, `fbneo`, `mame` and `pcenginecd` for SuperGrafx, WonderSwan Color, Atari Lynx, FinalBurn Neo, MAME 2003-Plus and TurboGrafx-CD. No art: use its scraper. |
| `-Device MustardOS` | [MustardOS](https://muos.dev) (muOS): `-Destination` is the card itself, the drive with `ROMS` on it. Games go to `ROMS\NES`, `SFC`, `GB`, `GBA`, `MD`, `PS` and so on, names muOS knows, so it picks the emulator by itself; if the card already has a folder it knows for a system (`ROMS\Super Nintendo`), that one is used. ROMs stay zipped; disc games are unpacked. Box art goes to `MUOS\info\catalogue\<system>\box`, where muOS shows it. See [MustardOS](#mustardos-muos). |
| `-Device BananaOS` | [BananaOS](https://github.com/Bananalinux/BananaLinux): `-Destination` is the card itself, the `BANANA` drive with `roms` on it. Games go to `roms\nes`, `snes`, `gba`, `megadrive`, `psx` and so on, arcade (FinalBurn Neo) games to `roms\arcade`. ROMs stay zipped; disc games are unpacked. Box art goes to `roms\<system>\media\box`, where BananaOS shows it. See [BananaOS](#bananaos). |
| `-Device AmberELEC` | [AmberELEC](https://amberelec.org): `-Destination` is the games card, the `STORAGE` drive that holds the system folders (`nes`, `snes`, `psx`...) itself. ROMs stay zipped; disc games are unpacked. Box art goes to `<system>\images`, and into each folder's `gamelist.xml` so AmberELEC shows it. See [AmberELEC](#amberelec). |
| `-Device Knulli` | [Knulli](https://knulli.org): `-Destination` is the drive that holds `roms` and `bios`: `SHARE`, or the second card if the handheld keeps its games there. Games go to `roms\nes`, `snes`, `gba`, `megadrive`, `psx`, `fbneo`, `mame` and so on. ROMs stay zipped; disc games are unpacked. Box art goes to `roms\<system>\images`, and into each folder's `gamelist.xml` so Knulli shows it. See [Knulli](#knulli). |
| `-Device Generic` | Any other card, handheld or front end. See [Generic export](#generic-export). |
| `-DeviceProfile <name>` | Export to a [saved device](#saved-devices): its kind, destination, hacks and cover art settings, and its own game picks. `-Destination` and `-Device` are then not needed. |
| `-SaveDevice <name>` | Save this export's settings as a device with this name. |
| `-ListDevices` | List the saved devices. |
| `-ProfileName <name>` | Generic: export with this saved profile, without asking. |
| `-SaveProfile <name>` | Generic: don't ask; save what it finds under this name. |
| `-NoPrompt` | Generic: don't ask; go ahead with the best guess (or the profile saved for this destination), and save it. |
| `-Source <path>` | The collection to copy. Default: your target (the window's choice, or `ROM_TARGET`). |
| `-Only <systems>` | NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), 32X, N64, PCE, SGX (SuperGrafx), WSC, NDS, 3DS, LYNX (Atari Lynx), A2600 (Atari 2600), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket), FBNEO and MAME (the two halves of Arcade), PS1, PS2, PSP, SAT (Saturn), DC, PCECD (TurboGrafx-CD). Default: all. Systems not built yet are skipped, and so are those a device can't run (Onion and the Pocket: Nintendo 3DS, PS2, PSP, Saturn and Dreamcast; Onion also Nintendo 64, the Pocket also arcade; MustardOS: PS2; AmberELEC: Nintendo 3DS and PS2; BananaOS: those two, Saturn, Channel F, SuperGrafx and MAME 2003-Plus). |
| `-LeaveOut <kinds>` | Kinds of games this device doesn't get, whatever your collection holds: `board`, `puzzle`, `quiz`, `racing`, `educational`, `sports`, `hardware`, `multipacks`, `translations`, `prototypes`, `unlicensed`, `homebrew`, `regions` (games released in none of your regions: `-RegionOrder`, else those ticked in the window), or `all` (every category and multi-packs). Games on your exceptions list stay. `none`: nothing left out, also when the saved device does. |
| `-Top <n>` | Only the best-rated n games of each system you have, by the ratings of [Top games](#top-games-experimental) (needs internet; the first time can take a few minutes). `0`: all. Python also takes numbers per system: `--top PS1=50,SAT=25`, or `--top discs=50` for every disc system. |
| `-DeviceOnly <systems>` | The systems this device gets, as `-Only` names them; kept with `-SaveDevice`. `all`: every one. |
| `-NoHacks` | Leave out the `Hacks` folders, and the [ROM hacks you added](#adding-rom-hacks) (listed in each folder's `_hacks.csv`). |
| `-NoArt` | Don't copy cover art (Onion, MustardOS, BananaOS, AmberELEC, Knulli, RetroArch, Generic). |
| `-AllGames` | Copy every game, also where you [picked games for the device](#picking-the-games-for-a-device). |
| `-GamesList` | Copies nothing: lists what is [on the device](#what-is-on-a-device), not copied yet, left out and why, and only there. |
| `-Force` | Overwrite files already on the card. By default they are skipped, so a rerun copies only what is new. |
| `-Plan` | Show what would be copied, the space it needs and the space free. Copy nothing. |

Export-Roms never deletes anything on the card, and checks for free space first.

#### Picking the games for a device

A full collection doesn't always fit on a handheld, and you may only want your
favourites there. **Pick games...** on the Devices tab opens the
[list window](#ticking-games-in-a-list) on a system's games, all ticked at
first. Untick what should stay off the device, or clear the search and press
**Untick shown** to start from nothing and tick only the ones you want.
**Games added to the collection later** says whether new games go to the device
too, or stay off until you tick them.

- Your collection is not changed: the picks only decide what Export-Roms
  copies, also as the Export step of a full run.
- With a [saved device](#saved-devices) picked on the Devices tab, the picks are
  that device's own, so a small card can take your favourites while RetroArch
  on the PC takes everything. Without one, they are shared by every export.
- They are saved per system in its folder: `_export picks (<device>).csv` for
  a saved device, else `_export picks.csv` (one row per game, `X` in
  **Export** to copy it; the `*` row is for games added later). A saved device
  with no picks of its own yet starts from the shared ones. Ticking everything
  again (with new games going to the device) goes back to exporting the
  system in full.
- Unticking a game already on the card doesn't delete it there; Export-Roms
  never deletes anything. Remove it from the card yourself.
- `-AllGames` (Python: `--all-games`) ignores the picks for one export.

#### Systems and rules for a device

**Systems and rules...** (or **Top games...**, the same box) on the Devices tab decides what a device gets without ticking games one by
one:

- **Systems**: only the ones ticked go there, whatever is ticked for runs on the Collection tab.
- **Leave out these kinds of games**: the same kinds as on the Rules tab, for this device only, and
  **Other regions**: games released in none of the regions ticked on the Regions tab. Games
  on your exceptions list and arcade BIOS files always go along.
- **Only the best-rated games**: a number per system, out of the games you have (Python only for now; the
  PowerShell version has one number for all of them). Type it next to a system, or fill them in at once with
  **Only the top 50 of: Disc systems**. Empty: every game. A system without ratings goes along whole, with a
  warning. So a handheld can take every cartridge game and the best 50 of each disc system, in one export or as an
  addition to what is on it already.

Your collection is never changed, so one complete [golden set](#a-golden-set-unpack-the-big-packs-once)
can fill a small card, a phone and a PC, each with its own choice. [Picked
games](#picking-the-games-for-a-device) count first; the rules choose among those. Games already on the
device stay there. On the command line: `-DeviceOnly`, `-LeaveOut`, `-Top` (Python: `--device-only`,
`--leave-out`, `--top`, which also takes `discs=50`, `PS1=50,SAT=25` or `200,discs=50`); in a full run `-DeviceOnly`, `-DeviceLeaveOut`, `-DeviceTop`.

#### What is on a device

**On this device...** on the Devices tab looks at the card, folder or server and lists every game of your collection
for that device, with a word on each:

- **On the device**, or **Not copied yet**: the next export copies it.
- **Left out**, with the reason: a rule of the device, not among its best-rated, a hack, or unticked by you.
- **Only on the device**: a game there that your collection doesn't have. Nothing on the device is ever deleted.

Search, or filter by system, status and reason. **Tick a left-out game** and press Save: it becomes an exception of
that device, and the next export copies it. Your collection's rules and your other devices don't change. Untick a game
and exports skip it from then on; if it is on the device already, it stays there. Grey games can't be ticked (the
device can't run them, or your collection doesn't have them).

The exceptions are saved per system in its folder: `_export always (<device>).csv` for a saved device, else
`_export always.csv`. In a terminal, `-GamesList` (Python: `--games-list`) makes the same list, in `device games.csv`
among [your own files](#your-own-files). With a big collection the PowerShell version needs about a minute for it.

#### Exporting over Wi-Fi

An export can go straight to a device on your network over SFTP, in the same folders as on its card:

1. Turn on SSH on the device. OnionOS: Apps, Tweaks, Network, SSH (user and password `onion`; the card
   is usually `/mnt/SDCARD`). For the others, see [MustardOS](#mustardos-muos), [BananaOS](#bananaos), [AmberELEC](#amberelec) and [Knulli](#knulli). ROCKNIX, Batocera and RetroPie have a setting for it as
   well; on a phone, an SFTP server app does it.
2. Add it on the **Servers** tab (see [Your own servers](#your-own-servers-sftp)) and press **Test**.
3. On the **Devices** tab pick the **Kind of device**, press **Over Wi-Fi...** and choose the server.
   **Plan export** shows what would go.

```powershell
.\Export-Roms.ps1 -Destination server:miyoo -Device Onion -LeaveOut sports,quiz -Top 100 -SaveDevice "Miyoo"
```
```sh
py romtools.py export --destination server:miyoo --device onion --leave-out sports,quiz --top 100 --save-device "Miyoo"
```

- `server:NAME/folder` copies to a folder in it. RetroArch on another device needs `-RetroArchPath`,
  the folder as RetroArch sees it there.
- The files are made in your temporary folder and sent about 2 GB at a time. If the connection drops,
  export again: what arrived whole is skipped.
- Nothing on the device is ever deleted. Wi-Fi on handhelds is slow: for a first big copy, a card
  reader is much faster.
- A ROM tools host isn't a device: send games to it with a push.

#### Saved devices

If you copy to more than one device (an OnionOS handheld, a Pocket, RetroArch on a
phone...), save each one under a name. A saved device keeps its kind (Onion,
Pocket, RetroArch... or a [Generic](#generic-export) layout), where it is,
**No hacks**, **No cover art**, the RetroArch path, its
[systems and rules](#systems-and-rules-for-a-device) and its own
[game picks](#picking-the-games-for-a-device).

- **In the window** (Devices tab): fill in **Kind of device**, **Card or folder** and the ticks, then
  **Save as...** and give it a name. Next time, pick it in the list under
  **Saved device** and everything is filled in. Changes you make with a device
  picked are saved to it when you press Export now or Run. **Delete** forgets the device and
  its picks (the games on it stay).
- **On the command line**:

```powershell
.\Export-Roms.ps1 -Destination E:\ -Device Onion -NoArt -SaveDevice "Handheld"   # export, and save the device
.\Export-Roms.ps1 -DeviceProfile "Handheld"                                     # later: the same, by name
.\Export-Roms.ps1 -ListDevices
.\Update-Collection.ps1 -DropAll -DeviceProfile "Handheld"                      # a full run that ends with it
```
```sh
py romtools.py export --destination E:\ --device Onion --no-art --save-device "Handheld"
py romtools.py export --device-profile "Handheld"
py romtools.py export --list-devices
py romtools.py update --drop-all --device-profile "Handheld"
```

  Options given with `-DeviceProfile` win over what is saved, for that run
  (for example `-Destination F:\` when the card shows up as another drive).
- Saved devices are in `devices.json` in [your own files](#your-own-files),
  shared by both versions.

#### Disc games on a device

Emulators don't read zipped discs, so for Onion (PlayStation, TurboGrafx-CD), RetroArch,
RetroPie, Batocera, MustardOS, BananaOS, AmberELEC and Knulli each disc game is unpacked:

- With `chdman` (on PATH or in `tools\roms\bin`; it comes with MAME, or
  `mame-tools` on Linux): one `.chd` per disc, smaller than the original and read
  by every emulator here, plus an `.m3u` for a multi-disc game so you can swap
  discs.
- Without it: a folder per game holding its `.cue`/`.bin` or `.gdi` files (and
  the `.m3u`).
- PS2 and PSP `.iso` files are copied out as they are.

#### Disc games on the Analogue Pocket

The Pocket's cores read plain `.cue` and `.bin` files, so every disc gets a folder
of its own holding them, with or without `chdman`. A game you only have as `.chd`
is left out, with a warning naming it.

- **TurboGrafx-CD** goes to `Assets\pcecd\common`. Both cores (Mazamars312's and
  Frazilpop's) need a system card there: `bios_3_0_usa.pce` for the first,
  `bios_3_0_jap.pce` for the second, unless you pick another in its settings.
- **PlayStation** goes to `Assets\playstation\common`, for GuardianSoul's core. It
  needs a PlayStation BIOS there, such as `scph5501.bin`. If the card has only
  akoaysigod's core, games go to `Assets\psx\common`, and the BIOS is `scph1001.bin`.
- **PlayStation game files**: after an export, make them with the card in your
  computer. For GuardianSoul's core, use its
  [plugin](https://github.com/GuardianSoul/openfpga-PlayStation-plugin) in Pocket Sync
  or pupdate; without them a disc still starts from its `.cue`, but the discs of one
  game don't share a memory card and can't be swapped. akoaysigod's core can't start
  a game without them: Pocket Sync (Games, Instance JSONs) or pupdate makes them. That
  core also needs one `.bin` per track, and can't swap discs.

#### MustardOS (muOS)

Pick the card itself (the drive with `ROMS` and `MUOS` on it), not its `ROMS` folder. Start the
handheld with the card once first, so muOS has made its folders.

- **One card or two**: games can be on either. If a second card has a `MUOS\info\catalogue`
  folder, muOS shows the artwork on that card and no longer the first card's. The export says so
  before it makes that folder; leave out cover art to keep the first card's.
- **BIOS files** go in `MUOS\bios` on the first card: `syscard3.pce` for TurboGrafx-CD,
  `colecovision.rom`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin`
  for Channel F. The export names the ones missing. It never makes a `MUOS\bios` folder, because on
  a second card that would hide the first card's BIOS files.
- **MAME 2003-Plus** games go to `ROMS\MAME`, which muOS starts with FinalBurn Neo by default. Change
  it once: highlight the folder, press **X**, then **Core**, **Arcade**, **MAME 2003-Plus**, **Directory**.
- Saturn, Dreamcast, PSP and Nintendo 64 games are copied for every muOS handheld, but the smaller
  ones run them slowly or not at all: untick those systems for them. Nintendo 3DS runs only on the
  RG Vita Pro.
- **Over Wi-Fi**: turn on **Configuration > Connectivity > Web Services > Secure File Transfer** on
  the handheld. Add it on the **Servers** tab with port `2022`, user and password `muos`, and as its
  folder `/Primary Storage` (the first card) or `/Secondary Storage` (the second).

#### BananaOS

Pick the card itself (the `BANANA` drive, with `roms` and `bios` on it), not its `roms` folder. A second
card works too: games go to its own `roms` folder.

- **Famicom Disk System** games in your NES folder go to `roms\fds`, as BananaOS keeps them apart. The
  export looks inside each NES zip to find them, which takes a while for thousands of games.
- **BIOS files** go in `bios` on the first card: `disksys.rom` for Famicom Disk System, `syscard3.pce` for
  TurboGrafx-CD, `lynxboot.img`, `colecovision.rom`, and `exec.bin` and `grom.bin` for Intellivision. The
  export names the ones missing.
- **Games on several discs** are listed once as the game and once per disc. Start the one without a disc
  number.
- BananaOS runs arcade games with FinalBurn Neo only, so MAME 2003-Plus games are left out.
- **Over Wi-Fi**: turn on **Settings > Network > File sharing** with a name and a password. Add the handheld
  on the **Servers** tab with port `22`, that name and password (`banana` and `linux` unless you changed
  them), and as its folder `/banana` (the first card) or `/sd2` (the second).

#### AmberELEC

Pick the games card itself: the drive named `STORAGE`, whose top level holds `nes`, `snes`, `bios` and
so on. Start the handheld with the card once first, so AmberELEC has made its folders.

- **Box art** needs an entry in each system's `gamelist.xml`, so the export adds one for every game with a
  picture. Everything already in that file stays, and a game that has a picture there keeps it. Restart
  AmberELEC to see the art, or choose **Game settings > Update gamelists**.
- **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`,
  `wonderswan` and `ngp`, as AmberELEC keeps them apart from `nes`, `wonderswancolor` and `ngpc`. The export
  looks inside each zip to find them, which takes a while for thousands of games.
- **BIOS files** go in `bios`: `disksys.rom` for Famicom Disk System, `syscard3.pce` for TurboGrafx-CD,
  `lynxboot.img`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin` for Channel F.
  ColecoVision needs the `Machines` and `Databases` folders of the emulator blueMSX. The export names the
  ones missing.
- **Games on several discs** are listed once as the game and once per disc. Start the one without a disc
  number. Saturn games are listed only by disc.
- **Over Wi-Fi**: add the handheld on the **Servers** tab with port `22`, user `root`, password `amberelec`
  (`351elec` on older installs), and as its folder `/storage/roms`.

#### Knulli

Pick the drive that holds `roms` and `bios`: the one named `SHARE` on a handheld with one card, or the
second card if you told Knulli to keep its games there. Knulli reads only one of the two. Windows also
shows a small drive named `KNULLI`: that one only starts the handheld, and games don't go there. Start the
handheld with the card once first, so Knulli has made its folders. Windows can read the card only when it
is formatted as exFAT; with ext4, copy over Wi-Fi.

- **Box art** needs an entry in each system's `gamelist.xml`, so the export adds one for every game with a
  picture. Everything already in that file stays, and a game that has a picture there keeps it. Restart
  Knulli to see the art, or choose **Game settings > Update gamelists**.
- **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`,
  `wswan` and `ngp`, as Knulli keeps them apart from `nes`, `wswanc` and `ngpc`. The export looks inside
  each zip to find them, which takes a while for thousands of games.
- **Systems your handheld can't run**: Knulli makes a folder for each system it has an emulator for, and
  smaller handhelds have none for PlayStation 2 or 3DS, for example. The export names the systems without
  a folder; untick them under **Systems and rules...** to save space.
- **BIOS files** go in `bios`: `disksys.rom` for Famicom Disk System, `syscard3.pce` for TurboGrafx-CD,
  `lynxboot.img`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin` for Channel F.
  The export names the ones missing. On the handheld, **Game settings > Missing BIOS check** lists all of them.
- **Over Wi-Fi**: turn on **SSH** under **System settings > Services**. Then add the handheld on the
  **Servers** tab with port `22`, user `root`, password `linux` (or your own: **System settings >
  Security**), and as its folder `/userdata`.

## Loading a new collection (Nintendo 64, TurboGrafx-16)

Both systems are ready: databases, genres, cover art, missing lists and export
folders. Their curated folders are `<target>\Nintendo 64` and
`<target>\TurboGrafx-16` (SuperGrafx games go there too, tagged
"(SuperGrafx)").

1. The sources are set to your sets, in your game sets folder: `ALL N64 ROMS and EMUs\n64\ROMS.7z` and,
   from `PCERen`, the USA, Japan, Hacks, translation and PD archives (not
   BadDumps, OverDumps, Trained or SoundRips). Change them in `Clean-Roms.ps1`'s
   `$Systems`, or add another with `-Source`. Loose ROMs, zips, or
   one big zip/7z/rar archive all work. N64 ROMs in any byte order (`.z64`,
   `.v64`, `.n64`) and PC Engine ROMs with copier headers are recognised.
2. Check the plan, then build:
   ```powershell
   .\Clean-Roms.ps1 -Only N64 -DropAll                 # dry run: reports\N64.csv
   .\Clean-Roms.ps1 -Only N64 -DropAll -Mode Copy
   .\Get-CoverArt.ps1 -Only N64
   .\Find-MissingGames.ps1 -Only N64 -DropAll
   ```
   ```sh
   py romtools.py clean-roms --only N64 --drop-all                # dry run: reports/N64.csv
   py romtools.py clean-roms --only N64 --drop-all --mode copy
   py romtools.py cover-art --only N64
   py romtools.py find-missing --only N64 --drop-all
   ```
   The same with `PCE`.

ROMs are copied as they are (byte order included); every emulator here reads
all three N64 formats.

### Generic export

For a card or front end that isn't one of the devices above. `-Device Generic`
looks up to three folders deep on `-Destination` for folders named after
systems in any of the usual ways (`nes`, `FC`, `Game Boy`, `psx`,
`Nintendo - Game Boy`...), takes the folder holding most of them as the games
folder, and then:

- copies each system into the folder it found for it, or a new one named the
  way the others are (Batocera's names in `roms` when nothing is there yet);
- leaves ROMs zipped, or unzips them when the folders found hold plain ROMs;
- unpacks disc games to a `.chd` per disc, or to a folder per game when the
  folders found hold `.cue` files (or chdman isn't there);
- puts box art in the picture folder the system folders already use (`Imgs`,
  `boxart`, `covers`, `images`, `media` or `box2dfront`), or none.

The first time, it lists all that and asks before copying anything (in the
window, a box with **Go ahead**). Then it saves those choices as a profile
under a name you can change, in `export-profiles.json` in
[your own files](#your-own-files). Later exports to the same place use the profile without
asking, and in the window each profile is in the device list as
**Generic: <name>**. `-NoPrompt` (the window's **Generic: don't ask**) skips
the question and goes with the best guess. If the plan says the card looks
like Onion, MustardOS, BananaOS, AmberELEC, Knulli, RetroArch, RetroPie, Batocera or a Pocket, that device's own
option fits it exactly and is the better choice.

To save space, or when your front end doesn't show box art, untick **Cover
art** in the window (`-NoArt`): no art is downloaded, not even for games you
add, and none is copied to the device.

## More systems

WonderSwan Color, Nintendo DS, Nintendo 3DS, PSP, Atari Lynx, Atari 2600, Game Gear,
Master System, SG-1000, Atari 7800, ColecoVision, Intellivision, Channel F,
Pokemon Mini, Commodore 64 and TurboGrafx-CD. For arcade games, see [Arcade](#arcade-finalburn-neo-and-mame-2003-plus).


- **WonderSwan Color** (`WSC`, folder `WonderSwan Color`): reads
  `Bandai - WonderSwan Color [95 ROMs]` in your game sets folder. Original (black and white)
  WonderSwan games belong in the same folder, as the Color plays them; they
  count in its missing list too. No-Intro's WonderWitch titles (programs made
  with Bandai's own homebrew kit) count as homebrew, so `-DropHomebrew` leaves
  them out. Exports to Onion's `Roms\WS` and the Pocket's
  `Assets\wonderswan\common` (which also needs the `bw.rom` and `color.rom`
  BIOS files).
- **Nintendo DS** (`NDS`, folder `Nintendo DS`): identified against No-Intro's
  decrypted DS set, the usual dump format (encrypted dumps are kept by name).
  No set is listed yet: add a line such as `NDS E:\DS` to `sources.txt` (read
  by both versions), use `-Source` with `-Only NDS`, or let Sort-Sources find
  them. Games are zipped like the rest; Onion's DraStic (`Roms\NDS`)
  reads zips, and for the Pocket (`Assets\nds\common`) they are unzipped.
- **Nintendo 3DS** (`3DS`, folder `Nintendo 3DS`): cartridge dumps (`.3ds`,
  also called `.cci`), identified against No-Intro's decrypted 3DS and New 3DS
  sets. Reads `Nintendo 3DS` in your game sets folder (a `.7z` per game is
  fine). Games are kept **unzipped**, as `<name>.3ds`: 3DS emulators (Azahar,
  Citra, RetroArch's Citra core) can't open zips, and a game is up to 4 GB.
  A dump trimmed of its unused end is recognised too. **Encrypted** dumps (as
  they come off a cartridge) are left out, and the report says
  `encrypted ...: decrypt it first`: no emulator plays them; GodMode9 on a 3DS
  decrypts them. `.cia` files (installable titles) are listed as not handled
  yet. Exports go to RetroArch (`Nintendo - Nintendo 3DS` playlist), RetroPie
  and Batocera (`3ds`); Onion and the Pocket have no 3DS emulator. Add ROM
  hacks does not patch 3DS games yet.
- **PSP** (`PSP`, folder `PlayStation Portable`): a disc system, built by
  Clean-Discs against Redump's PSP database. A game can be an `.iso` (or a
  zip/7z/rar holding one), identified by checksum; or a `.cso` (compressed),
  identified by name and kept as `.cso`. Sort-Sources and Import-Links also
  recognise a PSP `.iso` by its disc header, and any `.cso`. No set is listed
  yet: add a line such as `PSP E:\PSP` to `sources.txt`, or use `-Source` with
  `-Only PSP`. Each game is one zip holding its `.iso`; PPSSPP (the PSP
  emulator) needs the `.iso` unzipped. Neither device runs PSP.
- **Atari Lynx** (`LYNX`, folder `Atari Lynx`): identified against No-Intro's
  headerless LYX set, which lists the commercial games, then its LNX set
  (mostly aftermarket games). A `.lnx` file, which carries a 64-byte `LYNX`
  header, is also checked without the header, so `.lnx` and `.lyx` copies of a
  game both match; each keeps its own extension. No set is listed yet: add a
  line such as `LYNX E:\Lynx` to `sources.txt`, use `-Source` with
  `-Only LYNX`, or let Sort-Sources find them (by `.lnx`/`.lyx`). Exports to
  Onion's `Roms\LYNX`, RetroArch, RetroPie (`atarilynx`) and Batocera
  (`lynx`), and the Pocket's `Assets\lynx\common` (the community Lynx core);
  most Lynx emulators, the Pocket's included, need the `lynxboot.img` BIOS.
- **Atari 2600** (`A2600`, folder `Atari 2600`): identified against No-Intro's
  Atari 2600 set; games are `.a26` files (zipped like the rest). Besides the
  usual rules, tech demos (titles with "Demo") and single chips of a cartridge
  dumped in pieces (`(Chip 1 of 2)`) are left out, as neither plays as a game.
  No set is listed yet: add a line such as `A2600 E:\2600` to `sources.txt`
  (a `.zip` or `.rar` of the set works too), or use `-Source` with
  `-Only A2600`. Exports to Onion's `Roms\ATARI`, RetroArch, RetroPie and
  Batocera (`atari2600`), and the Pocket's `Assets\2600\common` (the
  community 2600 core works out the cartridge type itself).
- **Game Gear** (`GG`, folder `Game Gear`): identified against No-Intro's Game
  Gear set; games are `.gg` files. Reads `gg_20240312\GG.zip` in your sets
  folder (add others to `sources.txt` as `GG <folder>`). Exports to Onion's
  `Roms\GG`, the Pocket's `Assets\gg\common`, RetroArch, RetroPie and
  Batocera (`gamegear`).
- **Master System** (`SMS`, folder `Master System`): identified against
  No-Intro's Master System / Mark III set; games are `.sms` files. No set is
  listed yet: add a line such as `SMS E:\Master System` to `sources.txt`, use
  `-Source` with `-Only SMS`, or let Sort-Sources find them. Exports to Onion's
  `Roms\MS`, the Pocket's `Assets\sms\common`, RetroArch, RetroPie and
  Batocera (`mastersystem`).
- **SG-1000** (`SG1000`, folder `SG-1000`): identified against No-Intro's
  SG-1000 / SC-3000 set; games are `.sg` files, and the SC-3000 computer's
  cartridges `.sc` (each keeps its extension). No set is listed yet: add a line
  such as `SG1000 E:\SG-1000` to `sources.txt`, use `-Source` with
  `-Only SG1000`, or let Sort-Sources find them. Exports to Onion's
  `Roms\SEGASGONE`, the Pocket's `Assets\sg1000\common`, RetroArch, RetroPie
  (`sg-1000`) and Batocera (`sg1000`). No-Intro's `.sc` files are all SC-3000
  programs, left out like other programs unless you keep them; Onion's and the
  Pocket's SG-1000 emulators can't load `.sc`, so the export leaves them out
  there and says which.
- **Atari 7800** (`A7800`, folder `Atari 7800`): identified against No-Intro's
  headerless 7800 set (`.bin`, every game), then its headered `.a78` set. A
  file with the 128-byte `ATARI7800` header is also checked without it, so
  both kinds match; each keeps its own extension and header. When you have
  both kinds of the same game, the headered `.a78` is kept: every 7800
  emulator reads it, while a few (the older Spiritualized Pocket core) read
  nothing else.
  Exports to Onion's `Roms\SEVENTYEIGHTHUNDRED`, the Pocket's
  `Assets\7800\common`, RetroArch, RetroPie and Batocera (`atari7800`).
- **ColecoVision** (`COLECO`, folder `ColecoVision`): No-Intro's set (`.col`).
  Exports to Onion's `Roms\COLECO`, the Pocket's `Assets\coleco\common`,
  RetroArch, RetroPie (`coleco`) and Batocera (`colecovision`). Every
  ColecoVision emulator needs the `coleco.bin` BIOS (the Pocket's in
  `Assets\coleco\Spiritualized.Coleco`).
- **Intellivision** (`INTV`, folder `Intellivision`): No-Intro's set (mostly
  `.int`, some `.bin` and `.rom`; each keeps its extension). Exports to Onion's
  `Roms\INTELLIVISION`, the Pocket's `Assets\intv\common` (Miasmark's core,
  which needs `exec.bin` and `grom.bin`; the older Spiritualized core only
  loads `.intv` files), RetroArch,
  RetroPie and Batocera (`intellivision`).
- **Channel F** (`CHANF`, folder `Channel F`): No-Intro's set (`.bin`).
  Exports to Onion's `Roms\FAIRCHILD`, the Pocket's `Assets\channel_f\common`
  (needs `cfbios.bin`), RetroArch, RetroPie and Batocera (`channelf`).
- **Pokemon Mini** (`POKEMINI`, folder `Pokemon Mini`): No-Intro's set
  (`.min`). No genre list exists for it, so the genre rules only catch it by
  title words. Exports to Onion's `Roms\POKE`, the Pocket's
  `Assets\poke_mini\common`, RetroArch, RetroPie and Batocera (`pokemini`).
- None of these five has a set listed by default: add a line such as
  `COLECO E:\ColecoVision` to `sources.txt`, use `-Source` with `-Only`, or
  let Sort-Sources find them.
- **Commodore 64** (`C64`, folder `Commodore 64`): cartridge games (`.crt`),
  identified against No-Intro's Commodore 64 set. Reads
  `commodore-64-romset-us` in your sets folder. Programs (utilities, freezer
  and cheat cartridges) and BIOS files are left out. Exports to Onion's
  `Roms\COMMODORE`, RetroArch, RetroPie and Batocera (`c64`), and the
  Pocket's `Assets\c64\common` (the community C64 core loads cartridges).
  Disk and tape images (`.d64`, `.t64`, `.tap`) are not read yet.
- **Virtual Boy** (`VB`, folder `Virtual Boy`): identified against No-Intro's
  Virtual Boy set; games are `.vb` files. No set is listed yet: add a line such
  as `VB E:\Virtual Boy` to `sources.txt`, or use `-Source` with `-Only VB`.
  Exports to Onion's `Roms\VB`, RetroArch, RetroPie and Batocera
  (`virtualboy`), and the Pocket's `Assets\virtualboy\common`.
- **Neo Geo Pocket and Pocket Color** (`NGP`, folder `Neo Geo Pocket`):
  identified against No-Intro's Neo Geo Pocket Color set, then the original
  Pocket's; games are `.ngc` and `.ngp` files (the Color plays both). No set is
  listed yet: add a line such as `NGP E:\Neo Geo Pocket` to `sources.txt`, or
  use `-Source` with `-Only NGP`. Exports to Onion's `Roms\NGP`, RetroArch,
  RetroPie and Batocera (`ngpc`), and the Pocket's `Assets\ngpc\common`
  (`boot0.rom` and `boot1.rom` are optional there).
- **Neo Geo** (the arcade and home console, MVS and AES): built with the arcade
  games by Clean-Arcade (see [Arcade](#arcade-finalburn-neo-and-mame-2003-plus)).
  Games are rebuilt by checksum, so sets renamed with long names
  (`artoffighting1.zip`) are found too and come out under FinalBurn Neo's
  names (`aof.zip`), with `neogeo.zip` beside them. Add their folder as an
  `ARCADE` line in `sources.txt`.
- **TurboGrafx-CD / PC Engine CD** (`PCECD`, folder `TurboGrafx-CD`): a disc
  system, built by Clean-Discs against Redump's PC Engine CD database. A game is
  a `.cue` with its tracks (or a zip/7z/rar holding them), or a `.chd`.
  Sort-Sources tells one by the `PC Engine CD-ROM SYSTEM` mark on its data
  track (usually the second, after an audio warning), even when Redump doesn't
  list it. No set is listed yet: add a line such as `PCECD E:\PCE CD` to
  `sources.txt`, or use `-Source` with `-Only PCECD`. Exports unpacked (see
  [Disc games on a device](#disc-games-on-a-device)) to Onion's `Roms\PCECD`,
  RetroArch, RetroPie (`pcengine`) and Batocera (`pcenginecd`); every emulator
  needs the `syscard3.pce` BIOS. The Pocket's `Assets\pcecd\common` gets them
  too: see [Disc games on the Analogue Pocket](#disc-games-on-the-analogue-pocket).

## The window

To open it: double-click `powershell\Start-RomGui.cmd`, or run
`powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1`. For a desktop
shortcut with Kid's face as its icon, run that once with `-CreateShortcut`.

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1
```
```sh
py romtools.py gui                     # or double-click python\romtools-gui.pyw
py romtools.py gui --create-shortcut   # desktop shortcut (Windows)
```

The Python window has the same tabs and buttons.

Background music (`assets\music.mp3`: "Famicom Connection" by Sabrepulse; swap
in any mp3 of that name) plays on a loop while the window is open. Rest the
mouse on the music button to see the track. **Mute** (top right) turns it off, and the
window remembers that next time. The Python version uses Windows' own player;
on macOS `afplay`, on Linux `ffplay`, `mpv`, `mpg123` or `cvlc` if one is
installed, else it stays quiet.

The Kid Chameleon poster (``assets\kc_1.jpg``; swap in any image of that name and the window takes its shape) with the menu beside it. Tabs:

- **Collection**: *Sources to scan* (folders of games of any systems; sorted
  into `<first folder>\_rom-workspace` and remembered), with the folders of your
  `sources.txt` listed below them in grey (red: not there now; **Sources
  file...** opens it), *Target* (it tells you whether it found a collection
  there to add to, or will build a new one), *What a run does* (build, homebrew,
  cover art, missing lists) and the *Systems* to do.
- **Rules**: every `-Drop` switch (rest the mouse on one for its command-line
  name), **Also delete left-out games already in the target** (`-DeleteLeftOut`, in red
  because it removes files; off by default) and your `-KeepTitle` exceptions.
  **Skipped games...** opens the [list window](#ticking-games-in-a-list) on the
  games left out for their kind, to pick exceptions.
- **Regions**: tick the regions you want; the ticked ones move to the top, where
  **Up** and **Down** order them. The first is preferred.
- **Add games**: progress per system since your first missing list, and
  **Choose games to add...**, the [list window](#ticking-games-in-a-list) on a
  system's missing games. **Open a list as a file...** opens the CSV itself.
  Below, for games you got: your acquired-games folder, **Add acquired games
  now** (a quick run that only adds them) and **Add ROM hacks...**, which scans a
  patch, an archive or a folder of them and shows what it found, to tick and add
  (see [Adding ROM hacks](#adding-rom-hacks)).
- **Devices**: copies your collection to a handheld's card or an emulator's
  folder (Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, RetroArch, RetroPie, Batocera, or Generic and your saved
  [Generic profiles](#generic-export)). **Plan export** shows what would be
  copied, **Export now** copies it without a full run, and a tick box does it at
  the end of every run. Your [saved devices](#saved-devices),
  **[Pick games...](#picking-the-games-for-a-device)**,
  **[Systems and rules...](#systems-and-rules-for-a-device)** and
  **[Over Wi-Fi...](#exporting-over-wi-fi)** are here too.
- **Top games** (*experimental, needs internet*): a separate collection of
  only the best-rated games of each system, in a folder you don't mind having
  cleared and rebuilt. **Rated games...** shows a table of each system: its
  rated games and, from the last plan, how many were ranked and how many can
  be kept, to help choose how many to ask for. **Leave out...** chooses what is never ranked
  (educational and casino games, homebrew...) and the vote minimum.
  **Rating keys...** explains the optional free keys (with links) and saves
  them. See [Top games (experimental)](#top-games-experimental).
- **Servers**: push to, pull from and connect to your own servers, and host your
  collection for your own devices.
- **Settings**: temporary folder, the folder holding your game sets, **Don't zip
  cartridge ROMs** (`-NoZip`), when to download the game databases again, the
  update question, and **Reset window settings...**. The Python window also has
  **Work on at once**, **Keep unpacked sets** and **Faster disc zips** (see
  [Faster builds](#faster-builds-python-only)).
- **Log**: the output of the run, with the exact command at the top. **Wrap lines** folds long
  lines in every log window; without it, scroll sideways with the bar at the bottom.

The pencil button (**✎**, in the poster's bottom corner; or right-click the
poster) puts your own picture on that side of the window: **Choose a
picture...** takes a PNG, JPG, GIF, BMP or TIFF, fitted to the poster's space
with its own shape kept, so the menu never moves. A copy is kept as
`custom-picture.png` in [your own files](#your-own-files), so moving or
deleting the original doesn't matter. **Kid-Boffo's poster (default)** brings
the kid back. The window's icon is always the kid. The Python window reads
PNG and GIF on its own (on Windows also JPG and BMP, converted for it), and
fits them in whole steps; with Pillow (`pip install pillow`) it reads every
format and fits them exactly.

While something runs, a bar and the line under the buttons show the elapsed
time, the step and what it is doing (for example `GBA: identified 400 of 946
files`); it says "still working" if a step has been quiet for a while, as
unpacking a big archive can be. Short waits (the wipe preview, the update check)
show a small Working window.

**Plan** is a dry run, **Run** does it (asking about updates first, once a day at most), **Stop**
stops it, **Wipe target...** removes only what these scripts made in the target
after showing you what would go; a tick box there also removes the scan workspaces.
The Devices, Top games and Servers tabs have buttons of their own, so only **Stop** stays there. **Check for updates** (top right) gets the
newest version of the tools from GitHub with `git pull`. If you aren't signed in
to GitHub it asks whether to sign in (Git Credential Manager opens the sign-in)
or skip; other problems (no network, local changes) are explained and nothing
stops. Saying yes to the update question before **Run** goes through the same
steps. Your choices are saved in `gui-settings.json` in
[your own files](#your-own-files); **Reset window settings...** on the Settings tab
puts them all back to the defaults (keeping a copy).

### Ticking games in a list

Instead of editing the CSV files, the window can show a system's games as a
list to tick:

| Opened with | Shows | A tick means |
| --- | --- | --- |
| **On this device...** (Devices tab) | Every game for the device, on it or not, and those only there. | A left-out game becomes an exception of that device. See [What is on a device](#what-is-on-a-device). |
| **Pick games...** (Devices tab) | The games in a system folder of your collection, the ones an export copies. | The game goes to the device when you export. See [Picking the games for a device](#picking-the-games-for-a-device). |
| **Choose games to add...** (Add games tab) | The system's missing games (`_missing games.csv`). | The game is marked `X` in its **Manually Acquired** column, with today's date in **Marked on**. When its file is in an acquired folder (or, with the tick box on the Add games tab, in your full sets), **Add acquired games now** adds it. The **Where** column says whether your sets have it (*In your sets*) or you must find one (*Get a copy first*). After saving new ticks the window offers to run that straight away. |
| **Skipped games...** (Rules tab) | The games left out for their kind (board, puzzle, quiz, racing, learning, sports, multi-pack): the ones in your sets (from `_cleanup report.csv`) and the ones you don't have (`_missing games (skipped).csv`): the **You have it?** column says *In your sets* or *Get a copy first*. Other reasons (bad dumps, other versions, the `-Drop` switches for hacks, unlicensed games and so on) are not listed: an exception doesn't override them. A game your exceptions keep that you don't have yet stays listed (*on your exceptions list: get a copy to add it*), so you can untick it. Games no rule skips are in the Missing games list, not here. | The title goes into your exceptions file, the same as `-KeepTitle`, so it applies to every system. From the next run the game is kept: added to the folder if it is in your sets, listed as missing if not. Unticking takes the title back out. |

- **Search** narrows the list as you type, word by word, across the name,
  region, type and reason (`mario japan`). Your ticks stay as they are while
  you search. The row you were on stays selected, and clearing the search
  (**x** or Esc) brings you back to it in the full list.
- The filters show one type (licensed, unlicensed, homebrew; or in your sets /
  missing) and ticked or unticked games. **Tick shown** / **Untick shown** act
  on what the search and filters show. Click a column heading to sort by it.
- Keys: Ctrl+F goes to the search box, Down or Enter from there into the list,
  Space ticks the selected rows.
- Nothing is written until you press **Save**. Switching system or closing
  with unsaved ticks asks first. If the file is open in a spreadsheet, close it
  there and save again.
- Exceptions match whole words in any name, so ticking a game called
  *Baseball* also keeps every other game with *Baseball* in its name. The
  window tells you when a tick does that. A game kept by a wider exception
  you wrote yourself shows ticked and greyed out; change that one in the file
  (**Open file** on the Rules tab).

## Sorting any folder of games

```powershell
.\Sort-Sources.ps1 -Path "E:\Old ROM dump" -Plan     # which system is each file?
.\Sort-Sources.ps1 -Path "E:\Old ROM dump"           # build the workspace, record it as a source
.\Update-Collection.ps1 -DropAll                     # build / update the collection from it
```

```sh
py romtools.py sort-sources --path "E:\Old ROM dump" --plan
py romtools.py sort-sources --path "E:\Old ROM dump"
py romtools.py update --drop-all
```

Files are identified by checksum (No-Intro and Redump), else by file type.
The workspace holds hard links, so it takes no space and your files stay put
(on a drive without hard links, such as exFAT, they are copied). Archives
mixing systems, zips holding many games, and ROM packs burned to an `.iso`
(folders of zipped games rather than a game disc) are unpacked into it. Bad dumps,
overdumps, trainers, sound rips and emulators in GoodTools sets are skipped.
Files in a GoodTools *NonGood* set (`NonGoodNES` and the like: the files
GoodTools could not identify, mostly unlabelled hacks, translations and pirate
carts) are kept only when No-Intro knows them by checksum.
The recorded folders are in `sources.txt` (personal); `-Forget` removes them.

**Keep the workspace.** It holds your sorted games, including every game
unpacked from a multi-game pack, so making it again means sorting (and
unpacking) everything again: hours, for big packs. On NTFS most of it is hard
links that take no extra space, but moving it to another drive turns the links
into copies. Each sort leaves a `_READ ME.txt` in it saying what it is, and a
`_sources.txt` with a copy of its lines of your sources file.

**Moved it, or set up a fresh copy of the tools?** Your sources file still
points at the old place (or is gone), and the builds would quietly miss those
games (they warn about each folder not found). Record the workspace again in
seconds, without sorting anything:

```powershell
.\Sort-Sources.ps1 -Path "F:\ROM dump" -Reconnect
```

```sh
py romtools.py sort-sources --path "F:\ROM dump" --reconnect
```

or pick the folder in *Sources to scan* and press **Reconnect**. It records the
workspace's system folders, and moves any other entries that pointed to the old
place of that folder (`C:\Downloads\ROM dump\Nintendo DS` becomes
`F:\ROM dump\Nintendo DS` when that exists).

**After the first sort, you don't need to keep the folder in *Sources to scan*.**
Each run with it there sorts it again, which for big packs takes hours. Its
workspace stays recorded, so the builds keep using it; add the folder back only
when its contents change.

## Without internet

**Top games (experimental)** still needs internet to build (cover art) and
for the IGDB and RAWG ratings, but its LaunchBox ratings ship in `dat-seed`
too. See [Top games (experimental)](#top-games-experimental).

The scripts download their game databases (No-Intro, Redump, genres) and
refresh them every 30 days. A copy ships with the tools in `dat-seed`, so a
first run works offline: a database that is missing and can't be downloaded is
copied from there, with a note saying how old it is. When a refresh fails (no
internet, a site down), the scripts warn once and carry on with the copy they
have. Only cover art, homebrew and links need the internet.

To keep the shipped copy current (whoever pushes updates):

```powershell
.\Update-DatSeed.ps1                # copy the newest downloaded databases into dat-seed
.\Update-DatSeed.ps1 -InstallHook   # once: every git push checks dat-seed first
```

```sh
py romtools.py dat-seed
py romtools.py dat-seed --install-hook
```

With the hook, a push stops and says so when `dat-seed` is out of date or not
committed (`git add tools/roms/dat-seed`, commit, push again). It never
downloads anything, so a push never waits on a website.

## Arcade (FinalBurn Neo and MAME 2003-Plus)

Arcade games only run on the emulator version their files were made for. So
`Clean-Arcade.ps1` (`clean-arcade`) rebuilds them by checksum from whatever MAME
sets you have, of any version, for the two arcade emulators that handhelds and
RetroArch run well:

| Folder | Emulator |
|---|---|
| `<target>\Arcade\FBNeo` | FinalBurn Neo |
| `<target>\Arcade\MAME 2003-Plus` | MAME 2003-Plus (with its sound samples in `samples`) |

```powershell
.\Clean-Arcade.ps1 -DropAll                 # plan: reports\ARCADE.csv says what would be built and why
.\Clean-Arcade.ps1 -DropAll -Mode Copy      # build the Arcade folder
.\Clean-Arcade.ps1 -DropAll -Mode Add       # add games from sets you added since
```
```sh
py romtools.py clean-arcade --drop-all
py romtools.py clean-arcade --drop-all --mode copy
```

- **One emulator per game, never both.** FinalBurn Neo when it runs the game
  and every file it needs was found; else MAME 2003-Plus. Vector games, and
  games FinalBurn Neo marks imperfect or without sound, prefer MAME 2003-Plus.
- **One version per game**: the official release in your best region.
  Bootlegs are skipped when the real game is there (`-DropUnlicensed` leaves
  them all out).
- **Short names stay** (`sf2.zip`): the emulators and front ends need them.
  Export shows the full titles in RetroArch playlists and Onion's game list.
- **BIOS sets** (`neogeo.zip`, `pgm.zip`...) are built next to the games that
  need them.
- **Left out**: games neither emulator runs well, games missing files (the
  report says which), games that need a CHD disk image, non-games (utilities,
  electromechanical machines), and what your rules leave out. Genres come
  from MAME 2003-Plus's `catver.ini`: casino and mahjong count as Board; light
  gun, whac-a-mole, dance and drum cabinets as Hardware.
- **Sources**: lines starting `ARCADE` in `sources.txt` (folders of zips, or a
  `.rar`/`.7z`/`.iso` of them, unpacked to the workspace once), for example
  `ARCADE E:\Mame.rar`; `-Source` for one run; and an `Arcade` folder in your
  acquired folders. There is no default set folder for arcade.
- **The rest of the tools**: Update builds it (Arcade is in the window's
  Systems list), Get-CoverArt fetches art (`-Only ARCADE`), and the wipe
  removes it. Arcade has no missing-games list, as there is no list of
  "released" arcade games to compare with.
- **On a device**: Export copies FinalBurn Neo games to Onion's `Roms\FBNEO`,
  RetroArch's `FBNeo - Arcade Games`, RetroPie's `fba` and Batocera's
  `fbneo`; MAME 2003-Plus games to `Roms\ARCADE`, `MAME 2003-Plus`,
  `mame-libretro` and `mame`. The samples go to the device's BIOS or system
  folder (`mame2003-plus\samples`). Zips are never unpacked. Batocera's `mame`
  and RetroPie's `mame-libretro` start a different MAME by default: Export
  prints how to switch them to MAME 2003-Plus once.

## Starting fresh

```powershell
.\Remove-Collection.ps1 -Plan              # what a wipe of the target would delete
.\Remove-Collection.ps1 -Only N64,PCE      # wipe two systems (asks first)
```

```sh
py romtools.py wipe --plan
py romtools.py wipe --only N64,PCE
```

Only folders with a `_cleanup report.csv` are touched, and in them only the
games listed there, the [ROM hacks you added](#adding-rom-hacks) (listed in
`_hacks.csv`), their cover art, `.m3u` playlists and our CSV files.
Anything else stays (and is listed). `-Workspaces` also removes the
Sort-Sources workspaces.

## Disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD)

`Clean-Discs.ps1` does for disc games what `Clean-Roms.ps1` does for cartridges,
with the same switches (`-Mode Plan|Copy|Add`, `-Only PS2,DC`, `-Source`,
`-Region`, `-RegionOrder`, the `-Drop` switches, `-KeepTitle`, the database
options). Systems: `PS1`, `PS2`, `PSP`, `SAT` (Saturn), `DC`, `PCECD` (TurboGrafx-CD).

1. Put the games in `Playstation`, `PS2 ROMs` and `Dreamcast ROMs` in your game sets folder (or `-Source`). A game
   can be a zip/7z/rar, a `.cue` or `.gdi` with its track files, an `.iso`, a
   `.chd`, (PSP) a `.cso`, (Dreamcast) a `.cdi`, or an older image: `.nrg` (Nero), `.mds` + `.mdf`
   (Alcohol 120%) or `.ccd` + `.img` (CloneCD); loose or in folders. PSP, Saturn and TurboGrafx-CD
   have no default folder yet (see [More systems](#more-systems)):
   add one with `-Source` or `Sort-Sources.ps1`. Sort-Sources (and Import-Links,
   for an `.iso`) tell a Saturn disc by the `SEGA SEGASATURN` mark at its start,
   even when it is not in Redump; a PSP `.iso` by its `PSP GAME` header; a
   TurboGrafx-CD by the `PC Engine CD-ROM SYSTEM` mark on its data track.
2. Check the plan, then build:
   ```powershell
   .\Clean-Discs.ps1 -Only PS2 -DropAll                 # dry run: reports\PS2.csv
   .\Clean-Discs.ps1 -Only PS2 -DropAll -Mode Copy
   .\Get-CoverArt.ps1 -Only PS2
   .\Find-MissingGames.ps1 -Only PS2 -DropAll
   ```
   ```sh
   py romtools.py clean-discs --only PS2 --drop-all                # dry run: reports/PS2.csv
   py romtools.py clean-discs --only PS2 --drop-all --mode copy
   py romtools.py cover-art --only PS2
   py romtools.py find-missing --only PS2 --drop-all
   ```

- Games are identified by the checksums of their tracks against the
  [Redump](http://redump.org) databases (downloaded and refreshed like the
  others), `.chd` files and older images by name. Names from older sets are
  matched loosely: "OutRun" finds "Sega Ages - OutRun", "Discworld 2" finds
  "Discworld II - ...", and tags like `(US)`, `(EUR)` and `(JAP)` give the
  region. A game whose region Redump doesn't list is kept under its own name
  (reason `not in Redump`), not filed as another region's release.
- `.nrg`, `.mds` and `.ccd` images are turned into a `.cue` with one `.bin` per
  track when the game is built (emulators and chdman don't read them). Tracks
  are written as stored: data kept as 2048-byte sectors becomes `MODE1/2048`,
  subchannel data is dropped and byte-swapped CD audio is put right. An archive
  holding several discs (`DISK1.nrg`, `DISK2.nrg`...) becomes one game with
  `(Disc 1)`, `(Disc 2)`... and an `.m3u`.
- A Dreamcast `.cdi` (DiscJuggler) goes in the game's zip as it is: Flycast,
  Redream and the like read it, and a `.cue` can't hold its two sessions properly.
  It is checked first (whole, and a Dreamcast disc). Redump lists no `.cdi`, so one is
  never taken for the official release: an official disc of the same game wins,
  and a `.cdi` is kept for homebrew, prototypes, translations and games you have no
  other disc of. Several in one archive (`CD1.cdi`, `CD2.cdi`...) become one game.
- An English fan translation, told by its name (`(T)`, `[T+Eng]`, `(English v1.0)`),
  is kept as `Game (Translated)` when the game has no official English version;
  `-DropTranslations` keeps the original instead. `-DropHomebrew` leaves out
  `(Homebrew)`, `(Indie)`, `(Aftermarket)` and `(PD)` discs.
- Not games, so skipped: a folder holding a program (`.exe`/`.dll`), such as
  an emulator shipped with a set along with its BIOS, saves and states;
  `.bin`/`.img`/`.iso` files up to 2 MB (BIOS dumps and saves); archives with
  no disc image inside (a video, a text guide, a tool) or holding an emulator;
  BIOS packs; boot and swap discs for real consoles.
- Every curated game is one `.zip` holding all its files: the `.cue`/`.gdi`
  and tracks (renamed after the game, the `.cue`/`.gdi` rewritten to match) or
  the `.iso` or `.cdi`. A multi-disc game has all its discs in its one zip, with an `.m3u`
  playlist. Zips are tested before they are kept. A game you only have as
  `.chd` stays `.chd`; when you have both, the zip-able copy is used.
- One version per game by region, released over preproduction, latest
  revision. Demos, coverdiscs, applications, videos and add-ons are left out.
  Preproduction discs are kept only when nothing else exists (`-DropPrototypes`
  leaves them out).
- Redump has no genres, so the `-Drop` category switches go by title words
  (plus Redump's Educational category). Check `_missing games (skipped).csv`
  and use `-KeepTitle` for anything wrongly left out.

## Importing from links

```powershell
.\Import-Links.ps1 -Url "https://example.com/game.zip" -Plan      # see where it would go
.\Import-Links.ps1 -UrlFile .\my-links.txt -DropAll
```

```sh
py romtools.py import-links --url "https://example.com/game.zip" --plan
py romtools.py import-links --url-file my-links.txt --drop-all
```

For files you have the right to download (your own backups, free homebrew). For
each link it downloads the file, unpacks it, identifies each ROM by checksum
(else by file type) and puts it in `<acquired folder>\<system>\Links <date>`. Your acquired folder must already exist (it is never created).
Then it adds the new games to the curated folder with Clean-Roms (or
Clean-Discs), fetches their art and updates the missing list. Disc games stay
whole (a zip of the game, or a `.chd`/`.iso`/`.gdi`); a disc image whose system
can't be told needs `-Only PS2`, `-Only SAT`, `-Only DC` or `-Only PCECD`. Files it can't place go to
`<acquired folder>\_unsorted`. Links already imported are skipped (log:
`reports\link-imports.csv`) unless you add `-Force`. It takes the same rule
switches as Clean-Roms.

## Adding games you acquire

1. Put the game in your **acquired folder** (default `Acquired ROMs` in your game
   sets folder, if you have one; choose another with `-AcquiredPath` or on the
   window's **Add games** tab, and it is remembered). The tools only read it, so
   make the folder yourself. Games can be anywhere in it, in any subfolders and
   under any names: the tools work out each game's system from the file itself.

   - **Cartridge games** are told by checksum, **discs** by what their first
     sectors say, so sorting them takes seconds, however big they are.
   - Games found this way are added only when the game databases know them. The
     log names the ones they don't.
   - **A folder named after a system** (`SNES`, `Super Nintendo`, `PSX`, `Sega
     Genesis`..., at any depth) holds that system's games. Those are also added
     when no database knows them (translations, homebrew, prototypes), by your
     rules. Use one for `.chd` files too, and for a disc of an unusual kind.
   - Choosing a system's own folder works as well.
   - Of a whole drive only the top is searched: choose a folder on it.

   `find-missing --list-acquired` / `Find-MissingGames.ps1 -ListAcquired` shows what
   is there, by system, and adds nothing. **Add acquired games now** in the window
   shows the same and asks before it adds anything.

   **Several acquired folders** (another drive, a download folder) work too:
   `-AcquiredPath "E:\Acquired ROMs","F:\Got these"`, or one string separated
   by `;` (Python: repeat `--acquired-path`, or use `;`). On the Add games tab,
   **Add folder...** adds one to the list. All of them are read; the first is
   where imported links go. A folder on a drive that
   isn't plugged in is skipped with a warning.
2. Run `Find-MissingGames.ps1`, `Update-Collection.ps1 -AddAcquired` (only
   this, nothing else; Python: `py romtools.py find-missing --drop-all` or
   `py romtools.py update --drop-all --add-acquired`), or press **Add acquired games now** in the window. Only
   the acquired folder is read, not your full sets, so this takes seconds. Each
   game you have no version of is identified by checksum and named and copied
   with the same rules (`Clean-Roms.ps1` / `Clean-Discs.ps1 -Mode Add
   -QuickAdd`). Its cover art is fetched and it comes off the list. Games you
   already have stay in the folder untouched.
3. Optionally, put an `X` in a game's **Manually Acquired** column in
   `_missing games.csv` to say you're after it. **Marked on** records when. A
   marked game that isn't in the folder keeps its X and gets a warning;
   `-SearchAllSources` (or the tick box on the Add games tab) also looks for it in
   your full sets, which is slow.

   That search also fills the list's **Where** column (cartridge systems), so
   you know which games you can add right away:

   - **In your sets**: a version of the game is in your full sets but not in the
     folder (you deleted it, or the build left that version out).
     Mark it X and run the search again to add it.
   - **Get a copy first**: none of your sets has it. Put a copy in your
     acquired folder.

   The games found go in `_found games.csv` in the system folder. The tags
   stay as they are until the next search. The window's **Where** filter
   shows one kind at a time. Games already in the acquired folder never need
   a tag, because they are added on every run.

### Progress

Every missing-games run adds a line to `_missing games history.csv` in each
system folder: games you have, missing (licensed, unlicensed, homebrew),
skipped, marked, and acquired since the last run. Games that leave the list
because you now have them go into `_acquired games.csv` with the date. The run
then says how far you've come, e.g. *+13 games since your first list on
2026-12-10; 2 this run; still to find: 3 marked X, the oldest since
2026-12-12*. The **Add games** tab shows the same for every system, so you can
pick up where you left off.
## Your own servers (SFTP)

Keep a copy of your collection on **your own** server, NAS, other computer or
handheld (any SFTP server: a Linux box or NAS, a handheld running an SSH
server, Windows' own OpenSSH Server): send it what's new, and pull from it what
this computer is missing.
This is for your own copies only: the tools are not for sharing games with
other people.

The copying is done by [rclone](https://rclone.org) (free, for Windows, macOS
and Linux). Press **Get rclone** in the window, or run `remote get-rclone`: it
downloads the current rclone from rclone.org into your own folder and checks it
against rclone's published checksums. An rclone you installed yourself is used
too. Your own rclone setup is never read or changed.

In the window: the **Servers** tab. **Add...** a remote (a name,
the server, its SSH port, your user, the folder there, how you log in, and
optionally which systems), press **Test**, then **Push now**.

**How a push works.** It asks the server what it already has, system by
system. Games it doesn't have are sent into their system folders, already
cleaned up and named by your rules (they come from your collection). Games it
has are listed as **already on the server** and left as they are, even if the copy there
differs (it says so). **A push never deletes or overwrites anything on the
server**: removing games there is something you do on the server yourself.
`--plan` / `-Plan` (**Plan push**) shows what would be sent.

**Mirror** (on purpose only). **Mirror...** (`--mirror` / `-Mirror`) also
deletes on the server the games your collection no longer has, in the systems
pushed. It is never saved with a remote and never runs by itself. It lists every
file it would delete, and deletes only after you give your **mirror password**,
which you set once with **Mirror password...** (`remote mirror-password` /
`Sync-Remote.ps1 MirrorPassword`). Only a salted hash of it is kept (in
`mirror-password.json` in your own folder), and changing it needs the old one.
With no mirror password set, Mirror deletes nothing. Mirror with plan only lists.

The mirror password guards against **deleting by accident from this computer**.
It is not security for the server: it is set and checked here, and the server
doesn't know it. Anyone who can log in to the server and change files there can
also delete them, with these tools on another computer or with any other
program. To prevent that, limit what the account may do on the server itself.

**Logging in.**

- **An SSH key (recommended)**: there is then no password to type. How to make one is below.
- **ssh-agent**: the keys your agent holds.
- **A password**: asked once while the window is open, or at each command-line
  run (`ROM_SFTP_PASSWORD_<NAME>` or `ROM_SFTP_PASSWORD` for scripts). It is
  never saved, and it is masked in the logs. Use a password only on your home
  network; over the internet, use a key (a ROM tools host also asks for its [internet password](#hosting-your-collection)).

**Making a key.** **Key help...** (on the **Servers** tab and next to the key
box) walks through it. **Make a key for me** (`remote make-key` /
`Sync-Remote.ps1 MakeKey`) makes `romtools_ed25519` and `romtools_ed25519.pub`
in your `.ssh` folder (an existing one is kept, never overwritten), with no
passphrase, so nothing is asked when it logs in. The file without `.pub` is your
private key: it stays on your computer. **Copy public key** puts the one line
to add on the server on the clipboard. Then add it on the server, for the user
you log in as:

- **Easiest, for a remote you can log into with its password**: **Send my key
  to a server...** (`remote send-key NAME` / `Sync-Remote.ps1 SendKey NAME`).
  It logs in with the password once more and adds your key to
  `~/.ssh/authorized_keys` there, unless it is already in it. The old file is
  kept as `authorized_keys.romtools-bak`, and the new line is labelled
  `romtools: <remote name> from <this computer>, <date>`, so you can see later
  which device it is. Then it logs in with the key, and if that works, switches
  the remote to it. If not, the remote keeps its password and you are told why.
  No other approval is needed: you proved the account is yours with its
  password.
- **Linux, a NAS, macOS, or a handheld with SSH turned on** (muOS, Knulli,
  ROCKNIX, Batocera...): from macOS or Linux,
  `ssh-copy-id -i ~/.ssh/romtools_ed25519.pub USER@SERVER`; from Windows
  (PowerShell):
  ```powershell
  type "$env:USERPROFILE\.ssh\romtools_ed25519.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
  ```
  Or paste the line at the end of `~/.ssh/authorized_keys` on the server. A NAS
  may need its SSH service (and user home folders) turned on first.
- **A Windows PC running OpenSSH Server**: paste the line into
  `C:\Users\USER\.ssh\authorized_keys`. For a user who is an administrator,
  Windows reads `C:\ProgramData\ssh\administrators_authorized_keys` instead;
  after pasting it there, run as administrator:
  `icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"`
  (see [Microsoft's guide](https://learn.microsoft.com/windows-server/administration/openssh/openssh_keymanagement)).

Then, in the remote, choose **SSH key file**, pick `romtools_ed25519` (the
file without `.pub`), and press **Test**.

**The server's key.** The first **Test** shows the server's key fingerprint.
Compare it with the server's own (on the server:
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`) and trust it. From then on
every connection checks it, and stops with a warning, sending nothing, if it
ever changes.

**A nickname.** Give a remote a **Nickname** ("Living room NAS") to see that in the
window and the messages. Commands take the name or the nickname.

**What a server doesn't have.** **Missing games...** asks the server what it has and
shows what it lacks, with a search and filters for system, type and where the game
can come from: **In your collection** (a push sends it), **Sent, waiting there** (a
ROM tools host has yet to add it), **In your sets** or **Get a copy first**. A server
that another copy of these tools fills also has missing-games lists of its own, and
those are included; for any other, you see what your collection has and it lacks.

**What a server doesn't have is the full list**: your rules don't shorten it.

**Pulling.** **Pull new games...** (`remote pull NAME` / `Sync-Remote.ps1 Pull NAME`)
fetches the games on the server that your collection is missing, as **this computer's own**
rules, regions and exceptions want them, and adds them like a build does: named, cleaned
up and in the right system folder. It asks first; **No** only lists what it would fetch
(`--plan` / `-Plan`).

**Choosing games yourself.** **Choose games...** (`remote games NAME`, then `remote pull NAME
--pick FILE` / `Sync-Remote.ps1 Games NAME` and `Pull NAME -Pick FILE`) shows everything the
server has, whatever your rules say, with a search and filters for system, genre, type and
what your rules think of each game. **Get ticked games** fetches those no matter what your
rules say, and puts them on your exceptions (`keep-titles.txt`, as `=Title`: only the game with
exactly that name), so later runs keep them.

**Which servers are online.** Each saved server on the Servers tab has a gem: green when it
answers, red and hollow when it doesn't, grey when it hasn't been looked at yet. The window
looks while that tab is open (every half minute for a ROM tools host, every five minutes for
another server) and only waits for the server's hello; it doesn't log in. While you are
connected, the line above the list says so, and how many other devices are there too.

**Connecting.** **Connect** opens a window of its own that stays connected without pushing
or pulling anything. On a [ROM tools host](#hosting-your-collection) it shows which of your
devices are connected and a **message board** they all share, where you can leave a message
for the server and your other devices. Put it wherever you like; closing it only
disconnects. (`remote connect NAME`, and `remote message NAME --text "..."` to leave just
one / `Sync-Remote.ps1 Connect NAME`, `Message NAME -Text "..."`.)

**A direct message** goes to one device: pick it beside **To:** (or double-click it in the list)
instead of Everyone. Only that device and yours show it. The server passes it on and keeps it in its
files with the others, but doesn't show it in its window or log unless it is one of the two. A device
that is away reads it when it comes back. (`remote message NAME --to DEVICE --text "..."` / `Message
NAME -To DEVICE -Text "..."`; `server` is the server itself; while connected at a terminal, `@DEVICE:
text`.) The server needs version 1.17.0 or newer: with an older one nothing is sent, as it would show
the message to everyone.

**Auto push**, off unless you tick it. While you are connected, tick **Auto push to ... when
a run ends** on the Servers tab or in the connected window. After a run it asks **Proceed with
auto push? Yes / No**, and sends nothing without a yes. On the command line, a remote saved
with `--auto-push` / `-AutoPush` is offered the same way at the end of an update;
`--push NAME` / `-Push NAME` pushes for that run without asking, and `--no-push` / `-NoPush`
skips it. Handhelds often have no checksum tools, so sizes and dates decide what changed,
and nothing is run on the server.

```powershell
.\Sync-Remote.ps1 GetRclone
.\Sync-Remote.ps1 Add nas -HostName 192.168.1.20 -User me -Path /srv/roms -Key $HOME\.ssh\id_ed25519 -AutoPush
.\Sync-Remote.ps1 Test nas                 # shows the key fingerprint; -Trust once you have checked it
.\Sync-Remote.ps1 Push nas -Only NES,SNES -Plan
.\Sync-Remote.ps1 Push nas -Mirror -Plan    # what a mirror would delete
.\Sync-Remote.ps1 Pull nas -Plan            # what your collection is missing and your rules want
.\Sync-Remote.ps1 Connect pc                # until Ctrl+C; type to leave a message
.\Sync-Remote.ps1 List
```
```sh
py romtools.py remote get-rclone
py romtools.py remote add nas --host 192.168.1.20 --user me --path /srv/roms --key ~/.ssh/id_ed25519 --auto-push
py romtools.py remote test nas
py romtools.py remote push nas --only NES,SNES --plan
py romtools.py remote mirror-password
py romtools.py remote push nas --mirror
py romtools.py remote pull nas --plan
py romtools.py remote connect pc
py romtools.py update --push nas
```

## Hosting your collection

Another computer of yours can be the server: no NAS and no SSH server to set
up. It hosts its collection, and your other devices read it and send it new
games. For your own copies and your own devices only.

In the window: **Servers** tab, **Start hosting**. Then press **Host my collection...** to
pair your devices, or set a home password. That box shows the address, the key fingerprint, who connected and what arrived. Hosting is off
until you start it, goes on when you close the box, and stops when the main
window closes. It needs rclone (**Get rclone** on the same tab).
If Windows asks whether rclone may use the network, allow private networks.

**Which collection.** The target folder of the Collection tab, unless you pick another
folder at **Collection to host** (`--target` / `-Target`). That one is only for hosting, so you
can host your finished collection while runs, pushes and pulls on this computer work on
another. Games your devices send go into the hosted one. It can't be changed while hosting is on.

**What devices can do.** They read the collection; they can't change or overwrite anything
in it, and can't delete from it without the delete password. What they send lands in an
arrivals folder next to the collection first. The host then adds each game it is **missing**,
the way a build would: checked, renamed, cleaned up and in the right system folder. A game it
doesn't take is rejected, and the device is told why.

**What devices may send to your collection** is up to the host. This only concerns games sent *to* you: what a
device copies *from* you follows that device's own rules, not yours. Three ticks in the box
(`host accept` / `Host-Collection.ps1 Accept`), followed at once by a running host.

- **Accept only games from the regions I ticked** (on): a game from a region that isn't ticked on the
  host's Regions tab is rejected. Off takes any region.
- **Reject games I already have in another version or region** (on): with the USA Super
  Mario Bros. 3 there, the Japanese one is turned away. Off keeps both, side by side.
- **Also check them against my Rules tab** (off): hacks, prototypes, genres and the rest of the Rules
  tab. Off, those rules only shape the host's own builds.

**Your devices at a glance.** While hosting is on, the bottom of the Servers tab shows a gem
for each of your devices: green while its **Connect** window is open, red and hollow when it
isn't. A device that only pushes or pulls stays red. Click the row for the message board,
which lists them all; the settings box has the same gems beside the devices with a key.

**Message board...** shows the devices that are connected now and the messages they and the
host leave for each other. The last 500 are kept, so a device also sees what was
written while it was away. Beside **To:** you can pick one device instead of Everyone
(`host message --to DEVICE --text "..."` / `Message -To DEVICE -Text "..."`).

**Who can log in.**

- **A device with a key**, on your own network. **Pair a device...** lets one in (below), or
  **Add device...** takes its public key by hand (on the device: **Servers**
  tab, **Key help...**, **Copy public key**). **Revoke** takes it away and cuts
  its open connection.
- **The home password**: any of your devices, on your own network only. Only a
  salted hash of it is kept, and ten wrong tries from an address block it for ten
  minutes. **Remove password** turns it off.
- **From outside your network**, a device needs its key **and the internet password** (on by default;
  asking for it is Python only for now). Set it with **Set password...** (`host internet-password`); until then
  nobody gets in from outside. So a lost device, or a copied key, opens nothing from the internet. The device asks
  you for it each time it connects, or once while its **Connect** window is open. It is never saved or sent, only
  proof of it, and ten wrong tries block that device for ten minutes.
  - To let a key in on its own, untick **Devices outside my network need the internet password too**
    (`host internet-password --required off`). Pushes that run unattended from outside need that.
  - Both ends need version 1.21.0 or newer. A PowerShell host lets nobody in from outside while this is on
    (`Host-Collection.ps1 InternetPassword -Required Off` turns it off), and a PowerShell device can't give the password.

**Pairing a device.** No password and no copying of keys:

1. On the host: **Pair a device...** shows a code. It works once, for ten minutes.
2. On the device: **Servers** tab, **Add...** the host's address, tick **It is a
   ROM tools host**, save it, then press **Pair...** Compare the host's fingerprint with
   the one it shows, and type the code.
3. The host shows the device's name, its address, whether that is your own network, and
   its key fingerprint. If the device shows the same one, press **Let it in**.

Only the device's public key is sent, and the code alone lets nobody in: you do, on
the host. Ten wrong codes end the pairing. Closing the box does too.

**Deleting.** Off until you set a **delete password** on the host. A device that
mirrors (**Mirror...**, or `push --mirror`) is then asked for it, wherever that device
is. The host itself checks it: the password is never sent, only proof of it, and ten
wrong tries block that device for ten minutes. It must differ from the home password.
The host moves the games to a trash folder next to the collection
(`Curated ROMs trash\<date> <device>`), where they stay until you delete them; to undo,
move them back. A later run on the host can add a deleted game again if it is still
in its sets.

**On the other device.** On the **Servers** tab, add a remote with the
host's address and tick **It is a ROM tools host** (the port becomes 2022; no user
or folder is needed). Then press **Pair...**; no test is needed first. (On your own network
**Test** works too, with the home password.) Either way, compare the fingerprint with
the one the host shows. Then **Push now** sends what the host doesn't have.

**From outside your home**: see [Hosting over the internet](#hosting-over-the-internet).

```powershell
.\Host-Collection.ps1 Start                # until Ctrl+C
.\Host-Collection.ps1 Pair                 # in a second window, while it hosts
.\Host-Collection.ps1 Password             # or a home password
.\Host-Collection.ps1 DeletePassword       # only if devices may delete
.\Host-Collection.ps1 AddKey Laptop -Key D:\laptop.pub
.\Host-Collection.ps1 Revoke Laptop
.\Host-Collection.ps1 Accept -OtherVersions On    # keep other versions too
.\Host-Collection.ps1 Message -Text "New games are in"
.\Sync-Remote.ps1 Add pc -HostName 192.168.1.20 -ToolsHost             # on the other device
.\Sync-Remote.ps1 Pair pc
```
```sh
py romtools.py host start
py romtools.py host pair
py romtools.py host password
py romtools.py host delete-password
py romtools.py host internet-password
py romtools.py host internet
py romtools.py host add-key Laptop laptop.pub
py romtools.py host revoke Laptop
py romtools.py host accept --other-versions on
py romtools.py host message --text "New games are in"
py romtools.py remote add pc --host 192.168.1.20 --tools-host
py romtools.py remote pair pc
```

### Hosting over the internet

Python only for now. Your devices can reach your collection from anywhere, once your router lets
them through to the host.

1. **Set an internet password** in **Host my collection...** From outside, a device needs it besides
   its key. Pair your devices at home first if you can. From outside it works too (**Pair...**),
   as long as somebody at the host gives you the code and approves the device.
2. Press **Internet...** there and tick **Open the port on my router while I host**. Many routers can be asked to
   (UPnP or NAT-PMP). The port is closed again when hosting stops, and by itself within the hour if
   the computer is cut off, unless your router doesn't know time limits. Only the host's own port is opened.
3. On the device, use the public address shown there. Try it from a network that isn't yours,
   such as your phone's hotspot.

If your router can't be set up like that, the window says why, and lists **the steps to do it by hand** with your
own details filled in: this computer's address, the router's, the port, and the firewall. It also notices a
second router, a VPN, and providers that share one address between customers (then no port can be opened).
**Look up my public address** asks the website api.ipify.org, only when you press it.

In a terminal: `host internet` (the steps), `host internet --look-up`, `host internet --open on` / `off`.

**Safer still: a private VPN** between your own devices, such as Tailscale or WireGuard. It needs no open port, and
nobody else can even try to log in. Add the host by its VPN address. With Tailscale, devices count as outside
your network, so they give the internet password too.

### Hosting without a window

For a home server, a NAS or a small PC with no screen. Everything the window does for hosting has a command, and
Python needs no window toolkit (`tkinter`) for it. In `tools/roms/python`, on the server, as the user that will host:

```sh
python3 romtools.py remote get-rclone                              # once: rclone does the serving
python3 romtools.py host start --target "/srv/Curated ROMs"        # try it; Ctrl+C stops it
python3 romtools.py host pair                                      # in a second terminal: shows a code for a new device
python3 romtools.py host approve                                   # let that device in, once it has used the code
```

`ssh-keygen` (package `openssh-client`) is needed once. Then set what you want:

```sh
python3 romtools.py host internet-password        # needed for devices outside your network
python3 romtools.py host delete-password          # only if devices may delete
python3 romtools.py host accept --other-versions on --my-rules off
python3 romtools.py host internet --open on       # open the port on the router while hosting
python3 romtools.py host list                     # passwords set, devices let in
```

A running host follows these at once, no restart needed. For scripts, the passwords can come from
`ROM_HOST_INTERNET_PASSWORD_NEW`, `ROM_HOST_DELETE_PASSWORD_NEW` and `ROM_HOST_PASSWORD_NEW` instead.

**Starting with the computer.** This prints a ready-made setup with your paths filled in, and changes nothing itself:

```sh
python3 romtools.py host service --target "/srv/Curated ROMs"
```

- **Linux**: a systemd service. It starts again by itself when something fails, for example when the
  drive with the collection isn't there yet.
- **macOS**: a launchd service.
- **Windows**: a Task Scheduler task that runs with nobody logged in. The collection must be on a drive of
  that computer, not a network drive.

Good to know:

- The service must run as the user whose settings, devices and passwords it uses: they are in that user's own folder
  (see [Your own files](#your-own-files)).
- That user needs to be able to write next to the collection: what devices send waits in a folder beside it.
- To build or update the collection there too, run `python3 romtools.py update --help`, by hand or from cron.
- The Linux and macOS setups are written to those systems' rules but were not run on them yet. Please report
  anything that doesn't work.

## Adding ROM hacks

A ROM hack comes as a patch: a small file holding only the changes to one
particular game (its *base*). The tools patch a copy of a game you have and add
the result to your collection. Your own files are never changed.

```powershell
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Some Hack.zip" -Plan   # what it would do
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Hacks"                 # a folder of them
.\Add-RomHacks.ps1 .\mystery.ips -Base 'Super Mario World (USA)' -Title 'My Hack'
```

```sh
py romtools.py add-hacks ~/Downloads/"Some Hack.zip" --plan
py romtools.py add-hacks ~/Downloads/Hacks
py romtools.py add-hacks mystery.ips --base "Super Mario World (USA)" --title "My Hack"
```

In the window: **Add ROM hacks...** on the **Add games** tab, then a patch or
archive, or a folder. A table shows every patch found: tick the ones to add,
double-click a title or version to change it, and **Choose base ROM...** for a
hack whose game wasn't found. **Add ticked** adds them.

- **Formats**: IPS (and IPS32, and EBP, which is IPS with notes), UPS, BPS,
  xdelta (including the LZMA compression xdelta3 uses by default), APS (the
  Game Boy Advance and Nintendo 64 kinds), PPF (1.0, 2.0 and 3.0), RUP
  (NINJA 2.0) and bsdiff: between them nearly every hack on the usual hack
  sites. Nothing else to install. xdelta patches made with DJW compression
  (`-S djw`, rare) are listed as *not supported yet*.
- **Disc games** (PlayStation, PS2, PSP, Saturn, Dreamcast, TurboGrafx-CD) are
  patched from the zips the disc build keeps: the hack becomes a new zip beside
  its base, holding the patched track and the disc's other files, all renamed
  after the hack (the names inside its `.cue`, `.gdi` and `.m3u` too, so an
  export that unpacks it doesn't clash with the base). A hack with one patch
  per disc (`Disc 1.ppf`, `Disc 2.ppf`...) becomes one zip. The disc is patched
  when it is added, from file to file, so a 4 GB PS2 game needs no 4 GB of
  memory (PPF, IPS and xdelta; the other formats up to 1 GB a track). Games
  kept as `.chd` or `.cso` can't be patched: rebuild that system with zips
  to patch them.
- **MSU-1 hacks** (SNES hacks with CD-quality music): when the `.pcm` tracks
  (and a `.msu` file) are beside the patch, or in a folder next to it, the hack
  gets its own folder, `SNES\<hack>\`, holding the game unzipped (the emulator
  looks for the music beside it), `<hack>.msu` (an empty one when the download
  has none) and `<hack>-1.pcm`, `<hack>-2.pcm`... A music pack downloaded
  separately: put its `.pcm` files beside the patch before adding it.
- **Finding the base**, in your collection first, then your acquired folders,
  then your game sets:
  - UPS and BPS patches hold the checksum of the game they were made for.
  - APS patches for the GBA hold its size and a checksum of every part they
    change; N64 ones its cartridge id and header checksum; PPF 2.0 and 3.0 a
    piece of the game (and 2.0 its size). Each is matched against your games.
  - RUP patches hold the MD5 of the game they were made for.
  - xdelta patches usually hold the name of the file they were made from
    (often its No-Intro or Redump name), which is looked up.
  - Otherwise (IPS, PPF 1.0, bsdiff, the rest), a checksum or a No-Intro or
    Redump name in the hack's readme.

  Failing that, choose it (`-Base`/`--base`: a file, or a game's name in your
  collection; for a disc game, its zip). SNES copier headers, NES iNES headers and N64 byte orders are
  added, taken off or changed as the patch needs.
- **Checked**: a hack is only added when the base (and, for most formats, the
  result) matches the checksums in the patch. IPS, PPF 1.0, bsdiff and xdelta
  patches made without checksums (`-n`) can't be checked, so play such a hack
  once to be sure (the window and the log say so).
- **Names**: `<hack title> (v<version>) (Hack)`, such as
  `Rex Run Plus (v1.1) (Hack).zip`. The title comes from the patch's notes, its
  readme (`Title:`, `Hack name:`, `Version:`) or its file name; change it with
  `-Title`/`-HackVersion` or in the window.
- **Where they go**: into the system folder itself, next to the games (the
  build's own fan hacks stay in `Hacks`). `_hacks.csv` in that folder lists
  each one with its base, patch and checksums (an MSU-1 hack as
  `<hack>/<hack>.sfc`). A second copy of the same hack
  (the same patch in another archive) is added once. Running it again skips
  hacks already added (`-Replace`/`--replace` makes them again).
- **The rest of the tools know them**: cover art gives a hack its base game's
  picture, an export with **no hacks** leaves them out (MSU-1 folders too), and
  a wipe removes them.
  RetroArch gets them as ordinary games (patched copies, not soft-patching), so
  they work in every core and on every device.

| Option (PowerShell / Python) | What it does |
|---|---|
| `-Plan` / `--plan` | Show what would be done and write the plan (`reports\hacks-plan.csv`). Change nothing. |
| `-Base` / `--base` | The game the hack is for: a file (ROM or zip; for a disc game its zip, or `zip|entry` for one of its tracks), or a game's name in your collection. For one patch. |
| `-System` / `--system` | The base's system, when `-Base` is a file outside your collection that the databases don't know. |
| `-Title`, `-HackVersion` / `--title`, `--hack-version` | The hack's title and version. For one patch. |
| `-NoZip` / `--no-zip` | Write the patched game as it is instead of zipping it (cartridge games; disc games are always zipped). |
| `-Replace` / `--replace` | Make a hack again when it is already in the collection. |
| `-ApplyPlan <file>` / `--apply-plan` | Add the ticked rows (`Use` = 1) of a plan file, with their titles and bases (what the window does). |
| plus | `-Target`, `-AcquiredPath`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

## Top games (experimental)

> **Experimental. Needs internet.** Use it **only on a folder you don't mind
> having cleared completely and built again**: never your main collection, not a
> micro SD card you play from, and not a collection you have put work into.
> Every top-games build deletes what the previous one wrote in its folder.

Top games builds a separate collection of only the best-rated games of each
system, from the sets you already have. It never downloads games; it downloads
*ratings*.

**In the window:** the **Top games** tab. Choose a new or empty folder, pick
how many games of each system (25, 50, 100, 250 or 500; the tab shows how many
rated games each ticked system has), whether your rules apply, and press
**Plan top games** (changes nothing) or **Build top games**. The systems are
the ones ticked on the **Collection** tab.

**On the command line:**

```powershell
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll -Plan    # rankings and what would be kept
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll          # build
.\Get-TopGames.ps1 -KeysHelp                                        # how to get the optional keys
```

```sh
py romtools.py top-games --target "C:\Top games" --top 50 --drop-all --plan
py romtools.py top-games --target "C:\Top games" --top 50 --drop-all
py romtools.py top-games --keys-help
```

`--top` takes any number; when a system has fewer rated games than that, it
says so and keeps every rated game you have.

**How games are ranked.**

- **Where the ratings come from:**
  - [LaunchBox Games Database](https://gamesdb.launchbox-app.com) community
    ratings: always used, no key needed. It's a download of about 110 MB,
    refreshed every `-MaxAgeDays`. A copy of its ratings ships with the tools
    (`dat-seed`, refreshed by `Update-DatSeed.ps1`), so a first run doesn't
    need the download, and a run without internet uses the ratings it has.
  - [IGDB](https://www.igdb.com) critic and user ratings, and
    [RAWG](https://rawg.io) user ratings: used too when you have added their
    free keys. Their ratings are not shipped: their terms don't allow passing
    them on.
  - Arcade games: [Progetto-SNAPS](https://www.progettosnaps.net/bestgames/)'
    `bestgames.ini`, AntoPISA's scores (0 to 100) of about 3,500 arcade
    games. No key needed. It is one person's opinion, so it counts as 10
    votes in the score: it nudges the ranking, but doesn't count towards
    the votes a game needs to be ranked (those are people's). It comes with
    no license, so it is downloaded to `dat\ratings`, never shipped. The
    arcade genres (`catver.ini`, the one the arcade step uses) also decide
    the kinds `-LeaveOut` leaves out (casino, quiz, mahjong and other
    tabletop games), and its "MultiGame / Compilation" sets count as packs.
  - [RetroAchievements](https://retroachievements.org): how many people play
    a game there. Used when you have added its free key. It doesn't rate
    games: it vouches for them. A game rated by too few people, but above
    the system's quality cut, is ranked anyway when 1,000 or more
    people play it on RetroAchievements. Only those games are looked up (one
    request each, then saved for `-MaxAgeDays`). Its hack, homebrew and
    unlicensed sets never count.
  - Three more vouchers, which work the same way (only the games rated by
    too few people but above the quality cut are looked up, and saved for
    `-MaxAgeDays`). Any one of them is enough:
    - [IGDB](https://www.igdb.com) popularity: the game's share of IGDB's
      "played" marks, at least 10 in a million (more than most ranked
      games have). Needs the IGDB keys.
    - [speedrun.com](https://www.speedrun.com): 10 or more people with a
      verified speedrun of it. No key needed.
    - [Wikipedia](https://en.wikipedia.org) page views: 20 or more people a
      day read its English article (averaged over 60 days). The articles
      are found through [Wikidata](https://www.wikidata.org) (games listed
      on that system). No key needed.

    They catch classics with few votes: on the NES, DuckTales and Akumajou
    Densetsu; on the Mega Drive, Bare Knuckle III and King's Bounty; on the
    Saturn, Tactics Ogre and Gensou Suikoden; on the C64, Gauntlet, Pang and
    Pitfall II. A game picked up this way still has to be in your sets and
    score above the quality cut. `_top games.csv` says which voucher picked
    it.
- **Caching:** every source's ratings are saved in `dat\ratings` and reused
  for `-MaxAgeDays` (30 days), so runs in between ask IGDB and RAWG nothing.
- **When a source runs out of requests** (IGDB allows 4 a second; RAWG's free
  plan has a monthly allowance), the run waits briefly and retries. If it is
  still refused, it carries on with what it has: the ratings fetched before it
  stopped, else the saved copy, else none for that system. That source is not
  asked again in that run, and the end of the run lists the systems it
  affected. A source that can't be reached at all is skipped the same way.
  Run top-games again later to fill them in.
- **Each system's own version:** IGDB and RAWG rate a *game*, not one
  system's version of it, so their ratings only count on the system a game
  first came out on (or within about six months of it; Famicom and Super
  Famicom releases count as NES and SNES). A port doesn't borrow the
  original's rating: DOOM's PC rating doesn't rank the SNES or Game Boy Advance
  version. Nor does a version made alongside others: when a game came out on
  other systems within those six months too (Call of Duty 4 on the DS and on
  consoles), IGDB's rating is of the big version, so it doesn't count. IGDB
  has separate entries for some ports, rated on their own, and those count.
  RAWG has no dates per system, so it only counts for games on one family of
  systems (Nintendo, Sega, Sony...) that LaunchBox or IGDB rate on that
  system, and never for a port or shared release IGDB knows of. LaunchBox
  rates each system's version separately anyway.
- **Not ranked** (so never kept; their games' `_top games.csv` line says why):
  - packs and compilations (2-in-1 carts, "Collection", "2 Pak Special",
    "Super Mario Bros. / Duck Hunt", the bundles IGDB lists and the games
    LaunchBox files as compilations), and the console games of multi-game
    arcade boards (PlayChoice-10, Nintendo Super System, Mega Play,
    Mega-Tech), which are rated as the console games. Their games count on
    their own. These are one game each, so they are ranked: Kirby Super Star,
    Super Mario Advance 4, Bubble Bobble also featuring Rainbow Islands,
    Sonic 3 & Knuckles (and the two Sonic & Knuckles lock-on pairings);
  - kinds of games, by the LaunchBox genres: educational and casino games
    (pachinko, slots, poker...) by default; `-LeaveOut` (window: **Leave
    out...**) chooses among education, casino, quiz and board. Only
    LaunchBox's genres are used: IGDB's and RAWG's are too loose (IGDB files
    Banjo-Kazooie as a quiz game);
  - with `-DropHomebrew` / `-DropUnlicensed`, homebrew and unlicensed games
    (by LaunchBox's release type on that system). Assembloids (C64) stays
    either way;
  - games rated by too few people. The bar is set per system: the votes of
    its 300th most-voted game, at least 3 and at most 20 (so about 20 on big
    systems, 3 on small ones like the WonderSwan). The C64 needs 30: its
    LaunchBox ratings were stuffed (dozens of obscure games, most starting
    with a digit, rated near 5 by 20 to 29 people). A C64 game IGDB also
    knows needs only 20: IGDB lists the real classics with that few votes
    (Wizard of Wor, Defender of the Crown) and none of the stuffed ones.
    Without an IGDB key every C64 game needs 30. `-MinVotes` sets the bar
    yourself (0: no minimum).
- **Votes count:** a rating is weighed by how many people gave it. A game
  rated 5 stars by ten people doesn't beat a classic rated 4.7 by a thousand.
  Where several sources rate a game, their votes are pooled.
- **Quality cut:** the bottom-rated third of each system's ranked games is
  left out. That is where the shovelware is; the okay-to-good games stay. So
  a small system can get fewer than the top *N* rather than filling up with
  weak games: the run names the systems that come up short and why, and the
  **Rated games...** window shows it before you build. `-Fill` fills up to
  *N* anyway, still only with ranked games (never packs, the left-out kinds,
  or games rated by too few people).
- **Which version:** the usual rules choose it (your region order, plain
  names, zipped). Then the best-rated *N* games of each system **that you
  have** are kept.

**Your rules.** By default the rule switches you give apply. For example,
`-DropAll` leaves out a top-rated puzzle game such as Tetris. `-IgnoreRules`
(window: untick **Apply my rules**) lets the ratings alone decide.

Hacks are left out unless you add `-IncludeHacks`. Even then, a hack only
counts when it is rated under its own name. In the window, **Leave out...**
holds the other choices of what is left out: kinds of games, homebrew,
unlicensed games (bootlegs, unofficial carts and arcade bootlegs), the vote
minimum and the quality cut. The line under it sums them up.

**What you get.** One folder per system, as in your main collection, with
cover art and a `_cleanup report.csv`. You can export it to a device with
`Export-Roms.ps1 -Source <folder>`.

Each system folder also gets `_top games.csv`. It lists the ranking down to
the last game kept, with each source's rating and number of votes, and what
became of each game:

- in the collection (the file name);
- not in your sets;
- left out by a rule (which one);
- not ranked (why: a pack, an educational game, too few votes...);
- vouched for (in the "Vouched by" column): which of RetroAchievements,
  IGDB, speedrun.com and Wikipedia vouched for a game rated by too few
  people, and their numbers;
- rated in the system's bottom third (the quality cut);
- in your sets, not kept (another version, or below the cut).

The best-rated games you don't have are a good shopping list.

**The folder.** It must be new, empty, or one top-games made before, which is
marked by `_top games collection.txt`. That file lists what the build wrote,
and the next build deletes exactly that first. Top games refuses:

- your main collection, a folder inside it, or a folder that holds it;
- a whole drive (`E:\`);
- any other folder that already has files in it.

### Rating keys (optional)

Nothing stops without them; a run says which sources it used. All are free.
speedrun.com and Wikipedia need no key: they are always used.

- **IGDB** (run by Twitch):
  1. Sign in at [dev.twitch.tv](https://dev.twitch.tv/login). Twitch asks you
     to turn on two-factor authentication first.
  2. In [your applications](https://dev.twitch.tv/console/apps), press
     **Register Your Application**: any name, OAuth Redirect URL
     `http://localhost`, category *Application Integration*, client type
     *Confidential*.
  3. Open the app (**Manage**). Copy the **Client ID**, then press **New
     Secret** and copy the **Client Secret**.
  4. More help: [IGDB: getting started](https://api-docs.igdb.com/#account-creation).
- **RAWG:**
  1. Make an account at [rawg.io](https://rawg.io/signup).
  2. Press **Get API Key** on the [API page](https://rawg.io/apidocs).
- **RetroAchievements:**
  1. Make an account at [retroachievements.org](https://retroachievements.org)
     (**Sign up**) and confirm your email.
  2. Open your settings ([control panel](https://retroachievements.org/controlpanel.php))
     and copy the **Web API Key**.

Where to put them: in the window's **Top games** tab, **Rating keys...** (it
has the same steps and links). Or set them as user environment variables:

```powershell
setx IGDB_CLIENT_ID "your client id"
setx IGDB_CLIENT_SECRET "your client secret"
setx RAWG_API_KEY "your key"
setx RA_API_KEY "your web API key"
```

(Linux / macOS: `export` the same names in your shell profile.) They are your
own: never put them in the tools folder or share them.

| Option (PowerShell / Python) | What it does |
|---|---|
| `-Target` / `--target` | The folder for the top games (see above). The window remembers its choice. |
| `-Top` / `--top` | How many games of each system. Default 50. |
| `-Only` / `--only` | These systems only. |
| `-Plan` / `--plan` | Show the rankings and what would be kept; write nothing in the folder (the plans go to `reports\top games plan`). |
| `-IgnoreRules` / `--ignore-rules` | No category, multi-pack or exception rules: the ratings alone decide. |
| `-IncludeHacks` / `--include-hacks` | Hacks rated under their own name can make the list. |
| `-DropUnlicensed` / `--drop-unlicensed` | Leave out unlicensed games (bootlegs, unofficial carts): neither ranked nor kept. |
| `-DropHomebrew` / `--drop-homebrew` | Leave out homebrew (games made by fans or small makers, often long after the system): neither ranked nor kept. |
| `-LeaveOut` / `--leave-out` | Kinds of games never ranked, by LaunchBox's genres: any of `education`, `casino`, `quiz`, `board`, or `none`. Default `education,casino`. `-IgnoreRules` makes it `none`. |
| `-MinVotes` / `--min-votes` | Games rated by fewer people are not ranked. Default: set per system (3 to 20; C64 30, or 20 for games IGDB knows). 0: no minimum. |
| `-Fill` / `--fill` | Fill up to `-Top` with each system's bottom-rated third too. |
| `-NoArt` / `--no-art` | No cover art. |
| `-KeysHelp` / `--keys-help` | How to get the keys, and where to put them. |

It also takes the usual rule, region and database switches.

## Fingerprints: faster repeat runs

Games are identified by their contents, and a zip lists the checksum of each
file inside it, so zipped sets are quick. Loose ROMs, and files that need a
header stripped (NES, SNES, PC Engine), byte order changed (N64) or `.smd`
halves joined (Mega Drive), have to be read in full, which is slow on big sets
and slow storage.

So `Clean-Roms` saves what it worked out about each file it had to read in
`reports\fingerprints.tsv`: its checksums, with its path, size and modified
time. The next run (a dry run, a build or an add) reads a file again only when
it is new or its size or date has changed. A dry run of a set seen before takes
seconds instead of minutes.

- Only checksums are saved, never which game they matched, so new databases
  are used in full without reading anything again.
- The PowerShell and Python versions share the file.
- Entries for deleted files are dropped; entries for a drive that isn't
  plugged in are kept for when it is.
- `-NoCache` (Python: `--no-cache`) reads every file again and saves the
  results afresh. Deleting the file does the same.
- Disc systems (`Clean-Discs`) don't use it yet. Discs in archives are quick
  anyway (the archive lists the checksums), but loose disc images are read in
  full on every run.
- Archive sets (one big zip, 7z or rar) are unpacked into the workspace
  (`ROM_WORKSPACE`, Python `--workspace`), each into its own folder named
  after the archive plus a short code from its full path (`GG-1a2b3c`), so two
  archives with the same name never share a folder. A run removes only the
  folders it unpacked itself, so two runs at once don't get in each other's way. A dry run leaves them there, so the
  next run skips unpacking; a build or add removes them, unless you keep them
  ([Keep unpacked sets](#faster-builds-python-only), Python only). Each unpacked folder's `.done` file records the
  archive's size, date and file count; if any of those no longer match (a new
  archive, files gone), the archive is unpacked again.

## Storage speed: put the workspace on a fast drive

Measured on 2026-12-19 with the Python version: a dry run of all eight
cartridge systems with `--drop-all --no-cache` (every file read, every archive
unpacked). The machine had sets on a micro SD card in a USB reader (`D:`) and a
WD SN560 NVMe SSD (`C:`), 32 GB of RAM.

Raw speed, with Windows' file cache bypassed: the micro SD reads at 86 MB/s and
writes at **18 MB/s**; the NVMe writes at 1,581 MB/s.

| System (seconds) | Sets and workspace on SD | Sets on SD, workspace on NVMe | Sets and workspace on NVMe |
|---|---|---|---|
| SNES (one 3.7 GB zip) | 861 | 634 | 62 |
| Mega Drive (multi-part rar) | 507 | 370 | 80 |
| Nintendo 64 (one 4.8 GB 7z) | 406 | 148 | 235 |
| NES (4,352 loose zips) | 193 | 3\* | 61 |
| TurboGrafx-16 (six rars) | 51 | 17 | 16 |
| GB, GBC, GBA (loose zips) | 9\* | 11\* | 36 |
| **Total** | **34 min** | **20 min** | **8 min** |

\* Already in Windows' memory cache from an earlier read, so not a drive
measurement. The NVMe's own loose-set times are probably slowed by the virus
scanner checking freshly copied files on first read.

What it means:

- **Unpacking archives is what's slow**, because everything is written to the
  workspace first, and SD cards write slowly. Moving only the workspace to an
  SSD (the window's **Settings** tab, `-Workspace` / `--workspace` with
  Update-Collection for one run, or the `ROM_WORKSPACE` environment variable for
  every script) cut the run from 34 to 20 minutes without moving any games.
- **Keeping the sets on the SSD too** cut it to 8 minutes: 7-Zip reads a big
  archive slowly from an SD card as well.
- N64 gains least: unpacking its `.7z` is limited by the processor, not the
  drive.
- Repeat runs are fast wherever things are: the fingerprint cache and the kept
  unpacked folders mean a second dry run takes seconds.
- Building the collection on the SD card itself (the target) is fine: it
  writes each game once, and only new games on later runs.

## Faster builds (Python only)

The Python version reads and zips several games at once, and can keep unpacked
sets for the next build. **The PowerShell scripts don't have these speed-ups
yet**: they still do one thing at a time. We may bring some of them to
PowerShell later, but for now they're a Python-only feature.

Measured on 2026-12-24: a full build (`--mode copy --drop-all`) of 17
cartridge systems, 6 disc systems and arcade, from a fresh workspace and with
no fingerprints saved, on a 20-processor PC with sets, workspace and target on
an NVMe SSD. Each version built exactly the same files (PowerShell's zips are
a little different in size, as Windows zips them its own way, but hold the same
games under the same names).

| Build | PowerShell | Python before (one at a time) | Python now (automatic) | Python rebuild, unpacked sets kept |
|---|---|---|---|---|
| 17 cartridge systems | 40.1 min | 25.4 min | 9.9 min | 2.3 min |
| 6 disc systems | 22.6 min | 25.2 min | 6.0 min\*\* | 6.0 min\*\* |
| Arcade | 10.4 min | 10.5 min | 5.7 min | 1.1 min |
| **Total** | **73 min** | **61 min** | **22 min** | **9 min** |

\*\* Disc systems measured on their own after the space budget below (1.9.0,
with 4 disc games at a time, took 11.4 minutes; 10.3 for the rebuild). Disc
games are always unpacked one game at a time from their own archives, so
keeping unpacked sets doesn't change them.

Where the time went before: zipping finished games (a third), unpacking `.7z`
and `.rar` sets (a quarter), and opening files, which a virus scanner checks
one by one (a fifth). Now:

- **Several at once.** Cartridge games are identified and zipped up to 8 at a
  time (Nintendo DS 4, as each is read whole), arcade sets the same. Disc games
  are unpacked and zipped as many at a time as fit in **16 GB of temporary
  space** (or half the free space on that drive, if less), biggest first: each
  needs room for its whole disc while it's made, so that's many Saturn or
  PlayStation games at once but only a few PlayStation 2 DVDs. Each zip is still made on its own, so the files are the
  same as one at a time. A disc's tracks are zipped straight from where they are (renamed inside the zip), so only
  games unpacked from an archive, or converted from `.nrg`, `.mds` or `.ccd`, take temporary space. **Work on at once** on the window's Settings tab, or
  `--threads` with any command (`ROM_THREADS` in the environment), changes it:
  - **Automatic** (`auto`, the default): as above, never more than your
    processors minus one, so the computer stays usable.
  - A number (1, 2, 4, 8, ...): that many for everything (disc games still
    within the space budget). `1` does one thing at a time, as before.
  - **As many as possible** (`max`): one per processor, disc games within the
    space budget.
- **Keep unpacked sets.** A build or add normally removes the sets it unpacked,
  so the next build unpacks them again. Tick **Keep unpacked sets** on the
  window's Settings tab (or `--keep-unpacked` with `clean-roms` and `update`;
  `ROM_KEEP_UNPACKED=1` in the environment) to keep them in the temporary
  folder. Later builds skip unpacking: the rebuild column above. They take as
  much space as your sets unpacked (55 GB for the sets measured here); delete
  the temporary folder whenever you want the space back. Arcade sets are always
  kept, as before.
- **Faster disc zips** (the window's Settings tab, `--fast-zip` with
  `clean-discs` and `update`, `ROM_FAST_DISC_ZIP=1`; off unless ticked) zips
  disc games with lighter compression. Measured on the same discs: 6.0 to 5.0
  minutes, but the zips grew about 13% (33.4 to 37.7 GB). The games inside are
  the same. Worth it only if time matters more to you than space.
- Disc games are never converted: a game you have as `.chd` stays `.chd`, and
  a full disc image stays a full disc image (they can differ, in CD audio for
  one).

## A golden set: unpack the big packs once

Game sets often come as a few huge archives: a whole system in one 4 GB
`.7z`, a flash-cart "pack" of thousands of games, a multi-part `.rar`. They
are packed that way to be as small as possible to share, but they are slow
to work from. To read one game, the tools have to unpack the whole archive,
and they do that every time you build from it. On a USB hard drive, a first
build from a few hundred such packs can take hours.

The answer is to unpack them **once**, into a **golden set**: a full,
tidy collection of every game you have, one zip per game, that you build
everything else from.

### Making one

1. Keep your original packs where they are, as a fallback. You never need to
   touch them again unless you want to rebuild everything from scratch.
2. Build a collection of **everything**, with no category rules, to its own
   folder, ideally on a drive with room to spare:

   ```sh
   py romtools.py update --target "F:\Golden set" --scan "F:\ROM dump" --region-order USA,Japan,Europe --delete-left-out
   ```

   (or in the window: add the folder of packs under *Sources to scan* on the
   **Collection** tab, choose the target, leave every category on the Rules
   tab unticked, and press **Run**). You still get one version per game, in your
   region order, with clean names, box art and missing-games lists.
3. Let the first run take as long as it needs. It is the only slow one.
4. From then on, add new games through your [acquired folder](#adding-games-you-acquire)
   (**Add acquired games now**). That reads only the acquired folder, so it
   takes seconds, and works through your missing-games lists.
5. Export to your devices from the golden set: in
   the window, with the golden set as your target, use **Export now** on the
   **Devices** tab (`Export-Roms.ps1 -Source "F:\Golden set"`; Python:
   `py romtools.py export --source "F:\Golden set"`). Choose what goes on each
   device with a [saved device](#saved-devices),
   **[Systems and rules...](#systems-and-rules-for-a-device)** and
   **[Pick games...](#picking-the-games-for-a-device)**, so the golden set
   stays complete. For a smaller "best of" folder, build
   [top games](#top-games-experimental) from it.

Why it pays off:

- **No more unpacking.** One zip per game means a later build or export
  reads only the games it needs.
- **Small, quick updates.** New games go in a few at a time, not by
  rebuilding from the packs.
- **One source for every device.** Each device gets its own selection without
  you keeping several collections up to date.
- **Easy to back up**: one folder, already free of duplicates.

### Tips for speed

- **Use the Python version.** It works on several games at once
  ([Faster builds](#faster-builds-python-only)); PowerShell does one at a time.
- **Put the temporary folder on a fast drive**, ideally an internal SSD
  (the window's **Settings** tab, or `--workspace`). Unpacking writes every game
  there first ([Storage speed](#storage-speed-put-the-workspace-on-a-fast-drive)).
- **Keep the sets on a fast drive too**, if you can, for the first build.
  7-Zip reads a big archive slowly from an SD card or USB stick.
- **Don't run other copies to or from the same USB drive during a build.**
  Several programs reading and writing one drive at once slow every one of
  them down (Windows may even log retried reads in Event Viewer).
- **Keep unpacked sets** (Settings tab) if you will build from the packs again
  soon: later builds skip unpacking, at the cost of the space the unpacked
  games take.
- **Keep fingerprints on** ([Fingerprints](#fingerprints-faster-repeat-runs)):
  files already identified aren't read again.
- **Use an NTFS drive for the sets** rather than exFAT: the sorted view of
  your sets is then made of hard links, which take no time or space; on
  exFAT the files are copied.
- **Leave Work on at once on Automatic.** It keeps one processor free so the
  computer stays usable while it runs.

## Versions

The version is in the `VERSION` file next to this README; the window title and `--version` show it.
[CHANGELOG.md](CHANGELOG.md) says what each version changed. Each release has a git tag named
`roms-v<version>` (for example `roms-v1.0.0`).

Each release is also on the [releases page](https://github.com/StoryTyme/Big-Time-Phun/releases)
(needs access to the project), with two zips: the full one, and a lite one without the bundled
databases in `dat-seed` (it needs internet on the first run to download them). Check for updates in the window, or the update
question before a run, tells you which version you had and which you have now. A copy from a zip
cannot update itself: the window tells you when there is a newer version and opens its page.

## Reporting a bug

Something not working right? Thanks for telling us. Say what you did, what
happened and what you expected; the tools' version and the end of the log help
a lot.

- **In the window**: press **Report a bug** (top right). It shows those details
  and can open an email or a GitHub issue with them filled in (they are copied
  to your clipboard too). Look them over before sending: they can show your
  folder names.
- **By email**: write to [kid-boffo@proton.me](mailto:kid-boffo@proton.me).
- **On GitHub**: open an issue at
  [github.com/StoryTyme/Big-Time-Phun/issues](https://github.com/StoryTyme/Big-Time-Phun/issues/new)
  (you need a free GitHub account: [sign up](https://github.com/signup)).

### Logs

Every run keeps a log in the `logs` folder of [your own files](#your-own-files): everything it showed, with the
version, your system, the command and its settings at the top, and, if
something went wrong, the full details of the error (in the Python version, the
complete Python traceback). A run that fails says where its log is, and so does
the window when a run finishes. Attach the log to your report: **Report a bug**
names it and **Open log folder** opens the folder with it picked out.

- One run is one log: the steps a full run starts write into it too (in
  PowerShell, into files next to it named after the run, e.g.
  `2026-12-25 091500 Update-Collection - Clean-Roms.log`).
- The newest 30 runs are kept; older logs are deleted.
- Logs show your folder names, and the PowerShell version's also shows your
  Windows user and computer names (PowerShell writes them at the top). Look
  the log over before you send it. Rating keys are never written to it (the
  Python version masks them if they show up).
- The logs are yours, like your settings: they are never part of git or the
  shared zips.

## Credits and licenses

- The tools (the scripts, the Python port and these documents) are under the
  [MIT License](LICENSE).
- Music: "Famicom Connection" by **Sabrepulse** (2005), from
  [sabrepulse.bandcamp.com](https://sabrepulse.bandcamp.com/album/famicom-connection),
  under [Creative Commons Attribution-NonCommercial 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
  (CC BY-NC 4.0). It is not covered by the MIT License: share it only for
  non-commercial use, with this credit.
- The picture of the Kid (`assets\kc_*`) is not ours and is not covered by
  the MIT License either. If you own it and want it gone, open an issue and
  it will be replaced.
- The game databases shipped in `dat-seed` come from No-Intro, Redump, the
  libretro database and the LaunchBox Games Database, under their own terms.

## Notes

- Games are identified by checksum, not by name, against the No-Intro
  parent/clone databases.
- Files stored under chip names (`.u1`, `binary`, as in MAME-style SNES sets)
  that No-Intro doesn't know are kept when their internal header shows they are
  a real ROM (SNES, NES, Mega Drive, N64). They are named after another version
  in the same zip, else after the title in that header (`Star Fox 2`), and join
  that game like any other version. Files without such a header are left out as
  "not a ROM file"; so are joined chip sets that No-Intro doesn't know, whose
  extra chips can be a co-processor's program.
- Archive sources (zip, rar, 7z holding ROMs) are unpacked to a temporary
  folder with 7-Zip, which must be installed, and removed afterwards.
- Box art comes from [libretro-thumbnails](https://github.com/libretro-thumbnails),
  the collection RetroArch uses.
- Emulators and zips: Onion OS reads zipped ROMs for every cartridge system,
  but not PlayStation. Analogue Pocket cores need unzipped ROMs, which
  Export-Roms takes care of.
- Names: plain, full titles, with an article No-Intro moves to the end put
  back in front (`The Legend of Zelda - A Link to the Past.zip`). The region is added when it is not your first choice (`-Region`).
- Every curated game is a `.zip`, PlayStation included: few emulators read
  `.7z`. Export-Roms unpacks what a device needs unpacked.
