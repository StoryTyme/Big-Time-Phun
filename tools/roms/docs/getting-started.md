[Guide](../README.md) › **Getting started**

# Getting started

Download it, choose where your collection goes, and do a first run.

**On this page:** [Install it](#install-it) · [Your first run](#your-first-run) · [Your own files](#your-own-files) · [Carrying it with you](#carrying-it-with-you) · [Opening the tools from another computer](#opening-the-tools-from-another-computer) · [Without internet](#without-internet) · [Starting fresh](#starting-fresh) · [Versions and updates](#versions-and-updates)

## Install it

The tools run on Windows, Linux and macOS.

**Windows: batteries included, nothing to install**

1. [Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) the zip whose name ends in `-windows` and unzip it (not inside the zip).
2. Double-click `Start ROM Utilities.cmd`. Windows may ask first, as with every download: *More info*, *Run anyway*.

Python, 7-Zip and rclone (for hosting and syncing) are in its `runtime` folder, unchanged from [python.org](https://www.python.org),
[7-zip.org](https://www.7-zip.org) and [rclone.org](https://rclone.org), and used by these tools only. The game databases are in it too. The first time, the window offers to put a shortcut on your desktop; later that is **Add to desktop** on its **Settings** tab.
Commands work too: `runtime\python\python.exe python\romtools.py --help`.

**Linux: batteries included, nothing to install**

1. [Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) the zip whose name ends in `-linux` and unzip it. It is for 64-bit PCs (x86-64).
2. Run `Start ROM Utilities.sh`: in a terminal in that folder, `"./Start ROM Utilities.sh"`. Many file managers can also start it (right-click, *Run as a program*).
3. The first time, the window offers to add itself to your applications menu. Later: **Add to menu** on its **Settings** tab, or `"./Start ROM Utilities.sh" --menu`.

It brings Python, 7-Zip and rclone in its `runtime` folder, used by these tools only. If it won't start, the unzip program dropped the permission to run it:
`chmod +x "Start ROM Utilities.sh"`. On an ARM board (a Raspberry Pi), take the plain zip and see [python/README.md](../python/README.md).

**macOS: a few steps**

Apple only lets an app open without warnings when it comes from a paid developer account, and we have no Mac to test one on, so there is no such download.
It is still easy: [python/README.md](../python/README.md#macos).

**Windows: with your own Python** (the other zips, or a git copy)

1. Install Python 3 (3.8 or newer), either way:
   - From [python.org/downloads](https://www.python.org/downloads/): run the
     installer and tick **"Add python.exe to PATH"** on its first screen. Keep
     the default options; they include the window's toolkit (tcl/tk).
   - Or in a terminal: `winget install Python.Python.3.14`
2. Install [7-Zip](https://www.7-zip.org) (or `winget install 7zip.7zip`) for
   `.7z` and `.rar` sets.
3. Open the window: double-click `Start ROM Utilities.cmd` or `python\romtools-gui.pyw`. Or from a terminal
   in `tools\roms\python`: `py romtools.py gui`, or `py romtools.py --help` for
   every command.

**Linux with your own Python** (the other zips, or a git copy): [python/README.md](../python/README.md) says what to install.

**Coming from the PowerShell version?** It is gone since 2.0.0. Your collection, settings and saved devices carry over: open the
window and go on. [Legacy PowerShell guide](legacy-powershell.md) has each script's new command.

## Your first run

**First, choose where your collection goes.** The tools never assume a drive:
until you choose a folder for your collection, nothing is built and the
window's **Preview** and **Make it Boffo!** (run) stay greyed out.

- In the window: **Collection** tab, *Your collection*, **Browse...**. It is remembered,
  and the command line uses it too.
- On the command line: `--target "E:\Curated ROMs"`, or set
  the `ROM_TARGET` environment variable. A command that needs a collection and has
  none stops and says so, without creating anything.
- Choose a **folder**, not a whole drive: `E:\` is refused, `E:\Curated ROMs` is fine.
- Every run starts by saying where it writes and what that drive is, so a wrong
  pick is easy to spot: `Collection: E:\Curated ROMs on drive E: 'ROMS' (removable, 73 GB free of 120 GB)`.
  The window shows the same under that box.

Your **main folder to build from** and **folder with games you got** (below) are only read: the
tools never create them.

The whole workflow in one command:

```sh
cd tools/roms/python
py romtools.py update --target "E:\Curated ROMs" --drop-all --plan      # dry run: changes nothing
py romtools.py update --target "E:\Curated ROMs" --drop-all             # build / update everything
py romtools.py update --target "E:\Curated ROMs" --drop-all --export-to F:\ --device Onion
```

Once you have chosen it in the window, `--target` can be left out.

Options: `--only` (any systems), `--url`/`--url-file` (import links first),
`--export-to` with `--device Onion|Pocket|MustardOS|BananaOS|AmberELEC|Knulli|Android|EmuDeck|RetroDECK|RetroArch|RetroPie|Batocera|Generic` (and `--retroarch-path`; for Generic `--profile-name`,
`--save-profile`, `--no-prompt`), `--no-build`, `--no-homebrew`, `--no-art` (no cover art at all: none fetched or copied),
`--no-missing`, `--hacks` and `--no-hacks` (export), plus every rule and database switch below.
A failed step is reported at the end and the others still run.
`py romtools.py update --help` lists every option.

Each run of `update` first asks whether to check for updates
(`git pull` in the folder you opened the tools from). If that can't be done
(git not installed, not signed in to GitHub, no network, local changes in the
way) it says why and carries on. `--check-updates` / `--no-update-check` answer
the question in advance.

`--target <folder>` says where the collection is (a folder already holding one
is added to; a whole drive is refused), and
`--scan <folders>` sorts folders of mixed games in first (`sort-sources`). The
other commands use the collection you chose in the window, or the `ROM_TARGET`
environment variable, and stop if there is none. `ROM_WORKSPACE` (or the
window's **Temporary folder** box on the Settings tab) sets the temporary unpacking folder; by default it
is `romtools\workspace` in your own app data folder (`%LOCALAPPDATA%`; Linux and
macOS: `~/.cache/romtools`), never another drive.

**Your games in another folder?** The built-in source folders
(`NES COMPLETE (U) [!] ROMSET`, `PCERen`, `Playstation` and so on), `Homebrew
Downloads` and the default `Acquired ROMs` are all looked for in one folder,
your **main folder to build from**. There is none until you set one: set the **main folder to
build from** on the window's **Settings** tab, or the `ROM_SETS` environment variable (for example
`setx ROM_SETS "C:\Users\you\Downloads\ROM dump"`). Other folders go in
`sources.txt` (in [your own files](#your-own-files)), one `<system> <folder>` per line.

Or step by step, each command on its own:

```sh
cd tools/roms/python
py romtools.py clean-roms --drop-all                # dry run: writes the reports
py romtools.py clean-roms --drop-all --mode copy    # builds the collection (ROM_TARGET, or the window's)
py romtools.py free-homebrew --drop-all
py romtools.py cover-art
py romtools.py find-missing --drop-all
py romtools.py export --destination F:\ --device Onion --plan
```

Use the same `--drop-...`, `--keep-title` and `--region-order` switches on every run and
every command, or they will disagree about what belongs in the collection.
If your collection is built with `--drop-all`, add it to every run:
`find-missing --drop-all`, `clean-roms --drop-all` and so on.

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
  including your [sorted folders](building.md#sorting-any-folder-of-games).
- `keep-both.txt` (the games you [keep beside another version](building.md#keep-both)).
- `keep-titles.txt` (your always-keep list) and `extra-dats.txt` (extra databases).
- `devices.json` (saved devices) and `export-profiles.json` (Generic profiles).
- `custom-picture.png` (the window's picture, if you picked one).
- `pull-art.txt` and `export-art.txt` (your own drawings [at the end of a pull or an export](window.md), if you made them) `run-times.json` (how long each step took) and `patch-games.json` (which game you downloaded a patch for).
- `watcho.json`: what [Boffo Will Watcho](building.md#boffo-will-watcho) moved, so that it can be put back. `watcho-seen.json`: what he has seen in his folders, to tell what came while the tools were closed.
- `badges`: your [trophy case](window.md#how-boffo-are-you), a small file for each badge you earned.
- `host` (the settings and key of [your hosted collection](servers.md#hosting-your-collection))
- `remotes.json` (your [servers](servers.md#sftp-servers)), `known_hosts`
  (their keys), `mirror-password.json` (a salted hash of your mirror password,
  never the password) and `bin` (rclone, if the tools downloaded it).
- `reports`: what each preview said (`<system>.csv`), and the saved
  [fingerprints](speed.md#fingerprints-faster-repeat-runs). On Linux they are beside the logs.
- `logs` (see [Logs](help.md#logs)).

The folder is per computer on
purpose: most choices name drives and folders of that computer.

- **Updating from 1.13 or older:** the first run moves these files from
  `tools/roms` into that folder, once (each is copied and checked before the
  old one goes), and says so. If the folder already has one of them, that one
  is used and the old copy is renamed `<name>.old`.
- **Somewhere else:** set `ROM_USER_DIR` to a folder of your choice.
- **Portable (a copy on a USB drive):** see [Carrying it with you](#carrying-it-with-you).
- The databases (`dat`) and the temporary folder stay where they were: they are
  big, and the tools make them again when needed.
- **Updating from 1.19 or older:** the reports were in `tools/roms/reports`. The
  first run copies them to your user folder and leaves the old ones, which you
  can delete.

## Carrying it with you

The tools, your settings and your collection can live on one USB drive, and work on any computer you
plug it into:

1. Unzip the tools onto the drive, for example into `ROM tools`.
2. Open the window from there, and on the **Settings** tab tick **Keep my settings with these tools (portable)**. It copies your settings,
   always-keep list, saved devices, servers and lists into that folder and opens again; from then on everything is kept there, reports
   and logs too, and nothing on the computers you use it on. This computer keeps its own copy, for other copies of the tools.
   Untick it to go back. (It is a file named `portable.txt` next to `START HERE.txt`.)
3. Keep the collection on the same drive, and pick it as your collection on the Collection tab.

On another computer:

- With the `-windows` zip, a Windows computer needs nothing else. Others can use the same folder, with Python and 7-Zip
  ([Install it](#install-it)). The game databases are on the drive too, so it works [without internet](#without-internet).
- The drive may get another letter or path there. The collection, the folders you build from and others on it are found again by themselves.
  (Also in a normal copy on Windows: when a USB drive with your collection gets another letter, it is found by the drive itself.)
- The temporary folder for unpacking is on that computer, unless you choose another one (Settings tab).
- Your servers' keys are files on the computer that made them. Pair each computer on its own, and don't carry a key around: a lost
  drive would then open your collection. For the same reason, keep the drive safe: your settings on it can be read, with your
  rating keys and the identity of your hosting (not your servers' passwords).

Use a drive that Windows, macOS and Linux can all write to (exFAT), and eject it before you unplug it.

## Opening the tools from another computer

You can share the tools' folder on your network and start the window from another
PC, for example with a shortcut. The tools then run on that PC, with its own
settings, saved devices, reports and logs; only the program and the databases are
shared. Pick your collection there by the path that PC sees (a network path or its own
drive letter).

Only one PC at a time changes a collection. While a run does, a small file named
`_collection in use.lock` is in the collection's folder, and a run on another PC
stops and says which PC is working on it. Games clients send to a hosted
collection wait their turn. The file goes away by itself when the run ends, also
when it is stopped or the PC is switched off (a network drive may take a few
minutes to notice). Both PCs need version 1.20.0 or newer. Previews and exports change
nothing in the collection, so they never wait.

## Without internet

**Top games** still needs internet to build (cover art) and
for the IGDB and RAWG ratings, but its LaunchBox ratings ship in `dat-seed`
too. See [Top games](top-games.md#building-a-top-games-collection).

The scripts download their game databases (No-Intro, Redump, genres) and
refresh them every 30 days. A copy ships with the tools in `dat-seed`, so a
first run works offline: a database that is missing and can't be downloaded is
copied from there, with a note saying how old it is. When a refresh fails (no
internet, a site down), the tools warn once and carry on with the copy they
have. Only cover art, homebrew and links need the internet.

To keep the shipped copy current (whoever pushes updates):

```sh
py romtools.py dat-seed                  # copy the newest downloaded databases into dat-seed
py romtools.py dat-seed --install-hook   # once: every git push checks dat-seed first
```

With the hook, a push stops and says so when `dat-seed` is out of date or not
committed (`git add tools/roms/dat-seed`, commit, push again). It never
downloads anything, so a push never waits on a website.

## Starting fresh

```sh
py romtools.py wipe --plan            # what a wipe of your collection would delete
py romtools.py wipe --only N64,PCE    # wipe two systems (asks first)
```

Only folders with a `_cleanup report.csv` are touched, and in them only the
games listed there, the [ROM hacks you added](rom-hacks.md#adding-rom-hacks) (listed in
`_hacks.csv`), their cover art, `.m3u` playlists and our CSV files.
Anything else stays (and is listed). The files are kept for [Rewind](rewind.md) unless you say `--no-rewind`,
so a wipe can be taken back. `--workspaces` also removes the
`sort-sources` workspaces.

## Versions and updates

The version is in the `VERSION` file in `tools/roms`; the window title and `--version` show it.
[CHANGELOG.md](../CHANGELOG.md) says what each version changed. Each release has a git tag named
`roms-v<version>` (for example `roms-v1.0.0`).

Each release is also on the [releases page](https://github.com/StoryTyme/Big-Time-Phun/releases),
with four zips: one for Windows and one for Linux with everything in it (`-windows`, `-linux`), the plain one, and a lite one without the bundled
databases in `dat-seed` (it needs internet on the first run to download them).

**Check for updates** in the window, or the update question before a run, gets the newest version. A window shows **what's new** since the
version you have, and you choose: **Update now**, or not now. Read the notes again any time with **What's new...** on the Settings tab.

- **A copy from a zip:** it downloads the same kind of zip from the releases page, checks that it arrived intact, puts
  the new files in place and opens the window again. Your settings, paired devices and collection stay as they are. If a file can't be
  replaced, or the power fails halfway, the old version comes back. Press **Download page** to unzip the new version
  over your copy yourself instead. Files of the tools that you edited are replaced either way.
- **A copy made with git:** it gets the new version with git. Close and reopen the window afterwards.

Version 1.29.0 and older open the download page for a copy from a zip instead.

---

[Guide](../README.md) · [The window](window.md) →
