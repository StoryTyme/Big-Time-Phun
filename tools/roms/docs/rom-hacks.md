[Guide](../README.md) › **ROM hacks**

# ROM hacks

Patch your own copies with hacks and translations.

## Adding ROM hacks

A ROM hack comes as a patch: a small file holding only the changes to one
particular game (its *base*). The tools patch a copy of a game you have and add
the result to your collection. Your own files are never changed.

```sh
py romtools.py add-hacks ~/Downloads/"Some Hack.zip" --plan
py romtools.py add-hacks ~/Downloads/Hacks
py romtools.py add-hacks mystery.ips --base "Super Mario World (USA)" --title "My Hack"
```

```powershell
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Some Hack.zip" -Plan   # what it would do
.\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Hacks"                 # a folder of them
.\Add-RomHacks.ps1 .\mystery.ips -Base 'Super Mario World (USA)' -Title 'My Hack'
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
- **Disc games** (PlayStation, PS2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD) are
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

---

← [Systems](systems.md) · [Guide](../README.md) · [Top games](top-games.md) →
