[Guide](../README.md) › **Speed**

# Speed

What makes builds fast or slow, with measurements.

**On this page:** [Tips for speed](#tips-for-speed) · [Faster builds (Python only)](#faster-builds-python-only) · [Storage speed: put the workspace on a fast drive](#storage-speed-put-the-workspace-on-a-fast-drive) · [Fingerprints: faster repeat runs](#fingerprints-faster-repeat-runs)

## Tips for speed

- **Use the Python version.** It works on several games at once
  ([Faster builds](#faster-builds-python-only)); PowerShell does one at a time.
- **Put the temporary folder on a fast drive**, ideally an internal SSD
  (the window's **Settings** tab, or `--workspace`). Unpacking writes every game
  there first ([Storage speed](#storage-speed-put-the-workspace-on-a-fast-drive)).
- **Keep the sets on a fast drive too**, if you can, for the first build.
  7-Zip reads a big archive slowly from an SD card or USB stick.
- **Don't run other copies to or from the same USB drive during a build.**
  Several programs reading and writing one drive at once slow every one of
  them down (Windows may even log retried reads in Event Viewer).
- **Keep unpacked sets** (Settings tab) if you will build from the packs again
  soon: later builds skip unpacking, at the cost of the space the unpacked
  games take.
- **Keep fingerprints on** ([Fingerprints](#fingerprints-faster-repeat-runs)):
  files already identified aren't read again.
- **Use an NTFS drive for the sets** rather than exFAT: the sorted view of
  your sets is then made of hard links, which take no time or space; on
  exFAT the files are copied.
- **Get the faster zip add-on** if you build disc games: **Get faster zipping...** on the Settings tab, or `fast-zip get`
  (Python only; [python-isal](https://pypi.org/project/isal/), 300 KB, checked against its checksum, kept in your own folder). A disc
  track is zipped about 8 times faster for a zip 1 to 2% bigger, and **Faster disc zips** then makes no difference. `fast-zip remove` takes it away.
- **Leave Work on at once on Automatic.** It keeps one processor free so the
  computer stays usable while it runs.

## Faster builds (Python only)

The Python version reads and zips several games at once, and can keep unpacked
sets for the next build. **The PowerShell scripts don't have these speed-ups
yet**: they still do one thing at a time. We may bring some of them to
PowerShell later, but for now they're a Python-only feature.

Measured on 2026-12-24: a full build (`--mode copy --drop-all`) of 17
cartridge systems, 6 disc systems and arcade, from a fresh workspace and with
no fingerprints saved, on a 20-processor PC with sets, workspace and target on
an NVMe SSD. Each version built exactly the same files (PowerShell's zips are
a little different in size, as Windows zips them its own way, but hold the same
games under the same names).

| Build | PowerShell | Python before (one at a time) | Python now (automatic) | Python rebuild, unpacked sets kept |
|---|---|---|---|---|
| 17 cartridge systems | 40.1 min | 25.4 min | 9.9 min | 2.3 min |
| 6 disc systems | 22.6 min | 25.2 min | 6.0 min\*\* | 6.0 min\*\* |
| Arcade | 10.4 min | 10.5 min | 5.7 min | 1.1 min |
| **Total** | **73 min** | **61 min** | **22 min** | **9 min** |

\*\* Disc systems measured on their own after the space budget below (1.9.0,
with 4 disc games at a time, took 11.4 minutes; 10.3 for the rebuild). Disc
games are always unpacked one game at a time from their own archives, so
keeping unpacked sets doesn't change them.

Where the time went before: zipping finished games (a third), unpacking `.7z`
and `.rar` sets (a quarter), and opening files, which a virus scanner checks
one by one (a fifth). Now:

- **Several at once.** Cartridge games are identified and zipped up to 8 at a
  time (Nintendo DS 4, as each is read whole), arcade sets the same. Disc games
  are unpacked and zipped as many at a time as fit in **16 GB of temporary
  space** (or half the free space on that drive, if less), biggest first: each
  needs room for its whole disc while it's made, so that's many Saturn or
  PlayStation games at once but only a few PlayStation 2 DVDs. Each zip is still made on its own, so the files are the
  same as one at a time. A disc's tracks are zipped straight from where they are (renamed inside the zip), so only
  games unpacked from an archive, or converted from `.nrg`, `.mds`, `.ccd` or `.pbp`, take temporary space. **Work on at once** on the window's Settings tab, or
  `--threads` with any command (`ROM_THREADS` in the environment), changes it:
  - **Automatic** (`auto`, the default): as above, never more than your
    processors minus one, so the computer stays usable.
  - A number (1, 2, 4, 8, ...): that many for everything (disc games still
    within the space budget). `1` does one thing at a time, as before.
  - **As many as possible** (`max`): one per processor, disc games within the
    space budget.
- **Several systems at once** (Python only). When a build makes two or more new cartridge systems, up to 4 are built side by
  side, sharing the number of games above. In our test with made-up games on an SSD, four at once took 10.5 seconds instead of 26 to
  31. It happens by itself, but only when your sets, your collection and the temporary folder are all on an SSD: on a hard drive it
  would be slower, so there it stays one at a time, and also on USB sticks, memory cards and network drives. Nintendo DS, 3DS, disc and
  arcade games, and sets that are one big `.7z`, `.rar` or `.zip`, are still done one at a time. The log shows one system after
  another. `update --systems-at-once 1` turns it off; a higher number does it on any drive (some external SSDs don't say what they are).
- **Keep unpacked sets.** A build or add normally removes the sets it unpacked,
  so the next build unpacks them again. Tick **Keep unpacked sets** on the
  window's Settings tab (or `--keep-unpacked` with `clean-roms` and `update`;
  `ROM_KEEP_UNPACKED=1` in the environment) to keep them in the temporary
  folder. Later builds skip unpacking: the rebuild column above. They take as
  much space as your sets unpacked (55 GB for the sets measured here); delete
  the temporary folder whenever you want the space back. Arcade sets are always
  kept, as before.
- **Faster disc zips** (the window's Settings tab, `--fast-zip` with
  `clean-discs` and `update`, `ROM_FAST_DISC_ZIP=1`; off unless ticked) zips
  disc games with lighter compression. Measured on the same discs: 6.0 to 5.0
  minutes, but the zips grew about 13% (33.4 to 37.7 GB). The games inside are
  the same. Worth it only if time matters more to you than space.
- Disc games are never converted: a game you have as `.chd` stays `.chd`, and
  a full disc image stays a full disc image (they can differ, in CD audio for
  one).

## Storage speed: put the workspace on a fast drive

Measured on 2026-12-19 with the Python version: a dry run of all eight
cartridge systems with `--drop-all --no-cache` (every file read, every archive
unpacked). The machine had sets on a micro SD card in a USB reader (`D:`) and a
WD SN560 NVMe SSD (`C:`), 32 GB of RAM.

Raw speed, with Windows' file cache bypassed: the micro SD reads at 86 MB/s and
writes at **18 MB/s**; the NVMe writes at 1,581 MB/s.

| System (seconds) | Sets and workspace on SD | Sets on SD, workspace on NVMe | Sets and workspace on NVMe |
|---|---|---|---|
| SNES (one 3.7 GB zip) | 861 | 634 | 62 |
| Mega Drive (multi-part rar) | 507 | 370 | 80 |
| Nintendo 64 (one 4.8 GB 7z) | 406 | 148 | 235 |
| NES (4,352 loose zips) | 193 | 3\* | 61 |
| TurboGrafx-16 (six rars) | 51 | 17 | 16 |
| GB, GBC, GBA (loose zips) | 9\* | 11\* | 36 |
| **Total** | **34 min** | **20 min** | **8 min** |

\* Already in Windows' memory cache from an earlier read, so not a drive
measurement. The NVMe's own loose-set times are probably slowed by the virus
scanner checking freshly copied files on first read.

What it means:

- **Unpacking archives is what's slow**, because everything is written to the
  workspace first, and SD cards write slowly. Moving only the workspace to an
  SSD (the window's **Settings** tab, `-Workspace` / `--workspace` with
  Update-Collection for one run, or the `ROM_WORKSPACE` environment variable for
  every script) cut the run from 34 to 20 minutes without moving any games.
- **Keeping the sets on the SSD too** cut it to 8 minutes: 7-Zip reads a big
  archive slowly from an SD card as well.
- N64 gains least: unpacking its `.7z` is limited by the processor, not the
  drive.
- Repeat runs are fast wherever things are: the fingerprint cache and the kept
  unpacked folders mean a second dry run takes seconds.
- Building the collection on the SD card itself (the target) is fine: it
  writes each game once, and only new games on later runs.

## Fingerprints: faster repeat runs

Games are identified by their contents, and a zip lists the checksum of each
file inside it, so zipped sets are quick. Loose ROMs, and files that need a
header stripped (NES, SNES, PC Engine), byte order changed (N64) or `.smd`
halves joined (Mega Drive), have to be read in full, which is slow on big sets
and slow storage.

So `Clean-Roms` saves what it worked out about each file it had to read in
`reports\fingerprints.tsv`: its checksums, with its path, size and modified
time. The next run (a dry run, a build or an add) reads a file again only when
it is new or its size or date has changed. A dry run of a set seen before takes
seconds instead of minutes.

- Only checksums are saved, never which game they matched, so new databases
  are used in full without reading anything again.
- The PowerShell and Python versions share the file.
- Entries for deleted files are dropped; entries for a drive that isn't
  plugged in are kept for when it is.
- `-NoCache` (Python: `--no-cache`) reads every file again and saves the
  results afresh. Deleting the file does the same.
- Disc systems (`Clean-Discs`) don't use it yet. Discs in archives are quick
  anyway (the archive lists the checksums), but loose disc images are read in
  full on every run.
- Archive sets (one big zip, 7z or rar) are unpacked into the workspace
  (`ROM_WORKSPACE`, Python `--workspace`), each into its own folder named
  after the archive plus a short code from its full path (`GG-1a2b3c`), so two
  archives with the same name never share a folder. A run removes only the
  folders it unpacked itself, so two runs at once don't get in each other's way. A dry run leaves them there, so the
  next run skips unpacking; a build or add removes them, unless you keep them
  ([Keep unpacked sets](#faster-builds-python-only), Python only). Each unpacked folder's `.done` file records the
  archive's size, date and file count; if any of those no longer match (a new
  archive, files gone), the archive is unpacked again.

---

← [Top games](top-games.md) · [Guide](../README.md) · [Commands and options](commands.md) →
