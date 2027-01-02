[Guide](../README.md) › **Systems**

# Systems

Cartridge, disc and arcade systems, one by one: folders, formats and quirks.

**On this page:** [Cartridge systems and computers](#cartridge-systems-and-computers) · [Nintendo 64 and TurboGrafx-16](#nintendo-64-and-turbografx-16) · [Disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD, GameCube)](#disc-systems-playstation-playstation-2-psp-saturn-dreamcast-turbografx-cd-sega-cd-3do-neo-geo-cd-gamecube) · [Arcade (FinalBurn Neo and MAME 2003-Plus)](#arcade-finalburn-neo-and-mame-2003-plus)

## Cartridge systems and computers

Here are the systems that don't have a part of their own below, by maker and the oldest first: Nintendo, Sega, Sony, Atari, NEC, SNK, other consoles, and computers.
The tools list your systems in this order too. For arcade games, see [Arcade](#arcade-finalburn-neo-and-mame-2003-plus).

- **Virtual Boy** (`VB`, folder `Virtual Boy`): identified against No-Intro's
  Virtual Boy set; games are `.vb` files. No set is listed yet: add a line such
  as `VB E:\Virtual Boy` to `sources.txt`, or use `--source` with `--only VB`.
  Exports to Onion's `Roms\VB`, RetroArch, RetroPie and Batocera
  (`virtualboy`), and the Pocket's `Assets\virtualboy\common`.
- **GameCube** (`GC`, folder `GameCube`): a disc system, built by `clean-discs` against Redump's GameCube database. A game is an
  `.iso` or `.gcm`, which goes in a zip like other discs, or an `.rvz`, `.gcz`, `.ciso` or `.wia`, which stays as it is: emulators read
  those, and they are much smaller. They have no checksum to compare, so they are told by the ID, disc number and revision at
  the start of every GameCube disc, whatever the file is called (`identified by disc ID` in the report). A shrunken `.nkit.iso` is told by the
  original's checksum inside it. A game on two discs gets an `.m3u`. Wii discs are left out. Exports to `gamecube` on Batocera and Knulli, `gc` on RetroPie, Android and the Steam Deck, and
  to RetroArch. It takes a strong device: Onion, the Pocket, MustardOS, BananaOS and AmberELEC have no emulator for it, and on Knulli
  only the strongest handhelds do. Batocera and Knulli don't list `.wia`; on RetroPie, `.rvz` needs the standalone Dolphin. No BIOS is needed.
- **Pokemon Mini** (`POKEMINI`, folder `Pokemon Mini`): No-Intro's set
  (`.min`). No genre list exists for it, so the genre rules only catch it by
  title words. Exports to Onion's `Roms\POKE`, the Pocket's
  `Assets\poke_mini\common`, RetroArch, RetroPie and Batocera (`pokemini`).
- None of these seven has a set listed by default: add a line such as
  `COLECO E:\ColecoVision` to `sources.txt`, use `--source` with `--only`, or
  let `sort-sources` find them.
- **Nintendo DS** (`NDS`, folder `Nintendo DS`): identified against No-Intro's
  decrypted DS set, the usual dump format (encrypted dumps are kept by name).
  No set is listed yet: add a line such as `NDS E:\DS` to `sources.txt`,
  use `--source` with `--only NDS`, or let `sort-sources` find
  them. Games are zipped like the rest; Onion's DraStic (`Roms\NDS`)
  reads zips, and for the Pocket (`Assets\nds\common`) they are unzipped.
- **Nintendo 3DS** (`3DS`, folder `Nintendo 3DS`): cartridge dumps (`.3ds`,
  also called `.cci`), identified against No-Intro's decrypted 3DS and New 3DS
  sets. Reads `Nintendo 3DS` in your main folder to build from (a `.7z` per game is
  fine). Games are kept **unzipped**, as `<name>.3ds`: 3DS emulators (Azahar,
  Citra, RetroArch's Citra core) can't open zips, and a game is up to 4 GB.
  A dump trimmed of its unused end is recognised too. **Encrypted** dumps (as
  they come off a cartridge) are left out, and the report says
  `encrypted ...: decrypt it first`: no emulator plays them; GodMode9 on a 3DS
  decrypts them.
  Installable games (`.cia`) and bare programs (`.cxi`) are made into a `.3ds`, with
  their manual and Download Play part, so an emulator opens them without installing. No-Intro
  doesn't list these, so they go by their name (or by the title in the game, when the
  file is only called `0004000000123400`), and a cartridge dump of the same game wins. Updates,
  DLC, demos and DSiWare are left out, as they aren't games by themselves, and encrypted files
  too; the report says which. Exports go to RetroArch (`Nintendo - Nintendo 3DS` playlist), RetroPie
  and Batocera (`3ds`); Onion and the Pocket have no 3DS emulator. Add ROM
  hacks does not patch 3DS games yet.
- **SG-1000** (`SG1000`, folder `SG-1000`): identified against No-Intro's
  SG-1000 / SC-3000 set; games are `.sg` files, and the SC-3000 computer's
  cartridges `.sc` (each keeps its extension). No set is listed yet: add a line
  such as `SG1000 E:\SG-1000` to `sources.txt`, use `--source` with
  `--only SG1000`, or let `sort-sources` find them. Exports to Onion's
  `Roms\SEGASGONE`, the Pocket's `Assets\sg1000\common`, RetroArch, RetroPie
  (`sg-1000`) and Batocera (`sg1000`). No-Intro's `.sc` files are all SC-3000
  programs, left out like other programs unless you keep them; Onion's and the
  Pocket's SG-1000 emulators can't load `.sc`, so the export leaves them out
  there and says which.
- **Master System** (`SMS`, folder `Master System`): identified against
  No-Intro's Master System / Mark III set; games are `.sms` files. No set is
  listed yet: add a line such as `SMS E:\Master System` to `sources.txt`, use
  `--source` with `--only SMS`, or let `sort-sources` find them. Exports to Onion's
  `Roms\MS`, the Pocket's `Assets\sms\common`, RetroArch, RetroPie and
  Batocera (`mastersystem`).
- **Game Gear** (`GG`, folder `Game Gear`): identified against No-Intro's Game
  Gear set; games are `.gg` files. Reads `gg_20240312\GG.zip` in your folders
  folder (add others to `sources.txt` as `GG <folder>`). Exports to Onion's
  `Roms\GG`, the Pocket's `Assets\gg\common`, RetroArch, RetroPie and
  Batocera (`gamegear`).
- **Sega CD / Mega-CD** (`SCD`, folder `Sega CD`): a disc system, built by `clean-discs` against
  Redump's Mega CD database. A game is a `.cue` with its tracks (or a zip/7z/rar holding them), or a `.chd`. A disc
  Redump doesn't list is told by the `SEGADISCSYSTEM` mark at its start. Games made for the Sega CD and the 32X
  together (Night Trap, Slam City...) are kept beside the plain version, tagged `(32X)`; they need the PicoDrive
  emulator. Exports to Onion's `Roms\SEGACD`, the Pocket's `Assets\megacd\common`, `megacd` on BananaOS and `segacd`
  elsewhere. Emulators need `bios_CD_U.bin`, and `bios_CD_E.bin` and `bios_CD_J.bin` for European and Japanese games.
- **PSP** (`PSP`, folder `PlayStation Portable`): a disc system, built by
  `clean-discs` against Redump's PSP database. A game can be an `.iso` (or a
  zip/7z/rar holding one), identified by checksum; or a `.cso` (compressed),
  identified by name and kept as `.cso`. `sort-sources` and `import-links` also
  recognise a PSP `.iso` by its disc header, and any `.cso`. No set is listed
  yet: add a line such as `PSP E:\PSP` to `sources.txt`, or use `--source` with
  `--only PSP`. Each game is one zip holding its `.iso`; PPSSPP (the PSP
  emulator) needs the `.iso` unzipped. Neither device runs PSP.
- **Atari 2600** (`A2600`, folder `Atari 2600`): identified against No-Intro's
  Atari 2600 set; games are `.a26` files (zipped like the rest). Besides the
  usual rules, tech demos (titles with "Demo") and single chips of a cartridge
  dumped in pieces (`(Chip 1 of 2)`) are left out, as neither plays as a game.
  No set is listed yet: add a line such as `A2600 E:\2600` to `sources.txt`
  (a `.zip` or `.rar` of the set works too), or use `--source` with
  `--only A2600`. Exports to Onion's `Roms\ATARI`, RetroArch, RetroPie and
  Batocera (`atari2600`), and the Pocket's `Assets\2600\common` (the
  community 2600 core works out the cartridge type itself).
- **Atari 5200** (`A5200`, folder `Atari 5200`): No-Intro's set (`.a52`).
  Exports to Onion's `Roms\FIFTYTWOHUNDRED`, the Pocket's `Assets\5200\common` (danmorelle's core, which
  needs `5200.rom`), RetroArch, RetroPie, Batocera and Knulli (`atari5200`), MustardOS, BananaOS and AmberELEC.
- **Atari 7800** (`A7800`, folder `Atari 7800`): identified against No-Intro's
  headerless 7800 set (`.bin`, every game), then its headered `.a78` set. A
  file with the 128-byte `ATARI7800` header is also checked without it, so
  both kinds match; each keeps its own extension and header. When you have
  both kinds of the same game, the headered `.a78` is kept: every 7800
  emulator reads it, while a few (the older Spiritualized Pocket core) read
  nothing else.
  Exports to Onion's `Roms\SEVENTYEIGHTHUNDRED`, the Pocket's
  `Assets\7800\common`, RetroArch, RetroPie and Batocera (`atari7800`).
- **Atari Lynx** (`LYNX`, folder `Atari Lynx`): identified against No-Intro's
  headerless LYX set, which lists the commercial games, then its LNX set
  (mostly aftermarket games). A `.lnx` file, which carries a 64-byte `LYNX`
  header, is also checked without the header, so `.lnx` and `.lyx` copies of a
  game both match; each keeps its own extension. No set is listed yet: add a
  line such as `LYNX E:\Lynx` to `sources.txt`, use `--source` with
  `--only LYNX`, or let `sort-sources` find them (by `.lnx`/`.lyx`). Exports to
  Onion's `Roms\LYNX`, RetroArch, RetroPie (`atarilynx`) and Batocera
  (`lynx`), and the Pocket's `Assets\lynx\common` (the community Lynx core);
  most Lynx emulators, the Pocket's included, need the `lynxboot.img` BIOS.
- **Atari Jaguar** (`JAGUAR`, folder `Atari Jaguar`): cartridges, built against No-Intro's databases: `.j64`, `.rom`, `.jag`, `.cof` and
  `.abs`. A whole cartridge is stored as `.j64`, whatever it was called, because some emulators list nothing else; of a game you have
  both ways, the `.j64` is kept rather than the `.rom` without its header. Jaguar CD is not supported. Exports to Onion's `Roms\JAGUAR` (its
  emulator is one of the Expert apps), the Pocket's `Assets\jaguar\common` (`.j64` only; the core needs `jagboot.rom` there),
  `atarijaguar` on AmberELEC and RetroPie, and `jaguar` elsewhere. BananaOS has no Jaguar. It is hard to emulate: expect small handhelds to struggle.
- **TurboGrafx-CD / PC Engine CD** (`PCECD`, folder `TurboGrafx-CD`): a disc
  system, built by `clean-discs` against Redump's PC Engine CD database. A game is
  a `.cue` with its tracks (or a zip/7z/rar holding them), or a `.chd`.
  `sort-sources` tells one by the `PC Engine CD-ROM SYSTEM` mark on its data
  track (usually the second, after an audio warning), even when Redump doesn't
  list it. No set is listed yet: add a line such as `PCECD E:\PCE CD` to
  `sources.txt`, or use `--source` with `--only PCECD`. Exports unpacked (see
  [Disc games on a device](devices.md#disc-games-on-a-device)) to Onion's `Roms\PCECD`,
  RetroArch, RetroPie (`pcengine`) and Batocera (`pcenginecd`); every emulator
  needs the `syscard3.pce` BIOS. The Pocket's `Assets\pcecd\common` gets them
  too: see [Disc games on the Analogue Pocket](devices.md#disc-games-on-the-analogue-pocket).
- **Neo Geo CD** (`NGCD`, folder `Neo Geo CD`): a disc system, built by `clean-discs` against Redump's Neo Geo CD database. A
  game is a `.cue` with its tracks (or a zip/7z/rar holding them), or a `.chd`. A disc Redump doesn't list is told by its
  start-up list, `IPL.TXT`. Most of these games also came out as arcade games, so you may have them under [Arcade](#arcade-finalburn-neo-and-mame-2003-plus)
  already, with shorter loading. Exports to Onion's `Roms\NEOCD` (install **Neo Geo CD (NeoCD)** from Onion's Package Manager), `ROMS\NEOCD`
  on MustardOS, `neocd` on AmberELEC, `neogeo` on RetroPie and `neogeocd` on Knulli and Batocera. The Pocket and BananaOS have
  no emulator for it. NeoCD needs two files in a folder `neocd` in the device's BIOS folder: a Neo Geo CD BIOS, such as `neocd_z.rom`, and `ng-lo.rom` (or `000-lo.lo`).
- **Neo Geo Pocket and Pocket Color** (`NGP`, folder `Neo Geo Pocket`):
  identified against No-Intro's Neo Geo Pocket Color set, then the original
  Pocket's; games are `.ngc` and `.ngp` files (the Color plays both). No set is
  listed yet: add a line such as `NGP E:\Neo Geo Pocket` to `sources.txt`, or
  use `--source` with `--only NGP`. Exports to Onion's `Roms\NGP`, RetroArch,
  RetroPie and Batocera (`ngpc`), and the Pocket's `Assets\ngpc\common`
  (`boot0.rom` and `boot1.rom` are optional there).
- **Channel F** (`CHANF`, folder `Channel F`): No-Intro's set (`.bin`).
  Exports to Onion's `Roms\FAIRCHILD`, the Pocket's `Assets\channel_f\common`
  (needs `cfbios.bin`), RetroArch, RetroPie and Batocera (`channelf`).
- **Intellivision** (`INTV`, folder `Intellivision`): No-Intro's set (mostly
  `.int`, some `.bin` and `.rom`; each keeps its extension). Exports to Onion's
  `Roms\INTELLIVISION`, the Pocket's `Assets\intv\common` (Miasmark's core,
  which needs `exec.bin` and `grom.bin`; the older Spiritualized core only
  loads `.intv` files), RetroArch,
  RetroPie and Batocera (`intellivision`).
- **ColecoVision** (`COLECO`, folder `ColecoVision`): No-Intro's set (`.col`).
  Exports to Onion's `Roms\COLECO`, the Pocket's `Assets\coleco\common`,
  RetroArch, RetroPie (`coleco`) and Batocera (`colecovision`). Every
  ColecoVision emulator needs the `coleco.bin` BIOS (the Pocket's in
  `Assets\coleco\Spiritualized.Coleco`).
- **Vectrex** (`VECTREX`, folder `Vectrex`): No-Intro's set (`.vec`).
  Exports to Onion's `Roms\VECTREX`, the Pocket's `Assets\vectrex\common` (obsidian's core, which needs
  `vectrex.bin`), RetroArch, RetroPie, Batocera and Knulli (`vectrex`), MustardOS, BananaOS and AmberELEC.
- **3DO** (`3DO`, folder `3DO`): a disc system, built by `clean-discs` against Redump's 3DO database. A game is a `.cue` with
  its track, an `.iso` or a `.chd` (or a zip/7z/rar holding one). A disc Redump doesn't list is told by the 3DO's own mark at its start.
  No set is listed yet: add a line such as `3DO E:\3DO` to `sources.txt`, or use `--source` with `--only 3DO`. Exports
  to Onion's `Roms\PANASONIC` (install **3DO (Opera)** from Onion's Package Manager), the Pocket's `Assets\3do\common`, and `3do` elsewhere. BananaOS has no 3DO.
  The emulator Opera needs a 3DO BIOS, such as `panafz1.bin`. It asks a lot of a small handheld, so try one game before you copy them all.
- **WonderSwan Color** (`WSC`, folder `WonderSwan Color`): reads
  `Bandai - WonderSwan Color [95 ROMs]` in your main folder to build from. Original (black and white)
  WonderSwan games belong in the same folder, as the Color plays them; they
  count in its missing list too. No-Intro's WonderWitch titles (programs made
  with Bandai's own homebrew kit) count as homebrew, so `--drop-homebrew` leaves
  them out. Exports to Onion's `Roms\WS` and the Pocket's
  `Assets\wonderswan\common` (which also needs the `bw.rom` and `color.rom`
  BIOS files).
- **Commodore 64** (`C64`, folder `Commodore 64`): cartridge games (`.crt`),
  identified against No-Intro's Commodore 64 set. Reads
  `commodore-64-romset-us` in your main folder to build from. Programs (utilities, freezer
  and cheat cartridges) and BIOS files are left out. Exports to Onion's
  `Roms\COMMODORE`, RetroArch, RetroPie and Batocera (`c64`), and the
  Pocket's `Assets\c64\common` (the community C64 core loads cartridges).
  Disk and tape images (`.d64`, `.t64`, `.tap`) are not read yet.
- **Famicom Disk System** (part of `NES`, folder `NES`): games on a disk (`.fds`), loose or in a `.zip`, with or without the 16-byte header. They are told by their contents and tagged `(FDS)`. A disk is no
  version of the cartridge with the same name, so you get both; a later revision of a disk does take the place of an earlier one. Emulators need the BIOS file `disksys.rom`.
- **MSX and MSX2** (`MSX`, folder `MSX`): cartridge games (`.rom`), identified against No-Intro's MSX and MSX2 sets. MSX2
  games share the folder and are tagged `(MSX2)`. A dozen games, such as Dragon Quest, came out on both machines in
  different versions: you get both. No set is listed yet: add a line such as `MSX E:\MSX` to `sources.txt`, use `--source`
  with `--only MSX`, or let `sort-sources` find them. Exports to `Roms\MSX` on Onion, `ROMS\MSX` on MustardOS and `msx` on RetroPie.
  RetroArch, AmberELEC, Knulli, Batocera and the Pocket keep the two machines apart, so there MSX2 games get a folder of
  their own. If the Pocket has only the MSX2 core, which plays both, all of them go to its folder. BananaOS has no MSX.
  The Pocket's cores start games without a BIOS. Elsewhere the emulator blueMSX needs its `Machines` and `Databases` folders (Knulli
  brings them), and fMSX needs `MSX.ROM`, `MSX2.ROM` and `MSX2EXT.ROM`. Disk and tape images (`.dsk`, `.cas`) are not read yet.
- **Amiga** (`AMIGA`, folder `Amiga`): games installed with WHDLoad, as `.lha` archives (or zips holding one), which need no disk swapping.
  They are told by checksum, or by WHDLoad's usual file name (`AlienBreed3D_v1.9_AGA_0624.lha`), against the list RetroArch uses. Of
  each game you get one edition: the plain one before AGA, CD32, CDTV and low-memory ones, and the newest installer. Floppy
  images (`.adf`, `.ipf`), hard disk images and CD32 discs are left out. The games stay `.lha`, not zipped. Exports to Onion's `Roms\AMIGA` (install
  **Amiga (PUAE 2021)** from the Package Manager), `amiga` on MustardOS, AmberELEC and RetroPie, and `amiga1200` on Knulli and Batocera. The Pocket's core
  takes no `.lha`, and BananaOS has no Amiga. The emulator needs the Kickstart files `kick40068.A1200` and, for many games, `kick34005.A500` in the device's BIOS folder (Knulli and Batocera: in `amiga` in it).
- **PICO-8** (`PICO8`, folder `PICO-8`) and **TIC-80** (`TIC80`, folder `TIC-80`): small games by their own players, for consoles that never existed. Put your `.p8`, `.p8.png` and `.tic`
  files in a folder called `PICO-8` or `TIC-80` (or loose) with the games you got. They are named by the lists RetroArch uses. A game that is on no list is added all the same, as people
  make new ones every day: it is named after its file, or after the title in it when the file has only a number.
  - **A `.p8.png` is a game hidden in a picture.** Most tools and menus take it for a picture, so your collection keeps the game as a `.p8`, which every emulator and PICO-8 itself read, and
    the picture as its cover art. A picture with the same name beside a `.p8`, or in a folder `Imgs` there, is taken as cover art too. TIC-80 art is downloaded.
  - **Games made of several carts** that start or read each other are kept as one `.zip` with all of them, so each is one game in every list. An export unpacks it into a folder of its own on the device:
    start the cart named in the log, or the game itself where the device shows our list (Onion). When a part is missing, the game is left out and the report says which file it needs. The Analogue Pocket's
    core can't play these. Code a cart includes from other files (`#include`) is put in the cart itself.
  - **No missing list and no top 50**: there is no list of every game, and nobody rates them. "Only the top 50" leaves these two systems whole.
  - **Where they go**: `Roms\PICO` and `Roms\TIC` on OnionOS (with a game list, as Onion can't show the pictures without one), `PICO8` and `TIC80` on MustardOS, `pico-8` and `tic-80` on
    BananaOS and AmberELEC, `pico8` and `tic80` on Knulli, Batocera, RetroPie, Android and a Steam Deck. ES-DE starts Lexaloffle's own PICO-8, a program you buy; without it, choose
    **Retro8** (on Android **Fake-08**) under **Other settings > Alternative emulators**. The Pocket has a first test version of a PICO-8 core, and none for TIC-80.
  - The tools never download PICO-8 games: get them at [lexaloffle.com](https://www.lexaloffle.com/pico-8.php).
- **Neo Geo** (the arcade and home console, MVS and AES): built with the arcade
  games by `clean-arcade` (see [Arcade](#arcade-finalburn-neo-and-mame-2003-plus)).
  Games are rebuilt by checksum, so sets renamed with long names
  (`artoffighting1.zip`) are found too and come out under FinalBurn Neo's
  names (`aof.zip`), with `neogeo.zip` beside them. Add their folder as an
  `ARCADE` line in `sources.txt`.

## Nintendo 64 and TurboGrafx-16

Both systems are ready: databases, genres, cover art, missing lists and export
folders. Their curated folders are `<target>\Nintendo 64` and
`<target>\TurboGrafx-16` (SuperGrafx games go there too, tagged
"(SuperGrafx)").

1. Tell the tools where your games are: add the folder under *Folders to build from* on the **Collection** tab, or a line such as
   `N64 E:\N64 set` in `sources.txt` (in [your own files](getting-started.md#your-own-files)). Loose ROMs, zips, or
   one big zip/7z/rar archive all work. N64 ROMs in any byte order (`.z64`,
   `.v64`, `.n64`) and PC Engine ROMs with copier headers are recognised.
2. Check the preview, then build:
   ```sh
   py romtools.py clean-roms --only N64 --drop-all                # dry run: reports/N64.csv
   py romtools.py clean-roms --only N64 --drop-all --mode copy
   py romtools.py cover-art --only N64
   py romtools.py find-missing --only N64 --drop-all
   ```
   The same with `PCE`.

ROMs are copied as they are (byte order included); every emulator here reads
all three N64 formats.

## Disc systems (PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Sega CD, 3DO, Neo Geo CD, GameCube)

`clean-discs` does for disc games what `clean-roms` does for cartridges,
with the same switches (`--mode plan|copy|add`, `--only PS2,DC`, `--source`,
`--region`, `--region-order`, the `--drop-...` switches, `--keep-title`, the database
options). Systems: `PS1`, `PS2`, `PSP`, `SAT` (Saturn), `DC`, `PCECD` (TurboGrafx-CD), `SCD` (Sega CD), `3DO`, `NGCD` (Neo Geo CD), `GC` (GameCube).

1. Put the games in `Playstation`, `PS2 ROMs` and `Dreamcast ROMs` in your main folder to build from (or `--source`). A game
   can be a zip/7z/rar, a `.cue` or `.gdi` with its track files, an `.iso`, a
   `.chd`, (PSP) a `.cso`, (GameCube) a `.gcm`, `.rvz`, `.gcz`, `.ciso` or `.wia`, (Dreamcast) a `.cdi`, or an older image: `.nrg` (Nero), `.mds` + `.mdf`
   (Alcohol 120%) or `.ccd` + `.img` (CloneCD), or (PlayStation) a `.pbp`; loose or in folders. PSP, Saturn, TurboGrafx-CD, Sega CD, 3DO and GameCube
   have no default folder yet (see [More systems](#cartridge-systems-and-computers)):
   add one with `--source` or `sort-sources`, which (like `import-links`,
   for an `.iso`) tells a Saturn disc by the `SEGA SEGASATURN` mark at its start,
   even when it is not in Redump; a PSP `.iso` by its `PSP GAME` header; a
   TurboGrafx-CD by the `PC Engine CD-ROM SYSTEM` mark on its data track.
2. Check the preview, then build:
   ```sh
   py romtools.py clean-discs --only PS2 --drop-all                # dry run: reports/PS2.csv
   py romtools.py clean-discs --only PS2 --drop-all --mode copy
   py romtools.py cover-art --only PS2
   py romtools.py find-missing --only PS2 --drop-all
   ```

- Games are identified by the checksums of their tracks against the
  [Redump](http://redump.org) databases (downloaded and refreshed like the
  others), `.chd` files and older images by name. Names from older sets are
  matched loosely: "OutRun" finds "Sega Ages - OutRun", "Discworld 2" finds
  "Discworld II - ...", and tags like `(US)`, `(EUR)` and `(JAP)` give the
  region. A game whose region Redump doesn't list is kept under its own name
  (reason `not in Redump`), not filed as another region's release.
- `.nrg`, `.mds` and `.ccd` images are turned into a `.cue` with one `.bin` per
  track when the game is built (emulators and chdman don't read them). Tracks
  are written as stored: data kept as 2048-byte sectors becomes `MODE1/2048`,
  subchannel data is dropped and byte-swapped CD audio is put right. An archive
  holding several discs (`DISK1.nrg`, `DISK2.nrg`...) becomes one game with
  `(Disc 1)`, `(Disc 2)`... and an `.m3u`.
- A PlayStation `.pbp` (a disc packed for the PSP, with PSX2PSP and similar programs) is turned back into a
  `.cue` with its tracks. What the packing added at the end is taken off, so the disc is
  found in Redump by checksum, whatever the file is called. One holding several discs gives them all. A file
  named `EBOOT.PBP` goes by the title in it. Left out, with the reason in the report: games bought from Sony's
  store (encrypted for one console), those whose CD music was stored in Sony's compressed format, and the PSP's
  own programs. In a zip, a `.pbp` is found by the zip's name.
- An image with several sessions keeps them: the `.cue` says where each one starts
  (`REM SESSION 02`), which Flycast and chdman read. That is mostly Dreamcast
  games made for a CD-R, as `.nrg`, `.mds` or `.ccd`.
- A Dreamcast `.cdi` (DiscJuggler) goes in the game's zip as it is: Flycast,
  Redream and the like read it.
  It is checked first (whole, and a Dreamcast disc). Redump lists no `.cdi`, so one is
  never taken for the official release: an official disc of the same game wins,
  and a `.cdi` is kept for homebrew, prototypes, translations and games you have no
  other disc of. Several in one archive (`CD1.cdi`, `CD2.cdi`...) become one game.
- An English fan translation, told by its name (`(T)`, `[T+Eng]`, `(English v1.0)`),
  is kept as `Game (Translated)` when the game has no official English version;
  `--drop-translations` keeps the original instead. `--drop-homebrew` leaves out
  `(Homebrew)`, `(Indie)`, `(Aftermarket)` and `(PD)` discs.
- Not games, so skipped: a folder holding a program (`.exe`/`.dll`), such as
  an emulator shipped with a set along with its BIOS, saves and states;
  `.bin`/`.img`/`.iso` files up to 2 MB (BIOS dumps and saves); archives with
  no disc image inside (a video, a text guide, a tool) or holding an emulator;
  BIOS packs; boot and swap discs for real consoles.
- Every curated game is one `.zip` holding all its files: the `.cue`/`.gdi`
  and tracks (renamed after the game, the `.cue`/`.gdi` rewritten to match) or
  the `.iso` or `.cdi`. A multi-disc game has all its discs in its one zip, with an `.m3u`
  playlist. Zips are tested before they are kept. A game you only have as
  `.chd` stays `.chd`; when you have both, the zip-able copy is used.
- One version per game by region, released over preproduction, latest
  revision. Demos, coverdiscs, applications, videos and add-ons are left out.
  Preproduction discs are kept only when nothing else exists (`--drop-prototypes`
  leaves them out).
- Redump has no genres. They come from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com) (shipped with
  the tools): a game is left out when it is *only* of a kind you leave out. *Resident Evil* has puzzles and *Twisted Metal* has
  cars, but they are more than that, so they stay, and so do kart and combat racers and arcade sports games, as on the other
  systems. For the few games LaunchBox doesn't know, title words decide (plus Redump's Educational category). Check `_missing games (skipped).csv`
  and use `--keep-title` for anything wrongly left out.

## Arcade (FinalBurn Neo and MAME 2003-Plus)

Arcade games only run on the emulator version their files were made for. So
`clean-arcade` rebuilds them by checksum from whatever MAME
sets you have, of any version, for the arcade emulators that handhelds and
RetroArch run well:

| Folder | Emulator |
|---|---|
| `<target>\Arcade\FBNeo` | FinalBurn Neo |
| `<target>\Arcade\MAME 2003-Plus` | MAME 2003-Plus (with its sound samples in `samples`) |
| `<target>\Arcade\Atomiswave` | Flycast, for the games of the [Atomiswave](#atomiswave) |
| `<target>\Arcade\Naomi`, `<target>\Arcade\Naomi 2` | Flycast, for the games of the [Naomi and the Naomi 2](#naomi-and-naomi-2) |

```sh
py romtools.py clean-arcade --drop-all                # preview: reports/ARCADE.csv says what would be built and why
py romtools.py clean-arcade --drop-all --mode copy    # build the Arcade folder
py romtools.py clean-arcade --drop-all --mode add     # add games from sets you added since
```

- **One emulator per game, never two.** FinalBurn Neo when it runs the game
  and every file it needs was found; else MAME 2003-Plus. Vector games, and
  games FinalBurn Neo marks imperfect or without sound, prefer MAME 2003-Plus.
  The two often have other names for the same game (`dynwar` and `dw`: *Dynasty Wars*): it is told by its title and its files, or its
  title, maker and year. The same game on other hardware, such as Sega's Mega-Tech, or with other controls is a game of its own, and stays.
- **One version per game**: the official release in your best region.
  Bootlegs are skipped when the real game is there (`--drop-unlicensed` leaves
  them all out).
- **Short names stay** (`sf2.zip`): the emulators and front ends need them.
  Export shows the full titles in RetroArch playlists and Onion's game list.
- **BIOS sets** (`neogeo.zip`, `pgm.zip`, `awbios.zip`, `naomi.zip`...) are built next to the games that
  need them. When one is in none of your folders, you are told which games can't start without it. Put it with the
  games you got later, and it is added.
- **Left out**: games none of these emulators runs well, games missing files (the
  report says which), games that need a CHD disk image (the Naomi's are fine), non-games (utilities,
  electromechanical machines), and what your rules leave out. Genres come
  from MAME 2003-Plus's `catver.ini`: casino and mahjong count as Board; light
  gun, whac-a-mole, dance and drum cabinets as Hardware.
- **Where it looks**: lines starting `ARCADE` in `sources.txt` (folders of zips, or a
  `.rar`/`.7z`/`.iso` of them, unpacked to the workspace once), for example
  `ARCADE E:\Mame.rar`; `--source` for one run; and the arcade folders in your folders with games you got. There is no default set folder for arcade. The zips already in your collection count too, so a game stays when the
  set it came from is gone.

### Adding arcade sets

Put the sets in your [folder with games you got](building.md#adding-games-you-got) and press **Add these games** (or run
`find-missing --only ARCADE`). Only those sets are read, not your full ones, so it takes seconds to a minute.

- **Folders** called `Arcade`, `CPS1`, `CPS2`, `CPS3`, `NeoGeo`, `FBNeo`, `MAME`, `PGM`, `Atomiswave`, `Naomi` and the like are arcade. Loose `.zip` and `.7z` sets are
  recognised by their files. A Neo Geo folder with disc images in it is Neo Geo CD.
- **Better versions** take the place of what you have, as with other systems; the old zip moves to `<collection> replaced`, for 30 days.
- **What can't be used is named**, with what it lacks. `reports/ARCADE acquired.csv` says what became of each file.
- **CPS-2 games that only lack a `.key` file** come from a set that is too old: the emulators of today need that small file in the zip. A CPS-2
  set made for a current FinalBurn Neo has it.
- **The rest of the tools**: Update builds it (Arcade is in the window's
  Systems list), `cover-art` fetches art (`--only ARCADE`), and the wipe
  removes it. Arcade has no missing-games list, as there is no list of
  "released" arcade games to compare with.
- **On a device**: Export copies FinalBurn Neo games to Onion's `Roms\FBNEO`,
  RetroArch's `FBNeo - Arcade Games`, RetroPie's `fba` and Batocera's
  `fbneo`; MAME 2003-Plus games to `Roms\ARCADE`, `MAME 2003-Plus`,
  `mame-libretro` and `mame`. The samples go to the device's BIOS or system
  folder (`mame2003-plus\samples`). Zips are never unpacked. Batocera's `mame`
  and RetroPie's `mame-libretro` start a different MAME by default: Export
  prints how to switch them to MAME 2003-Plus once.

### Atomiswave

Sammy's arcade system of 2003, close to a Dreamcast inside: *Metal Slug 6*, *The King of Fighters XI*, *Dolphin Blue*, *Guilty Gear Isuka* and some two dozen more. MAME sets hold its
games too, so there is nothing extra to do: they are found in the same folders, and go to `Arcade\Atomiswave`. The list of these games comes with the tools.

- **They need `awbios.zip`**, the system's BIOS. It is in every full MAME set. Without it none of the games starts, and the tools tell you so.
- **They run on Flycast**, the Dreamcast emulator, and ask about as much of a device as Dreamcast games do. So a device has a row of its own for them, **Atomiswave (arcade)**, in
  **Device rules...** and in the window before an export: untick it for a small handheld, and the other arcade games still go. A device you saved earlier with its own choice of systems
  doesn't get them until you tick it.
- **Where they go**: `atomiswave` in the folder with your games on Batocera, Knulli, AmberELEC, Android, EmuDeck and RetroDECK, `ROMS/ATOMISWAVE` on MustardOS, `roms/Atomiswave` with a playlist
  for RetroArch, and `roms/arcade` on RetroPie, where you choose `lr-flycast` for them. OnionOS, BananaOS and the Analogue Pocket can't run them. Flycast finds the BIOS beside the games.
- **On their own**: `--only ATOMISWAVE` works for `export` and `cover-art`.

### Naomi and Naomi 2

Sega's arcade systems of 1998 and 2001, relatives of the Dreamcast: *Marvel vs. Capcom 2*, *Ikaruga*, *Crazy Taxi*, *Guilty Gear XX*, *Virtua Fighter 4*, *Initial D* and about 160 more. They are
found in your MAME sets like the other arcade games, and go to `Arcade\Naomi` and `Arcade\Naomi 2`. The list of these games comes with the tools.

- **They need a BIOS**: `naomi.zip` for the Naomi, `naomi2.zip` for the Naomi 2. A few games have one of their own: `hod2bios.zip` (*The House of the Dead 2*), `f355bios.zip`
  (*Ferrari F355 Challenge*) and `airlbios.zip` (*Airline Pilots*). You are told which one is missing.
- **Some games came on a disc**, a GD-ROM. Such a game is a small zip and a big `.chd` file, for example `ikaruga.zip` and `gdl-0010.chd`. Put both with the games you got, in any folder there, the
  `.chd` with its own name and not inside an archive. In your collection the disc is in a folder with the zip's name (`ikaruga\gdl-0010.chd`), where the emulator looks for it, and it goes along
  wherever the game goes. A game without its disc is left out, and the report says which disc it lacks.
- **A game that exists on a cartridge and on a disc** (*Virtua Tennis*, *Slashout*...) is one game: the cartridge is used when you have it, as it is smaller.
- **They run on Flycast**, and ask about as much of a device as Dreamcast games do; the Naomi 2 asks for more. On a device each has a row of its own, **Naomi (arcade)** and **Naomi 2 (arcade)**,
  which works as the [Atomiswave's](#atomiswave) does.
- **Where they go**: `naomi` and `naomi2` in the folder with your games on Batocera, Knulli, Android, EmuDeck and RetroDECK, `roms/Sega - Naomi` and `roms/Sega - Naomi 2` with playlists for
  RetroArch, `ROMS/NAOMI` for both on MustardOS, and `roms/arcade` on RetroPie, where you choose `lr-flycast` for them. AmberELEC runs the Naomi's only. OnionOS, BananaOS and the Analogue Pocket
  can't run them.
- **On EmuDeck** they start in the Flycast program, which looks for the BIOS in its own folder. Start Flycast once before you export: the BIOS files are then put there too.
- **Left out**: games for two or more machines linked together, such as *Star Horse*.
- **On their own**: `--only NAOMI` and `--only NAOMI2` work for `export` and `cover-art`.

---

← [Servers and hosting](servers.md) · [Guide](../README.md) · [ROM hacks](rom-hacks.md) →
