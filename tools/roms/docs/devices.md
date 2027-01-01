[Guide](../README.md) › **Devices**

# Devices

Copy your collection to a handheld, an SD card or an emulator, with the games each one should get.

**On this page:** [The window before an export](#the-window-before-an-export) · [Picking the games for a device](#picking-the-games-for-a-device) · [Device rules](#device-rules) · [What is on a device](#what-is-on-a-device) · [An exact copy](#an-exact-copy) · [Exporting over Wi-Fi](#exporting-over-wi-fi) · [Saved devices](#saved-devices) · [Disc games on a device](#disc-games-on-a-device) · [Disc games on the Analogue Pocket](#disc-games-on-the-analogue-pocket) · [MustardOS (muOS)](#mustardos-muos) · [BananaOS](#bananaos) · [AmberELEC](#amberelec) · [Knulli](#knulli) · [Android](#android) · [Steam Deck](#steam-deck-emudeck-and-retrodeck) · [Any other card or front end (Generic)](#any-other-card-or-front-end-generic) · [Every export option](#every-export-option)

| Device | Give it | Box art | Good to know |
|---|---|---|---|
| **OnionOS** (Miyoo Mini) | the SD card | yes | [every option](#every-export-option) |
| **Analogue Pocket** | the SD card | no | games are unzipped and converted for its cores; [discs](#disc-games-on-the-analogue-pocket) |
| **MustardOS** (muOS) | the card with `ROMS` on it | yes | [details](#mustardos-muos) |
| **BananaOS** | the `BANANA` drive | yes | [details](#bananaos) |
| **AmberELEC** | the `STORAGE` drive | yes | [details](#amberelec) |
| **Knulli** | the `SHARE` drive | yes | [details](#knulli) |
| **Android** (Retroid, Konkr, AYN, Anbernic, phones) | the SD card | yes | [details](#android) |
| **Steam Deck** (EmuDeck, RetroDECK) | nothing: its folder is found over Wi-Fi | yes | [details](#steam-deck-emudeck-and-retrodeck) |
| **RetroArch** | RetroArch's own folder | yes | playlists are made for you |
| **RetroPie** | the folder holding `roms` | use its scraper | |
| **Batocera** | the `userdata` share | use its scraper | |
| **Anything else** | the card or folder | if it has a place for it | [Generic](#any-other-card-or-front-end-generic) fits the folders already there |

**In the window:** on the **Devices** tab, pick the kind of device and its card or folder, and press **Preview export** or **Export now**. A
[window](#the-window-before-an-export) first shows what would go, and lets you change it. Games already there are skipped, and nothing on the device is deleted unless you ask for an
[exact copy](#an-exact-copy).

## The window before an export

**Preview export** and **Export now** first look at your collection and the device, then show a table: every system you have, how many games the device had, how many are new, how many
stay off, and the room they take. Nothing is copied until you press **Export now** there.

- **Untick a system** to leave it out, or tick one that was off. If you picked games of a system that is off, a line in gold says so.
- **Show...** opens that system's games. Tick or untick any of them; the last column says why a game stays off.
- **What you change counts for this export only.** Tick **Also save these choices for...** to keep it for that device: then it also changes its
  [device rules](#device-rules) and [picked games](#picking-the-games-for-a-device).
- The export copies exactly what the window showed. Games you untick are not removed from the device.
- **Preview in the log** writes the plan in the log, with what the device still needs (BIOS files, for example).
- **Show this window every time**, unticked: **Export now** goes right away, and only **Preview export** shows the window.
- Exports at the end of a run don't ask anything: they go by the device's rules and your picks.

## Picking the games for a device

A full collection doesn't always fit on a handheld, and you may only want your
favourites there. **Pick games...** on the Devices tab opens the
[list window](window.md#ticking-games-in-a-list) on a system's games, all ticked at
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
- Ticks count only while the system itself goes to the device. When it is turned off under
  [Device rules](#device-rules), saving your ticks asks whether to turn it on, and **Preview export** says how many picked games stay home.
- Unticking a game already on the card doesn't delete it there by itself: see
  [An exact copy](#an-exact-copy).
- `--all-games` ignores the picks for one export.

<a id="systems-and-rules-for-a-device"></a>

## Device rules

**Device rules...** on the Devices tab decides what a device gets without ticking games one by
one:

- **Systems**: only the ones ticked go there, whatever is ticked for runs on the Collection tab.
- **Leave out these kinds of games**: the same kinds as on the Rules tab, for this device only, and
  **Other regions**: games released in none of the regions ticked on the Regions tab. Games
  on your always-keep list and arcade BIOS files always go along.
- **Only the best-rated games**: a number per system, out of the games you have. Type it next to a system, or fill them in at once with
  **Only the top 50 of: Disc systems**. Empty: every game. A system without ratings goes along whole, with a
  warning. So a handheld can take every cartridge game and the best 50 of each disc system, in one export or as an
  addition to what is on it already.

Your collection is never changed, so one complete [golden set](building.md#a-golden-set-unpack-the-big-packs-once)
can fill a small card, a phone and a PC, each with its own choice. [Picked
games](#picking-the-games-for-a-device) count first; the rules choose among those. Games already on the
device stay there, unless you want [an exact copy](#an-exact-copy). On the command line: `--device-only`, `--leave-out` and `--top`
(which also takes `discs=50`, `PS1=50,SAT=25` or `200,discs=50`); in a full run `--device-only`, `--device-leave-out`, `--device-top`.

## Hacks on a device

**Also send:** on the Devices tab says what goes along besides the games:

- **Hacks I added**: the [ROM hacks you patched yourself](rom-hacks.md#adding-rom-hacks).
- **The whole Hacks folder**: the fan hacks that came in the folders you build from. There can be thousands.
- **Cover art.**

The same two hack switches are in **Pick games...**, for a system that has hacks, and in **Device rules...**, and
mean the same everywhere: ticked is sent. A hack you tick in Pick games only goes along while its switch is on: until then it is grey, and the window says how many
stay home. For just a few hacks out of thousands, leave the switch off and tick them in
[On this device...](#what-is-on-a-device) instead. In a terminal: `--hacks added`, `folder`, `all` or `none`.

A handheld saved before version 2.24 keeps sending what it did.

## Themes

A theme is a look for a device's own menu. Put the ones you download in one folder, tick **Themes** under **Also send:** on the Devices tab, and choose that folder. An export then also
sends the themes that fit the device. The tools don't download themes and don't change any setting on the device: you pick the theme there.

| Device | Kind of theme | Where it goes | Where you pick it |
|---|---|---|---|
| OnionOS | a `.zip` or folder with a `config.json` | `Themes` | the Themes app |
| MustardOS | `.muxthm` | `ARCHIVE` | install it with Archive Manager, then Theme Picker |
| BananaOS (two screens only) | a `.json`, with its folder | `banana/themes` | Settings > Look & sound > Theme |
| Knulli, Batocera | with a `theme.xml` | `themes`, beside `roms` | Main menu > User interface settings |
| AmberELEC | with a `theme.xml` | its own storage, so only over Wi-Fi | Main menu > UI settings |
| EmuDeck, RetroDECK | with a `capabilities.xml` | ES-DE's `themes` folder on the Deck | ES-DE: Main menu > UI settings |

- A theme can be a folder or a `.zip`, as it was downloaded. Unpack other kinds of archives yourself first.
- A theme that is already on the device is never replaced. For a newer version, delete the old one there first.
- **Preview export** lists the themes that go, and says why others stay home.
- Themes for Knulli, Batocera and AmberELEC look the same from the inside. If you have more than one of these, make a folder named `Knulli`, `Batocera` or `AmberELEC` in your themes folder:
  what is in it goes only to that device. It works with the name of any device in the table.
- A saved device remembers whether it gets themes. The folder can be changed in **All folders...** on the Settings tab.

## Manuals

If you have instruction manuals of your games, they can go along, to read on the device. Put them in one folder, best with a folder for each system (`NES`, `Mega Drive`...), tick
**Manuals** under **Also send:** on the Devices tab, and choose that folder. The tools don't download manuals: these are your own files, and they stay as they are. Only the copy on the
device gets the name of the game, as that is how a device finds it.

| Device | Opens | Where it goes | Where you read it |
|---|---|---|---|
| OnionOS | `.pdf` | `Roms/<system>/Manuals` | the menu of a game in the list; needs Onion's PDF Reader |
| MustardOS (2612 or later) | `.pdf`, `.epub`, `.cbz`, `.txt` | `MUOS/info/catalogue/<system>/manual` | the menu while a game runs |
| Knulli, AmberELEC | `.pdf` | `manuals`, in the system's folder | the options of a game |
| Batocera | `.pdf`, `.cbz` | `manuals`, in the system's folder | the options of a game |
| Android with ES-DE, EmuDeck, RetroDECK | `.pdf` | ES-DE's `downloaded_media/<system>/manuals` | ES-DE's media viewer: the X button on a game |

- A manual is matched by its name. Case, accents, tags such as `(USA)`, a leading or trailing "The", and a word such as `manual` at the end make no difference: `Jungle Book, The-manual.pdf`
  is for `The Jungle Book`. All versions of a game you have get it.
- **Not sure?** When a name could be for several games, or only looks like one of yours, the window before an export says so. Press **Choose...** there and pick the game, or **None of my
  games**. You are asked once; to change an answer, run `romtools manuals --folder FOLDER --match "FILE" ask`.
- A manual that isn't matched at all stays home. Name it like the game and it goes along next time. `romtools manuals --folder FOLDER` lists what each is for.
- They take room: about 2 MB each, often more. The window shows it with the games. When the games fit on the device and the manuals don't, only the games go.
- A manual that is already on the device is never replaced. In the game lists of Knulli, AmberELEC and Batocera, everything that is there stays. Restart the device once to see new manuals.
- A game that an exact copy removes from the device takes its manual along, when it is one you sent.
- A saved device remembers whether it gets manuals. The folder can be changed in **All folders...** on the Settings tab.

## What is on a device

**On this device...** on the Devices tab looks at the card, folder or server and lists every game of your collection
for that device, with a word on each:

- **On the device**, or **Not copied yet**: the next export copies it.
- **Left out**, with the reason: a rule of the device, not among its best-rated, a hack, or unticked by you.
- **Only on the device**: a game there that your collection doesn't have.

Search, or filter by system, status and reason. **Tick a left-out game** and press Save: it is always sent to
that device from then on, and the next export copies it. Your collection's rules and your other devices don't change. Untick a game
and exports skip it from then on; if it is on the device already, it stays there until you use **Remove games...** (see
[An exact copy](#an-exact-copy)). Grey games can't be ticked (the
device can't run them, or your collection doesn't have them).

Those games are saved per system in its folder: `_export always (<device>).csv` for a saved device, else
`_export always.csv`. In a terminal, `--games-list` makes the same list, in `device games.csv`
among [your own files](getting-started.md#your-own-files).

## Adding games from a device

**Add games from this device...** on the Devices tab goes the other way: it adds the games on a card that your
collection doesn't have. Choose the kind of device and the card itself (not a folder on it). It shows how many files each
system has there, and asks first. Your rules, regions and **Swap in better versions** count as they do for
[games you got](building.md#adding-games-you-got), and only systems your collection already has are added to. The card is only
read; nothing on it is changed or deleted.

**Over Wi-Fi** it works without taking the card out: press **Over Wi-Fi...** and choose the device, as for
[exporting over Wi-Fi](#exporting-over-wi-fi), then **Add games from this device...**. Games your collection has under the same name
are not fetched. The others are copied to the temporary folder first, which needs room for them, and are then checked as if they came from
the card. So a better version of a game you have, under the same name, is only found with the card in this computer.

Arcade games are left out. In a terminal: `py romtools.py update --from-device E:\ --device Onion`, or
`--from-device server:NAME` over Wi-Fi.

## An exact copy

Normally an export only adds. If you later untick games, choose fewer top games or leave out another
kind, what was copied before stays on the device. To have the device hold just what it should:

- **In the window:** tick **Exact copy** on the Devices tab (a saved device remembers it). **Export now** then first shows
  the games that are on the device but no longer go there. Untick what you want to keep, and press **Remove and copy**. When there are
  none, it goes straight on to the copy.
- **Without copying:** **On this device...**, then **Remove games...**.
- **In a terminal:** `export --exact` lists them and asks. `--plan --exact` only lists them, and `--yes` doesn't ask.
  With `--save-device` it is kept with the device; `--no-exact` skips it once.

What it does and doesn't touch:

- Only games your collection still has, so nothing is lost: the copy on the device goes, with its cover art.
- **Saves, save states and BIOS files stay**, and so does everything that isn't a game.
- **Games only the device has**, and files that differ from your copy, are never ticked for you. In the window you can tick them
  yourself; it warns you that a game only the device has is then gone for good. Arcade sets only the device has aren't offered, as sets need each other.
- A run with **Also copy to this device** never removes anything: nobody is there to look at the list. It says how many
  games no longer go there.
- RetroArch's playlists and OnionOS's arcade list are updated. AmberELEC and Knulli skip a missing game by
  themselves, and keep its play count in case it comes back.

## Exporting over Wi-Fi

An export can go straight to a device on your network over SFTP, in the same folders as on its card:

1. Turn on SSH on the device. OnionOS: Apps, Tweaks, Network, SSH (user and password `onion`; the card
   is usually `/mnt/SDCARD`). For the others, see [MustardOS](#mustardos-muos), [BananaOS](#bananaos), [AmberELEC](#amberelec), [Knulli](#knulli) and the [Steam Deck](#steam-deck-emudeck-and-retrodeck). ROCKNIX, Batocera and RetroPie have a setting for it as
   well; on a phone, an SFTP server app does it.
2. On the **Devices** tab press **Over Wi-Fi...**, then **Find handhelds...** Pick yours in the list and press **Add it**: its
   port, user and folder are filled in. Not in the list? [See below](#find-handhelds).
3. Press **OK**, then **Export now** (**Preview export** shows what would go). The first time it shows the handheld's key and asks whether that is your
   device, and it asks for the password.

```sh
py romtools.py export --destination server:miyoo --device onion --leave-out sports,quiz --top 100 --save-device "Miyoo"
```

- `server:NAME/folder` copies to a folder in it. RetroArch on another device needs `--retroarch-path`,
  the folder as RetroArch sees it there.
- The files are made in your temporary folder and sent about 2 GB at a time. If the connection drops,
  export again: what arrived whole is skipped.
- Wi-Fi on handhelds is slow: for a first big copy, a card
  reader is much faster.
- The log says how much was sent, and about how long the rest takes.
- A ROM tools host isn't a device: send games to it with a push.
- **Push new games** on the Servers tab notices that a server is a handheld, and offers to export to it instead: a push makes the folders
  of your collection there, which the handheld's menu may not show.

### Find handhelds

**Find handhelds...** knocks at every address of your own network (up to 254), at the three ports handhelds use: 22, 2022 and 1234. It only sees who answers,
sends nothing and never logs in, and it only looks when you press the button. What a device is gets guessed from its name; if the guess is wrong, choose the
right one under **What is it?**

- **Nothing found?** Keep the handheld awake with its screen on, check that SSH (or its file sharing) is on, and that it is on the same Wi-Fi as
  this computer. Devices on a *guest* network can't be seen, and some routers keep all Wi-Fi devices apart ("client isolation").
- **It worked before, and doesn't answer now?** Your router may have given it another address. Find handhelds knows it by its key, and **Use it** saves the new
  address.
- A NAS, a computer or your router can be in the list too. By hand works as well: **Servers** tab, **Add...** (see [SFTP servers](servers.md#sftp-servers)).

## Saved devices

If you copy to more than one device (an OnionOS handheld, a Pocket, RetroArch on a
phone...), save each one under a name. A saved device keeps its kind (Onion,
Pocket, RetroArch... or a [Generic](#any-other-card-or-front-end-generic) layout), where it is,
which hacks and cover art are [sent along](#hacks-on-a-device), the RetroArch path, its
[systems and rules](#systems-and-rules-for-a-device) and its own
[game picks](#picking-the-games-for-a-device).

- **In the window** (Devices tab): fill in **Kind of device**, **Card or folder** and the ticks, then
  **Save as...** and give it a name. Next time, pick it in the list under
  **Saved device** and everything is filled in. Changes you make with a device
  picked are saved to it when you press Export now or Run. **Forget** forgets the device and
  its picks (the games on it stay).
- **On the command line**:

```sh
py romtools.py export --destination E:\ --device Onion --no-art --save-device "Handheld"
py romtools.py export --device-profile "Handheld"
py romtools.py export --list-devices
py romtools.py update --drop-all --device-profile "Handheld"
```

  Options given with `--device-profile` win over what is saved, for that run
  (for example `--destination F:\` when the card shows up as another drive).
- Saved devices are in `devices.json` in [your own files](getting-started.md#your-own-files),
  used by the window and the command line alike.

## Disc games on a device

Emulators don't read zipped discs, so for Onion (PlayStation, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD), RetroArch,
RetroPie, Batocera, MustardOS, BananaOS, AmberELEC, Knulli, Android and the Steam Deck each disc game is unpacked:

- With `chdman` (on PATH or in `tools\roms\bin`; it comes with MAME, or
  `mame-tools` on Linux): one `.chd` per disc, smaller than the original and read
  by every emulator here, plus an `.m3u` for a multi-disc game so you can swap
  discs.
- Without it: a folder per game holding its `.cue`/`.bin` or `.gdi` files (and
  the `.m3u`).
- PS2, PSP and GameCube `.iso` files are copied out as they are.

**Getting chdman.** When disc games are about to go on unpacked, the [window before an export](#the-window-before-an-export) has a **Get chdman...** button (on Windows; or use
`romtools get-chdman`). chdman is part of [MAME](https://www.mamedev.org): its official download (88 MB) is checked against the checksum MAME publishes, and only chdman (3 MB) is kept. On
Linux, install the package `mame-tools`; on a Mac, `brew install rom-tools`. Disc games that are on a device unpacked already stay as they are.

## Disc games on the Analogue Pocket

The Pocket's cores read plain `.cue` and `.bin` files, so every disc gets a folder
of its own holding them, with or without `chdman`. A game you only have as `.chd`
is left out, with a warning naming it.

- **TurboGrafx-CD** goes to `Assets\pcecd\common`. Both cores (Mazamars312's and
  Frazilpop's) need a system card there: `bios_3_0_usa.pce` for the first,
  `bios_3_0_jap.pce` for the second, unless you pick another in its settings.
- **Sega CD** goes to `Assets\megacd\common`, for the MegaCD core. It needs a Sega CD BIOS there, under
  any name ending in `.bin`; the core keeps its saves under that name.
- **3DO** goes to `Assets\3do\common`, for RetroDriven's core, which is still a beta. Its `opera_boot.rom` comes with the core, so you
  need no BIOS of your own.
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

## MustardOS (muOS)

Pick the card itself (the drive with `ROMS` and `MUOS` on it), not its `ROMS` folder. Start the
handheld with the card once first, so muOS has made its folders.

- **One card or two**: games can be on either. If a second card has a `MUOS\info\catalogue`
  folder, muOS shows the artwork on that card and no longer the first card's. The export says so
  before it makes that folder; leave out cover art to keep the first card's.
- **BIOS files** go in `MUOS\bios` on the first card: `syscard3.pce` for TurboGrafx-CD, `bios_CD_U.bin`
  (`bios_CD_E.bin`, `bios_CD_J.bin` for European and Japanese games) for Sega CD, `panafz1.bin` for 3DO,
  `colecovision.rom`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin`
  for Channel F, `kick40068.A1200` and `kick34005.A500` for Amiga, and for Neo Geo CD `neocd\neocd_z.rom` (or another of its
  BIOS files) and `neocd\ng-lo.rom`. The export names the ones missing. It never makes a `MUOS\bios` folder, because on
  a second card that would hide the first card's BIOS files.
- **MAME 2003-Plus** games go to `ROMS\MAME`, which muOS starts with FinalBurn Neo by default. Change
  it once: highlight the folder, press **X**, then **Core**, **Arcade**, **MAME 2003-Plus**, **Directory**.
- Saturn, Dreamcast, PSP and Nintendo 64 games are copied for every muOS handheld, but the smaller
  ones run them slowly or not at all: untick those systems for them. Nintendo 3DS runs only on the
  RG Vita Pro.
- **Over Wi-Fi**: turn on **Configuration > Connectivity > Web Services > Secure File Transfer** on
  the handheld. Add it on the **Servers** tab with port `2022`, user and password `muos`, and as its
  folder `/Primary Storage` (the first card) or `/Secondary Storage` (the second).

## BananaOS

Pick the card itself (the `BANANA` drive, with `roms` and `bios` on it), not its `roms` folder. A second
card works too: games go to its own `roms` folder.

- **Famicom Disk System** games in your NES folder go to `roms\fds`, as BananaOS keeps them apart. The
  export looks inside each NES zip to find them, which takes a while the first time. After that only new and changed
  ones are opened.
- **BIOS files** go in `bios` on the first card: `disksys.rom` for Famicom Disk System, `syscard3.pce` for
  TurboGrafx-CD, `bios_CD_U.bin` (`_E`, `_J`) for Sega CD, `lynxboot.img`, `colecovision.rom`, and `exec.bin` and `grom.bin` for Intellivision. The
  export names the ones missing.
- **Games on several discs** are listed once as the game and once per disc. Start the one without a disc
  number.
- BananaOS runs arcade games with FinalBurn Neo only, so MAME 2003-Plus, Atomiswave and Naomi games are left out.
- **Over Wi-Fi**: turn on **Settings > Network > File sharing** with a name and a password. Add the handheld
  on the **Servers** tab with port `22`, that name and password (`banana` and `linux` unless you changed
  them), and as its folder `/banana` (the first card) or `/sd2` (the second).

## AmberELEC

Pick the games card itself: the drive named `STORAGE`, whose top level holds `nes`, `snes`, `bios` and
so on. Start the handheld with the card once first, so AmberELEC has made its folders.

- **Box art** needs an entry in each system's `gamelist.xml`, so the export adds one for every game with a
  picture. Everything already in that file stays, and a game that has a picture there keeps it. Restart
  AmberELEC to see the art, or choose **Game settings > Update gamelists**.
- **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`,
  `wonderswan` and `ngp`, as AmberELEC keeps them apart from `nes`, `wonderswancolor` and `ngpc`. The export
  looks inside each zip to find them, which takes a while the first time.
- **BIOS files** go in `bios`: `disksys.rom` for Famicom Disk System, `syscard3.pce` for TurboGrafx-CD,
  `bios_CD_U.bin` (`_E`, `_J`) for Sega CD, `panafz1.bin` for 3DO,
  `lynxboot.img`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin` for Channel F,
  `kick40068.A1200` and `kick34005.A500` for Amiga, and for Neo Geo CD `neocd\neocd_z.rom` (or another of its BIOS files) and `neocd\ng-lo.rom`.
  ColecoVision and MSX need the `Machines` and `Databases` folders of the emulator blueMSX. The export names the
  ones missing.
- **Games on several discs** are listed once as the game and once per disc. Start the one without a disc
  number. Saturn games are listed only by disc.
- **Over Wi-Fi**: add the handheld on the **Servers** tab with port `22`, user `root`, password `amberelec`
  (`351elec` on older installs), and as its folder `/storage/roms`.

## Knulli

Pick the drive that holds `roms` and `bios`: the one named `SHARE` on a handheld with one card, or the
second card if you told Knulli to keep its games there. Knulli reads only one of the two. Windows also
shows a small drive named `KNULLI`: that one only starts the handheld, and games don't go there. Start the
handheld with the card once first, so Knulli has made its folders. Windows can read the card only when it
is formatted as exFAT; with ext4, copy over Wi-Fi.

- **Box art** needs an entry in each system's `gamelist.xml`, so the export adds one for every game with a
  picture. Everything already in that file stays, and a game that has a picture there keeps it. Restart
  Knulli to see the art, or choose **Game settings > Update gamelists**.
- **Box art looks small?** The theme decides how big it is; the pictures themselves are large enough. Some themes, such as Knulli's own
  (Art Book Next), keep part of the screen free for a description. Setting **User Interface Settings > Theme Configuration > Game Metadata**
  to **Off** may make the art bigger, but not in every theme. If it doesn't, try another theme.
- **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`,
  `wswan` and `ngp`, as Knulli keeps them apart from `nes`, `wswanc` and `ngpc`. The export looks inside
  each zip to find them, which takes a while for thousands of games.
- **Systems your handheld can't run**: Knulli makes a folder for each system it has an emulator for, and
  smaller handhelds have none for PlayStation 2, GameCube or 3DS, for example. The export names the systems without
  a folder; untick them under **Device rules...** to save space.
- **BIOS files** go in `bios`: `disksys.rom` for Famicom Disk System, `syscard3.pce` for TurboGrafx-CD,
  `bios_CD_U.bin` (`_E`, `_J`) for Sega CD, `panafz1.bin` for 3DO,
  `lynxboot.img`, `exec.bin` and `grom.bin` for Intellivision, `sl31253.bin` and `sl31254.bin` for Channel F,
  `amiga\kick40068.A1200` and `amiga\kick34005.A500` for Amiga, and for Neo Geo CD `neocd\neocd_z.rom` (or another of its BIOS files) and `neocd\ng-lo.rom`.
  The export names the ones missing. On the handheld, **Game settings > Missing BIOS check** lists all of them.
- **Over Wi-Fi**: turn on **SSH** under **System settings > Services**. Then add the handheld on the
  **Servers** tab with port `22`, user `root`, password `linux` (or your own: **System settings >
  Security**), and as its folder `/userdata`.

## Android

For handhelds with Android, such as those of Retroid, Konkr, AYN and Anbernic, and for phones. Games go to `ROMs/<system>`, in the folder names
of the front end [ES-DE](https://es-de.org). Another launcher, such as Daijisho or the one your handheld came with, can be pointed at the same folders.

- **On a card**: put the SD card in your computer and pick the card itself, not its `ROMs` folder. Android must use it as *portable* storage: a card
  set up as internal storage can't be read by a computer.
- **Over Wi-Fi**: install an SFTP server app on the handheld, such as [Primitive FTPd](https://f-droid.org/packages/org.primftpd/), start it, and add the
  handheld on the **Servers** tab with the address, port, user and password the app shows (Primitive FTPd's SFTP port is `1234`). Its folder is the one that holds `ROMs`, usually
  `/storage/emulated/0`.
- **By USB cable** doesn't work: Android doesn't show up as a drive then. Use the card or Wi-Fi.
- **Box art** goes to `ES-DE/downloaded_media/<system>/covers`. ES-DE looks there on the handheld's own storage. When it is on the card, choose
  that folder in ES-DE: **Other settings > Game media directory**. Other launchers fetch their own art, or let you pick a folder of pictures.
- **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`, `wonderswan` and `ngp`. **Nintendo DS** games
  are unzipped, because DraStic can't open zips.
- **MAME** games are for MAME 2003-Plus: choose it in ES-DE under **Other settings > Alternative emulators**.
- **BIOS files** are up to you: each emulator app has a place of its own for them, which a computer often can't reach. Add them in the app.
- **Strong or not**: GameCube, PlayStation 2, Nintendo 3DS and Saturn need a strong handheld. Untick what yours can't run under
  **Device rules...** to save space.

## Steam Deck (EmuDeck and RetroDECK)

Copy over Wi-Fi, and leave the card in the Deck. Windows can't read a card that was formatted on the Deck, and may offer to format it:
don't, that erases it.

This is new, and tried on folders like those of a Deck, not on a real one yet. Press **Preview export** first: it copies nothing.

**Once, on the Deck:**

1. Switch to Desktop Mode: **STEAM** button, **Power**, **Switch to Desktop**.
2. Open **Konsole** and type `passwd`. Choose a password. Nothing shows while you type. Have you set one before? Then skip this.
3. Type `sudo systemctl enable --now sshd` and that password. This lets your network in, also after a restart. To switch it off again:
   `sudo systemctl disable --now sshd`.

**Then, on your computer:**

1. On the **Devices** tab press **Over Wi-Fi...**, then **Find handhelds...** Pick the Deck, choose **EmuDeck** or **RetroDECK** under
   **What is it?**, and press **Add it**. Not sure which line it is? On the Deck, `ip -4 address` in Konsole shows its address.
2. Press **Preview export**. It asks for the password of step 2.

- **Keep the Deck awake** while it copies, and plugged in: asleep, it can't be reached. If it did fall asleep, export again, and what arrived
  is skipped.
- **Which folder?** EmuDeck keeps its games in `Emulation`, RetroDECK in `retrodeck`, on the card or on the Deck itself. The tools ask the
  settings of EmuDeck or RetroDECK which one is used, else they look for it, and save it with the server. To use another one, set it as the
  server's folder (**Servers** tab, **Edit...**).
- **Games you have there already**: EmuDeck makes two folders for some systems, such as `megadrive` and `genesis`. If your games are in the second, the
  new ones go there too.
- **Show the new games**: start ES-DE again. Do you start games from Steam's own library? Then also run **Steam ROM Manager** in EmuDeck.
- **Box art** goes to `tools/downloaded_media` (EmuDeck) or `ES-DE/downloaded_media` (RetroDECK), where ES-DE looks for it. Art that ES-DE
  fetched itself stays, unless the game has a picture with the same name in your collection.
- **Nintendo DS** games are unzipped. **Famicom Disk System**, **WonderSwan** and **Neo Geo Pocket** games that aren't Color go to `fds`, `wonderswan` and `ngp`.
- **MAME** games are for MAME 2003-Plus: choose it in ES-DE under **Other settings > Alternative emulators**.
- **BIOS files** go in `bios`, from your own consoles. The export names the ones it misses. MSX and ColecoVision games also need blueMSX's `Databases` and `Machines` folders there.
- **On the Deck itself**: these tools run there too, in Desktop Mode, with the [Linux download](getting-started.md). Then give the `Emulation` or
  `retrodeck` folder as the card or folder.
- **SSH gone after a big SteamOS update?** Do step 3 once more.

## Any other card or front end (Generic)

For a card or front end that isn't one of the devices above. `--device Generic`
looks up to three folders deep on `--destination` for folders named after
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
[your own files](getting-started.md#your-own-files). Later exports to the same place use the profile without
asking, and in the window each profile is in the device list as
**Generic: <name>**. `--no-prompt` (the window's **Generic: don't ask**) skips
the question and goes with the best guess. If the preview says the card looks
like Onion, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera or a Pocket, that device's own
option fits it exactly and is the better choice.

To save space, or when your front end doesn't show box art, untick **Cover
art** in the window (`--no-art`): no art is downloaded, not even for games you
add, and none is copied to the device.

## Every export option

| Option | What it does |
|---|---|
| `--destination <path>` | Required. The root of the SD card or drive, e.g. `E:\`. Or `server:NAME`, to copy [over Wi-Fi](#exporting-over-wi-fi). |
| `--device Onion` | OnionOS. Writes `Roms\FC`, `SFC`, `GB`, `GBC`, `GBA`, `MD`, `THIRTYTWOX` (32X games split out of Mega Drive), `PCE`, `SGFX` (SuperGrafx games split out of TurboGrafx-16), `WS` (WonderSwan and Color), `NDS` (Nintendo DS, DraStic), `LYNX` (Atari Lynx), `ATARI` (Atari 2600), `FIFTYTWOHUNDRED` (Atari 5200), `GG` (Game Gear), `MS` (Master System), `SEGASGONE` (SG-1000), `SEVENTYEIGHTHUNDRED` (Atari 7800), `COLECO`, `INTELLIVISION`, `VECTREX`, `FAIRCHILD` (Channel F), `POKE` (Pokemon Mini), `COMMODORE` (Commodore 64), `MSX` (MSX and MSX2), `JAGUAR` (Atari Jaguar), `AMIGA`, `VB` (Virtual Boy), `NGP` (Neo Geo Pocket), `FBNEO` and `ARCADE` (MAME 2003-Plus; see [Arcade](systems.md#arcade-finalburn-neo-and-mame-2003-plus)), `PS` and `PCECD` (TurboGrafx-CD; put `syscard3.pce` in Onion's `BIOS` folder), `SEGACD` (Sega CD; `bios_CD_U.bin`, `bios_CD_E.bin`, `bios_CD_J.bin` there), `PANASONIC` (3DO; `panafz1.bin` there) and `NEOCD` (Neo Geo CD; its BIOS files in `neocd` there). Amiga needs its Kickstart files in `BIOS` too. Nintendo 64 is skipped: Onion has no N64 emulator. ROMs stay zipped. Cover art goes to `Roms\<system>\Imgs\<game>.png`. PlayStation games are unpacked (see [Disc games](#disc-games-on-a-device)), as Onion cannot read zipped PlayStation games. |
| `--device Pocket` | Analogue Pocket. Writes `Assets\nes`, `snes`, `gb`, `gbc`, `gba`, `genesis`, `32x`, `pce` (agg23's PC Engine core), `wonderswan` (agg23's WonderSwan core), `gg`, `sms`, `sg1000`, `lynx`, `2600`, `5200`, `7800`, `coleco`, `intv`, `vectrex`, `channel_f`, `poke_mini`, `c64` (cartridges), `msx`, `msx2`, `jaguar`, `virtualboy`, `ngpc`, `n64`, `nds`, `pcecd` (TurboGrafx-CD), `megacd` (Sega CD), `3do` and `playstation`, each `\common`, the folders the community cores read. ROMs are unzipped, because the cores load plain files. Mega Drive `.smd` dumps are converted to `.bin`, PC Engine copier headers are removed, and SuperGrafx games get the `.sgx` extension the core needs. Nintendo 64 games are written in the `.z64` byte order. PlayStation, TurboGrafx-CD, Sega CD and 3DO: see [Disc games on the Analogue Pocket](#disc-games-on-the-analogue-pocket). Nintendo 3DS, PlayStation 2, PSP, Saturn, Dreamcast, Neo Geo CD, Amiga, arcade games and cover art are skipped. Install the cores and their BIOS files yourself: the GBA core's `gba_bios.bin` (in `Assets\gba\common`), the WonderSwan core's `bw.rom` and `color.rom` (in `Assets\wonderswan\common`; it needs both) the Lynx core's `lynxboot.img` (in `Assets\lynx\common`), the Intellivision core's `exec.bin` and `grom.bin` (in `Assets\intv\common`), the Channel F core's `cfbios.bin` (in `Assets\channel_f\common`) and the ColecoVision core's `coleco.bin` (in `Assets\coleco\Spiritualized.Coleco`). The Atari 5200 core needs `5200.rom` (in `Assets\5200\common`), the Vectrex core `vectrex.bin` (in `Assets\vectrex\common`), the Atari Jaguar core `jagboot.rom` (in `Assets\jaguar\common`). Nintendo DS needs `bios9.bin`, `bios7.bin` and `firmware.bin` (in `Assets\nds\common`). The export says which files of the DS, Atari 5200, Vectrex, Atari Jaguar, PlayStation, TurboGrafx-CD and Sega CD cores are missing. The 7800 core's `7800bios.bin`, the Neo Geo Pocket core's `boot0.rom`/`boot1.rom`, the 32X core's `32X_G_BIOS.BIN`, `32X_M_BIOS.BIN`, `32X_S_BIOS.BIN` and the 2600 core's `supercharger.bin` are optional. Games a device's emulator can't load (Jaguar games that aren't `.j64`, for the Pocket; SC-3000 `.sc` files, for the Pocket, Onion and MustardOS) are left out for it, with a warning naming them. |
| `--device RetroArch` | RetroArch on any computer, phone or handheld. `--destination` is RetroArch's own folder (the one holding `playlists` and `thumbnails`). Games go to `roms\<system>`, named as RetroArch names its playlists (`roms\Nintendo - Game Boy`), with a ready playlist per system in `playlists`, so there is nothing to scan, and box art in `thumbnails\<system>\Named_Boxarts`. Each game's core is picked the first time it starts; to skip that, set a default core per playlist in **Settings → Playlists → Manage Playlists**. Entries you added to those playlists yourself are kept. ROMs stay zipped (RetroArch unzips for cores that need it); disc games are unpacked. |
| `--retroarch-path <path>` | With RetroArch: the folder as RetroArch will see it, when that differs from `--destination`, because playlists hold full paths. For example, filling an Android phone's card from this PC: `--destination F:\RetroArch --retroarch-path /storage/emulated/0/RetroArch`. Default: `--destination`. |
| `--device RetroPie` | RetroPie: `--destination` is the folder holding `roms` (the Pi's home folder, or its `\\retropie` share). Games go to `roms\nes`, `snes`, `gb`, `gbc`, `gba`, `megadrive`, `sega32x`, `n64`, `pcengine` (SuperGrafx too), `wonderswancolor`, `nds`, `3ds`, `atarilynx`, `atari2600`, `gamegear`, `c64`, `msx` (MSX2 too), `virtualboy`, `ngpc`, `fba` (FinalBurn Neo), `mame-libretro` (MAME 2003-Plus), `psx`, `ps2`, `psp`, `saturn`, `segacd`, `3do`, `atarijaguar`, `amiga`, `neogeo` (Neo Geo CD), `arcade` (Atomiswave, Naomi and Naomi 2) and `dreamcast` (TurboGrafx-CD games go into `pcengine` with the HuCards, as RetroPie wants); RetroPie finds them on its next start. No art: use its scraper. |
| `--device Batocera` | Batocera: `--destination` is the `userdata` share or partition. Games go to `roms\nes` ... as for RetroPie, with `supergrafx`, `wswanc`, `lynx`, `fbneo`, `mame`, `msx1`, `msx2`, `jaguar`, `amiga1200`, `neogeocd` and `pcenginecd` for SuperGrafx, WonderSwan Color, Atari Lynx, FinalBurn Neo, MAME 2003-Plus, MSX, MSX2, Atari Jaguar, Amiga, Neo Geo CD and TurboGrafx-CD. No art: use its scraper. |
| `--device MustardOS` | [MustardOS](https://muos.dev) (muOS): `--destination` is the card itself, the drive with `ROMS` on it. Games go to `ROMS\NES`, `SFC`, `GB`, `GBA`, `MD`, `PS` and so on, names muOS knows, so it picks the emulator by itself; if the card already has a folder it knows for a system (`ROMS\Super Nintendo`), that one is used. ROMs stay zipped; disc games are unpacked. Box art goes to `MUOS\info\catalogue\<system>\box`, where muOS shows it. See [MustardOS](#mustardos-muos). |
| `--device BananaOS` | [BananaOS](https://github.com/Bananalinux/BananaLinux): `--destination` is the card itself, the `BANANA` drive with `roms` on it. Games go to `roms\nes`, `snes`, `gba`, `megadrive`, `psx` and so on, arcade (FinalBurn Neo) games to `roms\arcade`. ROMs stay zipped; disc games are unpacked. Box art goes to `roms\<system>\media\box`, where BananaOS shows it. See [BananaOS](#bananaos). |
| `--device AmberELEC` | [AmberELEC](https://amberelec.org): `--destination` is the games card, the `STORAGE` drive that holds the system folders (`nes`, `snes`, `psx`...) itself. ROMs stay zipped; disc games are unpacked. Box art goes to `<system>\images`, and into each folder's `gamelist.xml` so AmberELEC shows it. See [AmberELEC](#amberelec). |
| `--device Android` | [An Android handheld](#android): `--destination` is the SD card, or what holds `ROMs` over Wi-Fi. Games go to `ROMs\<system>` in ES-DE's folder names, box art to `ES-DE\downloaded_media`. |
| `--device EmuDeck`, `--device RetroDECK` | [A Steam Deck](#steam-deck-emudeck-and-retrodeck): `--destination` is `server:NAME`, or EmuDeck's `Emulation` or RetroDECK's `retrodeck` folder. Games go to `roms/<system>` in ES-DE's folder names, box art to where ES-DE looks for it. |
| `--device Knulli` | [Knulli](https://knulli.org): `--destination` is the drive that holds `roms` and `bios`: `SHARE`, or the second card if the handheld keeps its games there. Games go to `roms\nes`, `snes`, `gba`, `megadrive`, `psx`, `fbneo`, `mame` and so on. ROMs stay zipped; disc games are unpacked. Box art goes to `roms\<system>\images`, and into each folder's `gamelist.xml` so Knulli shows it. See [Knulli](#knulli). |
| `--device Generic` | Any other card, handheld or front end. See [Generic export](#any-other-card-or-front-end-generic). |
| `--device-profile <name>` | Export to a [saved device](#saved-devices): its kind, destination, hacks and cover art settings, and its own game picks. `--destination` and `--device` are then not needed. |
| `--save-device <name>` | Save this export's settings as a device with this name. |
| `--list-devices` | List the saved devices. |
| `--profile-name <name>` | Generic: export with this saved profile, without asking. |
| `--save-profile <name>` | Generic: don't ask; save what it finds under this name. |
| `--no-prompt` | Generic: don't ask; go ahead with the best guess (or the profile saved for this destination), and save it. |
| `--source <path>` | The collection to copy. Default: your collection (the window's choice, or `ROM_TARGET`). |
| `--only <systems>` | By maker: NES, GB, SNES, VB (Virtual Boy), N64, GBC, GBA, GC (GameCube), POKEMINI (Pokemon Mini), NDS, 3DS; SG1000 (SG-1000), SMS (Master System), MD (Mega Drive / Genesis), 32X, GG (Game Gear), SCD (Sega CD), SAT (Saturn), DC (Dreamcast); PS1, PS2, PSP; A2600 (Atari 2600), A5200 (Atari 5200), A7800 (Atari 7800), LYNX (Atari Lynx), JAGUAR (Atari Jaguar); PCE, SGX (SuperGrafx), PCECD (TurboGrafx-CD); NGCD (Neo Geo CD), NGP (Neo Geo Pocket); CHANF (Channel F), INTV (Intellivision), COLECO (ColecoVision), VECTREX, 3DO, WSC; C64 (Commodore 64), MSX, MSX2, AMIGA; PICO8, TIC80; FBNEO, MAME, NAOMI, NAOMI2, ATOMISWAVE (the parts of Arcade). Default: all. Systems not built yet are skipped, and so are those a device can't run (Onion and the Pocket: Nintendo 3DS, PS2, PSP, Saturn and Dreamcast; Onion also Nintendo 64 and Atomiswave, the Pocket also TIC-80, arcade, Neo Geo CD and Amiga; MustardOS: PS2; AmberELEC: Nintendo 3DS and PS2; BananaOS: those two, Saturn, 3DO, Neo Geo CD, Atari Jaguar, Amiga, MSX, Channel F, SuperGrafx, MAME 2003-Plus and Atomiswave). |
| `--leave-out <kinds>` | Kinds of games this device doesn't get, whatever your collection holds: `board`, `puzzle`, `quiz`, `racing`, `educational`, `sports`, `hardware`, `multipacks`, `translations`, `prototypes`, `unlicensed`, `homebrew`, `regions` (games released in none of your regions: `--region-order`, else those ticked in the window), or `all` (every category and multi-packs). Games on your always-keep list stay. `none`: nothing left out, also when the saved device does. |
| `--top <n>` | Only the best-rated n games of each system you have, by the ratings of [Top games](top-games.md#building-a-top-games-collection) (needs internet; the first time can take a few minutes). `0`: all. Numbers per system work too: `--top "PS1=50,SAT=25"`, or `--top discs=50` for every disc system. |
| `--device-only <systems>` | The systems this device gets, as `--only` names them; kept with `--save-device`. `all`: every one. |
| `--hacks <which>` | The hacks that go along: `added` (the [ROM hacks you added](rom-hacks.md#adding-rom-hacks), listed in each folder's `_hacks.csv`), `folder` (those in the `Hacks` folders), `all` (both, the default) or `none`. Kept with `--save-device`. |
| `--no-hacks` | The same as `--hacks none`. |
| `--manuals <folder>` | Also send your own [manuals](#manuals) in this folder, each with its game. `none`: no manuals, also when the saved device has a folder. |
| `--themes <folder>` | Also send the [themes](#themes) in this folder that fit the device. `none`: no themes, also when the saved device has a folder. |
| `--no-art` | Don't copy cover art (Onion, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, Generic). |
| `--all-games` | Copy every game, also where you [picked games for the device](#picking-the-games-for-a-device). |
| `--games-list` | Copies nothing: lists what is [on the device](#what-is-on-a-device), not copied yet, left out and why, and only there. |
| `--exact` | Before copying, lists the games that no longer go to the device and asks to remove them there. See [An exact copy](#an-exact-copy). `--yes`: don't ask. `--no-exact`: not this time. |
| `--force` | Overwrite files already on the card. By default they are skipped, so a rerun copies only what is new. |
| `--plan` | Show what would be copied, the space it needs and the space free. Copy nothing. |

An export only adds to the card, unless you ask for [an exact copy](#an-exact-copy), and checks for free space first.

---

← [Building and growing your collection](building.md) · [Guide](../README.md) · [Servers and hosting](servers.md) →
