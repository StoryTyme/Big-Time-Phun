[Guide](../README.md) › **Legacy PowerShell guide**

# Legacy PowerShell guide

The tools began as PowerShell scripts for Windows. They are retired: **1.31.0 is the last version with them**, and since 2.0.0
there is one version, in Python. This page keeps their instructions in one place. If you are new here, you don't need it: start
with [Getting started](getting-started.md).

**On this page:** [Moving over](#moving-over) · [Each script's new command](#each-scripts-new-command) · [Keeping the scripts](#keeping-the-scripts) · [Running them](#running-them) · [Examples](#examples) · [What they can't do](#what-they-cant-do)

## Moving over

There is nothing to convert. The scripts and the Python version use the same collection, settings, saved devices, servers,
exceptions and reports, and each can [rewind](rewind.md) the other's runs.

1. [Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) the zip whose name ends in `-windows`. Python and 7-Zip
   are in it, so there is nothing to install.
2. Unzip it and double-click `Start ROM Utilities.cmd`. Your target, rules and devices are filled in already.
3. If a shortcut or a scheduled task of yours starts one of the scripts, change it to the new command (below).

**When a copy from a zip updates itself to 2.0.0**, the old scripts in its `powershell` folder are taken away the next time the tools start. A
script you changed, or a file of your own in that folder, stays.

## Each script's new command

| PowerShell script | Command now | What for |
|---|---|---|
| `Start-RomGui.ps1` (and `Start-RomGui.cmd`) | `gui` | The window |
| `Update-Collection.ps1` | `update` | Everything in one go |
| `Clean-Roms.ps1` | `clean-roms` | Cartridge systems |
| `Clean-Discs.ps1` | `clean-discs` | Disc systems |
| `Clean-Arcade.ps1` | `clean-arcade` | Arcade |
| `Sort-Sources.ps1` | `sort-sources` | Sort a folder of games |
| `Remove-Collection.ps1` | `wipe` | Delete a collection to start fresh |
| `Rewind-Collection.ps1` | `rewind` | Take back a run |
| `Import-Links.ps1` | `import-links` | Add games from links |
| `Add-RomHacks.ps1` | `add-hacks` | ROM hacks |
| `Get-CoverArt.ps1` | `cover-art` | Box art |
| `Find-MissingGames.ps1` | `find-missing` | Missing-games lists |
| `Get-FreeHomebrew.ps1` | `free-homebrew` | Free homebrew |
| `Export-Roms.ps1` | `export` | Copy to a device |
| `Sync-Remote.ps1` | `remote` | Servers: push, pull, message board |
| `Host-Collection.ps1` | `host` | Host your collection |
| `Get-TopGames.ps1` | `top-games` | Best-rated games only |
| `Update-DatSeed.ps1` | `dat-seed` | The databases shipped with the tools |

The options are the same, in lower case with dashes: `-DropAll -Only NES,SNES -Plan` is `--drop-all --only NES,SNES --plan`. So

```powershell
.\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll -Plan
```

is now, in the `python` folder:

```sh
py romtools.py update --target "E:\Curated ROMs" --drop-all --plan
```

Two are spelled differently: `-DropMultiPacks` is `--drop-multipacks`, and `-HostName` (`Sync-Remote.ps1 Add`) is `--host`. In a scheduled task, give the
whole path of `romtools.py`; with the `-windows` zip, its own Python is `runtime\python\python.exe`.
[Commands and options](commands.md) lists the rest.

## Keeping the scripts

They stay available in [version 1.31.0](https://github.com/StoryTyme/Big-Time-Phun/releases/tag/roms-v1.31.0), with
[the guide as it was then](https://github.com/StoryTyme/Big-Time-Phun/blob/roms-v1.31.0/tools/roms/README.md).

- Unzip it in a folder of its own, and don't update that copy.
- They get no more fixes, for security or anything else. Don't use them to host over the internet.

## Running them

They need Windows, and [7-Zip](https://www.7-zip.org) for `.7z` and `.rar` sets. `powershell\Start-RomGui.cmd` opens the window. In a terminal:

```powershell
cd tools\roms\powershell
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll -Plan   # dry run: changes nothing
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll         # build / update everything
powershell -ExecutionPolicy Bypass -File .\Update-Collection.ps1 -Target "E:\Curated ROMs" -DropAll -ExportTo F:\ -Device Onion
```

Or step by step:

```powershell
cd tools\roms\powershell
powershell -ExecutionPolicy Bypass -File .\Clean-Roms.ps1              # dry run: writes the reports
powershell -ExecutionPolicy Bypass -File .\Clean-Roms.ps1 -Mode Copy   # builds the target (ROM_TARGET, or the window's)
powershell -ExecutionPolicy Bypass -File .\Get-FreeHomebrew.ps1
powershell -ExecutionPolicy Bypass -File .\Get-CoverArt.ps1
powershell -ExecutionPolicy Bypass -File .\Find-MissingGames.ps1
powershell -ExecutionPolicy Bypass -File .\Export-Roms.ps1 -Destination F:\ -Device Onion -Plan
```

`Get-Help .\Clean-Roms.ps1 -Full` explains a script and every option it takes. The scripts are run with Windows PowerShell
(`powershell.exe`). Their logs are in the same `logs` folder, but unlike the Python version's they show your Windows user and
computer names (PowerShell writes them at the top), so look one over before you send it.

## Examples

These are for the `powershell` folder of version 1.31.0.

**Sorting a folder of games**, and recording it again after a move ([what it does](building.md#sorting-any-folder-of-games)):

```powershell
.\Sort-Sources.ps1 -Path "E:\Old ROM dump" -Plan     # which system is each file?
.\Sort-Sources.ps1 -Path "E:\Old ROM dump"           # build the workspace, record it as a source
.\Update-Collection.ps1 -DropAll                     # build / update the collection from it
.\Sort-Sources.ps1 -Path "F:\ROM dump" -Reconnect
```

**Importing from links** ([more](building.md#importing-from-links)):

```powershell
.\Import-Links.ps1 -Url "https://example.com/game.zip" -Plan      # see where it would go
.\Import-Links.ps1 -UrlFile .\my-links.txt -DropAll
```

**One new system, and disc games** ([more](systems.md)):

```powershell
.\Clean-Roms.ps1 -Only N64 -DropAll                 # dry run: reports\N64.csv
.\Clean-Roms.ps1 -Only N64 -DropAll -Mode Copy
.\Get-CoverArt.ps1 -Only N64
.\Find-MissingGames.ps1 -Only N64 -DropAll
.\Clean-Discs.ps1 -Only PS2 -DropAll                 # dry run: reports\PS2.csv
.\Clean-Discs.ps1 -Only PS2 -DropAll -Mode Copy
.\Get-CoverArt.ps1 -Only PS2
.\Find-MissingGames.ps1 -Only PS2 -DropAll
```

**Arcade** ([more](systems.md#arcade-finalburn-neo-and-mame-2003-plus)):

```powershell
.\Clean-Arcade.ps1 -DropAll                 # plan: reports\ARCADE.csv says what would be built and why
.\Clean-Arcade.ps1 -DropAll -Mode Copy      # build the Arcade folder
.\Clean-Arcade.ps1 -DropAll -Mode Add       # add games from sets you added since
```

**Copying to a device** ([more](devices.md)), over Wi-Fi in the first line:

```powershell
.\Export-Roms.ps1 -Destination server:miyoo -Device Onion -LeaveOut sports,quiz -Top 100 -SaveDevice "Miyoo"
.\Export-Roms.ps1 -Destination E:\ -Device Onion -NoArt -SaveDevice "Handheld"   # export, and save the device
.\Export-Roms.ps1 -DeviceProfile "Handheld"                                     # later: the same, by name
.\Export-Roms.ps1 -ListDevices
.\Update-Collection.ps1 -DropAll -DeviceProfile "Handheld"                      # a full run that ends with it
```

**Servers** ([more](servers.md)):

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

**Hosting** ([more](servers.md#hosting-your-collection)); both ends need version 1.29.0 or newer:

```powershell
.\Host-Collection.ps1 Start                # until Ctrl+C
.\Host-Collection.ps1 Pair                 # in a second window, while it hosts
.\Host-Collection.ps1 Password             # or a home password
.\Host-Collection.ps1 DeletePassword       # only if clients may delete
.\Host-Collection.ps1 AddKey Laptop -Key D:\laptop.pub
.\Host-Collection.ps1 Revoke Laptop
.\Host-Collection.ps1 Accept -OtherVersions On    # keep other versions too
.\Host-Collection.ps1 Message -Text "New games are in"
.\Sync-Remote.ps1 Add pc -HostName 192.168.1.20 -ToolsHost             # on the client
.\Sync-Remote.ps1 Pair pc
```

**ROM hacks** ([more](rom-hacks.md)):

```powershell
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Some Hack.zip" -Plan   # what it would do
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Hacks"                 # a folder of them
.\Add-RomHacks.ps1 .\mystery.ips -Base 'Super Mario World (USA)' -Title 'My Hack'
```

**Top games** ([more](top-games.md)):

```powershell
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll -Plan    # rankings and what would be kept
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll          # build
.\Get-TopGames.ps1 -KeysHelp                                        # how to get the optional keys
```

**Rewind** ([more](rewind.md)):

```powershell
.\Rewind-Collection.ps1                # the runs, newest first
.\Rewind-Collection.ps1 -Last          # take back the last run (asks first)
.\Rewind-Collection.ps1 -Redo          # put back what was rewound last
```

**Starting fresh** ([more](getting-started.md#starting-fresh)):

```powershell
.\Remove-Collection.ps1 -Plan              # what a wipe of the target would delete
.\Remove-Collection.ps1 -Only N64,PCE      # wipe two systems (asks first)
```

**The shipped databases** ([more](getting-started.md#without-internet)):

```powershell
.\Update-DatSeed.ps1                # copy the newest downloaded databases into dat-seed
.\Update-DatSeed.ps1 -InstallHook   # once: every git push checks dat-seed first
```

## What they can't do

These came to the Python version only:

- Atari 5200, Vectrex and Sega CD.
- Genres of disc games (the scripts go by words in the title), and pulling by genre.
- Working on several games at once, keeping unpacked sets, and the faster zip add-on. A full build that took the scripts 73
  minutes takes 22 ([the measurements](speed.md#faster-builds)).
- A number of top games for each system.
- Updating a copy that came from a zip by themselves.

---

← [What's coming](roadmap.md) · [Guide](../README.md)
