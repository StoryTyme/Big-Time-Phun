<div align="center">

<img src="tools/roms/assets/kc_1_gui.png" alt="Kid-Boffo" width="180">

# Kid-Boffo's ROM Utilities

**Turn a messy pile of ROM sets into one clean, well-named retro game collection, put it on your handheld, and keep all your own devices in step.**

[![Latest release](https://img.shields.io/github/v/release/StoryTyme/Big-Time-Phun?label=latest%20release&color=f5c542&style=for-the-badge)](https://github.com/StoryTyme/Big-Time-Phun/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/StoryTyme/Big-Time-Phun/total?color=5b8def&style=for-the-badge)](https://github.com/StoryTyme/Big-Time-Phun/releases)
[![License: MIT](https://img.shields.io/github/license/StoryTyme/Big-Time-Phun?color=3fb950&style=for-the-badge)](LICENSE)

![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![PowerShell 5.1](https://img.shields.io/badge/PowerShell-5.1-5391FE?logo=powershell&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-0078D6?logo=windows&logoColor=white)
![macOS](https://img.shields.io/badge/macOS-000000?logo=apple&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=black)

[**⬇️ Download**](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) ·
[**📖 Full guide**](tools/roms/README.md) ·
[**📝 What's new**](tools/roms/CHANGELOG.md) ·
[**🐛 Report a bug**](https://github.com/StoryTyme/Big-Time-Phun/issues/new)

</div>

---

## 🎮 What it does

You point it at the ROM sets you already own: GoodTools sets, No-Intro sets, a decade of downloads in random folders. It hands back **one copy of each game**: the best version, a clean name, sorted by system, with box art and a list of what you're still missing.

```mermaid
flowchart LR
    A["🗂️ Your ROM sets<br/>(zips, 7z, rar, folders)"] --> B["🔍 Identify every file<br/>No-Intro · Redump · MAME"]
    B --> C["🏆 Keep the best version<br/>USA › Japan › Europe"]
    C --> D["✨ Curated collection<br/>clean names + box art"]
    D --> E["🕹️ Your device<br/>OnionOS · Pocket · RetroArch…"]
```

- 🔍 **Knows what every file really is**, by checksum against the No-Intro, Redump and MAME databases, even when it's badly named, headered, byte-swapped, trimmed or inside an archive.
- 🏆 **One version per game**: your preferred region first, latest revision, verified dumps over bad ones. Fan hacks get their own folder, and English fan translations stand in for Japan-only games.
- ✨ **Clean, consistent names**, like `The Legend of Zelda - A Link to the Past.zip`.
- 🧹 **Your rules**: leave out sports, board, quiz, racing, educational or light-gun games, unlicensed carts, bootleg multicarts, prototypes… or keep them all. An exceptions list keeps your favourites whatever the rules say.
- 📋 **Missing-games lists** for every system, showing which released games you don't have yet, and **box art** for everything you do.
- 🩹 **ROM hacks made easy**: drop in `.ips`, `.ups`, `.bps`, `.xdelta`, `.aps`, `.ppf`, `.rup` or `.bdf` patches. It finds the right base game, patches a copy and files it under the hack's own name. Disc games and MSU-1 hacks too.
- 🕹️ **One-click export** to OnionOS, Analogue Pocket, RetroArch (with playlists and box art), RetroPie or Batocera, or into whatever folder layout your SD card already uses. Short on space? Send only the best-rated games of the systems you choose, such as the top 50 of each disc system.
- 📡 **Your own servers**: push your collection over SFTP to your NAS, server or handheld, or turn a computer into the server for your own devices, with a message board they share. [See below](#-your-own-devices-in-step).
- 💿 **Dreamcast `.cdi` images** as well as official discs, and English fan translations of disc games.
- 🏅 **Top games** *(experimental)*: build a separate "best of" collection of the top 25 to 500 games per system, from community and critic ratings (LaunchBox, IGDB, RAWG, Progetto-SNAPS for arcade). Well-loved games with too few ratings are vouched for by how many people play, speedrun or read about them (RetroAchievements, IGDB, speedrun.com, Wikipedia).
- ⚡ **Multi-core builds**: the Python version identifies and zips several games at once, up to 8 by default and always leaving one processor free so your PC stays usable, or one per processor if you choose **As many as possible**. Disc games are built biggest first, as many at a time as fit in the temporary space. A full build of 24 systems takes 22 minutes instead of 73 (PowerShell), or 9 if you keep unpacked sets. [Details](tools/roms/README.md#faster-builds-python-only)
- 🛡️ **Safe by design**: your original files are never changed, and **Plan** shows exactly what would happen before anything does.

> [!IMPORTANT]
> These tools **never download games**. They organise the ROMs you already have. Use them only with games you have the right to own.

## 📡 Your own devices, in step

New in 1.14.0: the **Servers** tab keeps one collection on all the devices you own, over SFTP (encrypted, with [rclone](https://rclone.org), which the tools can fetch for you).

```mermaid
flowchart LR
    H["🖥️ Your PC<br/>Host my collection"] -- "pull what's missing,<br/>or choose games" --> L["💻 Your laptop"]
    L -- "push new games" --> H
    H <-- "💬 message board" --> L
    L -- "push" --> N["🗄️ Your NAS, server<br/>or handheld"]
```

- 🖥️ **Host my collection**: one button makes your PC the server for your other devices. It's off until you start it, and stops when you close the window.
- 🔑 **Pair with a one-time code**: type the code on the new device, check that both show the same fingerprint, and let it in. **Revoke** cuts it off again at once.
- ⬇️ **Pull or choose**: fetch everything you're missing that fits your rules, or search the full list and tick just the games you want.
- ⬆️ **Push**: send games the host is missing. It checks, renames and files them like any other, and turns away regions you didn't tick or games it already has, saying why.
- 💬 **Connect**: see at a glance which of your devices are connected (a green or red gem each), and leave messages on a small **message board** they all share. It keeps the last 500, so a note is still there when you sit down at the other PC.
- 🌍 **From anywhere**: reach your collection over the internet. The tools can open the port on many routers while you host, or show you the steps. From outside, a device needs its key and an internet password you set on the host.
- 🏠 **Home servers**: host without a window, from the command line or as a service that starts with the computer.
- 🛡️ **Hard to break**: devices can't change or overwrite your games. Deleting needs a password you set on the host, and the games go to a trash folder first.

It also works with any SFTP server you already have, such as a NAS, a Linux box or a handheld with SSH; hosting, pairing and the message board need the tools on both sides. Hosting has been tested between Windows PCs, at home and over the internet, not yet on macOS or Linux. How it all works: [your own servers](tools/roms/README.md#your-own-servers-sftp) and [hosting your collection](tools/roms/README.md#hosting-your-collection).

> [!NOTE]
> This is for **your own copies on your own devices**, not for sharing games with other people.

## 🕹️ Systems

| | Systems |
|---|---|
| **Cartridge** | NES / Famicom · Super Nintendo · Game Boy · Game Boy Color · Game Boy Advance · Nintendo 64 · Nintendo DS · Nintendo 3DS · Virtual Boy · Genesis / Mega Drive · 32X · Game Gear · Master System · SG-1000 · TurboGrafx-16 / PC Engine · SuperGrafx · WonderSwan (Color) · Neo Geo Pocket (Color) · Atari 2600 · Atari 7800 · Atari Lynx · ColecoVision · Intellivision · Channel F · Pokémon Mini · Commodore 64 |
| **Disc** | PlayStation · PlayStation 2 · PSP · Saturn · Dreamcast · TurboGrafx-CD |
| **Arcade** | FinalBurn Neo · MAME 2003-Plus (built from your MAME sets, BIOS and samples included) |

## 🚀 Quick start

1. **Download** the [latest release](https://github.com/StoryTyme/Big-Time-Phun/releases/latest) and unzip it anywhere.
   - `Kid-Boffos-ROM-Utilities-x.y.z.zip`: **full**, with the game databases included, so it works offline from the first run.
   - `Kid-Boffos-ROM-Utilities-x.y.z-lite.zip`: **lite**, which downloads the databases (about 100 MB) on its first run.
2. **Install [Python 3](https://www.python.org/downloads/)** (on Windows, tick *"Add python.exe to PATH"*) and **[7-Zip](https://www.7-zip.org)** for `.7z` and `.rar` sets.
3. **Open the window**:
   - Windows: double-click `python\romtools-gui.pyw`
   - macOS / Linux: `python3 romtools.py gui` in the `python` folder
4. **Pick your game folders and a target folder**, press **Plan** for a dry run, then **Run**. ✨

<details>
<summary><b>No Python? Prefer the command line?</b></summary>

<br>

- **Windows without Python:** double-click `powershell\Start-RomGui.cmd`. It's the original PowerShell version: slower, and it gets new features later than the Python version.
- **Command line:** every step is also a command, e.g.

  ```sh
  python3 romtools.py clean-roms --mode plan --only SNES,GBA
  python3 romtools.py find-missing
  python3 romtools.py export --device Onion --destination E:\
  ```

  Run `python3 romtools.py --help` for the full list, or see the [full guide](tools/roms/README.md).

</details>

## 📚 Learn more

- 📖 **[The full guide](tools/roms/README.md)**: every tool, option, rule and device, explained.
- 🌟 **[A golden set, and tips for speed](tools/roms/README.md#a-golden-set-unpack-the-big-packs-once)**: start from huge packs? Unpack them once into a tidy one-zip-per-game set and build everything from that.
- 🐍 **[Python version notes](tools/roms/python/README.md)**
- 📝 **[Changelog](tools/roms/CHANGELOG.md)**

## 🐛 Found a bug?

Thanks for telling us! Press **Report a bug** at the top of the window. It gathers the details that help and can open a pre-filled email or GitHub issue. Or [open an issue](https://github.com/StoryTyme/Big-Time-Phun/issues/new) directly, or email **kid-boffo@proton.me**.

## 💛 Credits and licenses

- The code is released under the **[MIT License](LICENSE)**.
- 🎵 Music: **"Famicom Connection" by [Sabrepulse](https://sabrepulse.bandcamp.com/album/famicom-connection)** (2005), used under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Not covered by the MIT License.
- 🖼️ The picture of the Kid isn't ours and isn't covered by the MIT License. If it's yours and you'd like it gone, [open an issue](https://github.com/StoryTyme/Big-Time-Phun/issues/new) and it will be replaced.
- 🗃️ Game databases from [No-Intro](https://no-intro.org), [Redump](http://redump.org), the [libretro database](https://github.com/libretro/libretro-database) and the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), under their own terms. Box art from [libretro-thumbnails](https://github.com/libretro-thumbnails).
- 🏅 Top games ratings and popularity from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), [IGDB](https://www.igdb.com), [RAWG](https://rawg.io), [Progetto-SNAPS](https://www.progettosnaps.net/bestgames/), [RetroAchievements](https://retroachievements.org), [speedrun.com](https://www.speedrun.com) (CC BY-NC) and [Wikipedia](https://en.wikipedia.org) page views via [Wikidata](https://www.wikidata.org), under their own terms. Only the LaunchBox ratings ship with the tools; the rest are downloaded on your computer when you run it.

<div align="center">

<sub>Shared free and as-is, with no warranty. Keep a backup of anything you'd hate to lose. 🕹️</sub>

</div>
