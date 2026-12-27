[Guide](../README.md) › **Commands and options**

# Commands and options

Every command, in both versions, and what each option does.

**On this page:** [All commands](#all-commands) · [Options several commands share](#options-several-commands-share) · [clean-roms (Clean-Roms.ps1)](#clean-roms-clean-romsps1) · [find-missing (Find-MissingGames.ps1)](#find-missing-find-missinggamesps1) · [free-homebrew (Get-FreeHomebrew.ps1)](#free-homebrew-get-freehomebrewps1) · [cover-art (Get-CoverArt.ps1)](#cover-art-get-coverartps1)

## All commands

Run them in `tools/roms/python`: `py romtools.py <command>` on Windows, `python3 romtools.py <command>` on Linux and
macOS. `py romtools.py <command> --help` lists every option of one. The PowerShell scripts are in
`tools\roms\powershell` (Windows PowerShell, `powershell.exe`); `Get-Help .\Clean-Roms.ps1 -Full` explains one.

| Command | PowerShell script | What it does |
|---|---|---|
| `gui` | `Start-RomGui.ps1` | **A window for all of it**: pick folders to scan, the target, every rule and step with check boxes, then Plan, Run or Wipe. See [The window](window.md#the-tabs). |
| `update` | `Update-Collection.ps1` | **Runs everything below in order** with the same rules: imports links (if given), builds every system not built yet, adds new discs, fetches free homebrew, cover art and missing lists, adds games you marked X, and copies to a device (if asked). Each script still works on its own. |
| `clean-roms` | `Clean-Roms.ps1` | Copies each ROM set (NES, SNES, Game Boy, GBC, GBA, Mega Drive/Genesis/32X, Nintendo 64, TurboGrafx-16/SuperGrafx, WonderSwan Color, Nintendo DS, Nintendo 3DS, Atari Lynx, Atari 2600, Game Gear, Master System, SG-1000, Atari 7800, ColecoVision, Intellivision, Channel F, Pokemon Mini, Commodore 64; in the Python version also Atari 5200 and Vectrex) into `<target>\<system>` (the collection folder you choose): one version per game (USA, else Japan, else PAL), plain names, fan hacks in `Hacks`, ROMs zipped, and a `_cleanup report.csv` saying what happened to every file. Originals are never changed. |
| `clean-discs` | `Clean-Discs.ps1` | The same for disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, and in Python Sega CD) into `<target>\PlayStation`, `PlayStation 2`, `PlayStation Portable`, `Saturn`, `Dreamcast`, `TurboGrafx-CD` and `Sega CD`: one `.zip` per game holding all its files and discs. See [Disc systems](systems.md#disc-systems-playstation-playstation-2-psp-saturn-dreamcast-turbografx-cd). |
| `clean-arcade` | `Clean-Arcade.ps1` | Builds the arcade games from your MAME sets (any MAME version) into `<target>\Arcade\FBNeo` and `Arcade\MAME 2003-Plus`, for the two arcade emulators handhelds and RetroArch run, BIOS sets and sound samples included. See [Arcade](systems.md#arcade-finalburn-neo-and-mame-2003-plus). |
| `sort-sources` | `Sort-Sources.ps1` | Sorts any folder of games (any systems, any layout) into `<folder>\_rom-workspace\<system>` with hard links (no extra space, your files untouched), and records those folders as sources. |
| `wipe` | `Remove-Collection.ps1` | Wipes a collection to start fresh: deletes only what these scripts made (the games in each `_cleanup report.csv`, their art, our CSVs), shows what would go and asks first. |
| `rewind` | `Rewind-Collection.ps1` | Takes back what a run did to the collection, or redoes it. See [Rewind](rewind.md). |
| `import-links` | `Import-Links.ps1` | Downloads the files at links you give (on the command line or in a file), works out which system each belongs to, and adds them with the same rules and naming. Only for files you have the right to download. |
| `add-hacks` | `Add-RomHacks.ps1` | Patches games with ROM hacks (`.ips`, `.ups`, `.bps`, `.xdelta`, `.aps`, `.ppf`, `.rup`, `.bdf`, loose or in a `.zip`/`.7z`/`.rar`), cartridge and disc games alike, and puts each in its system's folder, named after the hack. Finds the game each hack was made for by itself. See [Adding ROM hacks](rom-hacks.md#adding-rom-hacks). |
| `cover-art` | `Get-CoverArt.ps1` | Downloads box art into `Cover Art` inside each curated folder, named like the game. Running it again fetches only what is missing. |
| `find-missing` | `Find-MissingGames.ps1` | Writes `_missing games.csv` in each curated folder: released games you have no version of. Adds games you mark as acquired. It downloads no games. |
| `free-homebrew` | `Get-FreeHomebrew.ps1` | Downloads missing homebrew (GB, GBC, GBA, NES) that its authors share for free on [Homebrew Hub](https://hh.gbdev.io): originals to `Homebrew Downloads\<system>` in your game sets folder, which `Clean-Roms.ps1` also reads, and a named copy into the curated folder. |
| `export` | `Export-Roms.ps1` | Copies the curated collection to a device's SD card in the folders that device expects (OnionOS, MustardOS or Analogue Pocket), or for RetroArch (with ready playlists and box art), RetroPie or Batocera, or fits whatever folders are already on a card or front end (Generic). |
| `remote` | `Sync-Remote.ps1` | Pushes the collection to a server, NAS or handheld over SFTP (with [rclone](https://rclone.org)): sends only the games it doesn't have yet, lists the rest as "already on the server", and never deletes or overwrites there unless you mirror on purpose, with your mirror password. Also pulls the games you are missing, lets you choose games from its full list, and connects to a host's message board. See [SFTP servers](servers.md#sftp-servers). |
| `fast-zip` | (Python only) | Fetches (`get`) or takes away (`remove`) the optional add-on that zips disc games about 8 times faster. See [Speed](speed.md#tips-for-speed). |
| `host` | `Host-Collection.ps1` | Makes this computer an SFTP host: clients read the collection and can't change it, and the games they send are added when it is missing them. Off until you start it. See [Hosting your collection](servers.md#hosting-your-collection). |
| `top-games` | `Get-TopGames.ps1` | **Experimental; needs internet.** Builds a *separate* collection of only the best-rated games of each system (top 25 to 500, or any number), from your sets, using community and critic ratings. Only for a folder you don't mind having cleared and rebuilt. See [Top games (experimental)](top-games.md#top-games-experimental). |
| `dat-seed` | `Update-DatSeed.ps1` | Refreshes the copy of the game databases (and top-games' LaunchBox ratings) shipped with the tools (`dat-seed`), used when there is no internet. `-InstallHook` makes every `git push` check it first. For whoever publishes updates. |
| `common.py` | `RomDats.ps1` | Shared helper: the game databases, the category rules and the exceptions. Not run on its own. |

> **How options are written here.** The tables on these pages give the PowerShell spelling. In Python the same option is
> in lower case with dashes: `-DropAll -Only NES,SNES -Plan` is `--drop-all --only NES,SNES --plan`.

The options of the other commands are on their own pages: [export](devices.md#every-export-option),
[remote and host](servers.md), [add-hacks](rom-hacks.md), [top-games](top-games.md),
[sort-sources, import-links](building.md) and [wipe](getting-started.md#starting-fresh).

## Options several commands share

| Option | What it does |
|---|---|
| `-Only <systems>` | Do these systems only, e.g. `-Only NES,SNES`. Names: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64, PCE (TurboGrafx-16 / PC Engine, SuperGrafx included), WSC (WonderSwan Color, WonderSwan included), NDS (Nintendo DS), 3DS (Nintendo 3DS), LYNX (Atari Lynx), A2600 (Atari 2600), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket and Color), A5200 (Atari 5200) and VECTREX (both Python only), PS1, PS2, PSP, SAT (Saturn), DC, PCECD (TurboGrafx-CD) and SCD (Sega CD, Python only) (Find-MissingGames, Get-CoverArt; built by Clean-Discs), ARCADE (Get-CoverArt; built by Clean-Arcade) (Get-FreeHomebrew: GB, GBC, GBA, NES). Default: all. |
| `-Region <region>` | Your preferred region. Default: USA (World and Canada releases count as USA). Any No-Intro region works: `Japan`, `Europe` (or `PAL`), `Germany`, `France`, `Korea`... The rest follow USA, Japan, Europe (for a European country: Europe, USA, Japan). The region is left out of names when it is your first choice. |
| `-RegionOrder <list>` | The whole order, e.g. `-RegionOrder Europe,USA,Japan`. With `-Region`, the region given goes first and this list follows. |
| `-OnlyRegions` | Leave out games released in none of the regions of your order (window: **Leave out games from regions I didn't tick**, Regions tab). Off by default: the order only says which release you prefer, and a game that exists only elsewhere is kept. Games on your exceptions list stay, and so do hacks, translations into English and games of no known region. The games left out are in the missing-games (skipped) list, and with `-DeleteLeftOut` a run also deletes those already in the collection. Arcade games are not affected. For one device only: `-LeaveOut regions`. |
| `-ExtraDat "SYS=link-or-path"` | Use another game database too (Logiqx XML `.dat`, or a zip of them), for a system named as in `-Only`. Links are downloaded and refreshed like the others. Added to your extra-databases file, so it applies to every later run. They never override No-Intro or Redump; they only identify what those don't know. |
| `-ExtraDatFile <path>` | That file: one `SYS link-or-path` per line. Default: `extra-dats.txt` in [your own files](getting-started.md#your-own-files). A path you give is remembered (`ROM_EXTRA_DATS`). |
| `-DatPath <folder>` | Where the downloaded game databases are kept (No-Intro, genres, Homebrew Hub index). Remembered for later runs of every script, as the user environment variable `ROM_DAT_PATH`. The first time, databases already downloaded are copied there. Default: the remembered folder, else `tools\roms\dat`. |
| `-MaxAgeDays <n>` | Download the No-Intro and genre databases again once they are older than this. Default: 30. The Homebrew Hub index is always refreshed after 7 days. |
| `-RefreshDats` | Download all the databases again now, whatever their age. |

## clean-roms (Clean-Roms.ps1)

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

## find-missing (Find-MissingGames.ps1)

| Option | What it does |
|---|---|
| `-Region`, `-RegionOrder` | Which release each missing-games row names. Passed on when adding games. |
| `-OnlyRegions` | Games released in none of your regions are not missing: they go to the skipped list. Passed on when adding games. |
| `-DropUnlicensed` | Leave unlicensed games off the lists. |
| `-DropHomebrew` | Leave homebrew off the lists. |
| `-NoAdd` | Only write the lists. Don't add games marked X. |
| `-NoZip` | When adding games, copy unzipped ROMs as they are. |
| plus | `-Only`, the `-Drop` category switches, `-KeepTitle`, `-KeepTitleFile`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

## free-homebrew (Get-FreeHomebrew.ps1)

| Option | What it does |
|---|---|
| `-Plan` | List what would be downloaded. Download nothing. |
| plus | `-Only`, the `-Drop` category switches (no `-DropMultiPacks`), `-KeepTitle`, `-KeepTitleFile`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

## cover-art (Get-CoverArt.ps1)

| Option | What it does |
|---|---|
| `-Parallel <n>` | How many pictures to download at once. Default: 8. |
| plus | `-Only`, `-DatPath`, `-MaxAgeDays`, `-RefreshDats`. |

---

← [Speed](speed.md) · [Guide](../README.md) · [Help](help.md) →
