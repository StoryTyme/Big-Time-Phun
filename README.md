<div align="center">

# Kid-Boffo's ROM Utilities

**Turn a messy pile of ROM sets into one clean retro game collection, and put it on everything you play on.**

[![Latest release](https://img.shields.io/github/v/release/StoryTyme/Big-Time-Phun?label=release&color=f5c542&style=flat-square)](https://github.com/StoryTyme/Big-Time-Phun/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/StoryTyme/Big-Time-Phun/total?color=5b8def&style=flat-square)](https://github.com/StoryTyme/Big-Time-Phun/releases)
![Windows, macOS, Linux](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-30363d?style=flat-square)
[![License: MIT](https://img.shields.io/github/license/StoryTyme/Big-Time-Phun?color=3fb950&style=flat-square)](LICENSE)

### [⬇️ Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest)  ·  [🚀 Quick start](#-quick-start)  ·  [📖 Guide](tools/roms/README.md)  ·  [📝 What's new](tools/roms/CHANGELOG.md)

<img src="tools/roms/docs/img/window.png" alt="The window: the Kid's poster on the left, and the Collection tab with the folders to scan, the target and the systems">

</div>

<table>
<tr>
<td width="33%"><img src="tools/roms/docs/img/rules.png" alt="The Rules tab: the kinds of games to leave out"></td>
<td width="33%"><img src="tools/roms/docs/img/devices.png" alt="The Devices tab: the kind of device, its card, and what goes on it"></td>
<td width="33%"><img src="tools/roms/docs/img/servers.png" alt="The Servers tab: your servers, and hosting from this computer"></td>
</tr>
<tr>
<td align="center"><b>1. Build</b><br>Keep what you like, leave out the rest</td>
<td align="center"><b>2. Play</b><br>Copy it to your handheld</td>
<td align="center"><b>3. Keep in step</b><br>Share it between your own devices</td>
</tr>
</table>

You have GoodTools sets, No-Intro sets, a decade of downloads in random folders. You get **one copy of each game**: the best version, a clean name, sorted by system, with box art and a list of what you're still missing.

> [!IMPORTANT]
> These tools **never download games**. They organise the ROMs you already have. Use them only with games you have the right to own.

## ✨ What you get

<table>
<tr>
<td width="50%" valign="top">

### 🏆 One best copy of each game
Every file is recognised by what's in it, not by its name. Your region first, latest revision, good dumps over bad.

</td>
<td width="50%" valign="top">

### 🧹 Your rules
Skip sports, quiz games, bootleg multicarts, prototypes, or nothing at all. Your exceptions always stay.

</td>
</tr>
<tr>
<td valign="top">

### 🕹️ Ready for your device
Right folders, box art and disc formats for OnionOS, muOS, Knulli, Analogue Pocket, RetroArch and more.

</td>
<td valign="top">

### 🩹 ROM hacks made easy
Drop in a patch. It finds the right game, patches a copy and files it under the hack's own name.

</td>
</tr>
<tr>
<td valign="top">

### 📋 Know what's missing
A list per system of the released games you don't have yet, and box art for all the ones you do.

</td>
<td valign="top">

### 🛡️ Safe and fast
Your originals are never changed, and **Plan** shows everything first. Several games are worked on at once.

</td>
</tr>
</table>

## 📡 One collection, all your devices

Your PC can be the server for your laptop and your other computers: they fetch the games they're missing and send back new ones. No NAS, no accounts, no cloud: press **Start hosting**. Handhelds and servers with SSH get their games pushed to them.

```mermaid
flowchart LR
    H["🖥️ Your PC<br/>Host my collection"] -- "pull what's missing,<br/>or choose games" --> L["💻 Your laptop"]
    L -- "push new games" --> H
    H <-- "💬 message board" --> L
    L -- "push" --> N["🗄️ Your NAS, server<br/>or handheld"]
```

- 🔑 **Pair once, with a code.** Type the code on the new device and approve it on your PC. **Revoke** cuts it off again at once.
- 🌍 **At home or away.** The tools can open the port on many routers while you host, or show you the steps. From outside, a device needs its key *and* an internet password.
- 🛡️ **Your games stay safe.** Devices can't change or overwrite them. Deleting needs a password you set, and goes to a trash folder first.
- 🧒 **Sharing a computer with the kids?** One tick makes your PC refuse everything sent to it. Their devices can still copy games.
- 🏠 **Got a home server?** Host without a window, as a service that starts with the computer. Or push to a NAS or any other SFTP server you already have.

For **your own copies on your own devices**, not for sharing games with other people. **[How hosting works →](tools/roms/docs/servers.md#hosting-your-collection)**

### Everything it does

<details>
<summary><b>🔍 Building the collection</b>: recognising, naming, rules, hacks</summary>
<br>

- **Knows what every file really is**, by checksum against the No-Intro, Redump and MAME databases, even when it's badly named, headered, byte-swapped, trimmed or inside an archive.
- **One version per game**: your preferred region first, latest revision, verified dumps over bad ones. Fan hacks get their own folder, and English fan translations stand in for Japan-only games.
- **Clean, consistent names**, like `The Legend of Zelda - A Link to the Past.zip`.
- **Rules by kind**: leave out sports, board, quiz, racing, educational or light-gun games, unlicensed carts, bootleg multicarts, prototypes, or keep them all. An exceptions list keeps your favourites whatever the rules say.
- **Missing-games lists** for every system, and **box art** for everything you have.
- **ROM hacks made easy**: drop in `.ips`, `.ups`, `.bps`, `.xdelta`, `.aps`, `.ppf`, `.rup` or `.bdf` patches. It finds the right base game, patches a copy and files it under the hack's own name. Disc games and MSU-1 hacks too.
- **Discs**: Dreamcast `.cdi` images as well as official discs, and English fan translations of disc games.

[More about building](tools/roms/docs/building.md) · [ROM hacks](tools/roms/docs/rom-hacks.md)

</details>

<details>
<summary><b>🕹️ Devices</b>: OnionOS, MustardOS, BananaOS, AmberELEC, Knulli, Analogue Pocket, RetroArch, RetroPie, Batocera</summary>
<br>

- **One-click export** into the folders each one expects, with box art where it shows it and playlists for RetroArch. Any other card or front end works too: the tools fit whatever folders are already there.
- **A choice per device**: pick single games, systems and kinds of games to leave out. Short on space? Send only the best-rated games of the systems you choose, such as the top 50 of each disc system.
- **See what's on it**: every game on the device, not copied yet, or left out and why.
- **Exact copy**, if you want it: also take off the games you've since left out. It shows you the list first, and saves stay.
- **Over Wi-Fi**, without taking the card out.

[More about devices](tools/roms/docs/devices.md)

</details>

<details>
<summary><b>📡 Hosting and servers</b>: push, pull, choose games, message board</summary>
<br>

- **Host my collection**: one button makes your PC the server for your other devices. It's off until you start it, and stops when you close the window.
- **Pull or choose**: fetch everything you're missing that fits your rules, or search the full list and tick just the games you want.
- **Push**: send games the host is missing. It checks, renames and files them like any other, and turns away regions you didn't tick or games it already has, saying why.
- **Connect**: see which of your devices are connected, and leave messages on a small board they all share.

It uses SFTP (encrypted, with [rclone](https://rclone.org), which the tools can fetch for you), so any SFTP server you already have works too: a NAS, a Linux box or a handheld with SSH. Hosting, pairing and the message board need the tools on both sides. Hosting has been tested between Windows PCs, at home and over the internet, not yet on macOS or Linux.

[More about servers and hosting](tools/roms/docs/servers.md)

</details>

<details>
<summary><b>🏅 Top games</b>: a "best of" collection, by ratings <i>(experimental)</i></summary>
<br>

A separate collection of the top 25 to 500 games per system, from community and critic ratings (LaunchBox, IGDB, RAWG, Progetto-SNAPS for arcade). Well-loved games with too few ratings are vouched for by how many people play, speedrun or read about them (RetroAchievements, IGDB, speedrun.com, Wikipedia).

[More about top games](tools/roms/docs/top-games.md)

</details>

<details>
<summary><b>⚡ Speed</b>: a full build of 24 systems in 22 minutes</summary>
<br>

The Python version identifies and zips several games at once, always leaving one processor free so your PC stays usable, or one per processor if you choose **As many as possible**. Disc games are built biggest first, as many at a time as fit in the temporary space. On a 20-processor PC with an SSD, a full build of 24 systems took 22 minutes instead of 73 with the PowerShell version, or 9 with unpacked sets kept.

[More about speed](tools/roms/docs/speed.md)

</details>

<details>
<summary><b>🎮 All the systems</b>: cartridge, disc and arcade</summary>
<br>

| | Systems |
|---|---|
| **Cartridge** | NES / Famicom · Super Nintendo · Game Boy · Game Boy Color · Game Boy Advance · Nintendo 64 · Nintendo DS · Nintendo 3DS · Virtual Boy · Genesis / Mega Drive · 32X · Game Gear · Master System · SG-1000 · TurboGrafx-16 / PC Engine · SuperGrafx · WonderSwan (Color) · Neo Geo Pocket (Color) · Atari 2600 · Atari 7800 · Atari Lynx · ColecoVision · Intellivision · Channel F · Pokémon Mini · Commodore 64 |
| **Disc** | PlayStation · PlayStation 2 · PSP · Saturn · Dreamcast · TurboGrafx-CD · Sega CD / Mega-CD |
| **Arcade** | FinalBurn Neo · MAME 2003-Plus (built from your MAME sets, BIOS and samples included) |

[More about each system](tools/roms/docs/systems.md)

</details>

## 🚀 Quick start

1. **[Download](https://github.com/StoryTyme/Big-Time-Phun/releases/latest)** the zip and unzip it anywhere. (The `-lite` one is smaller, and fetches the game databases, about 100 MB, on its first run.)
2. **Install [Python 3](https://www.python.org/downloads/)** (on Windows, tick *"Add python.exe to PATH"*) and **[7-Zip](https://www.7-zip.org)** for `.7z` and `.rar` sets.
3. **Open the window**: double-click `python\romtools-gui.pyw` on Windows, or run `python3 romtools.py gui` in the `python` folder on macOS and Linux.
4. **Choose your game folders and a target folder**, press **Plan** for a dry run, then **Run**. ✨

<details>
<summary>No Python, or prefer the command line?</summary>
<br>

- **Windows without Python:** double-click `powershell\Start-RomGui.cmd`. It's the original PowerShell version: slower, and it gets new features later than the Python version.
- **Command line:** every step is also a command:

  ```sh
  python3 romtools.py clean-roms --mode plan --only SNES,GBA
  python3 romtools.py find-missing
  python3 romtools.py export --device Onion --destination E:\
  ```

  `python3 romtools.py --help` lists them all, and so does [Commands and options](tools/roms/docs/commands.md).

</details>

## 📖 The guide

| Start | Use | Go further |
|---|---|---|
| [Getting started](tools/roms/docs/getting-started.md) | [Building and growing your collection](tools/roms/docs/building.md) | [ROM hacks](tools/roms/docs/rom-hacks.md) |
| [The window](tools/roms/docs/window.md) | [Devices](tools/roms/docs/devices.md) | [Top games](tools/roms/docs/top-games.md) |
| [Systems](tools/roms/docs/systems.md) | [Your own servers, and hosting](tools/roms/docs/servers.md) | [Speed](tools/roms/docs/speed.md) |
| [Help](tools/roms/docs/help.md) | [Commands and options](tools/roms/docs/commands.md) | [Changelog](tools/roms/CHANGELOG.md) |

## 🐛 Found a bug?

Thanks for telling us! Press **Report a bug** at the top of the window: it gathers the details that help. Or [open an issue](https://github.com/StoryTyme/Big-Time-Phun/issues/new), or email **kid-boffo@proton.me**.

<details>
<summary><b>💛 Credits and licenses</b></summary>
<br>

- The code is released under the **[MIT License](LICENSE)**.
- 🎵 Music: **"Famicom Connection" by [Sabrepulse](https://sabrepulse.bandcamp.com/album/famicom-connection)** (2005), used under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Not covered by the MIT License.
- 🖼️ The picture of the Kid isn't ours and isn't covered by the MIT License. If it's yours and you'd like it gone, [open an issue](https://github.com/StoryTyme/Big-Time-Phun/issues/new) and it will be replaced.
- 🗃️ Game databases from [No-Intro](https://no-intro.org), [Redump](http://redump.org), the [libretro database](https://github.com/libretro/libretro-database) and the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), under their own terms. Box art from [libretro-thumbnails](https://github.com/libretro-thumbnails).
- 🏅 Top games ratings and popularity from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), [IGDB](https://www.igdb.com), [RAWG](https://rawg.io), [Progetto-SNAPS](https://www.progettosnaps.net/bestgames/), [RetroAchievements](https://retroachievements.org), [speedrun.com](https://www.speedrun.com) (CC BY-NC) and [Wikipedia](https://en.wikipedia.org) page views via [Wikidata](https://www.wikidata.org), under their own terms. Only the LaunchBox ratings ship with the tools; the rest are downloaded on your computer when you run it.

</details>

<div align="center">
<br>
<sub>Shared free and as-is, with no warranty. Keep a backup of anything you'd hate to lose. 🕹️</sub>
</div>
