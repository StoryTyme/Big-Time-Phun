# The guide

One clean, well-named copy of each game you own, copied to every device you play on. This is the full guide; the
[front page](../../README.md) is the short version.

> **New here?** [Install it and do a first run](docs/getting-started.md). It takes a few minutes, and **Preview** shows what
> would happen before anything does.

## Find your page

| Page | What's in it |
|---|---|
| <a name="use-the-python-version-if-you-can"></a><a name="quick-start"></a><a name="your-own-files"></a><a name="opening-the-tools-from-another-computer"></a><a name="without-internet"></a><a name="starting-fresh"></a><a name="versions"></a>**[Getting started](docs/getting-started.md)** | Install it, first run, where your own files are, updating, working offline |
| <a name="what-counts-as-part-of-the-collection"></a><a name="sorting-any-folder-of-games"></a><a name="adding-games-you-acquire"></a><a name="progress"></a><a name="importing-from-links"></a><a name="a-golden-set-unpack-the-big-packs-once"></a><a name="making-one"></a><a name="notes"></a>**[Building and growing your collection](docs/building.md)** | What is kept and left out, sorting folders, adding games, golden sets |
| **[Rewind](docs/rewind.md)** | Take back a bad pull or build, redo it, and the space that takes |
| <a name="the-window"></a><a name="ticking-games-in-a-list"></a>**[The window](docs/window.md)** | What each tab and button does |
| <a name="picking-the-games-for-a-device"></a><a name="systems-and-rules-for-a-device"></a><a name="what-is-on-a-device"></a><a name="exporting-over-wi-fi"></a><a name="saved-devices"></a><a name="disc-games-on-a-device"></a><a name="disc-games-on-the-analogue-pocket"></a><a name="mustardos-muos"></a><a name="bananaos"></a><a name="amberelec"></a><a name="knulli"></a><a name="generic-export"></a><a name="export-romsps1"></a>**[Devices](docs/devices.md)** | Export to a card, handheld or emulator; pick games; top games per system; over Wi-Fi |
| <a name="your-own-servers-sftp"></a><a name="hosting-your-collection"></a><a name="hosting-over-the-internet"></a><a name="hosting-without-a-window"></a>**[Servers and hosting](docs/servers.md)** | SFTP servers, hosting, clients, internet access, headless hosts |
| <a name="more-systems"></a><a name="loading-a-new-collection-nintendo-64-turbografx-16"></a><a name="disc-systems-playstation-playstation-2-psp-saturn-dreamcast-turbografx-cd"></a><a name="arcade-finalburn-neo-and-mame-2003-plus"></a>**[Systems](docs/systems.md)** | Every cartridge, disc and arcade system: folders, formats, quirks |
| <a name="adding-rom-hacks"></a>**[ROM hacks](docs/rom-hacks.md)** | Patch games with hacks and translations |
| <a name="top-games-experimental"></a><a name="rating-keys-optional"></a>**[Top games](docs/top-games.md)** | A separate "best of" collection, by ratings |
| <a name="tips-for-speed"></a><a name="faster-builds-python-only"></a><a name="storage-speed-put-the-workspace-on-a-fast-drive"></a><a name="fingerprints-faster-repeat-runs"></a>**[Speed](docs/speed.md)** | Faster builds, with measurements |
| <a name="options"></a><a name="shared-by-clean-roms-find-missinggames-get-freehomebrew-and-get-coverart"></a><a name="clean-romsps1"></a><a name="find-missinggamesps1"></a><a name="get-freehomebrewps1"></a><a name="get-coverartps1"></a>**[Commands and options](docs/commands.md)** | Every command and shared option |
| <a name="reporting-a-bug"></a><a name="logs"></a>**[Help](docs/help.md)** | Report a bug, find the logs |
| **[What's coming](docs/roadmap.md)** | What we plan to build, and how to ask for something |
| **[Legacy PowerShell guide](docs/legacy-powershell.md)** | For the scripts of the versions before 2.0.0: each one's new command, and how they were used |

## Find it by what you want to do

| I want to... | Read |
|---|---|
| tidy a folder of mixed games | [Sorting any folder of games](docs/building.md#sorting-any-folder-of-games) |
| add a few games I just got | [Adding games you got](docs/building.md#adding-games-you-acquire) |
| keep a game the rules leave out | [What counts as part of the collection](docs/building.md#what-counts-as-part-of-the-collection) |
| choose what goes on my handheld | [Picking the games for a device](docs/devices.md#picking-the-games-for-a-device) |
| fit big disc systems on a small card | [Device rules](docs/devices.md#device-rules) |
| see what is on my device, and what isn't | [What is on a device](docs/devices.md#what-is-on-a-device) |
| copy to my handheld without taking the card out | [Exporting over Wi-Fi](docs/devices.md#exporting-over-wi-fi) |
| use one collection on two computers | [Hosting your collection](docs/servers.md#hosting-your-collection) |
| reach my collection from outside my home | [Hosting over the internet](docs/servers.md#hosting-over-the-internet) |
| let two of my hosts pull from each other | [Link two hosts](docs/servers.md#link-two-hosts-from-a-third-computer) |
| run it on a home server | [Hosting without a window](docs/servers.md#hosting-without-a-window) |
| make a slow first build faster | [Tips for speed](docs/speed.md#tips-for-speed) |
| find out what to play tonight | [What should I play next?](docs/window.md#what-should-i-play-next) |
| find games worth adding, and keep a wish list | [What should I get next?](docs/window.md#what-should-i-get-next) |
| look through my games and move files about | [The Files window](docs/window.md#the-files-window) |
| undo a bad pull or a bad build | [Rewind](docs/rewind.md#going-back) |
| start over | [Starting fresh](docs/getting-started.md#starting-fresh) |

## What's in this folder

```
START HERE.txt  the quick start, for the zip
python/         the tools (Windows, Linux, macOS)
docs/           this guide
assets/ dat/ dat-seed/   pictures and music, and the game databases
```

Your own files (settings, always-keep list, saved devices, reports, logs) are kept in your user profile, not here: see
[Your own files](docs/getting-started.md#your-own-files). What each version changed is in the [changelog](CHANGELOG.md).

## No warranty

These tools are shared free, as they are, in the hope that they are useful, but with no warranty of any kind. They are
careful by design: they never change your original files by themselves, and **Preview** shows what would happen before anything does. Still,
nobody can promise software is bug-free, so keep a backup of anything you would hate to lose. Using them is up to you, at
your own risk. Found a problem? [Tell us](docs/help.md).

## Credits and licenses

- The tools (the programs and these documents) are under the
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
