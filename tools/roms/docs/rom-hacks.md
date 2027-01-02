[Guide](../README.md) › **ROM hacks**

# ROM hacks

Find hacks and translations for the games you have, and patch your games with them.

## Finding hacks for your games

**Patch my games...** > **Find hacks for my games...** lists the hacks, translations and improvements made for games in your
collection: SNES, Nintendo 64 and Game Boy Advance so far. A hack only works on the exact version it was made for, so the
tools compare checksums, and by default you see only those that fit the version you have.

Pick one to see what is known about it, beside the box art of your own game. **Open page** opens its page in your browser.
**Open patch page** opens the place where RetroAchievements keeps its patch, for the hacks that are there. Get the patch
yourself, then press **Patch my games...** to make the game. The tools download no hacks and no patches.

You can search by name, game, maker or tag, and choose a system or a kind. Translations into other languages than English
show when you tick their box. Hacks marked as for adults are left out.

```sh
py romtools.py find-hacks                    # the first 50 that fit your games
py romtools.py find-hacks zelda --only SNES  # with a word in the name, game, makers or tags
py romtools.py find-hacks --all --most 0     # every hack, also for games you don't have
```

### Looking on other sites

The list covers three systems and doesn't know every hack. **Look on...** searches a hack site in your browser: for the
game of the hack you picked, or for what you typed in **Search**, so it works for games of every system.
On the cover wall, open a game and press **Hacks...** to search for hacks of that one, by its English name too when it has a Japanese one here. Both offer
[romhacking.net](https://www.romhacking.net), and for Mario games also the hacks of *Super Mario World*, *Super Mario 64* or *Yoshi's Island* on
[SMW Central](https://www.smwcentral.net). The tools only open the page, they read nothing from these sites.

### Patches you download

After you open a hack page or a search from the tools, they look at your Downloads folder for half an hour. When a new patch arrives there,
or an archive with one in it, a note appears in the corner of the screen with its name and the game you were looking for. (Games you
download in that time are in it too.)

- **Patch now...** moves the patches to your patches folder and shows which of your games they fit. You still choose what is made.
- **Keep for later** only moves them. Download as many as you like, for any number of games; **Patch my games...** > **My patches
  folder** then takes them all at once.
- **Leave them there** leaves them in Downloads, and doesn't ask about these again.

Downloading a lot? Tick **Do this for the next 30 minutes** before you press a button, and it goes for what comes after it too, without a
note each time. You can change the number. Or have it done always: tick [Boffo Will Watcho](building.md#boffo-will-watcho).

Each patch goes in a folder of its game, such as `Mega Drive\Kid Chameleon`. If you have no patches folder yet, one is made beside your
collection. The tools also remember which game you were looking for. That helps with patches that don't say what they are for (most `.ips` files):
your game is filled in as the base. It is ticked only if the patch, its archive or its readme names that game, so look at the others before
you tick them.

Only files that arrive after you opened the page are looked at, only in the Downloads folder itself, and nothing moves before you press a
button. To turn it off, untick **Offer to take in the patches I download** in the menu of **Look on...** or **Hacks...**.

### Where the list comes from

The list is the work of others: the open
[romhack-catalogue](https://github.com/adamPlusPlus/romhack-catalogue) (CC BY-SA 4.0), put together from SMW Central,
Romhacking.com, RetroAchievements and the libretro database. The tools look for a newer one when you open the window, at
most once a day, and use the one they have when there is no internet. It doesn't know every hack, and it can be wrong: the
hack's own page is the one to trust.

## Adding ROM hacks

A ROM hack comes as a patch: a small file holding only the changes to one
particular game (its *base*). The tools patch a copy of a game you have and add
the result to your collection. Your own files are never changed.

```sh
py romtools.py add-hacks ~/Downloads/"Some Hack.zip" --plan   # what it would do
py romtools.py add-hacks ~/Downloads/Hacks                  # a folder of them
py romtools.py add-hacks ~/Downloads/patches --sure          # only patches that prove which game they are for
py romtools.py add-hacks mystery.ips --base "Super Mario World (USA)" --title "My Hack"
```

In the window: **Patch my games...** on the **Add games** tab, then a patch or
archive, or a folder. The folder is remembered: next time **My patches folder** looks through it again, and
hacks you added before are not ticked. A table shows every patch found, and how many fit your games: tick the ones to add,
double-click a title or version to change it, and **Choose base ROM...** for a
hack whose game wasn't found. **Add ticked** adds them.

- **Formats**: IPS (and IPS32, and EBP, which is IPS with notes), UPS, BPS,
  xdelta (including the LZMA compression xdelta3 uses by default), APS (the
  Game Boy Advance and Nintendo 64 kinds), PPF (1.0, 2.0 and 3.0), RUP
  (NINJA 2.0) and bsdiff: between them nearly every hack on the usual hack
  sites. Nothing else to install. xdelta patches made with DJW compression
  (`-S djw`, rare) are listed as *not supported yet*.
- **Disc games** (PlayStation, PS2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD, GameCube) are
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
- **Finding the base**, in your collection first, then your folders with games you got,
  then the folders you build from:
  - UPS and BPS patches hold the checksum of the game they were made for.
  - APS patches for the GBA hold its size and a checksum of every part they
    change; N64 ones its cartridge id and header checksum; PPF 2.0 and 3.0 a
    piece of the game (and 2.0 its size). Each is matched against your games.
  - RUP patches hold the MD5 of the game they were made for.
  - xdelta patches usually hold the name of the file they were made from
    (often its No-Intro or Redump name), which is looked up.
  - Otherwise (IPS, PPF 1.0, bsdiff, the rest), a checksum or a No-Intro or
    Redump name in the hack's readme.

  Failing that, choose it (`--base`: a file, or a game's name in your
  collection; for a disc game, its zip). SNES copier headers, NES iNES headers and N64 byte orders are
  added, taken off or changed as the patch needs.
- **Checked**: a hack is only added when the base (and, for most formats, the
  result) matches the checksums in the patch. IPS, PPF 1.0, bsdiff and xdelta
  patches made without checksums (`-n`) can't be checked, so play such a hack
  once to be sure (the window and the log say so).
- **Names**: `<hack title> (v<version>) (Hack)`, such as
  `Rex Run Plus (v1.1) (Hack).zip`. The title comes from the patch's notes, its
  readme (`Title:`, `Hack name:`, `Version:`) or its file name; change it with
  `--title`/`--hack-version` or in the window.
- **Where they go**: into the system folder itself, next to the games (the
  build's own fan hacks stay in `Hacks`). `_hacks.csv` in that folder lists
  each one with its base, patch and checksums (an MSU-1 hack as
  `<hack>/<hack>.sfc`). A second copy of the same hack
  (the same patch in another archive) is added once. Running it again skips
  hacks already added (`--replace` makes them again).
- **The rest of the tools know them**: cover art gives a hack its base game's
  picture, an export sends them along when
  **Hacks I added** is ticked on the Devices tab (MSU-1 folders too), and
  a wipe removes them.
  RetroArch gets them as ordinary games (patched copies, not soft-patching), so
  they work in every core and on every device.

| Option | What it does |
|---|---|
| `--plan` | Show what would be done and write the list (`reports\hacks-plan.csv`). Change nothing. |
| `--base` | The game the hack is for: a file (ROM or zip; for a disc game its zip, or `zip|entry` for one of its tracks), or a game's name in your collection. For one patch. |
| `--system` | The base's system, when `--base` is a file outside your collection that the databases don't know. |
| `--title`, `--title`, `--hack-version` | The hack's title and version. For one patch. |
| `--no-zip` | Write the patched game as it is instead of zipping it (cartridge games; disc games are always zipped). |
| `--replace` | Make a hack again when it is already in the collection. |
| `--apply-plan` | Add the ticked rows (`Use` = 1) of such a list, with their titles and bases (what the window does). |
| plus | `--target`, `--acquired-path`, `--dat-path`, `--max-age-days`, `--refresh-dats`. |

---

← [Systems](systems.md) · [Guide](../README.md) · [Top games](top-games.md) →
