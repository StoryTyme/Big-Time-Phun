[Guide](../README.md) › **Commands and options**

# Commands and options

Every command, and what each option does.

**On this page:** [All commands](#all-commands) · [Options several commands share](#options-several-commands-share) · [clean-roms](#clean-roms) · [find-missing](#find-missing) · [free-homebrew](#free-homebrew) · [cover-art](#cover-art)

## All commands

Run them in `tools/roms/python`: `py romtools.py <command>` on Windows, `python3 romtools.py <command>` on Linux and
macOS. `py romtools.py <command> --help` lists every option of one. For the scripts of the
versions before 2.0.0, see the [legacy PowerShell guide](legacy-powershell.md).

| Command | What it does |
|---|---|
| `gui` | **A window for all of it**: pick folders to scan, your collection, every rule and step with check boxes, then Preview, Make it Boffo! (run) or Wipe collection... See [The window](window.md#the-tabs). |
| `update` | **Runs everything below in order** with the same rules: imports links (if given), builds every system not built yet, adds new discs, fetches free homebrew, cover art and missing lists, adds games you marked X, and copies to a device (if asked). Each command still works on its own. |
| `clean-roms` | Copies each ROM set (NES, SNES, Game Boy, GBC, GBA, Mega Drive/Genesis/32X, Nintendo 64, TurboGrafx-16/SuperGrafx, WonderSwan Color, Nintendo DS, Nintendo 3DS, Atari Lynx, Atari 2600, Game Gear, Master System, SG-1000, Atari 7800, ColecoVision, Intellivision, Channel F, Pokemon Mini, Commodore 64, Atari 5200, Vectrex, MSX/MSX2) into `<target>\<system>` (the collection folder you choose): one version per game (USA, else Japan, else PAL), plain names, fan hacks in `Hacks`, ROMs zipped, and a `_cleanup report.csv` saying what happened to every file. Originals are never changed. |
| `clean-discs` | The same for disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD, GameCube) into `<target>\PlayStation`, `PlayStation 2`, `PlayStation Portable`, `Saturn`, `Dreamcast`, `TurboGrafx-CD`, `Sega CD`, `3DO`, `Neo Geo CD` and `GameCube`: one `.zip` per game holding all its files and discs. See [Disc systems](systems.md#disc-systems-playstation-playstation-2-psp-saturn-dreamcast-turbografx-cd-sega-cd-3do-neo-geo-cd-gamecube). |
| `clean-arcade` | Builds the arcade games from your MAME sets (any MAME version) into `<target>\Arcade\FBNeo`, `Arcade\MAME 2003-Plus`, `Arcade\Atomiswave`, `Arcade\Naomi` and `Arcade\Naomi 2`, for the arcade emulators handhelds and RetroArch run, BIOS sets and sound samples included. See [Arcade](systems.md#arcade-finalburn-neo-and-mame-2003-plus). |
| `sort-sources` | Sorts any folder of games (any systems, any layout) into `<folder>\_rom-workspace\<system>` with hard links (no extra space, your files untouched), and adds those folders to the ones you build from. |
| `wipe` | Wipes a collection to start fresh: deletes only what these tools made (the games in each `_cleanup report.csv`, their art, our CSVs), shows what would go and asks first. |
| `strays` | Finds files in the collection that don't belong there: a game you have twice, homebrew, test pictures (`--move-all` moves them to a folder beside it). See [Strays](building.md#strays). |
| `keep-both` | Keeps a game beside another one that the databases file as the same game (`--add NAME`, `--remove NAME`, `--looks on`). See [Keep both](building.md#keep-both). |
| `rewind` | Takes back what a run did to the collection, or redoes it. See [Rewind](rewind.md). |
| `watcho` | Says what the files are that you downloaded (a game and its system, a patch, a part of something), and with `--move` puts the games in your folder for games you got and the patches in your patches folder. Only what is surely a game moves. `--put-back 3` moves the last three back. See [Boffo Will Watcho](building.md#boffo-will-watcho) |
| `import-links` | Downloads the files at links you give (on the command line or in a file), works out which system each belongs to, and adds them with the same rules and naming. Only for files you have the right to download. |
| `add-hacks` | Patches games with ROM hacks (`.ips`, `.ups`, `.bps`, `.xdelta`, `.aps`, `.ppf`, `.rup`, `.bdf`, loose or in a `.zip`/`.7z`/`.rar`), cartridge and disc games alike, and puts each in its system's folder, named after the hack. Finds the game each hack was made for by itself. See [Adding ROM hacks](rom-hacks.md#adding-rom-hacks). |
| `find-hacks` | Lists the ROM hacks, translations and improvements made for games you have, with their pages (SNES, N64, GBA). Words narrow it down; so do `--only`, `--all`, `--every-language` and `--most`. Downloads only the list. See [Finding hacks](rom-hacks.md#finding-hacks-for-your-games). |
| `cover-art` | Downloads box art into `Cover Art` inside each curated folder, named like the game. Running it again fetches only what is missing. |
| `find-missing` | Writes `_missing games.csv` in each curated folder: released games you have no version of. Adds the games you marked X. It downloads no games. |
| `free-homebrew` | Downloads missing homebrew (GB, GBC, GBA, NES) that its authors share for free on [Homebrew Hub](https://hh.gbdev.io): originals to `Homebrew Downloads\<system>` in your main folder to build from, which `clean-roms` also reads, and a named copy into the curated folder. |
| `export` | Copies the curated collection to a device's SD card in the folders that device expects (OnionOS, MustardOS or Analogue Pocket), or for RetroArch (with ready playlists and box art), RetroPie or Batocera, or fits whatever folders are already on a card or front end (Generic). |
| `remote` | Pushes the collection to a server, NAS or handheld over SFTP (with [rclone](https://rclone.org)): sends only the games it doesn't have yet, lists the rest as "already on the server", and never deletes or overwrites there unless you mirror on purpose, with your mirror password. Also pulls the games you are missing, lets you choose games from its full list, can split a pull between several servers (`--split`, experimental), and connects to a host's message board. See [SFTP servers](servers.md#sftp-servers). |
| `fast-zip` | Fetches (`get`) or takes away (`remove`) the optional add-on that zips disc games about 8 times faster. See [Speed](speed.md#tips-for-speed). |
| `host` | Makes this computer an SFTP host: clients read the collection and can't change it, and the games they send are added when it is missing them. Off until you start it. See [Hosting your collection](servers.md#hosting-your-collection). |
| `vouch` | Lets a new computer of yours in at your hosts, from one they trust, with a one-time code ([how](servers.md#vouch-let-a-client-in-from-elsewhere)). `link` lets two hosts pull from each other ([how](servers.md#link-two-hosts-from-a-third-computer)). |
| `top-games` | **Needs internet.** Builds a *separate* collection of only the best-rated games of each system (top 25 to 500, or any number), from your folders, using community and critic ratings. Only for a folder you don't mind having cleared and rebuilt. See [Top games](top-games.md#building-a-top-games-collection). |
| `next` | What should I play next, and what should I get next? `play` picks games from your collection, `get` from its missing lists (`--wish` puts them on your wish list), `wishes` shows that list and `never` the games you don't want suggested. `--only`, `--count` and `--chance` narrow it down. See [the window](window.md#what-should-i-play-next). |
| `badges` | How Boffo are you? The badges this computer has, and how to earn the others. See [the trophy case](window.md#how-boffo-are-you). |
| `dat-seed` | Refreshes the copy of the game databases (and top-games' LaunchBox ratings) shipped with the tools (`dat-seed`), used when there is no internet. `--install-hook` makes every `git push` check it first. For whoever publishes updates. |

The options of the other commands are on their own pages: [export](devices.md#every-export-option),
[remote and host](servers.md), [add-hacks](rom-hacks.md), [top-games](top-games.md),
[sort-sources, import-links](building.md) and [wipe](getting-started.md#starting-fresh).

## Options several commands share

| Option | What it does |
|---|---|
| `--only <systems>` | Do these systems only, e.g. `--only NES,SNES`. Names, by maker: NES, GB (Game Boy), SNES, VB (Virtual Boy), N64, GBC, GBA, GC (GameCube), POKEMINI (Pokemon Mini), NDS, 3DS; SG1000 (SG-1000), SMS (Master System), MD (Mega Drive / Genesis), GG (Game Gear), SCD (Sega CD), SAT (Saturn), DC (Dreamcast); PS1, PS2, PSP; A2600 (Atari 2600), A5200 (Atari 5200), A7800 (Atari 7800), LYNX (Atari Lynx), JAGUAR (Atari Jaguar); PCE (TurboGrafx-16 / PC Engine, SuperGrafx included), PCECD (TurboGrafx-CD); NGCD (Neo Geo CD), NGP (Neo Geo Pocket and Color); CHANF (Channel F), INTV (Intellivision), COLECO (ColecoVision), VECTREX, 3DO, WSC (WonderSwan and Color); C64 (Commodore 64), MSX (MSX2 included), AMIGA (WHDLoad); PICO8 (PICO-8), TIC80 (TIC-80); ARCADE (`cover-art`; built by `clean-arcade`). The disc systems (GC, SCD, SAT, DC, PS1, PS2, PSP, PCECD, NGCD, 3DO) work with `find-missing` and `cover-art`, and are built by `clean-discs` (`free-homebrew`: GB, GBC, GBA, NES). Default: all. |
| `--region <region>` | Your preferred region. Default: USA (World and Canada releases count as USA). Any No-Intro region works: `Japan`, `Europe` (or `PAL`), `Germany`, `France`, `Korea`... The rest follow USA, Japan, Europe (for a European country: Europe, USA, Japan). The region is left out of names when it is your first choice. |
| `--region-order <list>` | The whole order, e.g. `--region-order Europe,USA,Japan`. With `--region`, the region given goes first and this list follows. |
| `--only-regions` | Leave out games released in none of the regions of your order (window: **Leave out games from regions I didn't tick**, Regions tab). Off by default: the order only says which release you prefer, and a game that exists only elsewhere is kept. Games on your always-keep list stay, and so do hacks, translations into English and games of no known region. The games left out are in the missing-games (skipped) list, and with `--delete-left-out` a run also deletes those already in the collection. Arcade games are not affected. For one device only: `--leave-out regions`. |
| `--extra-dat "SYS=link-or-path"` | Use another game database too (Logiqx XML `.dat`, or a zip of them), for a system named as in `--only`. Links are downloaded and refreshed like the others. Added to your extra-databases file, so it applies to every later run. They never override No-Intro or Redump; they only identify what those don't know. |
| `--extra-dat-file <path>` | That file: one `SYS link-or-path` per line. Default: `extra-dats.txt` in [your own files](getting-started.md#your-own-files). A path you give is remembered (`ROM_EXTRA_DATS`). |
| `--dat-path <folder>` | Where the downloaded game databases are kept (No-Intro, genres, Homebrew Hub index). Remembered for later runs of every command, as the user environment variable `ROM_DAT_PATH`. The first time, databases already downloaded are copied there. Default: the remembered folder, else `tools\roms\dat`. |
| `--max-age-days <n>` | Download the No-Intro and genre databases again once they are older than this. Default: 30. The Homebrew Hub index is always refreshed after 7 days. |
| `--refresh-dats` | Download all the databases again now, whatever their age. |

<a name="clean-roms-clean-romsps1"></a>

## clean-roms

| Option | What it does |
|---|---|
| `--mode plan` | Default. Dry run: writes `reports\<system>.csv` saying what would be kept, renamed or dropped, and why. Copies nothing. |
| `--mode copy` | Builds `<target>\<system>`. Refuses to write into a system folder that already exists: rename or delete it first. |
| `--source <path>` | Read ROMs from this folder or archive too, this run only, for the one system given with `--only`: `--only N64 --source "E:\My N64 set"`. To read it every time, add it to your `sources.txt`. |
| `--mode add` | Adds the games marked X in **Manually Acquired** to the existing folders. Normally run for you by `find-missing`. |
| `--list-found` | With `--mode add`: write `_found games.csv`, the missing games your folders hold, even when none is marked. `find-missing` uses it with `--search-all-sources` for the **Where** column. |
| `--add-source <path>` | With `--mode add` and one system: add every game in this folder that the collection doesn't have yet (hacks included), and remember the folder as a source. `import-links` uses it. |
| `--drop-hacks` | Leave out fan hacks. (Kept by default, in a `Hacks` subfolder.) |
| `--drop-translations` | Leave out English fan translations and keep the original Japanese game instead. |
| `--drop-prototypes` | Leave out prototypes, betas and demos, even when no released version exists. |
| `--drop-unlicensed` | Leave out unlicensed games. |
| `--drop-homebrew` | Leave out homebrew, including the Homebrew Hub downloads. |
| `--no-zip` | Copy unzipped ROMs as they are instead of zipping them. Messy zips (several files, chip dumps) are still rewritten as clean zips. |
| `--delete-left-out` | With `--mode add`: also delete the games already in the folder that the rules now leave out (a category you ticked since, a program), and swap a game for a better version of it when one turns up. Its cover art goes too, and the folder's report is updated. Off by default; `--mode plan` with it lists what would go (`would delete ...`). Games whose source files are gone are never deleted. `clean-discs`, `clean-arcade` and `update` take it too; in the window it is **Also delete them if they are in my collection already** (Rules tab) on the Rules tab. |
| plus | `--only`, `--region`, `--region-order`, `--only-regions`, the `--drop-...` category switches, `--keep-title`, `--keep-title-file`, `--dat-path`, `--max-age-days`, `--refresh-dats`, `--extra-dat`, `--extra-dat-file`. |

Which copy of a game is kept: one that No-Intro lists as it is always beats a
hack, overdump, bad or pirate dump of the same game, whatever its region; then
your region order decides.

<a name="find-missing-find-missinggamesps1"></a>

## find-missing

| Option | What it does |
|---|---|
| `--region`, `--region-order` | Which release each missing-games row names. Passed on when adding games. |
| `--only-regions` | Games released in none of your regions are not missing: they go to the skipped list. Passed on when adding games. |
| `--drop-unlicensed` | Leave unlicensed games off the lists. |
| `--drop-homebrew` | Leave homebrew off the lists. |
| `--no-add` | Only write the lists. Don't add games marked X. |
| `--no-zip` | When adding games, copy unzipped ROMs as they are. |
| plus | `--only`, the `--drop-...` category switches, `--keep-title`, `--keep-title-file`, `--dat-path`, `--max-age-days`, `--refresh-dats`. |

<a name="free-homebrew-get-freehomebrewps1"></a>

## free-homebrew

| Option | What it does |
|---|---|
| `--plan` | List what would be downloaded. Download nothing. |
| plus | `--only`, the `--drop-...` category switches (no `--drop-multipacks`), `--keep-title`, `--keep-title-file`, `--dat-path`, `--max-age-days`, `--refresh-dats`. |

<a name="cover-art-get-coverartps1"></a>

## cover-art

| Option | What it does |
|---|---|
| `--parallel <n>` | How many pictures to download at once. Default: 8. |
| plus | `--only`, `--dat-path`, `--max-age-days`, `--refresh-dats`. |

<a id="words"></a>

## The words in the options

The window speaks plainly; the options keep the names they always had, so your scripts go on working.

| Option | In the window |
| --- | --- |
| `--target` | Your collection (its folder) |
| `--source`, `sources.txt` | The folders you build from |
| `--acquired-path`, `--add-acquired` | Games you got |
| `--plan`, `--mode plan` | Preview |
| `--keep-title`, `keep-titles.txt` | Always-keep list |
| `--delete-left-out` | Also delete them if they are in my collection already |

---

← [Speed](speed.md) · [Guide](../README.md) · [Help](help.md) →
