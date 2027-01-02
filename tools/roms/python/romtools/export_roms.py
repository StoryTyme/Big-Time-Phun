"""export: copies the collection to a handheld's SD card, or a RetroArch / RetroPie / Batocera
folder, in the layout it expects.

  Onion  (OnionOS): zipped ROMs to Roms/<system>, box art to Roms/<system>/Imgs,
         PlayStation as .chd (with chdman) or .cue/.bin folders
  Pocket (Analogue Pocket, openFPGA): unzipped ROMs to Assets/<core>/common, Mega Drive as plain .bin,
         PC Engine without copier headers (SuperGrafx as .sgx). Community cores need BIOS files you supply:
         the WonderSwan core bw.rom and color.rom in Assets/wonderswan/common, the Lynx core lynxboot.img in
         Assets/lynx/common, the Intellivision core exec.bin and grom.bin in Assets/intv/common, the Channel F core
         cfbios.bin in Assets/channel_f/common, the ColecoVision core coleco.bin in Assets/coleco/Spiritualized.Coleco
         (optional ones: 7800 7800bios.bin, NGP boot0.rom/boot1.rom, 32X 32X_G/M/S_BIOS.BIN).
         The Atari 5200 core needs 5200.rom in Assets/5200/common, the Vectrex core vectrex.bin in Assets/vectrex/common.
         The Atari Jaguar core needs jagboot.rom in Assets/jaguar/common, and takes .j64 games only.
         MSX to Assets/msx/common and MSX2 to Assets/msx2/common (all to msx2 when the card has only that core); no BIOS needed.
         Nintendo 64 as .z64 to Assets/n64/common, Nintendo DS to Assets/nds/common (bios9.bin, bios7.bin and firmware.bin there),
         TurboGrafx-CD to Assets/pcecd/common (bios_3_0_usa.pce or bios_3_0_jap.pce there), Sega CD to Assets/megacd/common
         (a Sega CD BIOS there, any name, .bin), 3DO to Assets/3do/common (opera_boot.rom comes with the core) and PlayStation to
         Assets/playstation/common (GuardianSoul's core; a scph5501.bin or other BIOS there), or to Assets/psx/common when the card
         has only akoaysigod's core (scph1001.bin). Discs are .cue/.bin, a folder per disc; a .chd is left out. PlayStation then needs
         its game files, which the core's plugin for Pocket Sync or pupdate makes. The export says which BIOS files are missing.
Nintendo DS goes to Onion's Roms/NDS (DraStic) (Nintendo 3DS games, kept unzipped, only to RetroArch and front ends), Atari Lynx to Roms/LYNX, Atari 2600 to Roms/ATARI, Atari 5200 to Roms/FIFTYTWOHUNDRED, Game Gear to Roms/GG,
Master System to Roms/MS, SG-1000 to Roms/SEGASGONE, Atari 7800 to Roms/SEVENTYEIGHTHUNDRED, ColecoVision to Roms/COLECO,
Intellivision to Roms/INTELLIVISION, Vectrex to Roms/VECTREX, Channel F to Roms/FAIRCHILD, Pokemon Mini to Roms/POKE, Commodore 64 cartridges to Roms/COMMODORE, MSX to Roms/MSX, 3DO to Roms/PANASONIC, Neo Geo CD to Roms/NEOCD, Atari Jaguar to Roms/JAGUAR (its emulator is one of Onion's Expert apps), Amiga to Roms/AMIGA, PICO-8 to Roms/PICO, TIC-80 to Roms/TIC, Virtual Boy to Roms/VB, Neo Geo Pocket to Roms/NGP and TurboGrafx-CD to Roms/PCECD;
the Pocket takes Game Gear, Master System, SG-1000, 32X, Lynx, Atari 2600, 5200 and 7800, ColecoVision, Intellivision, Vectrex, Channel F, Pokemon Mini,
Commodore 64 cartridges, Atari Jaguar, Virtual Boy and Neo Geo Pocket in
Assets/<gg, sms, sg1000, 32x, lynx, 2600, 5200, 7800, coleco, intv, vectrex, channel_f, poke_mini, c64, virtualboy, ngpc>/common; neither device runs PSP, PS2, GameCube, Saturn, Dreamcast or (Onion) N64, and the Pocket no Neo Geo CD or Amiga (its core takes no .lha).
  RetroArch: games to roms/<system> (named as RetroArch names its playlists), a ready playlist per system in
         playlists/ (no scan needed; the core is picked on first launch) and box art in
         thumbnails/<system>/Named_Boxarts. --retroarch-path: where RetroArch sees the destination, if not
         at the same path (e.g. /storage/emulated/0/RetroArch on Android).
  RetroPie, Batocera: games to roms/<system> in their folder names (nes, snes, megadrive, psx...); they
         find the games themselves.
  MustardOS (muOS): zipped ROMs to ROMS/<system>: in a folder already there whose name muOS knows for the system, else a new one it
         knows (NES, SFC, GBA, PS...), so it picks the emulator by itself. Box art to MUOS/info/catalogue/<muOS's system name>/box.
         --destination is the card itself (the drive with ROMS on it). BIOS files go in MUOS/bios on the first card; the export says
         which are missing. It never makes a MUOS/bios folder: on a second card that would hide the first card's BIOS files.
  BananaOS: zipped ROMs to roms/<system> in its own folder names (Famicom Disk System games to fds, apart from nes), box art to
         roms/<system>/media/box. --destination is the card itself (the BANANA drive, with roms on it). BIOS files go in bios.
  AmberELEC: zipped ROMs to <system> in its own folder names, on the games card itself (the STORAGE drive; over Wi-Fi
         /storage/roms). Famicom Disk System, WonderSwan and Neo Geo Pocket games that aren't Color go to fds, wonderswan and ngp.
         Box art to <system>/images, and into <system>/gamelist.xml, where it looks for it. BIOS files go in bios.
  Knulli: zipped ROMs to roms/<system> in its own folder names (Batocera's, with Famicom Disk System, WonderSwan and Neo Geo Pocket
         games that aren't Color in fds, wswan and ngp). --destination is the drive that holds roms and bios (SHARE, or the second
         card; over Wi-Fi /userdata). Box art to roms/<system>/images, and into roms/<system>/gamelist.xml. BIOS files go in bios.
  Android: a handheld with Android (Retroid, Konkr, AYN, Anbernic...), or a phone. Zipped ROMs to ROMs/<system>, in the folder names of the
         front end ES-DE; other launchers can be pointed at the same folders. Nintendo DS games are unzipped, as DraStic wants. --destination
         holds the ROMs folder: the SD card itself, or over Wi-Fi the storage (/storage/emulated/0). Box art to
         ES-DE/downloaded_media/<system>/covers.
  EmuDeck, RetroDECK: a Steam Deck. Zipped ROMs to roms/<system> in ES-DE's folder names, Nintendo DS games unzipped. --destination is
         EmuDeck's Emulation folder or RetroDECK's retrodeck folder, or over Wi-Fi server:NAME: then it is looked up, on the card and
         in the Deck's own storage. Box art to tools/downloaded_media (EmuDeck) or ES-DE/downloaded_media (RetroDECK). BIOS files go in bios.
  Generic: any other front end or card. Looks on the destination for folders named after systems (nes, FC,
         Game Boy, psx, Nintendo - Game Boy...), and copies each system into the folder it found, or a new
         one named the same way; zipped or not, .chd or not, and box art into a picture folder (Imgs,
         boxart...) as the folders it found do. The first time it lists what it will do and asks, then
         saves that as a profile (tools/roms/export-profiles.json) that later runs to the same place use
         without asking. --profile NAME uses a saved profile; --no-prompt goes ahead with the best guess.
  Arcade (built by clean-arcade): FinalBurn Neo games to Onion's Roms/FBNEO, RetroArch's "FBNeo - Arcade Games",
         RetroPie's fba, Batocera's, AmberELEC's and Knulli's fbneo, MustardOS's FBNEO and BananaOS's arcade; MAME 2003-Plus games to Onion's Roms/ARCADE (with a miyoogamelist.xml
         of full names), "MAME 2003-Plus", mame-libretro and mame (not on BananaOS). Its sound samples go to the device's BIOS or
         system folder (mame2003-plus/samples). Zips are copied as they are, with their short names.
  Disc games for RetroArch, RetroPie, Batocera, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK and Generic (and PlayStation and TurboGrafx-CD for Onion) are unpacked: .chd per disc
  when chdman is installed, else a folder per game; PS2/PSP .iso files as they are. Multi-disc games get
  an .m3u.
Files already on the card are skipped, so running it again only copies what is new. --plan shows the counts.
Saved devices: --save-device NAME keeps an export's settings under a name (tools/roms/devices.json); --device-profile
NAME exports to it again, with its own game picks (_export picks (NAME).csv); --list-devices lists them.
What a device gets: --only (its systems), --leave-out (kinds of games: board, puzzle, quiz, racing, educational, sports,
hardware, multipacks, translations, prototypes, unlicensed, homebrew, regions: those you didn't tick) and --top N (the best-rated N of each system; needs
internet), or --top PS1=50,SAT=25 for some systems only (--top discs=50: every disc system). --save-device keeps them with the device. Your collection never changes, and games already on the card stay.
--games-list copies nothing: it lists every game with whether it is on the device, not copied yet or left out, and why, and the games
that are only on the device. In the window (On this device...) you can tick left-out games there: they become exceptions of that
device, kept in '_export always (NAME).csv' in each system folder.
Over Wi-Fi: --destination server:NAME copies to a saved server (remote add; an OnionOS handheld with SSH on, a phone, a PC with
RetroArch) over SFTP, in the same layout; server:NAME/folder, to a folder in it. RetroArch there needs --retroarch-path.
"""

import argparse
import contextlib
import copy
import datetime
import functools
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor

from . import common as C
from . import deck as DK
from . import slow as SL
from . import export_rules as R
from . import export_server as S
from . import picklists as P
from . import remote as RM
from . import together as TG
from .common import say, warn
from .carts import first_of as first_cart
from .hacks import hack_files
from .clean_roms import ext_of, leaf, to_z64

# Playlist: RetroArch's name for the system (its playlists, thumbnails and our roms/<name> folder).
LAYOUT = [
    {'Name': 'NES', 'Source': 'NES', 'Onion': 'Roms/FC', 'Pocket': 'Assets/nes/common',
     'Playlist': 'Nintendo - Nintendo Entertainment System', 'RetroPie': 'nes', 'Batocera': 'nes'},
    {'Name': 'SNES', 'Source': 'SNES', 'Onion': 'Roms/SFC', 'Pocket': 'Assets/snes/common',
     'Playlist': 'Nintendo - Super Nintendo Entertainment System', 'RetroPie': 'snes', 'Batocera': 'snes'},
    {'Name': 'GB', 'Source': 'Game Boy', 'Onion': 'Roms/GB', 'Pocket': 'Assets/gb/common',
     'Playlist': 'Nintendo - Game Boy', 'RetroPie': 'gb', 'Batocera': 'gb'},
    {'Name': 'GBC', 'Source': 'Game Boy Color', 'Onion': 'Roms/GBC', 'Pocket': 'Assets/gbc/common',
     'Playlist': 'Nintendo - Game Boy Color', 'RetroPie': 'gbc', 'Batocera': 'gbc'},
    {'Name': 'GBA', 'Source': 'Game Boy Advance', 'Onion': 'Roms/GBA', 'Pocket': 'Assets/gba/common',
     'Playlist': 'Nintendo - Game Boy Advance', 'RetroPie': 'gba', 'Batocera': 'gba'},
    {'Name': 'MD', 'Source': 'Mega Drive', 'Onion': 'Roms/MD', 'Pocket': 'Assets/genesis/common',
     'Playlist': 'Sega - Mega Drive - Genesis', 'RetroPie': 'megadrive', 'Batocera': 'megadrive',
     'Filter': lambda n: not re.search(r'\(32X\)', n, re.I)},
    {'Name': '32X', 'Source': 'Mega Drive', 'Onion': 'Roms/THIRTYTWOX', 'Pocket': 'Assets/32x/common',
     'Playlist': 'Sega - 32X', 'RetroPie': 'sega32x', 'Batocera': 'sega32x', 'Filter': lambda n: bool(re.search(r'\(32X\)', n, re.I))},
    {'Name': 'N64', 'Source': 'Nintendo 64', 'Onion': None, 'Pocket': 'Assets/n64/common',
     'Playlist': 'Nintendo - Nintendo 64', 'RetroPie': 'n64', 'Batocera': 'n64'},
    {'Name': 'PCE', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/PCE', 'Pocket': 'Assets/pce/common',
     'Playlist': 'NEC - PC Engine - TurboGrafx 16', 'RetroPie': 'pcengine', 'Batocera': 'pcengine',
     'Filter': lambda n: not re.search(r'\(SuperGrafx\)', n, re.I)},
    {'Name': 'SGX', 'Source': 'TurboGrafx-16', 'Onion': 'Roms/SGFX', 'Pocket': 'Assets/pce/common',
     'Playlist': 'NEC - PC Engine SuperGrafx', 'RetroPie': 'pcengine', 'Batocera': 'supergrafx',
     'Filter': lambda n: bool(re.search(r'\(SuperGrafx\)', n, re.I))},
    {'Name': 'WSC', 'Source': 'WonderSwan Color', 'Onion': 'Roms/WS', 'Pocket': 'Assets/wonderswan/common',
     'Playlist': 'Bandai - WonderSwan Color', 'RetroPie': 'wonderswancolor', 'Batocera': 'wswanc'},
    {'Name': 'NDS', 'Source': 'Nintendo DS', 'Onion': 'Roms/NDS', 'Pocket': 'Assets/nds/common',
     'Playlist': 'Nintendo - Nintendo DS', 'RetroPie': 'nds', 'Batocera': 'nds'},
    {'Name': '3DS', 'Source': 'Nintendo 3DS', 'Onion': None, 'Pocket': None,
     'Playlist': 'Nintendo - Nintendo 3DS', 'RetroPie': '3ds', 'Batocera': '3ds'},
    {'Name': 'LYNX', 'Source': 'Atari Lynx', 'Onion': 'Roms/LYNX', 'Pocket': 'Assets/lynx/common',
     'Playlist': 'Atari - Lynx', 'RetroPie': 'atarilynx', 'Batocera': 'lynx'},
    {'Name': 'A2600', 'Source': 'Atari 2600', 'Onion': 'Roms/ATARI', 'Pocket': 'Assets/2600/common',
     'Playlist': 'Atari - 2600', 'RetroPie': 'atari2600', 'Batocera': 'atari2600'},
    {'Name': 'A5200', 'Source': 'Atari 5200', 'Onion': 'Roms/FIFTYTWOHUNDRED', 'Pocket': 'Assets/5200/common',
     'Playlist': 'Atari - 5200', 'RetroPie': 'atari5200', 'Batocera': 'atari5200'},
    {'Name': 'GG', 'Source': 'Game Gear', 'Onion': 'Roms/GG', 'Pocket': 'Assets/gg/common',
     'Playlist': 'Sega - Game Gear', 'RetroPie': 'gamegear', 'Batocera': 'gamegear'},
    {'Name': 'SMS', 'Source': 'Master System', 'Onion': 'Roms/MS', 'Pocket': 'Assets/sms/common',
     'Playlist': 'Sega - Master System - Mark III', 'RetroPie': 'mastersystem', 'Batocera': 'mastersystem'},
    # Takes: the ROM types a device's emulator for the system loads, where some of ours aren't among them (from the
    # emulators' own lists: Onion's Gearsystem core, the Pocket's SG-1000 cores). Others are left out there, and listed.
    {'Name': 'SG1000', 'Source': 'SG-1000', 'Onion': 'Roms/SEGASGONE', 'Pocket': 'Assets/sg1000/common',
     'Takes': {'Onion': {'.sms', '.gg', '.sg', '.mv', '.bin', '.rom'}, 'Pocket': {'.sg'}, 'MustardOS': {'.sg', '.sms', '.gg', '.bin'},
               'BananaOS': {'.sg', '.sms', '.gg', '.bin'}, 'AmberELEC': {'.sms', '.gg', '.sg', '.mv', '.bin', '.rom'}, 'Knulli': {'.sg', '.sms', '.gg', '.bin'},
               **{d: {'.sg', '.sms', '.gg', '.bin', '.rom'} for d in ('Android', 'EmuDeck', 'RetroDECK')}},
     'Playlist': 'Sega - SG-1000', 'RetroPie': 'sg-1000', 'Batocera': 'sg1000'},
    {'Name': 'A7800', 'Source': 'Atari 7800', 'Onion': 'Roms/SEVENTYEIGHTHUNDRED', 'Pocket': 'Assets/7800/common',
     'Playlist': 'Atari - 7800', 'RetroPie': 'atari7800', 'Batocera': 'atari7800'},
    {'Name': 'COLECO', 'Source': 'ColecoVision', 'Onion': 'Roms/COLECO', 'Pocket': 'Assets/coleco/common',
     'Playlist': 'Coleco - ColecoVision', 'RetroPie': 'coleco', 'Batocera': 'colecovision'},
    {'Name': 'INTV', 'Source': 'Intellivision', 'Onion': 'Roms/INTELLIVISION', 'Pocket': 'Assets/intv/common',
     'Playlist': 'Mattel - Intellivision', 'RetroPie': 'intellivision', 'Batocera': 'intellivision'},
    {'Name': 'VECTREX', 'Source': 'Vectrex', 'Onion': 'Roms/VECTREX', 'Pocket': 'Assets/vectrex/common',
     'Playlist': 'GCE - Vectrex', 'RetroPie': 'vectrex', 'Batocera': 'vectrex'},
    {'Name': 'CHANF', 'Source': 'Channel F', 'Onion': 'Roms/FAIRCHILD', 'Pocket': 'Assets/channel_f/common',
     'Playlist': 'Fairchild - Channel F', 'RetroPie': 'channelf', 'Batocera': 'channelf'},
    {'Name': 'POKEMINI', 'Source': 'Pokemon Mini', 'Onion': 'Roms/POKE', 'Pocket': 'Assets/poke_mini/common',
     'Playlist': 'Nintendo - Pokemon Mini', 'RetroPie': 'pokemini', 'Batocera': 'pokemini'},
    {'Name': 'C64', 'Source': 'Commodore 64', 'Onion': 'Roms/COMMODORE', 'Pocket': 'Assets/c64/common',
     'Playlist': 'Commodore - 64', 'RetroPie': 'c64', 'Batocera': 'c64'},
    {'Name': 'MSX', 'Source': 'MSX', 'Onion': 'Roms/MSX', 'Pocket': 'Assets/msx/common',
     'Playlist': 'Microsoft - MSX', 'RetroPie': 'msx', 'Batocera': 'msx1',
     'Filter': lambda n: not re.search(r'\(MSX2\)', n, re.I)},
    {'Name': 'MSX2', 'Source': 'MSX', 'Onion': 'Roms/MSX', 'Pocket': 'Assets/msx2/common',
     'Playlist': 'Microsoft - MSX2', 'RetroPie': 'msx', 'Batocera': 'msx2',
     'Filter': lambda n: bool(re.search(r'\(MSX2\)', n, re.I))},
    # (the Pocket's core takes only images with their header, .j64)
    {'Name': 'JAGUAR', 'Source': 'Atari Jaguar', 'Onion': 'Roms/JAGUAR', 'Pocket': 'Assets/jaguar/common',
     'Takes': {'Pocket': {'.j64'}}, 'Playlist': 'Atari - Jaguar', 'RetroPie': 'atarijaguar', 'Batocera': 'jaguar'},
    # (WHDLoad's .lha archives, always as they are; amiga1200, as it runs the AGA games too)
    {'Name': 'AMIGA', 'Source': 'Amiga', 'Onion': 'Roms/AMIGA', 'Pocket': None,
     'Playlist': 'Commodore - Amiga', 'RetroPie': 'amiga', 'Batocera': 'amiga1200'},
    {'Name': 'PICO8', 'Source': 'PICO-8', 'Onion': 'Roms/PICO', 'Pocket': 'Assets/pico8/common/cards',
     'Playlist': 'PICO-8', 'RetroPie': 'pico8', 'Batocera': 'pico8'},
    {'Name': 'TIC80', 'Source': 'TIC-80', 'Onion': 'Roms/TIC', 'Pocket': None,
     'Playlist': 'TIC-80', 'RetroPie': 'tic80', 'Batocera': 'tic80'},
    {'Name': 'VB', 'Source': 'Virtual Boy', 'Onion': 'Roms/VB', 'Pocket': 'Assets/virtualboy/common',
     'Playlist': 'Nintendo - Virtual Boy', 'RetroPie': 'virtualboy', 'Batocera': 'virtualboy'},
    {'Name': 'NGP', 'Source': 'Neo Geo Pocket', 'Onion': 'Roms/NGP', 'Pocket': 'Assets/ngpc/common',
     'Playlist': 'SNK - Neo Geo Pocket Color', 'RetroPie': 'ngpc', 'Batocera': 'ngpc'},
    {'Name': 'PS1', 'Source': 'PlayStation', 'Onion': 'Roms/PS', 'Pocket': 'Assets/playstation/common', 'Disc': True,
     'Playlist': 'Sony - PlayStation', 'RetroPie': 'psx', 'Batocera': 'psx'},
    {'Name': 'PS2', 'Source': 'PlayStation 2', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sony - PlayStation 2', 'RetroPie': 'ps2', 'Batocera': 'ps2'},
    {'Name': 'PSP', 'Source': 'PlayStation Portable', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sony - PlayStation Portable', 'RetroPie': 'psp', 'Batocera': 'psp'},
    {'Name': 'SAT', 'Source': 'Saturn', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sega - Saturn', 'RetroPie': 'saturn', 'Batocera': 'saturn'},
    {'Name': 'DC', 'Source': 'Dreamcast', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Sega - Dreamcast', 'RetroPie': 'dreamcast', 'Batocera': 'dreamcast'},
    {'Name': 'PCECD', 'Source': 'TurboGrafx-CD', 'Onion': 'Roms/PCECD', 'Pocket': 'Assets/pcecd/common', 'Disc': True,
     'Playlist': 'NEC - PC Engine CD - TurboGrafx-CD', 'RetroPie': 'pcengine', 'Batocera': 'pcenginecd'},
    {'Name': 'SCD', 'Source': 'Sega CD', 'Onion': 'Roms/SEGACD', 'Pocket': 'Assets/megacd/common', 'Disc': True,
     'Playlist': 'Sega - Mega-CD - Sega CD', 'RetroPie': 'segacd', 'Batocera': 'segacd'},
    {'Name': '3DO', 'Source': '3DO', 'Onion': 'Roms/PANASONIC', 'Pocket': 'Assets/3do/common', 'Disc': True,
     'Playlist': 'The 3DO Company - 3DO', 'RetroPie': '3do', 'Batocera': '3do'},
    {'Name': 'NGCD', 'Source': 'Neo Geo CD', 'Onion': 'Roms/NEOCD', 'Pocket': None, 'Disc': True,
     'Playlist': 'SNK - Neo Geo CD', 'RetroPie': 'neogeo', 'Batocera': 'neogeocd'},
    {'Name': 'GC', 'Source': 'GameCube', 'Onion': None, 'Pocket': None, 'Disc': True,
     'Playlist': 'Nintendo - GameCube', 'RetroPie': 'gc', 'Batocera': 'gamecube'},
    # arcade (built by clean-arcade): one folder per emulator. Zips keep MAME's short names; never unzipped.
    {'Name': 'FBNEO', 'Source': 'Arcade/FBNeo', 'Onion': 'Roms/FBNEO', 'Pocket': None, 'Arcade': True,
     'Playlist': 'FBNeo - Arcade Games', 'RetroPie': 'fba', 'Batocera': 'fbneo'},
    {'Name': 'MAME', 'Source': 'Arcade/MAME 2003-Plus', 'Onion': 'Roms/ARCADE', 'Pocket': None, 'Arcade': True,
     'Samples': 'mame2003-plus', 'Playlist': 'MAME 2003-Plus', 'RetroPie': 'mame-libretro', 'Batocera': 'mame'},
    # (on Flycast, which also finds its BIOS, awbios.zip, beside the games)
    {'Name': 'ATOMISWAVE', 'Source': 'Arcade/Atomiswave', 'Onion': None, 'Pocket': None, 'Arcade': True,
     'Playlist': 'Atomiswave', 'RetroPie': 'arcade', 'Batocera': 'atomiswave'},
    {'Name': 'NAOMI', 'Source': 'Arcade/Naomi', 'Onion': None, 'Pocket': None, 'Arcade': True,
     'Playlist': 'Sega - Naomi', 'RetroPie': 'arcade', 'Batocera': 'naomi'},
    {'Name': 'NAOMI2', 'Source': 'Arcade/Naomi 2', 'Onion': None, 'Pocket': None, 'Arcade': True,
     'Playlist': 'Sega - Naomi 2', 'RetroPie': 'arcade', 'Batocera': 'naomi2'},

]
LAYOUT.sort(key=lambda s: C.system_rank(s['Name']))
DEVICES = ['Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'Android', 'EmuDeck', 'RetroDECK', 'RetroArch', 'RetroPie', 'Batocera', 'Generic']
# MustardOS (muOS), from its own system list (share/info/manifest/core.json): its folder in ROMS, muOS's name for the system (its folder
# in MUOS/info/catalogue, for box art), and other folder names muOS knows it by, used when the card has one. PS2: no emulator there.
MUOS = {
    'NES': ('NES', 'Nintendo NES - Famicom', 'fc famicom nintendones nintendoentertainmentsystem nintendonintendoentertainmentsystem'),
    'SNES': ('SFC', 'Nintendo SNES - SFC', 'snes supernintendo superfamicom supernintendoentertainmentsystem nintendosnes nintendosupernintendoentertainmentsystem'),
    'GB': ('GB', 'Nintendo Game Boy', 'gameboy nintendogameboy nintendogb'),
    'GBC': ('GBC', 'Nintendo Game Boy Color', 'gameboycolor nintendogameboycolor nintendogbc'),
    'GBA': ('GBA', 'Nintendo Game Boy Advance', 'gameboyadvance nintendogameboyadvance nintendogba'),
    'MD': ('MD', 'Sega Mega Drive - Genesis', 'megadrive genesis gen segamegadrive segagenesis'),
    '32X': ('32X', 'Sega 32X', 'sega32x thirtytwox s32x'),
    'N64': ('N64', 'Nintendo N64', 'nintendo64 nintendon64 nintendonintendo64'),
    'PCE': ('PCE', 'NEC PC Engine', 'pcengine tg16 turbografx16 turbografx necpcengine necturbografx16'),
    'SGX': ('SGFX', 'NEC PC Engine SuperGrafx', 'supergrafx necsupergrafx necsgfx'),
    'WSC': ('WSC', 'Bandai WonderSwan Color', 'ws wonderswancolor wonderswan bandaiwonderswancolor bandaiwonderswan'),
    'NDS': ('NDS', 'Nintendo DS', 'ds nintendods'),
    '3DS': ('3DS', 'Nintendo 3DS', 'n3ds nintendo3ds'),
    'LYNX': ('LYNX', 'Atari Lynx', 'atarilynx'),
    'A2600': ('ATARI2600', 'Atari 2600', 'a2600 2600 atari twentysixhundred'),
    'A5200': ('ATARI5200', 'Atari 5200', 'a5200 5200 fiftytwohundred'),
    'GG': ('GG', 'Sega Game Gear', 'gamegear segagamegear segagg'),
    'SMS': ('MS', 'Sega Master System', 'sms mastersystem segamastersystem segasms segams'),
    'SG1000': ('SG1000', 'Sega SG-1000', 'segasg1000 segasgone'),
    'A7800': ('ATARI7800', 'Atari 7800', 'a7800 7800 seventyeighthundred'),
    'COLECO': ('COLECO', 'ColecoVision', 'colecovision'),
    'INTV': ('INTELLIVISION', 'Mattel Intellivision', 'intv mattelintellivision'),
    'VECTREX': ('VECTREX', 'GCE Vectrex', 'gcevectrex gce'),
    'CHANF': ('CHANNELF', 'Fairchild Channel F', 'fairchild fairchildchannelf'),
    'POKEMINI': ('POKEMINI', 'Nintendo Pokemon Mini', 'pokemonmini poke nintendopokemonmini nintendopokemini'),
    'C64': ('C64', 'Commodore C64', 'commodore64 commodore commodorec64'),
    'MSX': ('MSX', 'Microsoft MSX', 'msx1 microsoftmsx msx2'),
    'MSX2': ('MSX', 'Microsoft MSX', 'msx1 microsoftmsx msx2'),
    'VB': ('VB', 'Nintendo Virtual Boy', 'virtualboy nintendovb'),
    'NGP': ('NGPC', 'SNK Neo Geo Pocket - Color', 'ngp neogeopocketcolor neogeopocket snkneogeopocketcolor snkneogeopocket'),
    'PS1': ('PS', 'Sony PlayStation', 'psx ps1 playstation sonyplaystation sonypsx sonyps1'),
    'PSP': ('PSP', 'Sony PlayStation Portable', 'playstationportable sonypsp sonyplaystationportable'),
    'SAT': ('SATURN', 'Sega Saturn', 'segasaturn sat ss'),
    'DC': ('DC', 'Sega Dreamcast', 'dreamcast segadreamcast segadc'),
    'PCECD': ('PCECD', 'NEC PC Engine CD', 'pcenginecd turbografxcd tgcd necpcenginecd necturbografxcd'),
    'SCD': ('SEGACD', 'Sega Mega CD - Sega CD', 'megacd segamegacd segasegacd segamcd segascd scd megadrivecd mdsegacd mdcd genesiscd gencd'),
    '3DO': ('3DO', 'The 3DO Company - 3DO', '3d0'),
    'NGCD': ('NEOCD', 'SNK Neo Geo CD', 'snkngcd snkneogeocd ngcd neogeocd neocdz arcneogeocd arcadeneogeocd'),
    'JAGUAR': ('JAGUAR', 'Atari Jaguar', 'atarijaguar'),
    'AMIGA': ('AMIGA', 'Commodore Amiga', 'commodoreamiga amiga500'),
    'PICO8': ('PICO8', 'PICO-8', 'pico'),
    'TIC80': ('TIC80', 'TIC-80', 't80'),
    'FBNEO': ('FBNEO', 'Arcade', 'fba'),
    'MAME': ('MAME', 'Arcade', ''),
    'ATOMISWAVE': ('ATOMISWAVE', 'Sega Atomiswave Naomi', 'aw segaatomiswave arcatomiswave arcsegaatomiswave arcadeatomiswave arcadesegaatomiswave'),
    'NAOMI': ('NAOMI', 'Sega Atomiswave Naomi', 'seganaomi arcnaomi arcseganaomi arcadenaomi arcadeseganaomi'),
    'NAOMI2': ('NAOMI', 'Sega Atomiswave Naomi', 'seganaomi arcnaomi arcseganaomi arcadenaomi arcadeseganaomi'),   # (muOS knows no folder named Naomi 2)
}
for _s in LAYOUT:
    _s['MustardOS'] = 'ROMS/' + MUOS[_s['Name']][0] if _s['Name'] in MUOS else None
# BIOS files its default emulators can't do without (in MUOS/bios): (name to show, pattern)
SCD_BIOS = [('bios_CD_U.bin (for European and Japanese games bios_CD_E.bin and bios_CD_J.bin)', r'bios_CD_[UEJ]\.bin')]
OPERA_BIOS = [('panafz1.bin (or another 3DO BIOS, such as panafz10.bin or goldstar.bin)', r'(panafz1.*|goldstar|sanyotry)\.bin')]
# (in a folder of its own; any one of the console's, and any one with the zoom table)
NEOCD_BIOS = [("neocd/neocd_z.rom (or another Neo Geo CD BIOS, such as neocd/neocd_f.rom or neocd/uni-bioscd.rom)", r'neocd/(neocd_s?[ftz]\.rom|(front|top)-sp1\.bin|neocd\.bin|uni-bioscd\.rom)'),
              ('neocd/ng-lo.rom (or neocd/000-lo.lo)', r'neocd/(ng-lo\.rom|000-lo\.lo)')]


def kickstarts(folder=''):
    """The Kickstart files WHDLoad games need: the Amiga 1200's to start, and the Amiga 500's, which many games ask for."""
    return [(folder + 'kick40068.A1200', folder + r'(kick40068\.A1200|amiga-os-310-a1200\.rom)'), (folder + 'kick34005.A500 (for many games)', folder + r'(kick34005\.A500|amiga-os-130\.rom)')]


MUOS_BIOS = {'SCD': SCD_BIOS, '3DO': OPERA_BIOS, 'NGCD': NEOCD_BIOS, 'AMIGA': kickstarts(), 'COLECO': [('colecovision.rom', r'colecovision\.rom')], 'INTV': [('exec.bin', r'exec\.bin'), ('grom.bin', r'grom\.bin')],
             'PCECD': [('syscard3.pce', r'syscard3\.pce')], 'CHANF': [('sl31253.bin (or sl90025.bin)', r'sl(31253|90025)\.bin'), ('sl31254.bin', r'sl31254\.bin')]}
# BananaOS and AmberELEC, from their own system lists (systems.conf, es_systems.cfg): the folder of each system they run
BANANA = {
    'NES': 'nes', 'SNES': 'snes', 'GB': 'gb', 'GBC': 'gbc', 'GBA': 'gba', 'MD': 'megadrive', '32X': 'sega32x', 'N64': 'n64', 'PCE': 'pcengine',
    'WSC': 'wonderswancolor', 'NDS': 'nds', 'LYNX': 'atarilynx', 'A2600': 'atari2600', 'A5200': 'atari5200', 'GG': 'gamegear', 'SMS': 'mastersystem', 'SG1000': 'sg-1000',
    'A7800': 'atari7800', 'COLECO': 'coleco', 'INTV': 'intellivision', 'VECTREX': 'vectrex', 'POKEMINI': 'pokemini', 'C64': 'c64', 'VB': 'virtualboy', 'NGP': 'ngpc',
    'PS1': 'psx', 'PSP': 'psp', 'DC': 'dreamcast', 'PCECD': 'pcenginecd', 'SCD': 'megacd', 'FBNEO': 'arcade', 'PICO8': 'pico-8', 'TIC80': 'tic-80',
}
AMBER = dict(BANANA, SCD='segacd', SGX='sgfx', CHANF='channelf', MSX='msx', MSX2='msx2', SAT='saturn', FBNEO='fbneo', MAME='mame', ATOMISWAVE='atomiswave', NAOMI='naomi', NGCD='neocd', JAGUAR='atarijaguar', AMIGA='amiga', **{'3DO': '3do'})
# ES-DE (its es_systems.xml, the same names for Android and the Steam Deck), where its names are not Batocera's
ESDE = {'SGX': 'supergrafx', 'WSC': 'wonderswancolor', '3DS': 'n3ds', 'LYNX': 'atarilynx', 'SG1000': 'sg-1000', 'MSX': 'msx', 'JAGUAR': 'atarijaguar', 'AMIGA': 'amiga', 'GC': 'gc'}
for _s in LAYOUT:
    _s['Android'] = 'ROMs/' + ESDE.get(_s['Name'], _s['Batocera'])
    _s['EmuDeck'] = _s['RetroDECK'] = 'roms/' + ESDE.get(_s['Name'], _s['Batocera'])
    _s['BananaOS'] = 'roms/' + BANANA[_s['Name']] if _s['Name'] in BANANA else None
    _s['AmberELEC'] = AMBER.get(_s['Name'])
    _s['Knulli'] = 'roms/' + _s['Batocera']   # (its own system list, es_systems.yml, has Batocera's names)
# Systems these split in two where the collection has one folder: ROM type -> the folder it goes to
BY_TYPE = {
    'BananaOS': {'NES': {'.fds': 'roms/fds'}},
    'AmberELEC': {'NES': {'.fds': 'fds'}, 'WSC': {'.ws': 'wonderswan'}, 'NGP': {'.ngp': 'ngp'}},
    'Knulli': {'NES': {'.fds': 'roms/fds'}, 'WSC': {'.ws': 'roms/wswan'}, 'NGP': {'.ngp': 'roms/ngp'}},
    'Android': {'NES': {'.fds': 'ROMs/fds'}, 'WSC': {'.ws': 'ROMs/wonderswan'}, 'NGP': {'.ngp': 'ROMs/ngp'}},
    **{d: {'NES': {'.fds': 'roms/fds'}, 'WSC': {'.ws': 'roms/wonderswan'}, 'NGP': {'.ngp': 'roms/ngp'}} for d in DK.KINDS},
}
UNZIPS = {'Android': ('NDS',), **{d: ('NDS',) for d in DK.KINDS}}   # systems with an emulator much used there that opens no zips
SPLIT_NAMES = {'.fds': 'Famicom Disk System', '.ws': 'WonderSwan', '.ngp': 'Neo Geo Pocket'}
# BIOS files their default emulators can't do without (in bios); FDS: when such games go along
LYNX_BIOS = [('lynxboot.img', r'lynxboot\.img')]
CARD_BIOS = {
    'BananaOS': {'FDS': [('disksys.rom', r'disksys\.rom')], **{k: MUOS_BIOS[k] for k in ('COLECO', 'INTV', 'PCECD', 'SCD')}, 'LYNX': LYNX_BIOS},
    'AmberELEC': {'FDS': [('disksys.rom', r'disksys\.rom')], **{k: MUOS_BIOS[k] for k in ('INTV', 'PCECD', 'CHANF', 'SCD', '3DO', 'NGCD', 'AMIGA')}, 'LYNX': LYNX_BIOS,
                  **{k: [('Machines and Databases (the folders of blueMSX)', 'machines')] for k in ('COLECO', 'MSX', 'MSX2')}},
    # (Knulli brings blueMSX's folders itself)
    'Knulli': {'FDS': [('disksys.rom', r'disksys\.rom')], **{k: MUOS_BIOS[k] for k in ('INTV', 'PCECD', 'CHANF', 'SCD', '3DO', 'NGCD')}, 'LYNX': LYNX_BIOS, 'AMIGA': kickstarts('amiga/')},
}
# The Steam Deck's: EmuDeck's and RetroDECK's own lists. The emulators for PlayStation and PlayStation 2 take a BIOS under any name; these are the usual ones
DECK_BIOS = {'FDS': [('disksys.rom', r'disksys\.rom')], **{k: MUOS_BIOS[k] for k in ('INTV', 'PCECD', 'CHANF', 'SCD', '3DO', 'NGCD', 'AMIGA')}, 'LYNX': LYNX_BIOS,
             'PS1': [('a PlayStation BIOS (such as scph5501.bin)', r'(scph-?\d{3,4}[a-z]?|ps-\d\d[a-z]|psxonpsp\d+|ps1_rom)\b.*\.(bin|rom)')],
             'PS2': [('a PlayStation 2 BIOS (such as SCPH-70012.bin)', r'(ps2.*|scph-?\d{5}.*)\.(bin|rom0)')],
             'SAT': [('mpr-17933.bin (for Japanese games sega_101.bin)', r'(mpr-17933|sega_101|sega1003|saturn_bios.*)\.bin')]}
# The Pocket has two PlayStation cores, each with a folder of its own: psx is used when the card has only that one
MSX_CORE, MSX2_CORE = 'Cores/boogermann.msx/core.json', 'Cores/plasticbugs.msx2/core.json'
PSX_CORE, PLAYSTATION_CORE = 'Cores/akoaysigod.PSX/core.json', 'Cores/GuardianSoul.PlayStation/core.json'
# Pocket systems whose ROMs may need converting for the core
POCKET_CONVERTS = ('MD', 'N64', 'PCE', 'SGX', 'MSX', 'MSX2')
# BIOS files the Pocket's cores need, by the system's folder: (the folders they may be in, [(name to show, pattern)...], all needed)
POCKET_BIOS = {
    'Assets/nds/common': (['Assets/nds/common'], [(n, re.escape(n)) for n in ('bios9.bin', 'bios7.bin', 'firmware.bin')]),
    'Assets/jaguar/common': (['Assets/jaguar/common'], [('jagboot.rom', r'jagboot\.rom')]),
    'Assets/5200/common': (['Assets/5200/common'], [('5200.rom', r'5200\.rom')]),
    'Assets/vectrex/common': (['Assets/vectrex/common'], [('vectrex.bin', r'vectrex\.bin')]),
    'Assets/pcecd/common': (['Assets/pcecd/common', 'Assets/pcecd/frazilpop.PCEngineCD'],
                            [("bios_3_0_usa.pce (Mazamars312's core) or bios_3_0_jap.pce (Frazilpop's)", r'bios_\d_\d_(usa|jap)\.pce')]),
    'Assets/megacd/common': (['Assets/megacd/common'], [('a Sega CD BIOS (any name, .bin)', r'.+\.bin')]),
    'Assets/3do/common': (['Assets/3do/common'], [("opera_boot.rom (it comes with the core) or cd_bios.rom", r'(opera_boot|cd_bios)\.rom')]),
    'Assets/playstation/common': (['Assets/playstation/common'], [('scph5501.bin (or another PlayStation BIOS, named like that)', r'scph\d+\.bin')]),
    'Assets/psx/common': (['Assets/psx/common'], [('scph1001.bin', r'scph1001\.bin')]),
}


# What each zip holds, so it is opened only once (RomTypes)
TYPES_FILE = C.user_file('rom types.json')


def zip_type(f):
    """The extension of the ROM in a zip: '.zip' when it holds none, None when it can't be read."""
    try:
        with zipfile.ZipFile(f) as z:
            roms = sorted([e for e in z.infolist() if ROM_EXT.search(leaf(e.filename))], key=lambda e: -e.file_size)
        return ext_of(roms[0].filename).lower() if roms else '.zip'
    except (OSError, zipfile.BadZipFile):
        return None


class RomTypes:
    """The type of each ROM: a file's extension; for a zip, that of the ROM inside. What was found in a zip is remembered with its size and
    date (TYPES_FILE), so a later export opens only new and changed ones."""

    def __init__(self, sizes):
        self.sizes, self.known, self.new = sizes, None, False

    def _load(self):
        try:
            with open(TYPES_FILE, encoding='utf-8') as f:
                d = json.load(f)
            self.known = {k: v for k, v in d['Folders'].items() if isinstance(v, dict)} if d.get('Version') == 1 else {}
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            self.known = {}

    def of(self, files, system=''):
        """{file: type} for these files ('.zip' when a zip holds no ROM or can't be read)."""
        if self.known is None:
            self._load()
        out, ask = {}, []
        for f in files:
            ext = ext_of(f).lower()
            if ext != '.zip':
                out[f] = ext
                continue
            d, n = os.path.split(f)
            was = self.known.get(os.path.normcase(os.path.abspath(d)), {}).get(n)
            if isinstance(was, list) and len(was) == 3 and was[:2] == self.sizes.stamp(f):
                out[f] = was[2]
            else:
                ask.append(f)
        if len(ask) > 200:
            say(f"  {system + ': ' if system else ''}looking inside {len(ask)} files (once: what is in them is remembered)...")
        with ThreadPoolExecutor(8) as pool:   # (most of it is waiting for the disk)
            for f, kind in SL.each(zip(ask, pool.map(zip_type, ask)), len(ask), 'Reading', 'files'):
                out[f] = kind or '.zip'
                stamp = self.sizes.stamp(f)
                if kind and stamp:
                    d, n = os.path.split(f)
                    self.known.setdefault(os.path.normcase(os.path.abspath(d)), {})[n] = stamp + [kind]
                    self.new = True
        return out

    def save(self):
        """Keeps what was found; files that are gone from the folders looked at are forgotten."""
        if not self.new:
            return
        for d, got in self.sizes.dirs.items():
            k = os.path.normcase(os.path.abspath(d))
            if got and k in self.known:
                self.known[k] = {n: v for n, v in self.known[k].items() if os.path.normcase(n) in got}
        part = f'{TYPES_FILE}.{os.getpid()}.part'
        try:
            C.mkdir(os.path.dirname(TYPES_FILE))
            with open(part, 'w', encoding='utf-8') as f:
                json.dump({'Version': 1, 'Folders': self.known}, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(part, TYPES_FILE)
            self.new = False
        except OSError as e:   # (only slower next time)
            warn(f'What is in the zips could not be remembered: {e}')


class Sizes:
    """The files of folders with their sizes, a whole folder at a time: a list of many thousands of games on a slow disk takes seconds
    that way, and many minutes when every file is asked about by itself."""

    def __init__(self):
        self.dirs, self.dates = {}, {}

    def stamp(self, path):
        """[size, date] of a file, to tell whether it changed; None when it is not there."""
        size = self.of(path)
        d, n = os.path.split(path)
        when = self.dates.get(d, {}).get(os.path.normcase(n))
        return None if size is None or when is None else [size, when]

    def of(self, path):
        """A file's size (a folder's: 0), or None when it is not there."""
        d, n = os.path.split(path)
        if d not in self.dirs:
            got, dates = {}, {}
            try:
                with os.scandir(d) as es:
                    for e in es:
                        try:
                            st = e.stat()
                            got[os.path.normcase(e.name)] = 0 if e.is_dir() else st.st_size
                            dates[os.path.normcase(e.name)] = int(st.st_mtime * 1000)
                        except OSError:
                            pass
            except OSError:
                pass
            self.dirs[d], self.dates[d] = got, dates
        size = self.dirs[d].get(os.path.normcase(n))
        if size is None and self.dirs[d] and not C.IS_WINDOWS and os.path.exists(path):   # (a card that doesn't mind capitals)
            size = os.path.getsize(path)
        return size


def split_takes(files, takes, types):
    """(files whose ROM is a type in takes, the others). A zip is judged by the ROM inside it. types: {file: ROM type}."""
    ok, cant = [], []
    for f in files:
        ext = types[f]
        (ok if ext in takes or ext == '.zip' else cant).append(f)
    return ok, cant

def device_folders(card, device):
    """Where a card has the games of each system: {the collection's folder: [folders on the card]}. Looks like the device that was
    chosen first, then like any other, so that a wrong choice still finds them."""
    out = {}
    folder_of = {n: f for n, f, _ in C.ACQUIRED_NAMES}
    prof = profile_for(None, card) if device == 'Generic' else None
    kinds = [device] if device != 'Generic' or prof else [d for d in DEVICES if d != 'Generic']
    for s in LAYOUT:
        name = {'32X': 'MD', 'SGX': 'PCE', 'MSX2': 'MSX', **dict.fromkeys(C.ARCADE_PARTS, 'ARCADE')}.get(s['Name'], s['Name'])
        for d in kinds:
            t = target_of(s, d, prof)
            p = os.path.join(card, *t.split('/')) if t else ''
            if p and os.path.isdir(p):
                have = out.setdefault(folder_of[name], [])
                if not any(C.same_path(p, x) for x in have):
                    have.append(p)
            # (the other folders of a system that is split there: Famicom Disk System beside NES; the Steam Deck's second names)
            for t in [*BY_TYPE.get(d, {}).get(s['Name'], {}).values(), *('roms/' + n for n in (DK.ALSO.get(s['Name'], ()) if d in DK.KINDS else ()))]:
                p = os.path.join(card, *t.split('/'))
                if os.path.isdir(p) and not any(C.same_path(p, x) for x in out.get(folder_of[name], [])):
                    out.setdefault(folder_of[name], []).append(p)
    return out


def read_from(card, device, only=None, plan=False):
    """Makes a device's card the acquired folder of this run and its steps (nothing is saved, and the card is only read). server:NAME: a
    device over Wi-Fi, whose new games are fetched first; with plan nothing is fetched: the device, and lines that say what would be."""
    from . import export_server as S
    if S.is_server(card):
        from .import_server import read
        names = {n: f for n, f, _ in C.ACQUIRED_NAMES}
        root, device, folders = read(card, device, {names[s.upper()] for s in only if s.upper() in names} if only else None, plan)
        if plan:
            return device, folders
        os.environ['ROM_ACQUIRED_FOLDERS'] = json.dumps(folders)
        os.environ['ROM_ACQUIRED'] = root
        C.ACQUIRED_ROOTS, C.ACQUIRED_ROOT = [root], root
        return device
    card = os.path.abspath(card)
    if not os.path.isdir(card):
        raise SystemExit(f'{card} is not there. Is the card in?')
    if device in DK.KINDS:
        card = DK.local(card, device)
    like = looks_like(card)
    if like and like != device:
        say(f'The card looks like {like}, so it is read as that' + (f' (not {device})' if device else ''))
        device = like
    if not device:
        raise SystemExit('Which device is it? --device Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera or Generic')
    folders = device_folders(card, device)
    if not folders:
        raise SystemExit(f"No {device} game folders found on {card}. Choose the card itself, not a folder on it, and check the kind of device.")
    os.environ['ROM_ACQUIRED_FOLDERS'] = json.dumps(folders)
    os.environ['ROM_ACQUIRED'] = card
    C.ACQUIRED_ROOTS, C.ACQUIRED_ROOT = [card], card
    return device


# ------------------------------------------------------------------ Generic: fit an existing layout
PROFILES_FILE = C.user_file('export-profiles.json')
# Folder names front ends use for each system, besides the devices' own (compared in lower case, letters and digits only)
ALIASES = {
    'NES': ['fc', 'famicom', 'nintendo entertainment system', 'nintendo'], 'SNES': ['sfc', 'super famicom', 'super nintendo'],
    'GB': ['game boy', 'gameboy'], 'GBC': ['game boy color', 'gameboy color'], 'GBA': ['game boy advance', 'gameboy advance'],
    'MD': ['genesis', 'sega genesis', 'mega drive', 'sega mega drive', 'megadrive', 'md'], '32X': ['32x', 'sega 32x', 'thirtytwox'],
    'N64': ['n64', 'nintendo 64'], 'PCE': ['tg16', 'turbografx 16', 'turbografx', 'pc engine', 'pce'], 'SGX': ['sgx', 'sgfx', 'supergrafx'],
    'WSC': ['ws', 'wsc', 'wonderswan', 'wonderswan color', 'wswan'], 'NDS': ['ds', 'nds', 'nintendo ds'], '3DS': ['3ds', 'n3ds', 'nintendo 3ds', 'citra', 'azahar'], 'LYNX': ['lynx', 'atari lynx'],
    'A2600': ['2600', 'a2600', 'atari 2600', 'atari', 'vcs'],
    'A5200': ['5200', 'a5200', 'atari 5200'], 'VECTREX': ['vectrex', 'gce vectrex'], 'GG': ['gg', 'gamegear', 'game gear', 'sega game gear'],
    'SMS': ['sms', 'ms', 'mastersystem', 'master system', 'sega master system', 'mark iii', 'sega mark iii'],
    'SG1000': ['sg1000', 'sg 1000', 'sega sg 1000', 'segasgone', 'sc3000', 'sg'],
    'A7800': ['7800', 'a7800', 'atari 7800', 'atari7800', 'prosystem', 'seventyeighthundred'],
    'COLECO': ['coleco', 'colecovision', 'cv'],
    'INTV': ['intv', 'intellivision', 'mattel intellivision'],
    'CHANF': ['channelf', 'channel f', 'fairchild', 'fairchild channel f', 'chanf'],
    'POKEMINI': ['pokemini', 'pokemon mini', 'poke', 'pm'],
    'C64': ['c64', 'commodore', 'commodore 64', 'commodore64', 'vice'], 'MSX': ['msx', 'msx1', 'microsoft msx'], 'MSX2': ['msx2', 'microsoft msx2'], 'VB': ['vb', 'virtualboy', 'virtual boy', 'nintendo virtual boy'],
    'NGP': ['ngp', 'ngpc', 'neo geo pocket', 'neogeo pocket', 'neo geo pocket color', 'neogeo pocket color'], 'PS1': ['ps1', 'ps', 'psx', 'playstation'], 'PS2': ['ps2', 'playstation 2'],
    'PSP': ['psp', 'playstation portable'], 'SAT': ['saturn', 'sega saturn', 'ss'], 'DC': ['dc', 'dreamcast', 'sega dreamcast'],
    'PCECD': ['pcecd', 'pce cd', 'pc engine cd', 'tgcd', 'turbografx cd', 'pcenginecd'],
    'SCD': ['segacd', 'sega cd', 'megacd', 'mega cd', 'sega mega cd', 'scd', 'mcd'],
    '3DO': ['3do', 'panasonic', 'panasonic 3do', '3do interactive multiplayer', 'opera'],
    'NGCD': ['neocd', 'neogeocd', 'neo geo cd', 'ngcd', 'neocdz', 'snk neo geo cd'], 'GC': ['gc', 'gamecube', 'nintendo gamecube', 'ngc', 'gcn'], 'JAGUAR': ['jaguar', 'atari jaguar'],
    'AMIGA': ['amiga', 'commodore amiga', 'amiga1200', 'amiga500', 'amiga whdload'],
    'PICO8': ['pico8', 'pico 8', 'pico'], 'TIC80': ['tic80', 'tic 80', 'tic', 't80'],
    'FBNEO': ['fbneo', 'fba', 'fbalpha', 'finalburn', 'finalburn neo', 'final burn neo'],
    'ATOMISWAVE': ['atomiswave', 'sammy atomiswave', 'sega atomiswave', 'aw'],
    'NAOMI': ['naomi', 'sega naomi'],
    'NAOMI2': ['naomi2', 'sega naomi 2'],
    'MAME': ['mame', 'arcade', 'mame2003', 'mame 2003 plus', 'mame2003plus', 'mame libretro'],
}
# Where each device's emulators look for MAME 2003-Plus's sound samples (under -Destination)
SAMPLES_DIR = {'EmuDeck': 'bios', 'RetroDECK': 'bios', 'Onion': 'BIOS', 'MustardOS': 'MUOS/bios', 'AmberELEC': 'bios', 'Knulli': 'bios', 'RetroArch': 'system', 'RetroPie': 'BIOS', 'Batocera': 'bios'}
STYLES = ['Batocera', 'RetroPie', 'Onion', 'RetroArch']
NOT_GAMES = ('art', 'manual', 'extra')   # the kinds of job that are no game
ART_DIRS = ['Imgs', 'boxart', 'covers', 'images', 'media', 'box2dfront']
# folders that are never a system's games
NOT_SYSTEMS = {'imgs', 'images', 'media', 'thumbnails', 'bios', 'saves', 'states', 'screenshots', 'cores', 'system volume information'}


def key_of(name):
    return re.sub(r'[^a-z0-9]', '', str(name).lower())


def style_name(s, style):
    """A system's folder name in one device's style (None when that device has none)."""
    if style == 'RetroArch':
        return s['Playlist']
    v = s.get(style)
    return v.split('/')[-1] if v else None


def system_keys():
    """Folder name key -> systems it can mean, in order of preference (a system's own names first)."""
    out = {}
    for s in LAYOUT:
        for n in [style_name(s, st) for st in ('Batocera', 'RetroArch', 'Onion', 'RetroPie')] + ALIASES.get(s['Name'], []) + [s['Name']]:
            if n:
                out.setdefault(key_of(n), [])
                if s['Name'] not in out[key_of(n)]:
                    out[key_of(n)].append(s['Name'])
    return out


def looks_like(dest):
    """A device these tools know, from the files at the top of the destination (a hint for the plan)."""
    top = {n.lower() for n in os.listdir(dest)} if os.path.isdir(dest) else set()
    if {'playlists', 'thumbnails'} <= top or 'retroarch.cfg' in top:
        return 'RetroArch'
    if '.tmp_update' in top or 'miyoo' in top:
        return 'Onion'
    if {'assets', 'cores', 'platforms'} <= top:
        return 'Pocket'
    if {'muos', 'roms'} <= top:
        return 'MustardOS'
    if {'banana', 'roms'} <= top:
        return 'BananaOS'
    if {'gamedata', 'bios'} <= top:
        return 'AmberELEC'
    if 'roms' in top and os.path.exists(os.path.join(dest, 'system', 'knulli.conf')):
        return 'Knulli'
    if {'roms', 'bios', 'tools', 'storage'} <= top:
        return 'EmuDeck'
    if {'roms', 'bios', 'es-de', 'texture_packs'} <= top:
        return 'RetroDECK'
    if 'es-de' in top or {'android', 'roms'} <= top:
        return 'Android'
    if 'batocera-boot.conf' in top or 'batocera' in top:
        return 'Batocera'
    if 'retropie' in top or 'retropiemenu' in top:
        return 'RetroPie'
    return None


def detect(dest, chdman):
    """What is on the destination, and how our systems best fit it: a profile (without a name)."""
    keys, cands = system_keys(), []
    for r, dirs, _ in os.walk(dest):
        rel = os.path.relpath(r, dest)
        depth = 0 if rel == '.' else rel.count(os.sep) + 1
        dirs[:] = [d for d in dirs if not d.startswith(('.', '$')) and d.lower() not in NOT_SYSTEMS]
        if depth >= 3:
            dirs[:] = []
        for d in dirs:
            if key_of(d) in keys:
                cands.append((os.path.join(r, d), keys[key_of(d)]))
    # the games folder: the parent holding the most system folders (on a tie the shallowest, then by name)
    by_parent = {}
    for path, systems in cands:
        by_parent.setdefault(os.path.dirname(path), []).append((path, systems))
    root = min(by_parent, key=lambda pth: (-len(by_parent[pth]), pth.count(os.sep), pth.upper()), default=None)
    found = {}
    if root:
        for path, systems in sorted(by_parent[root], key=lambda x: x[0].upper()):
            for s in systems:   # a folder goes to the first of its systems that has none yet ('pcengine': PCE, then PC Engine CD)
                if s not in found:
                    found[s] = leaf(path)
                    break
    else:
        top = {n.lower(): n for n in os.listdir(dest)}
        root = os.path.join(dest, top.get('roms', 'roms'))
    # naming style: the device whose names match the folders found best
    score = {st: sum(1 for s in LAYOUT if s['Name'] in found and (style_name(s, st) or '').lower() == found[s['Name']].lower()) for st in STYLES}
    style = max(STYLES, key=lambda st: score[st]) if any(score.values()) else 'Batocera'
    folders = {}
    for s in LAYOUT:
        folders[s['Name']] = found.get(s['Name']) or style_name(s, style) or style_name(s, 'Batocera')
    # zipped or not, discs as .chd or folders, box art: as the folders found hold them
    zips = raw = chd = cue = 0
    art = {}
    for s in LAYOUT:
        if s['Name'] not in found:
            continue
        d = os.path.join(root, found[s['Name']])
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            low, full = n.lower(), os.path.join(d, n)
            if os.path.isdir(full):
                if any(a.lower() == low for a in ART_DIRS) and any(x.lower().endswith('.png') for x in os.listdir(full)):
                    art[n] = art.get(n, 0) + 1
                elif s.get('Disc') and any(x.lower().endswith(('.cue', '.gdi', '.cdi')) for x in os.listdir(full)):
                    cue += 1
            elif low.endswith(('.zip', '.7z')):
                zips += 1
            elif low.endswith('.chd'):
                chd += 1
            elif ROM_EXT.search(low) or low.endswith(('.a26', '.nds', '.lnx', '.lha', '.p8', '.tic')):
                raw += 1
            elif low.endswith(('.cue', '.gdi', '.cdi')):
                cue += 1
    discs = 'folder' if (cue > chd or not chdman) else 'chd'
    return {'Destination': dest, 'Root': os.path.relpath(root, dest).replace(os.sep, '/') if root != dest else '',
            'Folders': folders, 'Found': sorted(found, key=[s['Name'] for s in LAYOUT].index), 'Style': style,
            'Unzip': raw > zips, 'Discs': discs, 'Art': max(art, key=art.get) if art else None, 'LooksLike': looks_like(dest)}


def read_profiles():
    try:
        with open(PROFILES_FILE, encoding='utf-8-sig') as f:
            return json.load(f).get('Profiles', [])
    except (OSError, ValueError):
        return []


def save_profile(prof):
    profiles = [p for p in read_profiles() if p['Name'].lower() != prof['Name'].lower()] + [prof]
    with open(PROFILES_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Profiles': profiles}, f, indent=2)
    C.replace(PROFILES_FILE + '.part', PROFILES_FILE)


def profile_for(name=None, dest=None):
    """A saved profile, by its name or by the destination it was made for."""
    for p in read_profiles():
        if (name and p['Name'].lower() == name.lower()) or (not name and dest and
                                                            os.path.normcase(os.path.abspath(p.get('Destination', ''))) == os.path.normcase(os.path.abspath(dest))):
            return p
    return None


# ------------------------------------------------------------------ saved devices
# tools/roms/devices.json: one entry per device you copy to (an OnionOS handheld, a Pocket, RetroArch on a phone...): its kind,
# where it is, hacks and cover art on or off. Its game picks are its own ('_export picks (<name>).csv').
DEVICES_FILE = C.user_file('devices.json')
DEVICE_KEYS = ['Name', 'Device', 'Layout', 'Destination', 'RetroArchPath', 'NoHacks', 'Hacks', 'NoArt', 'Themes', 'Manuals', 'Exact', 'Systems', 'LeaveOut', 'Top', 'TopBy']
DEVICE_BLANK = {'NoHacks': False, 'NoArt': False, 'Exact': False, 'Systems': [], 'LeaveOut': [], 'Top': 0, 'TopBy': {}}   # TopBy: a system's own number, else Top


HACKS = ('all', 'added', 'folder', 'none')   # the hacks a device gets: those you added yourself, those of the Hacks folders, both or neither


def hacks_of(d):
    """Which hacks a saved device (or the window's settings) gets. Those saved before 2.24 only say all or none (NoHacks)."""
    return d['Hacks'] if d.get('Hacks') in HACKS else 'none' if d.get('NoHacks') else 'all'


def read_devices():
    try:
        with open(DEVICES_FILE, encoding='utf-8-sig') as f:
            return [d for d in json.load(f).get('Devices', []) if d.get('Name')]
    except (OSError, ValueError):
        return []


def _write_devices(devices):
    with open(DEVICES_FILE + '.part', 'w', encoding='utf-8') as f:
        json.dump({'Devices': devices}, f, indent=2)
    C.replace(DEVICES_FILE + '.part', DEVICES_FILE)


def get_device(name):
    return next((d for d in read_devices() if d['Name'].lower() == (name or '').lower()), None)


def save_device(dev):
    """Adds or replaces a saved device (by name, case ignored)."""
    dev = {k: dev.get(k, DEVICE_BLANK.get(k, '')) for k in DEVICE_KEYS}
    dev['Hacks'] = hacks_of(dev)
    dev['NoHacks'] = dev['Hacks'] != 'all'   # (for an older version: rather none than thousands nobody asked for)
    devices = [d for d in read_devices() if d['Name'].lower() != dev['Name'].lower()]
    _write_devices(devices + [dev])
    return dev


def delete_device(name):
    """Removes a saved device; True when there was one. (Its picks files: picklists.remove_device_picks.)"""
    devices = read_devices()
    rest = [d for d in devices if d['Name'].lower() != (name or '').lower()]
    if len(rest) != len(devices):
        _write_devices(rest)
    return len(rest) != len(devices)


def apply_device(a):
    """--device-profile: fills in what the command line leaves out from the saved device."""
    if not a.device_profile:
        return None
    d = get_device(a.device_profile)
    if not d:
        names = ', '.join(x['Name'] for x in read_devices()) or 'none yet'
        raise SystemExit(f"No saved device named '{a.device_profile}'. Saved devices: {names}")
    a.device_profile = d['Name']
    a.destination = a.destination or d.get('Destination') or None
    a.device = a.device or (device_name(d['Device']) if d.get('Device') else None)
    if a.device == 'Generic' and not a.profile and d.get('Layout'):
        a.profile = d['Layout']
    a.retroarch_path = a.retroarch_path or d.get('RetroArchPath') or None
    a.hacks = a.hacks or hacks_of(d)
    a.no_art = a.no_art or bool(d.get('NoArt'))
    a.themes = a.themes if a.themes is not None else d.get('Themes') or None
    a.manuals = a.manuals if a.manuals is not None else d.get('Manuals') or None
    a.exact = bool(d.get('Exact')) if a.exact is None else a.exact
    a.device_systems = [s.upper() for s in d.get('Systems') or []]
    a.leave_out = a.leave_out if a.leave_out is not None else list(d.get('LeaveOut') or [])
    a.top = a.top if a.top is not None else str(R.Top(d.get('Top'), d.get('TopBy')))
    return d


def default_profile_name(dest):
    base = leaf(dest.rstrip('\\/')) or dest.rstrip('\\/')
    return f"{base} ({datetime.date.today().isoformat()})"


def describe(prof, layout):
    """The plan, as lines for the person to read."""
    dest, root = prof['Destination'], os.path.join(*prof['Root'].split('/')) if prof['Root'] else ''
    out = []
    if prof.get('LooksLike'):
        art = 'an' if prof['LooksLike'][0] in 'AEIOU' else 'a'
        out.append(f"This looks like {art} {prof['LooksLike']} card or folder: --device {prof['LooksLike']} fits it exactly.")
    found = prof.get('Found', [])
    if found:
        out.append(f"Games folder: {os.path.join(dest, root) if root else dest} ({len(found)} system folders there, named like {prof['Style']})")
    else:
        out.append(f"No system folders found: games go to {os.path.join(dest, root) if root else dest}, in folders named like {prof['Style']}")
    for s in layout:
        f = prof['Folders'].get(s['Name'])
        if f:
            out.append(f"  {s['Name']:<6} -> {os.path.join(root, f) if root else f}{'' if s['Name'] in found else '   (new folder)'}")
    out.append('  ROMs: ' + ('unzipped (as the folders found hold them)' if prof['Unzip'] else 'zipped' + (' (as the folders found hold them)' if found else '')))
    out.append('  Disc games: ' + ('.chd per disc' if prof['Discs'] == 'chd' else 'a folder per game (.cue/.bin)'))
    out.append('  Box art: ' + (f"<system folder>/{prof['Art']}/<game>.png" if prof.get('Art') else 'none (no picture folders found; most front ends fetch their own)'))
    return out
ROM_EXT = re.compile(r'\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|rom|min|chf|crt|vb|ngp|ngc|npc|mx1|mx2|j64|jag|cof|abs)$', re.I)


def sega_at(b, at):
    return len(b) >= at + 4 and b[at:at + 4] == b'SEGA'


def from_smd(d):
    """.smd copier dump -> plain ROM: drop the 512-byte header, un-interleave each 16 KB block."""
    n = (len(d) - 512) // 16384
    if 0 < d[0] < n:
        n = d[0]   # the header's block count; anything after it is junk
    o = bytearray(n * 16384)
    for b in range(n):
        src, dst = 512 + b * 16384, b * 16384
        o[dst:dst + 16384:2] = d[src + 8192:src + 16384]
        o[dst + 1:dst + 16384:2] = d[src:src + 8192]
    return bytes(o)


def plain_md(b, ext):
    """A Mega Drive ROM as a plain .bin: un-interleave .smd copier dumps, drop copier headers."""
    if sega_at(b, 0x100) or sega_at(b, 0x101):
        return b
    if len(b) > 16896 and (ext == '.smd' or (b[8] == 0xAA and b[9] == 0xBB)):
        return from_smd(b)
    if len(b) % 16384 == 512:
        o = from_smd(b)
        if sega_at(o, 0x100):
            return o
        if sega_at(b, 0x300):
            return b[512:]
    return b


def device_name(s):
    """A --device value, any case, as its canonical name."""
    for d in DEVICES:
        if d.lower() == str(s).lower():
            return d
    raise argparse.ArgumentTypeError(f"use one of: {', '.join(DEVICES)}")


def target_of(s, device, prof=None):
    """A system's folder on the destination for a device (/-separated), or None when it has none."""
    if device == 'Generic':
        f = prof['Folders'].get(s['Name'])
        return ((prof['Root'] + '/') if prof['Root'] else '') + f if f else None
    if device == 'RetroArch':
        return 'roms/' + s['Playlist']
    if device in ('RetroPie', 'Batocera'):
        return 'roms/' + s[device]
    return s[device]


def art_label(name):
    """RetroArch's thumbnail file name for a playlist label: these characters become _."""
    return re.sub(r'[&*/:`<>?\\|"]', '_', name)


@functools.lru_cache(maxsize=None)
def in_zip(f):
    """The files in a zip: ((name without folders, size)...)."""
    with zipfile.ZipFile(f) as z:
        return tuple((leaf(e.filename), e.file_size) for e in z.infolist() if not e.is_dir())


def disc_size(f, mode, zipped):
    """About how much room a curated disc game takes on the device. A .chd is about as large as the zip; otherwise it is there unpacked."""
    return zipped if mode == 'chd' else sum(size for _, size in in_zip(f))


def disc_plan(f, out_dir, chdman):
    """How a curated disc game (one zip) is unpacked: (load file, mode). mode: chd | iso | folder."""
    game = os.path.splitext(leaf(f))[0]
    names = [n for n, _ in in_zip(f)]
    desc = [n for n in names if re.search(r'\.(cue|gdi)$', n, re.I)]
    isos = [n for n in names if re.search(r'\.(iso|gcm|rvz|wia|gcz|ciso|cdi)$', n, re.I)]
    m3u = [n for n in names if n.lower().endswith('.m3u')]
    if desc and chdman:
        load = game + '.m3u' if len(desc) > 1 else os.path.splitext(desc[0])[0] + '.chd'
        return os.path.join(out_dir, load), 'chd'
    if isos and not desc and len(isos) == 1:
        return os.path.join(out_dir, isos[0]), 'iso'
    first = (m3u or desc or isos or names or [game])[0]
    return os.path.join(out_dir, game, first), 'folder'


def unpack_disc(j, chdman):
    """Unpacks one curated disc game (a zip) to its place: .chd per disc, the .iso, or a folder of its files."""
    out_dir = j['Out']
    tmp = os.path.join(tempfile.gettempdir(), 'export-disc-' + uuid.uuid4().hex)
    try:
        SL.unzip(j['From'], tmp)
        files = sorted((os.path.join(r, f) for r, _, fs in os.walk(tmp) for f in fs), key=lambda p: leaf(p).upper())
        C.mkdir(out_dir)
        if j['Mode'] == 'chd':
            desc = [p for p in files if re.search(r'\.(cue|gdi)$', p, re.I)]
            made = []
            for d in desc:
                chd = os.path.join(out_dir, os.path.splitext(leaf(d))[0] + '.chd')
                if SL.run([chdman, 'createcd', '-i', d, '-o', chd, '-f'], 'Converting', leaf(chd))[0]:
                    raise RuntimeError(f'chdman could not convert {leaf(d)}')
                made.append(leaf(chd))
            if len(made) > 1:
                with open(j['To'], 'w', encoding='utf-8', newline='\n') as f:
                    f.write('\n'.join(made) + '\n')
        elif j['Mode'] == 'iso':
            iso = next(p for p in files if p.lower().endswith(('.iso', '.gcm', '.rvz', '.wia', '.gcz', '.ciso', '.cdi')))
            SL.copy(iso, j['To'] + '.part')
            C.replace(j['To'] + '.part', j['To'])
        else:
            game_dir = os.path.dirname(j['To'])
            C.mkdir(game_dir)
            own = j['System'] == 'PICO8'   # (its carts may ask for one in a folder; the one to start comes last: when it is there, all of them are)
            for p in sorted(files, key=lambda p: own and os.path.relpath(p, tmp) == os.path.relpath(j['To'], game_dir)):
                to = os.path.join(game_dir, os.path.relpath(p, tmp) if own else leaf(p))
                C.mkdir(os.path.dirname(to))
                SL.copy(p, to)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pocket_disc_plan(f, out_dir):
    """disc_plan for the Pocket: .cue/.bin, a folder per disc. The load file is the last disc's .cue, which is written last."""
    cues = sorted((n for n, _ in in_zip(f) if n.lower().endswith('.cue')), key=str.upper)
    if not cues:
        raise ValueError("left out: it has no .cue, which the Pocket's cores need")
    return os.path.join(out_dir, os.path.splitext(cues[-1])[0], cues[-1]), 'discs'


def unpack_pocket_discs(j):
    """Unpacks a curated disc game for the Pocket: each .cue, with its tracks (and .sbi), in a folder of its own."""
    def put(z, entry, path):
        with z.open(entry) as i, open(path + '.part', 'wb') as o:
            SL.pour(i, o, entry.file_size, name=os.path.basename(path))
        C.replace(path + '.part', path)

    with zipfile.ZipFile(j['From']) as z:
        entries = {leaf(e.filename).lower(): e for e in z.infolist() if not e.is_dir()}
        cues = sorted((e for n, e in entries.items() if n.endswith('.cue')), key=lambda e: leaf(e.filename).upper())
        for cue in cues:
            name = leaf(cue.filename)
            stem = os.path.splitext(name)[0]
            data = z.read(cue)
            try:
                text = data.decode('utf-8-sig')
            except UnicodeDecodeError:
                text = data.decode('latin-1')
            tracks = [leaf((a or b).replace('\\', '/')) for a, b in re.findall(r'^[ \t]*FILE[ \t]+(?:"([^"\r\n]+)"|(\S+))', text, re.I | re.M)]
            missing = [t for t in tracks if t.lower() not in entries]
            if missing or not tracks:
                raise RuntimeError(f"{name} names {missing[0]}, which is not in the zip" if missing else f'{name} names no tracks')
            folder = os.path.join(j['Out'], stem)
            C.mkdir(folder)
            for t in dict.fromkeys(tracks):
                put(z, entries[t.lower()], os.path.join(folder, t))
            if stem.lower() + '.sbi' in entries:
                put(z, entries[stem.lower() + '.sbi'], os.path.join(folder, stem + '.sbi'))
            put(z, cue, os.path.join(folder, name))   # last: a disc with its .cue is complete


def pocket_rom(system, data, ext):
    """A ROM as the Pocket's core for its system loads it: (data, extension)."""
    if system == 'MD':
        return plain_md(data, ext), '.bin'
    if system == 'N64':   # the core reads the .z64 byte order only
        first = data[:4]
        if first in (b'\x37\x80\x40\x12', b'\x40\x12\x37\x80'):
            return to_z64(data), '.z64'
        return data, '.z64' if first == b'\x80\x37\x12\x40' else ext
    if system in ('MSX', 'MSX2'):   # (the cores list .rom files only)
        return data, '.rom'
    # PC Engine: no copier header; SuperGrafx games must be .sgx for the core to run them as such
    return data[512:] if len(data) % 8192 == 512 else data, '.sgx' if system == 'SGX' else '.pce'


def pocket_notes(layout, jobs, names_in):
    """What the Pocket's cores still need for the systems exported: BIOS files not on the card, PlayStation's game files.
    names_in(folder): the file names there."""
    out = []
    for s in layout:
        if s['Pocket'] in POCKET_BIOS and any(j['System'] == s['Name'] for j in jobs):
            folders, need = POCKET_BIOS[s['Pocket']]
            have = [n for d in folders for n in names_in(d)]
            missing = [show for show, pat in need if not any(re.fullmatch(pat, n, re.I) for n in have)]
            if missing:
                out.append(f"  {s['Source']}: its core also needs {', '.join(missing)} in {s['Pocket']}{'' if s['Name'] == '3DO' else ', from your own console'}. Not there yet.")
        if s['Name'] == 'PS1' and any(j['System'] == 'PS1' for j in jobs):
            out.append("  PlayStation: next, make its game files, with the card in this computer: Pocket Sync (Games, Instance JSONs) or pupdate (instance JSON files)."
                       if s['Pocket'] == 'Assets/psx/common' else
                       "  PlayStation: next, make its game files, with the card in this computer: the core's plugin (GuardianSoul/openfpga-PlayStation-plugin)"
                       ' in Pocket Sync or pupdate. Without them, open a disc by its .cue; discs of one game then do not share a memory card.')
    return out


def bios_files(d):
    """What a BIOS folder holds, also in its folders for one system (neocd/neocd_z.rom); None when there is no such folder."""
    if not os.path.isdir(d):
        return None
    out = os.listdir(d)
    for sub in ('neocd', 'amiga'):
        for name in [n for n in out if n.lower() == sub and os.path.isdir(os.path.join(d, n))]:
            out += [sub + '/' + n for n in os.listdir(os.path.join(d, name))]
    return out


def muos_card(dest, srv, layout):
    """How a MustardOS card is laid out: (the layout, with the system folders already in ROMS; its MUOS/bios files, None when it has no
    such folder; whether it has a place for box art)."""
    if srv:
        paths = [p.split('/') for p in srv.look({'ROMS', 'MUOS/bios', 'MUOS/info/catalogue'})]
        if not paths and leaf(srv.path.rstrip('/')).lower() == 'roms':
            raise SystemExit('MustardOS: give the card itself as the destination, not its ROMS folder.')
        folders = {p[1] for p in paths if p[0].lower() == 'roms' and len(p) > 2}
        bios = [x for p in paths if len(p) > 2 and [x.lower() for x in p[:2]] == ['muos', 'bios'] for x in (p[2], '/'.join(p[2:]))] or None
        art = bios is not None or any(p[0].lower() == 'muos' and p[1].lower() == 'info' for p in paths if len(p) > 1)
    else:
        roms, bdir = os.path.join(dest, 'ROMS'), os.path.join(dest, 'MUOS', 'bios')
        if leaf(dest.rstrip('\\/')).lower() == 'roms' and not os.path.isdir(roms):
            raise SystemExit('MustardOS: give the card itself as the destination, not its ROMS folder.')
        folders = {d for d in os.listdir(roms) if os.path.isdir(os.path.join(roms, d))} if os.path.isdir(roms) else set()
        bios = bios_files(bdir)
        art = os.path.isdir(os.path.join(dest, 'MUOS', 'info', 'catalogue'))
    known = {}
    for d in sorted(folders, reverse=True):   # (as muOS compares names: lower case, without spaces, - _ and +)
        known[re.sub(r'[ _+-]', '', d.lower())] = d
    out = []
    for s in layout:
        if s['Name'] in MUOS:
            first, _, others = MUOS[s['Name']]
            mine = next((known[n] for n in [first.lower()] + others.split() if n in known), first)
            s = dict(s, MustardOS='ROMS/' + mine)
        out.append(s)
    return out, bios, art


def muos_notes(layout, jobs, bios, art):
    """What MustardOS still needs for the systems exported, and what a new artwork folder means."""
    out = []
    names = {j['System'] for j in jobs}
    for s in layout:
        if s['Name'] in names and s['Name'] in MUOS_BIOS:
            missing = [show for show, pat in MUOS_BIOS[s['Name']] if not any(re.fullmatch(pat, n, re.I) for n in bios or [])]
            if missing:
                out.append(f"  {s['Source']}: its emulator also needs {', '.join(missing)} in MUOS/bios, from your own console. "
                           + ('Not there yet.' if bios is not None else 'This card has no MUOS/bios: it goes on the first card.'))
    if '3DS' in names:
        out.append('  Nintendo 3DS: muOS has an emulator for it only on the RG Vita Pro.')
    if not art and any(j['Kind'] == 'art' for j in jobs):
        out.append('  Box art: this card had no MUOS/info/catalogue, so the export makes it. In the second slot, muOS then shows the artwork on this card '
                   "and no longer the first card's. To keep the first card's, leave out cover art.")
    return out


def xml_escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def add_gamelist_art(path, pics, box=False, books=None):
    """Adds pictures (game -> picture, both from the folder) to an EmulationStation gamelist.xml. Everything already in it stays; a game
    that has a picture there keeps it. box: also as its <thumbnail>, which Knulli's theme shows when Game Artwork is set to Boxart
    (<image> then counts for nothing). books: its manuals, the same way. True when the file changed; None when it isn't a game list (then it is left alone)."""
    tags = {}   # game -> [(tag, file)]
    for g, p in pics.items():
        tags.setdefault(g, []).extend([('image', p)] + [('thumbnail', p)] * bool(box))
    for g, p in (books or {}).items():
        tags.setdefault(g, []).append(('manual', p))
    text = ''
    if os.path.exists(path):
        with open(path, 'rb') as f:
            text = f.read().decode('utf-8-sig')
    if not text.strip():
        text = '<?xml version="1.0"?>\n<gameList>\n</gameList>\n'
    text = re.sub(r'<gameList\s*/>', lambda m: '<gameList>\n</gameList>', text)
    if '</gameList>' not in text:
        return None
    left = {('./' + g).lower(): (g, mine) for g, mine in tags.items()}
    folder = '/' + leaf(os.path.dirname(path)).lower() + '/'

    def entry(m):
        where = re.search(r'<path>(.*?)</path>', m.group(0), re.S)
        key = html.unescape(where.group(1).strip()).lower() if where else ''
        if key.startswith('/') and folder in key:   # (a full path there: /storage/roms/nes/Game.zip)
            key = './' + key.split(folder, 1)[1]
        g = left.pop(key, None)
        body = m.group(0)
        for tag, file in g[1] if g else ():
            if not re.search(rf'<{tag}>[^<]*[^<\s]', body):
                body = re.sub(rf'[ \t]*<{tag}>\s*</{tag}>\r?\n?|[ \t]*<{tag}\s*/>\r?\n?', '', body)
                body = body[:-len('</game>')].rstrip() + f'\n\t\t<{tag}>./{xml_escape(file)}</{tag}>\n\t</game>'
        return body

    new = re.sub(r'<game(?:\s[^>]*)?>.*?</game>', entry, text, flags=re.S)
    more = ''.join(f'\t<game>\n\t\t<path>./{xml_escape(g)}</path>\n' + ''.join(f'\t\t<{tag}>./{xml_escape(p)}</{tag}>\n' for tag, p in mine) + '\t</game>\n'
                   for _, (g, mine) in sorted(left.items()))
    at = new.rindex('</gameList>')
    new = new[:at] + more + new[at:]
    if new == text and os.path.exists(path):
        return False
    with open(path + '.part', 'wb') as f:
        f.write(new.encode('utf-8'))
    C.replace(path + '.part', path)
    return True


GAMES_LIST = C.user_file('device games.csv')
GAMES_ABOUT = C.user_file('device games.json')   # what else the window wants to know of that device (written with the list)
SEND_LIST = C.user_file('device send.json')      # the window: exactly these games, this time
LIST_COLUMNS = ['System', 'Game', 'Region', 'Type', 'Size', 'Status', 'Why', 'Reason', 'Rule', 'Ticked', 'Locked', 'Folder', 'File', 'There', 'Same', 'Base', 'Name', 'Room', 'Art', 'Manual']
ON, NOT_YET, LEFT_OUT, ONLY_THERE = 'On the device', 'Not copied yet', 'Left out', 'Only on the device'
GAME_FILE = re.compile(ROM_EXT.pattern + r'|\.(zip|7z|chd|cue|gdi|cdi|iso|gcm|rvz|wia|gcz|ciso|cso|pbp|m3u|3ds|cci|cia|dsi|lha|p8|tic)$', re.I)


def no_disc(name):
    """A file or folder name in lower case, without its extension's and disc number's part."""
    return re.sub(r'\s*\(disc \d.*$', '', name.lower())


def only_there(s, target, ours, listing, discs):
    """The games in a system's folder on the device that aren't ours: [(path in it, size)]. ours: names our games have there."""
    out = []
    for rel, size in listing(target):
        parts = rel.split('/')
        if not GAME_FILE.search(rel) or any(p.lower() in NOT_SYSTEMS or p.startswith('.') for p in parts[:-1]):
            continue
        if discs and rel.lower().endswith('.bin') and len(parts) > 1:   # (a disc's tracks: its .cue stands for it)
            continue
        if any(no_disc(p) in ours for p in parts[:-1] + [os.path.splitext(parts[-1])[0]]):
            continue
        out.append((rel, size))
    return out


def device_files(j, size_at, names_at):
    """The files on the device a game is made of, and whether they are copies of the collection's: ([paths], bool).
    size_at(path): a file's size there, or None; names_at(folder): the names there."""
    if j['Kind'] == 'copy':
        size = size_at(j['To'])
        discs = [(to, size_at(to), size_at(p, True)) for p, to in j.get('Discs', ())]
        return ([], False) if size is None else ([j['To']] + [to for to, got, _ in discs if got is not None], size == size_at(j['From'], True) and all(got in (None, want) for _, got, want in discs))
    if j['Kind'] == 'unzip':
        d, stem = os.path.split(j['To'])
        got = [os.path.join(d, n) for n in names_at(d) if ROM_EXT.search(n) and os.path.splitext(n)[0].lower() == stem.lower()]
        try:
            roms = sorted((size for n, size in in_zip(j['From']) if ROM_EXT.search(n)), reverse=True) if j['From'].lower().endswith('.zip') else [size_at(j['From'], True)]
        except (OSError, zipfile.BadZipFile):
            roms = []
        # (converted for a core: without its copier header)
        return got, len(got) == 1 and bool(roms) and size_at(got[0]) in (roms[0], roms[0] - 512)
    inside = in_zip(j['From'])
    if j['Mode'] == 'chd':   # (made there, so its size says nothing; the name has the game, region and disc)
        want = {os.path.join(j['Out'], os.path.splitext(n)[0] + '.chd'): None for n, _ in inside if re.search(r'\.(cue|gdi)$', n, re.I)}
        want[j['To']] = None
    elif j['Mode'] == 'iso':
        want = {j['To']: next((size for n, size in inside if n == leaf(j['To'])), None)}
    elif j['Mode'] == 'discs':   # the Pocket: a folder for each disc
        want = {os.path.join(j['Out'], os.path.splitext(cue)[0], n): size for cue, _ in inside if cue.lower().endswith('.cue') for n, size in inside}
    else:
        want = {os.path.join(os.path.dirname(j['To']), n): size for n, size in inside}
    got = {p: size_at(p) for p in want}
    got = {p: size for p, size in got.items() if size is not None}
    return list(got), bool(got) and all(want[p] in (None, size) for p, size in got.items())


# Files in a system's folder that are not games: BIOS files kept beside them (the Pocket's cores, arcade sets), never offered for removal
BIOS_FILE = re.compile(r'bios|^(boot\d*|bw|color|exec|grom|ecs|ivoice|coleco|lynxboot|disksys|firmware|syscard\d*|sl\d+|scph\d+|32x_[gms]_.*|neogeo|pgm|cps\d?|kernal|basic|chargen|jagboot.*|kick\d+)\.', re.I)


def find_removable(a, export_again):
    """The games on the device that don't go there any more: looks again, as On this device... does. Every row of that list that could go."""
    b = copy.copy(a)
    b.games_list, b.save_device, b.save_profile, b.no_prompt, b.force, b.exact, b.remove_list = True, None, None, True, False, False, None
    b.send_list = None   # (what an exact copy removes goes by the device's own rules and picks, not by what you ticked just for now)
    said = io.StringIO()   # (the copy says it all again)
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            out = export_again(b)
    except BaseException:
        say(said.getvalue())
        raise
    if out:
        raise SystemExit(said.getvalue())
    return [r for r in C.read_csv(GAMES_LIST) if r['There'] and not r['Ticked']]


def left_there(r):
    """A copy of one of the collection's games, on a device that doesn't get it any more: what an exact copy removes."""
    return r['Status'] == ON and bool(r['Same'])


def tracks_of(path):
    """The files a .cue or .gdi names that are beside it."""
    try:
        with open(path, 'rb') as f:
            text = f.read(1 << 20).decode('utf-8-sig', 'replace')
    except OSError:
        return []
    if path.lower().endswith('.cue'):
        names = [x or y for x, y in re.findall(r'^[ \t]*FILE[ \t]+(?:"([^"\r\n]+)"|(\S+))', text, re.I | re.M)]
    else:
        names = [x or y for x, y in re.findall(r'^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"\r\n]+)"|(\S+))', text, re.M)]
    return [n for n in dict.fromkeys(names) if not re.search(r'[\\/]', n) and n not in ('.', '..')]


def remove_games(rows, dest, srv):
    """Deletes these games (rows of the games list) from the device: {system: how many}, and the paths gone, as they were in it."""
    count, gone, folders, sizes = {}, set(), set(), Sizes()
    real = {p.lower(): p for p in srv.look({p.rsplit('/', 1)[0] for r in rows for p in r['There'].split('|')})} if srv else {}
    wanted = []
    for r in rows:
        paths = r['There'].split('|')
        for p in [p for p in paths if r['Status'] == ONLY_THERE and p.lower().endswith(('.cue', '.gdi'))]:
            full = os.path.join(dest, *p.split('/'))
            if srv:
                srv.fetch(full)
            paths += [p.rsplit('/', 1)[0] + '/' + n for n in tracks_of(full)]
            if srv and os.path.exists(full):
                os.remove(full)   # (only fetched to look at)
        wanted.append((r, [p for p in dict.fromkeys(paths) if '..' not in p.split('/')]))
    if srv:
        fd, listed = tempfile.mkstemp(suffix='.txt')
        try:
            files = [real.get(p.lower(), p) for _, paths in wanted for p in paths]
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
                f.write(''.join(p + '\n' for p in files))
            code, hint = RM.run_rclone(srv.rclone, ['delete', srv._at(), '--files-from-raw', listed], srv.env)
            if code:
                warn(f"Some games could not be removed from {srv.label}.{' ' + hint if hint else ''}")
        finally:
            os.remove(listed)
        left = {p.lower() for p in srv.look({p.rsplit('/', 1)[0] for p in files})}
    for r, paths in wanted:
        fine = True
        for p in paths:
            if srv:
                bad = p.lower() in left
            else:
                full, bad = os.path.join(dest, *p.split('/')), False
                try:
                    if sizes.of(full) is not None:
                        os.remove(full)
                except OSError as e:
                    bad = True
                    warn(f'{full}: {e}')
            if bad:
                fine = False
            else:
                gone.add(p.lower())
                folders.add((r['Base'], real.get(p.lower(), p).rsplit('/', 1)[0]))
        if fine:
            count[r['System']] = count.get(r['System'], 0) + 1
        else:
            warn(f"{r['System']}: {r['Game']} could not be removed")
    # a disc game's own folder goes when nothing is left in it; a system's folder stays
    for base, d in sorted(folders, key=lambda x: -len(x[1])):
        while d.lower().startswith(base.lower() + '/'):
            if srv:
                if subprocess.run([srv.rclone, 'rmdir', srv._at(d)] + RM.NO_CONFIG, env=srv.env, capture_output=True).returncode:
                    break
            else:
                try:
                    os.rmdir(os.path.join(dest, *d.split('/')))
                except OSError:
                    break
            d = d.rsplit('/', 1)[0]
    return count, gone


def exact_copy(a, dest, srv, export_again):
    """--exact, --remove-list: takes the games off the device that it doesn't get any more, once somebody agreed to the list. Returns the
    paths removed."""
    say('  Looking for games on the device that no longer go there...')
    can = find_removable(a, export_again)
    if a.remove_list:   # (chosen in the window; only what is still exactly as it was shown there)
        with open(a.remove_list, encoding='utf-8') as f:
            asked = {tuple(x) for x in json.load(f)}
        rows = [r for r in can if (r['System'], r['File'], r['There']) in asked]
        if len(rows) < len(asked):
            warn(f'{len(asked) - len(rows)} of the {len(asked)} games to remove have changed since they were listed, so they stay')
    else:
        rows, other = [r for r in can if left_there(r)], sum(1 for r in can if r['Status'] == ON and not r['Same'])
        for r in rows:
            say(f"  - {r['System']}: {r['Game']} ({r['Why']})")
        if other:
            say(f'  {other} more are not the same as the copy in your collection, so they stay. The window can remove them: On this device..., then Remove games...')
        if not rows:
            say('  None: nothing to remove.')
            return set()
        size = sum(int(r['Size'] or 0) for r in rows)
        many = f"{len(rows)} game{'s' if len(rows) != 1 else ''} ({size / 2**30:,.2f} GB)"
        if a.plan:
            say(f'  {many} would be removed from the device. They stay in your collection.')
            return set()
        if not a.yes:
            if not RM.can_ask():
                warn(f'{many} on the device no longer go there. Nothing was removed, as nobody could be asked: add --yes, or use Export now in the window.')
                return set()
            try:
                if not input(f'  Remove {many} from the device? They stay in your collection. [y/N] ').strip().lower().startswith('y'):
                    say('  Nothing removed.')
                    return set()
            except EOFError:
                return set()
    if not rows:
        return set()
    count, gone = remove_games(rows, dest, srv)
    say(f"  Removed from the device: {sum(count.values())} games" + (f" ({', '.join(f'{k} {v}' for k, v in sorted(count.items()))})" if count else ''))
    return gone


def games_list(a, source, layout, prof, jobs, everything, info, done, there, listing, sizes, on_device, claimed, room_for, about):
    """--games-list: a file with every game of the collection for this device, and those only on it. everything: {system: (folder, files)};
    info: file -> dict(Picked, Rule, Always, Cant); on_device(job): its files there; claimed: the paths there of games that stay."""
    rows, by_file = [], {j['From']: j for j in jobs if j['Kind'] not in NOT_GAMES}
    say('')
    seen_dirs, same_dir = set(), {}
    for s in LAYOUT:   # (also the systems not asked for, where several share a folder there)
        t = target_of(s, a.device, prof)
        if t:
            same_dir.setdefault(t.lower(), []).append(s)
    for s in [s for s in layout if s['Name'] in everything]:
        say(f"  Step: {s['Name']} on the device")
        src_dir, files = everything[s['Name']]
        folder, prefix = P.device_folder(source, s['Source'])
        regions, count = {}, dict.fromkeys((ON, NOT_YET, LEFT_OUT, ONLY_THERE), 0)
        report = os.path.join(folder, P.REPORT_FILE)
        for x in C.read_csv(report) if os.path.exists(report) else []:
            if x.get('Output'):
                regions[re.split(r'[\\/]', x['Output'])[-1].lower()] = x.get('Region') or ''
        ours, dirs = {}, {target_of(s, a.device, prof)}
        dirs |= set(BY_TYPE.get(a.device, {}).get(s['Name'], {}).values())

        def row(game, status, why, reason, **more):
            rows.append(dict({'System': s['Source'], 'Game': game, 'Region': '', 'Type': 'Game', 'Size': 0, 'Status': status, 'Why': why, 'Reason': reason,
                              'Rule': '', 'Ticked': '', 'Locked': '', 'Folder': os.path.basename(folder), 'File': '', 'There': '', 'Same': '', 'Base': target_of(s, a.device, prof)}, **more))
            count[status] += 1

        for f in files:
            rel = os.path.relpath(f, src_dir).replace(os.sep, '/')
            name = os.path.splitext(leaf(f))[0]
            i, j = info[f], by_file.get(f)
            ours[no_disc(name)] = 1
            if j:
                ours[no_disc(os.path.splitext(leaf(j['To']))[0])] = 1
            rule = re.sub(r'\s*\(--?[\w-]+\)', '', i['Rule'])
            short = re.split(r' \(|;| #|: ', rule)[0].strip()
            goes = i['Picked'] and (not rule or i['Always']) and not i['Cant'] and j is not None
            if i['Cant'] or j is None:
                why, reason = i['Cant'] or 'It could not be read', "Can't run there"
            elif not i['Picked']:
                why, reason = 'Unticked by you', 'Unticked by you'
            elif rule:
                why, reason = ('Always sent: ' if i['Always'] else 'Left out: ') + rule, short[:1].upper() + short[1:]
            else:
                why, reason = '', ''
            on = j is not None and (done(j) or (j['Kind'] == 'copy' and there(j['To'])))
            kind = 'Arcade' if s.get('Arcade') else 'Hack' if i['Hack'] else '32X' if s['Name'] == '32X' else 'SuperGrafx' if s['Name'] == 'SGX' else 'MSX2' if s['Name'] == 'MSX2' else 'Game'
            paths, same = on_device(s, j) if on and not goes else ([], False)
            room, pic, book = room_for(s, j) if j is not None else (0, False, False)
            row(name, ON if on else NOT_YET if goes else LEFT_OUT, why, reason, There='|'.join(paths), Same='X' if same else '', Region=regions.get(leaf(f).lower(), ''), Type=kind, Size=(sizes.of(f) or 0) + sum(sizes.of(p) or 0 for p in naomi_discs(s, f)),
                Rule=rule, Ticked='X' if goes else '', Locked='X' if i['Cant'] or j is None else '', File=prefix + rel, Name=s['Name'], Room=room, Art='X' if pic else '', Manual='X' if book else '')
        for t in sorted(dirs):
            if t.lower() in seen_dirs:
                continue
            seen_dirs.add(t.lower())
            names, discs = set(ours), bool(s.get('Disc'))
            for other in same_dir.get(t.lower(), []):
                d = os.path.join(source, *other['Source'].split('/'))
                discs = discs or bool(other.get('Disc'))
                if other['Name'] != s['Name'] and os.path.isdir(d):
                    names |= {no_disc(os.path.splitext(x)[0]) for _, _, fs in os.walk(d) for x in fs}
            for rel, size in only_there(s, t, names, listing, discs):
                path = t + '/' + rel   # (arcade sets need each other, so none is offered for removal)
                row(os.path.splitext(leaf(rel))[0], ONLY_THERE, 'Not in your collection', 'Not in your collection', Size=size, Locked='X', File=path, Base=t,
                    There='' if s.get('Arcade') or discs and rel.lower().endswith('.bin') or BIOS_FILE.search(leaf(rel)) or path.lower() in claimed else path)
        say(f"  {s['Name']:<8} " + ', '.join(f'{count[k]} {k[:1].lower() + k[1:]}' for k in (ON, NOT_YET, LEFT_OUT, ONLY_THERE)))
    C.write_csv(GAMES_LIST + '.part', rows, LIST_COLUMNS)
    C.replace(GAMES_LIST + '.part', GAMES_LIST)
    about['Discs'] = sorted({j['System'] for j in jobs if j['Kind'] == 'disc' and j['Mode'] == 'folder' and re.search(r'\.(cue|gdi|m3u)$', j['To'], re.I)}) if a.device != 'Pocket' else []
    with open(GAMES_ABOUT + '.part', 'w', encoding='utf-8') as f:
        json.dump(about, f)
    C.replace(GAMES_ABOUT + '.part', GAMES_ABOUT)
    say(f'  List: {GAMES_LIST}')
    say('  --games-list: nothing copied.')
    return 0


def games_card(device, dest, srv):
    """Checks that the destination is a BananaOS, AmberELEC or Knulli games card; returns the files in its bios folder (None when it has none)."""
    if device == 'BananaOS':
        wrong = 'BananaOS: give the card itself as the destination, not its roms folder' + (' (over Wi-Fi, the folder is /banana, or /sd2 for the second card).' if srv else '.')
        inside = {'banana/roms', 'banana/bios'}
        bad = leaf((srv.path if srv else dest).rstrip('\\/')).lower() == 'roms' and (srv or not os.path.isdir(os.path.join(dest, 'roms')))
    elif device == 'Knulli':
        wrong = 'Knulli: give the folder that holds roms and bios as the destination' + (': over Wi-Fi, /userdata.' if srv else ': the SHARE drive, or the second card if the handheld keeps its games there.')
        inside = {'userdata/roms', 'share/roms'}
        bad = leaf((srv.path if srv else dest).rstrip('\\/')).lower() == 'roms' and (srv or not os.path.isdir(os.path.join(dest, 'roms')))
        # (its start-up partition, which Windows shows as a drive too)
        if not srv and any(os.path.exists(os.path.join(dest, n)) for n in ('knulli-boot.conf', 'batocera-boot.conf')):
            raise SystemExit(f"{dest} is Knulli's start-up drive, where games don't go. Pick the card's other drive, named SHARE (or the second card, if the handheld keeps its games there).")
    else:
        wrong = 'AmberELEC: give the folder that holds the system folders (nes, snes...) as the destination' + (': over Wi-Fi, /storage/roms.' if srv else ": the STORAGE drive itself.")
        inside = {'roms/bios', 'roms/gamedata', 'roms/nes'}
        bad = not srv and os.path.isdir(os.path.join(dest, 'roms'))
    if not bad and srv:
        paths = [p.lower().split('/') for p in srv.look({'bios'} | inside)]
        bad = any('/'.join(p[:2]) in inside for p in paths)
        bios = [x for p in paths if len(p) > 1 and p[0] == 'bios' for x in (p[1], '/'.join(p[1:]))] or None
    if bad:
        raise SystemExit(wrong)
    if not srv:
        bios = bios_files(os.path.join(dest, 'bios'))
    return bios


def android_card(dest, srv):
    """Checks that the destination is what holds the ROMs folder, not that folder."""
    if leaf((srv.path if srv else dest).rstrip('\\/')).lower() == 'roms' and (srv or not any(n.lower() == 'roms' for n in os.listdir(dest))):
        raise SystemExit('Android: give the place that holds the ROMs folder as the destination, not that folder: '
                         + ('the storage itself, such as /storage/emulated/0.' if srv else 'the SD card itself.'))


def android_notes(jobs):
    """What there is to do on an Android handheld after the export."""
    out, names = [], {j['System'] for j in jobs}
    if any(j['Kind'] == 'art' for j in jobs):
        out.append('  Box art: ES-DE looks for it in ES-DE/downloaded_media on the handheld\'s own storage. For a card: in ES-DE, Other settings > Game media directory, pick that folder on the card.')
    if 'MAME' in names:
        out.append('  MAME: these games are for MAME 2003-Plus. In ES-DE, choose it for this system under Other settings > Alternative emulators.')
    if any(j['Kind'] != 'art' and j['To'].lower().endswith('.m3u') for j in jobs):
        out.append('  Games on several discs are listed once for the whole game (the .m3u) and once per disc. Start the first to be able to swap discs.')
    if names & {'GC', 'PS2', '3DS', 'SAT'}:
        out.append('  GameCube, PlayStation 2, Nintendo 3DS and Saturn need a strong handheld. Try one game before you copy them all.')
    return out


def games_card_notes(device, layout, jobs, bios, split, dest, srv):
    """What a BananaOS, AmberELEC or Knulli card still needs for the systems exported, and what to know there."""
    out, names = [], {j['System'] for j in jobs}
    need = [('Famicom Disk System', 'FDS')] if '.fds' in split else []
    for title, k in need + [(s['Source'], s['Name']) for s in layout if s['Name'] in names]:
        missing = [show for show, pat in CARD_BIOS[device].get(k, []) if not any(re.fullmatch(pat, n, re.I) for n in bios or [])]
        if missing:
            out.append(f"  {title}: its emulator also needs {', '.join(missing)} in bios{'' if 'blueMSX' in missing[0] else ', from your own console'}. "
                       + ('This card has no bios folder: it goes on the first card.' if bios is None and device == 'BananaOS' else 'Not there yet.'))
    if device == 'Knulli':   # it makes a folder for every system the handheld can run, with a file in each
        folders = {(s[device], s['Source']) for s in layout if s['Name'] in names} | {(BY_TYPE[device][n][t], SPLIT_NAMES[t]) for n in BY_TYPE[device] for t in BY_TYPE[device][n] if t in split}
        if srv:
            known = srv.have
            have = {'/'.join(p.lower().split('/')[:2]) for p in srv.look({'roms/nes', 'roms/gb'} | {f for f, _ in folders})}
            srv.have = known
        else:
            have = {'roms/' + n.lower() for n in (os.listdir(os.path.join(dest, 'roms')) if os.path.isdir(os.path.join(dest, 'roms')) else [])}
        if not have & {'roms/nes', 'roms/gb'}:
            out.append('  Knulli has not made its folders there yet. Start the handheld with this card once first, so it does; the games can go on now as well.')
        else:
            none = sorted(name for f, name in folders if f not in have)
            if none:
                out.append(f"  No folder there yet for {', '.join(none)}: Knulli makes one for each system a handheld can run, so this one probably can't.")
        if any(j['System'] == 'PCECD' and j['To'].lower().endswith('.m3u') for j in jobs):
            out.append('  TurboGrafx-CD games on several discs are listed by disc.')
    elif any(j['Kind'] == 'disc' and j['To'].lower().endswith('.m3u') for j in jobs):
        out.append('  Games on several discs: BananaOS also lists each disc. Start the entry without a disc number to be able to swap discs.' if device == 'BananaOS' else
                   '  Games on several discs: AmberELEC also lists each disc. Start the entry without a disc number to be able to swap discs. Saturn games are listed only by disc.')
    if device in ('AmberELEC', 'Knulli') and any(j['Kind'] == 'art' for j in jobs):
        out.append(f'  Box art: {device} shows it after a restart, or after Update gamelists in its game settings.')
        if device == 'Knulli':
            out.append('  Small box art there? That is up to the theme. In some, User Interface Settings > Theme Configuration > Game Metadata: Off makes it bigger.')
    return out


def in_words(size):
    return f'{size / 2**30:,.1f} GB' if size >= 2 ** 30 else f'{max(1, round(size / 2**20)):,} MB'


TABLE = 79   # letters: what fits in the Log tab, and in a plain screen of 80


def table(layout, jobs, todo, all_of, folder):
    """What goes to the device, one line for each system: how many games it had, how many are new, both together, the new
    pictures, and how many stay off."""
    is_game, rows = lambda j: j['Kind'] not in NOT_GAMES, []
    for s in layout:
        g = [j for j in jobs if j['System'] == s['Name']]
        new = [j for j in todo if j['System'] == s['Name']]
        if g:
            games, fresh = sum(map(is_game, g)), sum(map(is_game, new))
            rows.append([s['Name'], games - fresh, fresh, games, sum(j['Kind'] in ('art', 'extra') and not j.get('Disc') for j in new), max(0, all_of.get(s['Name'], games) - games), folder(s)])
    if not rows:
        return []
    heads, last = ['System', 'Had', 'New Games', 'Total', 'Art', 'Left', 'Location'], []
    if len(rows) > 1:
        last = [['TOTAL'] + [sum(r[i] for r in rows) for i in range(1, 6)] + ['']]
    show = [[r[0]] + [f'{n:,}' if n else '-' for n in r[1:6]] + [r[6]] for r in rows + last]
    digits = [max(len(r[i]) for r in show) for i in range(7)]
    wide = [max(len(r[i]) for r in show + [heads]) for i in range(7)]
    wide[:6] = [w + (w - len(h)) % 2 for h, w in zip(heads, wide[:6])]   # (so that the heading can be exactly in the middle)
    if sum(wide) + 3 * 7 + 1 > TABLE and len({r[6].split('/')[0] for r in rows}) == 1 and all('/' in r[6] for r in rows):   # (roms/nes, roms/snes...: too long, so said once)
        heads[6] = f"In {rows[0][6].split('/')[0]}/"
        for r in show[:len(rows)]:
            r[6] = r[6].split('/', 1)[1]
        wide[6] = max(len(r[6]) for r in show + [heads])
    wide[6] = max(len(heads[6]), min(wide[6], TABLE - sum(wide[:6]) - 3 * 7 - 1))
    wide[6] += (wide[6] - len(heads[6])) % 2 if sum(wide) + 3 * 7 + 1 < TABLE else 0
    row = lambda r: '\u2502 ' + ' \u2502 '.join([r[0].ljust(wide[0])] + [x.rjust(d).center(w) for x, d, w in zip(r[1:6], digits[1:6], wide[1:6])]   # (in the middle as a group, the digits under each other)
                                                    + [(r[6] if len(r[6]) <= wide[6] else r[6][:wide[6] - 3] + '...').ljust(wide[6])]) + ' \u2502'
    heads = [h.center(w) for h, w in zip(heads, wide)]
    edge = lambda x: x[0] + x[1].join('\u2500' * (w + 2) for w in wide) + x[2]
    out = [edge('\u250c\u252c\u2510'), row(heads), edge('\u251c\u253c\u2524')] + [row(r) for r in show[:len(rows)]]
    if last:
        out += [edge('\u251c\u253c\u2524'), row(show[-1])]
    out.append(edge('\u2514\u2534\u2518'))
    try:
        '\n'.join(out).encode(getattr(sys.stdout, 'encoding', None) or 'ascii')
    except (UnicodeEncodeError, LookupError):   # (a screen that only knows plain letters)
        out = [re.sub('[\u250c-\u253c]', '+', x.replace('\u2500', '-').replace('\u2502', '|')) for x in out]
    return out


def ra_path(root, rel):
    """A path as RetroArch will see it: root (the destination, or --retroarch-path) joined with rel."""
    if root.startswith('/'):
        return root.rstrip('/') + '/' + rel.replace('\\', '/')
    return root.rstrip('\\/') + '\\' + rel.replace('/', '\\')


def write_playlist(path, name, items, ours):
    """Writes a RetroArch playlist (JSON): our games, plus any entries already there that are not under ours."""
    keep = []
    if os.path.exists(path):
        try:
            with open(path, encoding='utf-8') as f:
                old = json.load(f)
            keep = [i for i in old.get('items', []) if not str(i.get('path', '')).lower().startswith(ours.lower())]
        except (OSError, ValueError):
            shutil.copyfile(path, path + '.old')
            warn(f'  {leaf(path)} could not be read as a playlist; saved as {leaf(path)}.old and replaced')
    data = {'version': '1.5', 'default_core_path': '', 'default_core_name': '', 'label_display_mode': 0,
            'right_thumbnail_mode': 0, 'left_thumbnail_mode': 0, 'sort_mode': 0,
            'items': keep + [{'path': p, 'label': label, 'core_path': 'DETECT', 'core_name': 'DETECT',
                              'crc32': 'DETECT', 'db_name': name + '.lpl'} for p, label in items]}
    C.mkdir(os.path.dirname(path))
    with open(path + '.part', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    C.replace(path + '.part', path)


def picked_but_off(source, device, on, gets=lambda s: True, folder='', ticked=None):
    """[(system, how many games are ticked for the device)] of the systems it doesn't get (on: those it does), though games were picked there.
    gets(system): whether that kind of device has a place for it; folder: only the systems kept in that folder; ticked: its picks, when they
    are known already."""
    out, read = [], {}
    for s in LAYOUT:
        if s['Name'] in on or folder and s['Source'].split('/')[0].lower() != folder.lower() or not gets(s):
            continue
        d, prefix = P.device_folder(source, s['Source'])
        if d not in read:
            read[d] = P.ticked(d, device) if ticked is None else ticked
        n = sum(f.lower().startswith(prefix.lower()) and (not s.get('Filter') or bool(s['Filter'](leaf(f)))) for f in read[d])
        if n:
            out.append((s['Name'], n))
    return out


# The arcade machines Flycast runs: each name in an export, and in words
FLYCAST = {'ATOMISWAVE': 'Atomiswave', 'NAOMI': 'Naomi', 'NAOMI2': 'Naomi 2'}


def is_flycast_bios(name):
    from . import naomi_sets as NS
    return name.lower().endswith('.zip') and name[:-4].lower() in {'awbios', *NS.BIOS}


def bios_of_sets(sets):
    """{BIOS set: how many of these arcade sets need it}, for Flycast's machines."""
    from . import flycast_sets as FS
    from . import naomi_sets as NS
    out = {}
    for bios in [FS.BIOS[0] for x in FS.ATOMISWAVE if x[0] in sets] + [x[6] for x in NS.NAOMI + NS.NAOMI2 if x[0] in sets]:
        out[bios] = out.get(bios, 0) + 1
    return out


def naomi_discs(s, f):
    """The disc of an arcade game, in the folder with its zip's name (Naomi GD-ROM games), or []."""
    if not s.get('Arcade') or not s['Name'].startswith('NAOMI'):
        return []
    from .clean_arcade import discs_of
    return discs_of(f)


def arcade_titles(source):
    """Arcade set name -> (full title, genre), from the Arcade folder's report (empty when there is none)."""
    out = {}
    report = os.path.join(source, 'Arcade', '_cleanup report.csv')
    if os.path.exists(report):
        for r in C.read_csv(report):
            if r.get('Action') == 'kept' and r.get('Set'):
                out[r['Set'].lower()] = (r.get('Title') or r.get('Game') or r['Set'], r.get('Genre', ''))
    return out


def label_of(s, path, titles):
    """A game's name in a playlist: its file name, or for an arcade set its full title."""
    base = os.path.splitext(leaf(path))[0]
    return titles.get(base.lower(), (base, ''))[0] if s.get('Arcade') else base


def write_onion_gamelist(folder, jobs, titles, there=os.path.exists, gone=(), others=()):
    """Onion's miyoogamelist.xml for an arcade folder: full names for our sets; other entries already there are kept, but not those of
    games removed (gone: './name.zip', lower case). others: games of your own there, which would not show if the list left them out."""
    from xml.sax.saxutils import escape
    path = os.path.join(folder, 'miyoogamelist.xml')
    ours = {}
    for j in jobs:
        several = j['Kind'] == 'disc'   # (a PICO-8 game of several carts, in a folder with its name)
        base = os.path.basename(os.path.dirname(j['To'])) if several else os.path.splitext(leaf(j['To']))[0]
        title, genre = titles.get(base.lower(), (base, ''))
        if genre != 'BIOS':
            ours['./' + (f'{base}/' if several else '') + leaf(j['To'])] = (title if j['System'] == 'PICO8' else re.sub(r'\s*\([^)]*\)\s*$', '', title) or title, base)
    keep = []
    if os.path.exists(path):
        with open(path, encoding='utf-8', errors='replace') as f:
            for m in re.finditer(r'<game>.*?</game>', f.read(), re.S):
                p = re.search(r'<path>(.*?)</path>', m.group(0))
                if p and p.group(1) not in ours and html.unescape(p.group(1)).lower() not in gone:
                    keep.append(m.group(0))
    lines = ['<?xml version="1.0"?>', '<gameList>'] + ['\t' + k for k in keep]
    listed = {html.unescape(re.search(r'<path>(.*?)</path>', k).group(1)).lower() for k in keep} | {p.lower() for p in ours} | set(gone)
    ours.update({'./' + n: (os.path.splitext(n)[0], os.path.splitext(n)[0]) for n in others if f'./{n}'.lower() not in listed})
    for p, (name, base) in sorted(ours.items(), key=lambda x: x[1][0].upper()):
        img = f'\n\t\t<image>./Imgs/{escape(base)}.png</image>' if there(os.path.join(folder, 'Imgs', base + '.png')) else ''
        lines.append(f'\t<game>\n\t\t<path>{escape(p)}</path>\n\t\t<name>{escape(name)}</name>{img}\n\t</game>')
    lines.append('</gameList>')
    with open(path + '.part', 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    C.replace(path + '.part', path)


def generic_profile(a, dest, chdman, layout, look=None):
    """Generic: the saved profile to use, or the detected layout (asked about, then saved). None when cancelled."""
    if a.profile:
        prof = profile_for(name=a.profile)
        if not prof:
            names = ', '.join(p['Name'] for p in read_profiles()) or 'none yet'
            raise SystemExit(f"No export profile named '{a.profile}'. Saved profiles: {names}")
        say(f"Using your export profile '{prof['Name']}'")
        return prof
    saved = None if a.save_profile else profile_for(dest=dest)
    if saved:
        if a.detect_only:
            return dict(saved, Saved=True)
        say(f"Using your export profile '{saved['Name']}' (saved for {dest}; --profile picks another)")
        return saved
    prof = dict(detect(look or dest, chdman), Destination=dest)
    name = a.save_profile or default_profile_name(dest)
    if a.detect_only:
        return dict(prof, Name=name, Saved=False)
    say('')
    for line in describe(prof, layout):
        say(line)
    if a.plan:
        return prof
    if not a.no_prompt and not a.save_profile:
        need = 'A Generic export asks first: run it in a terminal, or add --no-prompt (go with what is shown above) or --profile NAME.'
        if not sys.stdin.isatty():
            raise SystemExit(need)
        try:
            if input('Go ahead? [Y/n] ').strip().lower().startswith('n'):
                say('Cancelled: nothing was copied.')
                return None
            name = input(f'Name for these choices, to use them again (Enter for "{name}"): ').strip() or name
        except EOFError:
            raise SystemExit('\n' + need)
    prof.update(Name=name, Created=datetime.date.today().isoformat())
    save_profile(prof)
    say(f"Saved as export profile '{name}' ({PROFILES_FILE}): later exports to {dest} use it without asking.")
    return prof


def add_parser(sub):
    p = sub.add_parser('export', help="Copy the collection to a handheld's SD card, or for RetroArch, RetroPie or Batocera.",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--destination', help="The SD card (drive or folder); for RetroArch, its folder (where playlists/ is).")
    p.add_argument('--device', type=device_name, help='Onion, Pocket, MustardOS (muOS), BananaOS, AmberELEC, Knulli, Android, EmuDeck or RetroDECK (a Steam Deck), RetroArch, RetroPie, Batocera or Generic (any other layout).')
    p.add_argument('--device-profile', metavar='NAME', help='A saved device: its kind, destination, hacks and art settings, and its own game '
                   'picks. Options given as well win.')
    p.add_argument('--save-device', metavar='NAME', help='Save this export (device, destination, --retroarch-path, --hacks, --no-art) as a '
                   'device with this name, to use later with --device-profile.')
    p.add_argument('--list-devices', action='store_true', help='List the saved devices and stop.')
    p.add_argument('--retroarch-path', help='RetroArch: where it will see --destination, if not at the same path (paths in the playlists).')
    p.add_argument('--source', help='The collection (default: the usual one).')
    p.add_argument('--only', action='append', default=[], help='Systems: ' + ' '.join(l['Name'] for l in LAYOUT) + ' (MD = Mega Drive / Genesis)')
    p.add_argument('--hacks', choices=HACKS, help='The hacks that go along: added (the ROM hacks you added yourself), folder (those in the Hacks folders), '
                   'all (both; the default) or none. Kept with --save-device.')
    p.add_argument('--no-hacks', dest='hacks', action='store_const', const='none', help='Leave out all hacks: the same as --hacks none.')
    p.add_argument('--games-list', action='store_true', help='Copies nothing: lists what is on the device, what is not copied yet, what is left out '
                   'and why, and what only the device has.')
    p.add_argument('--all-games', action='store_true', help="Copy every game, also where a system's _export picks.csv (the games you picked "
                   'in the window) leaves some out.')
    C.add_region_args(p)
    p.add_argument('--leave-out', action='append', metavar='KINDS', help='Kinds of games this device does not get, whatever your collection holds: '
                   + ', '.join(R.KINDS) + '; all: every category (not regions). regions: games released in none of your regions (--region-order, else those ticked in the window). Your always-keep list stays. none: nothing left out, also when the saved device does.')
    p.add_argument('--device-only', action='append', metavar='SYSTEMS', help="The systems this device gets, as --only names them (all: every one); "
                   'kept with --save-device, and used within --only.')
    p.add_argument('--top', metavar='N', help='Only the best-rated N games of each system you have (needs internet; 0: all). For some systems only: PS1=50,SAT=25, or '
                   'discs=50 (every disc system); the others go whole, or give them a number too: 200,discs=50.')
    p.add_argument('--no-art', action='store_true', help='Leave out box art (Onion, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, Generic).')
    p.add_argument('--themes', metavar='FOLDER', help="Also send the themes you downloaded into this folder that fit the device (Onion, MustardOS, BananaOS, AmberELEC, Knulli, "
                   'Batocera, EmuDeck, RetroDECK). None that is there is replaced. none: no themes, also when the saved device has a folder. Kept with --save-device.')
    p.add_argument('--manuals', metavar='FOLDER', help="Also send your own instruction manuals in this folder (.pdf, and what else the device opens), each with the game it is for (Onion, MustardOS, "
                   'AmberELEC, Knulli, Batocera, Android with ES-DE, EmuDeck, RetroDECK). None that is there is replaced. See romtools manuals. none: no manuals, also when the saved device has a folder. Kept with --save-device.')
    p.add_argument('--profile', '--profile-name', dest='profile', help='Generic: use this saved export profile.')
    p.add_argument('--save-profile', metavar='NAME', help="Generic: don't ask; save what it finds as a profile with this name.")
    p.add_argument('--no-prompt', action='store_true', help="Generic: don't ask; go with the best guess (saved as a profile for next time).")
    p.add_argument('--detect-only', action='store_true', help=argparse.SUPPRESS)   # the window: prints the plan as JSON
    p.add_argument('--exact', action='store_true', default=None, help='Exact copy: before copying, lists the games on the device that it no longer gets (left out, '
                   'or unticked since) and asks to remove them there. They stay in your collection; games only the device has are never removed this way. '
                   'With --plan: only lists them. Kept with --save-device.')
    p.add_argument('--no-exact', dest='exact', action='store_false', help='Removes nothing, also when the saved device is an exact copy.')
    p.add_argument('--yes', action='store_true', help="--exact: don't ask, remove them.")
    p.add_argument('--remove-list', help=argparse.SUPPRESS)   # the window: the games ticked there
    p.add_argument('--send-list', help=argparse.SUPPRESS)   # the window: exactly the games ticked there, whatever the rules and picks say
    p.add_argument('--no-copy', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--force', action='store_true', help='Copy everything again, even files already there.')
    p.add_argument('--plan', action='store_true', help='Only show what would be copied.')
    p.set_defaults(func=run)
    return p


def run(a):
    if a.list_devices:
        devices = read_devices()
        if not devices:
            say(f'No saved devices yet ({DEVICES_FILE}). Save one with --save-device NAME.')
        for d in devices:
            t = R.Top(d.get('Top'), d.get('TopBy'))
            layout = f" ({d['Layout']})" if d.get('Layout') else ''
            say(f"  {d['Name']}: {d['Device']}{layout} at {d['Destination']}" + {'all': '', 'none': ', no hacks', 'added': ', only the hacks you added', 'folder': ', only the hacks of the Hacks folders'}[hacks_of(d)]
                + (', no cover art' if d.get('NoArt') else '') + (', with themes' if d.get('Themes') else '') + (', with manuals' if d.get('Manuals') else '') + (', exact copy' if d.get('Exact') else '') + (f"; only {', '.join(d['Systems'])}" if d.get('Systems') else '')
                + (f"; leaves out {', '.join(d['LeaveOut'])}" if d.get('LeaveOut') else '') + (f'; {t.words()}' if t else ''))
        return 0
    a.device_systems = []
    if apply_device(a):
        say(f"Device '{a.device_profile}': {a.device} at {a.destination}")
    a.themes = None if not a.themes or a.themes.lower() == 'none' else os.path.abspath(a.themes)
    a.manuals = None if not a.manuals or a.manuals.lower() == 'none' else os.path.abspath(a.manuals)
    if not a.destination or not a.device:
        raise SystemExit('Say where to copy to: --destination and --device, or --device-profile NAME (a saved device).')
    if a.device_only is not None:
        a.device_systems = [x.upper() for x in C.split_list(a.device_only) if x.lower() != 'all']
        bad = [x for x in a.device_systems if x not in [s['Name'] for s in LAYOUT]]
        if bad:
            raise SystemExit(f"--device-only: unknown system '{bad[0]}'. Use: {', '.join(s['Name'] for s in LAYOUT)}")
    kinds, top = R.parse(a.leave_out), R.parse_top(a.top)
    source = C.require_target(a.source, announce=False)
    if a.region or a.region_order:
        C.apply_region_options(a)
    else:
        C.O.region_order = C.gui_regions()
    layout = LAYOUT
    only = C.split_list(a.only)
    if only:
        names = [l['Name'] for l in LAYOUT]
        for o in only:
            if o.upper() not in names:
                raise SystemExit(f"--only: unknown system '{o}'. Use: {', '.join(names)}")
        layout = [l for l in LAYOUT if l['Name'] in [o.upper() for o in only]]
    if a.device_systems:   # (the saved device's own, within --only)
        layout = [l for l in layout if l['Name'] in a.device_systems]
        if not layout:
            say(f"Nothing to export: {a.device_profile or 'this device'} takes only {', '.join(a.device_systems)}.")
            return 0
    if not os.path.isdir(source):
        raise SystemExit(f'Folder to copy from not found: {source}')
    srv = None
    if S.is_server(a.destination):
        srv = S.Server(a.destination)
        try:
            if a.device in DK.KINDS:
                srv.settle(a.device)
            return export(a, source, layout, srv, kinds, top)
        finally:
            srv.close()
    if not os.path.isdir(a.destination):
        raise SystemExit(f'Destination not found: {a.destination} (is the card attached?)' + (' ' + DK.WINDOWS if a.device in DK.KINDS and C.IS_WINDOWS else ''))
    if a.device in DK.KINDS:
        a.destination = DK.local(a.destination, a.device)
    own = {'MustardOS': 'MUOS', 'BananaOS': 'banana', 'Knulli': 'bios', 'Android': 'Android'}.get(a.device)
    if own:   # its ROMS folder picked instead of the card itself: the card is meant
        picked = os.path.abspath(a.destination).rstrip('\\/')
        card = os.path.dirname(picked)
        if leaf(picked).lower() == 'roms' and os.path.isdir(os.path.join(card, own)):
            say(f'  {picked} is the games folder of a {a.device} card, so the export goes to the card itself: {card}')
            a.destination = card
    return export(a, source, layout, None, kinds, top)


def export(a, source, layout, srv, kinds, top, ready=None):
    """The copy itself; srv: the server it goes to (export_server), dest then being the folder its files are made in. ready: Generic's
    profile, when it was settled already."""
    given = layout
    dest = srv.stage if srv else os.path.abspath(a.destination)
    shown = srv.label if srv else dest
    from .chdman import find
    chdman = find()
    prof = None
    if ready:
        prof = ready
    elif a.device == 'Generic':
        if srv:   # its folders and file names, looked at as a local folder; the profile is remembered for the server
            look = srv.skeleton()
            try:
                prof = generic_profile(a, a.destination, chdman, layout, look)
            finally:
                shutil.rmtree(look, ignore_errors=True)
        else:
            prof = generic_profile(a, dest, chdman, layout)
        if prof is None:
            return 1
        if a.detect_only:
            print('PLAN-JSON ' + json.dumps(dict(prof, Lines=describe(prof, layout))), flush=True)
            return 0
    if prof and prof['Discs'] == 'folder':
        chdman = None
    if a.save_device:
        layout_name = (prof or {}).get('Name', '') if a.device == 'Generic' else ''
        d = save_device({'Name': a.save_device, 'Device': a.device, 'Layout': layout_name, 'Destination': a.destination if srv else dest,
                         'RetroArchPath': a.retroarch_path or '', 'Hacks': a.hacks or 'all', 'NoArt': bool(a.no_art), 'Themes': a.themes or '', 'Manuals': a.manuals or '', 'Exact': bool(a.exact),
                         'Systems': a.device_systems or ([s['Name'] for s in layout] if C.split_list(a.only) else []), 'LeaveOut': kinds, 'Top': top.base, 'TopBy': top.by})
        a.device_profile = d['Name']
        say(f"Saved as device '{d['Name']}' ({DEVICES_FILE}): later, --device-profile \"{d['Name']}\" exports the same way, "
            'with its own game picks.')

    gone = set()
    if (a.exact or a.remove_list) and not a.games_list:
        gone = exact_copy(a, dest, srv, lambda b: export(b, source, given, srv, kinds, top, prof))

    ra_root = a.retroarch_path or (srv.path if srv else dest)
    if srv and a.device == 'RetroArch' and not ra_root.startswith('/'):
        raise SystemExit('RetroArch on a server: say where it sees that folder there, with --retroarch-path (for example /storage/emulated/0/RetroArch).')
    if a.device == 'Pocket' and any(s['Name'] == 'PS1' for s in layout):
        if srv:
            list(srv.look({os.path.dirname(PSX_CORE), os.path.dirname(PLAYSTATION_CORE)}))
        psx, playstation = ((srv.size(os.path.join(dest, *c.split('/'))) is not None) if srv else os.path.exists(os.path.join(dest, *c.split('/')))
                            for c in (PSX_CORE, PLAYSTATION_CORE))
        if psx and not playstation:
            say("  PlayStation: the card has akoaysigod's core, so games go to its folder, Assets/psx/common")
            layout = [dict(s, Pocket='Assets/psx/common') if s['Name'] == 'PS1' else s for s in layout]
    if a.device == 'Pocket' and any(s['Name'] == 'MSX' for s in layout):   # the MSX2 core plays both
        if srv:
            list(srv.look({os.path.dirname(MSX_CORE), os.path.dirname(MSX2_CORE)}))
        msx, msx2 = ((srv.size(os.path.join(dest, *c.split('/'))) is not None) if srv else os.path.exists(os.path.join(dest, *c.split('/')))
                     for c in (MSX_CORE, MSX2_CORE))
        if msx2 and not msx:
            say('  MSX: the card has only the MSX2 core, which plays both, so all games go to its folder, Assets/msx2/common')
            layout = [dict(s, Pocket='Assets/msx2/common') if s['Name'] == 'MSX' else s for s in layout]
    muos_bios, muos_art, art_seen = None, True, set()
    if a.device == 'MustardOS':
        layout, muos_bios, muos_art = muos_card(dest, srv, layout)
    if a.device == 'Android':
        android_card(dest, srv)
    if a.device in DK.KINDS:
        layout, deck_bios = DK.card(dest, srv, layout, a.device)
    card_bios, split = games_card(a.device, dest, srv) if a.device in CARD_BIOS else None, set()
    apart = []   # what goes to a second folder of its system
    lists = {}   # AmberELEC, Knulli: a system's folder -> its games with a picture, for its gamelist.xml
    tagged = {}   # the same of their manuals (Batocera's too)
    titles = arcade_titles(source)
    # One job per file: Kind = copy | unzip | disc | art; From; To; Size (estimate)
    jobs, chosen = [], {}
    sizes = Sizes()   # (as they are before the copy)
    types = RomTypes(sizes)
    none = []   # not in the collection
    told, unticked, all_of = {}, 0, {}   # what was left out, for the table below; the games of each system before that
    exactly = None
    if a.send_list and not a.games_list:
        with open(a.send_list, encoding='utf-8') as f:
            exactly = {x.lower() for x in json.load(f)['Files']}
    everything, info, always = {}, {}, set()   # --games-list: what is known of each file; the files this device always gets
    for s in layout:
        target = target_of(s, a.device, prof)
        src_dir = os.path.join(source, *s['Source'].split('/'))
        if not target:
            say(f"  {s['Name']}: skipped, {a.device} has no folder for it")
            continue
        if not os.path.isdir(src_dir):
            none.append(s['Name'])
            continue
        if a.games_list:
            say(f"  Step: {s['Name']} in your collection")
        files, hacks, unsent, out_kinds = [], set(), set(), {'none': ('added', 'folder'), 'added': ('folder',), 'folder': ('added',)}.get(a.hacks, ())
        for r, dirs, fs in os.walk(src_dir):
            rel_dir = os.path.relpath(r, src_dir)
            first = rel_dir.split(os.sep)[0]
            if first in ('Cover Art', 'samples'):
                dirs[:] = []
                continue
            dirs.sort(key=str.upper)
            # (hacks: those of the Hacks folder, and the ROM hacks add-hacks patched into the system folder itself, and MSU-1 hacks' own folders)
            patched = hack_files(r) if out_kinds or a.games_list else set()
            if r == src_dir:
                own = {f.split('/')[0] for f in patched if '/' in f}
            here = [os.path.join(r, f) for f in sorted(fs, key=str.upper) if not f.startswith('_')]
            if s.get('Arcade'):   # (a Naomi game's disc goes with its zip)
                here = [f for f in here if not f.lower().endswith('.chd')]
            files += here
            for f in here:
                kind = 'added' if first.lower() in own or leaf(f).lower() in patched else 'folder' if first.lower() == 'hacks' else ''
                if kind:
                    hacks.add(f)
                    if kind in out_kinds:
                        unsent.add(f)
        if s.get('Filter'):
            files = [f for f in files if s['Filter'](leaf(f))]
        pick_dir, prefix = P.device_folder(source, s['Source'])
        keep, mine = P.read_always(pick_dir, a.device_profile), set()
        if keep:
            mine = {f for f in files if (prefix + os.path.relpath(f, src_dir).replace(os.sep, '/')).lower() in keep}
            always |= mine
        if a.games_list:
            for f in files:
                info[f] = {'Hack': f in hacks, 'Picked': True, 'Rule': 'hack' if f in unsent else '', 'Always': f in mine, 'Cant': ''}
            whole = files
        all_of[s['Name']] = len(files)
        if exactly is not None:
            whole_dir = os.path.basename(pick_dir)
            files = [f for f in files if f"{whole_dir}/{prefix}{os.path.relpath(f, src_dir)}".replace(os.sep, '/').lower() in exactly]
        elif unsent:
            files = [f for f in files if f not in unsent or f in mine]
            all_of[s['Name']] = len(files)
        takes = s.get('Takes', {}).get(a.device)
        if takes:
            files, cant = split_takes(files, takes, types.of(files, s['Name']))
            if cant and a.games_list:
                for f in cant:
                    info[f]['Cant'] = f"Its emulator there can't load it (only {', '.join(sorted(takes))})"
            elif cant:
                names = [os.path.splitext(leaf(f))[0] for f in cant]
                warn(f"{s['Name']}: {C.many(len(cant), 'game')} left out for {a.device}, as its emulator loads only "
                     f"{', '.join(sorted(takes))}: {', '.join(names[:10])}" + (f' and {len(names) - 10} more' if len(names) > 10 else ''))
        if a.device == 'Pocket' and s.get('Disc'):
            if a.games_list:
                for f in files:
                    if not f.lower().endswith('.zip'):
                        info[f]['Cant'] = "Its cores load only .cue and .bin, not .chd"
            cant = [] if a.games_list else [os.path.splitext(leaf(f))[0] for f in files if not f.lower().endswith('.zip')]
            files = [f for f in files if f.lower().endswith('.zip')]
            if cant:
                warn(f"{s['Name']}: {len(cant)} games left out for Pocket, as its cores load only .cue and .bin (not .chd): "
                     f"{', '.join(cant[:10])}" + (f' and {len(cant) - 10} more' if len(cant) > 10 else ''))
        picks = None if a.all_games or exactly is not None else P.read_picks(pick_dir, a.device_profile)
        if picks is not None:
            before = len(files)
            files = [f for f in files if P.picked(picks, prefix + os.path.relpath(f, src_dir))]
            if a.games_list:
                for f in whole:
                    info[f]['Picked'] = P.picked(picks, prefix + os.path.relpath(f, src_dir))
            used = P.picks_file(a.device_profile)
            used = used if os.path.exists(os.path.join(pick_dir, used)) else P.PICKS_FILE
            unticked += before - len(files)
            if a.games_list:
                say(f"  {s['Name']}: {len(files)} of {before} games picked ({used}; --all-games ignores it)")
        chosen[s['Name']] = (src_dir, files)
        if a.games_list:
            everything[s['Name']] = (src_dir, whole)
    if none:
        say(f"  Not in your collection: {', '.join(none)}" if len(none) < len(layout) else f'  None of these systems is in your collection ({source})')
    reasons = {}
    if a.games_list:   # (the ones unticked don't count for the best N; their rules are worked out apart)
        took, known = {f for _, fs in chosen.values() for f in fs}, {}
        R.choose(source, {n: (d, [f for f in fs if f not in took]) for n, (d, fs) in everything.items()}, kinds, 0, always, reasons, quiet=True, known=known)
        R.choose(source, chosen, kinds, top, always, reasons, known=known)
        for f, why in reasons.items():
            info[f]['Rule'] = info[f]['Rule'] or why
        chosen = everything
    elif exactly is None:
        say('  Looking which games this device gets...')
        chosen = R.choose(source, chosen, kinds, top, always, told=told)

    # Onion shows Roms/<system>/Imgs/<game>.png; RetroArch thumbnails/<playlist>/Named_Boxarts/<label>.png
    art_dir = 'Imgs' if a.device == 'Onion' else (prof or {}).get('Art')
    has_art = bool(art_dir) or a.device in ('RetroArch', 'MustardOS', 'Android') or a.device in CARD_BIOS or a.device in DK.KINDS

    def beside(s, j, kind, ext):
        """Where MustardOS and ES-DE keep a picture or manual of a game: in a folder for that kind."""
        if a.device == 'MustardOS':   # by the name muOS lists: the file's, or the game's own folder's
            shows = leaf(j['To'] if j['Kind'] == 'copy' or j['Mode'] != 'folder' else os.path.dirname(j['To']) + '.x')
            return os.path.join(dest, 'MUOS', 'info', 'catalogue', MUOS[s['Name']][1], kind, os.path.splitext(shows)[0] + ext)
        # ES-DE: by the file listed, in a folder of its own that has the systems' names
        roms, media = ('roms', DK.MEDIA[a.device]) if a.device in DK.KINDS else ('ROMs', 'ES-DE/downloaded_media')
        folder, below = os.path.relpath(j['Dir'], os.path.join(dest, roms)), os.path.relpath(os.path.dirname(j['To']), j['Dir'])
        return os.path.normpath(os.path.join(dest, *media.split('/'), folder, kind, below, stem_of(j) + ext))

    def stem_of(j):
        return leaf(j['To']) if j['Kind'] == 'unzip' else os.path.splitext(leaf(j['To']))[0]

    def manual_to(s, j, book):
        """Where a game's manual goes."""
        ext = os.path.splitext(book)[1].lower()
        if a.device == 'Onion':
            return os.path.join(j['Dir'], 'Manuals', stem_of(j) + ext)
        if a.device in ('AmberELEC', 'Knulli', 'Batocera'):   # (as its own scraper names them; the game list points to it)
            return os.path.join(j['Dir'], 'manuals', stem_of(j) + '-manual' + ext)
        return beside(s, j, 'manual' if a.device == 'MustardOS' else 'manuals', ext)

    books = None
    if a.manuals:
        from .manuals import Going
        books = Going(a.manuals, a.device, source)

    def art_to(s, j):
        """Where a game's picture goes."""
        if a.device in ('MustardOS', 'Android') or a.device in DK.KINDS:
            return beside(s, j, 'box' if a.device == 'MustardOS' else 'covers', '.png')
        if a.device in CARD_BIOS:   # by the name of the file listed, in the system's folder (also for games deeper in it)
            return os.path.join(j['Dir'], *(('media', 'box') if a.device == 'BananaOS' else ('images',)), os.path.splitext(leaf(j['To']))[0] + '.png')
        return (os.path.join(j['Dir'], art_dir, leaf(j['Pic'])) if art_dir else
                os.path.join(dest, 'thumbnails', s['Playlist'], 'Named_Boxarts', art_label(label_of(s, j['From'], titles)) + '.png'))

    for s in [s for s in layout if s['Name'] in chosen]:
        src_dir, files = chosen[s['Name']]
        main_dir = os.path.join(dest, *target_of(s, a.device, prof).split('/'))
        by_type, moved = BY_TYPE.get(a.device, {}).get(s['Name'], {}), {}
        if a.games_list:   # (no need to look inside each zip: the device shows which of its folders a game is in, see below)
            by_type = {}
        inside = types.of(files, s['Name']) if by_type else {}
        for f in files:
            rel = os.path.relpath(f, src_dir)
            out_dir, kind = main_dir, inside.get(f, '')
            if kind in by_type:
                out_dir = os.path.join(dest, *by_type[kind].split('/'))
                moved[kind] = moved.get(kind, 0) + 1
            size = sizes.of(f) or 0
            if s.get('Disc') and f.lower().endswith('.zip'):
                try:
                    out = os.path.join(out_dir, os.path.dirname(rel))
                    to, mode = pocket_disc_plan(f, out) if a.device == 'Pocket' else disc_plan(f, out, chdman)
                    room = disc_size(f, mode, size)
                    other = None if a.device == 'Pocket' or mode not in ('chd', 'folder') or not any(re.search(r'\.(cue|gdi)$', n, re.I) for n, _ in in_zip(f)) \
                        else disc_plan(f, out, None if mode == 'chd' else 'chdman')
                except (OSError, ValueError, zipfile.BadZipFile) as e:
                    if a.games_list:
                        info[f]['Cant'] = str(e)[:1].upper() + str(e)[1:]
                    else:
                        warn(f'{f}: {e}')
                    continue
                jobs.append({'System': s['Name'], 'Kind': 'disc', 'From': f, 'To': to, 'Out': os.path.join(out_dir, os.path.dirname(rel)),
                             'Mode': mode, 'Size': room, 'Other': other})
            elif s['Name'] == 'PICO8' and f.lower().endswith('.zip'):   # (a game of several carts: in a folder of its own)
                if a.device == 'Pocket':
                    why = "a game of several carts, which the Pocket's core for PICO-8 can't play"
                    if a.games_list:
                        info[f]['Cant'] = why[:1].upper() + why[1:]
                    else:
                        warn(f'{leaf(f)}: {why}')
                    continue
                out = os.path.join(out_dir, os.path.dirname(rel))
                jobs.append({'System': s['Name'], 'Kind': 'disc', 'From': f, 'To': os.path.join(out, os.path.splitext(leaf(f))[0], first_cart(f)), 'Out': out, 'Mode': 'folder',
                             'Size': size * 2, 'Other': None})
            elif not s.get('Arcade') and f.lower().endswith('.zip') and (a.device == 'Pocket' or s['Name'] in UNZIPS.get(a.device, ()) or (prof and prof['Unzip'])):
                # name decided when unzipping; estimate size as twice the zip
                jobs.append({'System': s['Name'], 'Kind': 'unzip', 'From': f, 'To': os.path.join(out_dir, os.path.splitext(rel)[0]), 'Size': size * 2})
            elif a.device == 'Pocket' and s['Name'] in POCKET_CONVERTS and ROM_EXT.search(f):   # kept unpacked: may still need converting
                jobs.append({'System': s['Name'], 'Kind': 'unzip', 'From': f, 'To': os.path.join(out_dir, os.path.splitext(rel)[0]), 'Size': size})
            else:
                jobs.append({'System': s['Name'], 'Kind': 'copy', 'From': f, 'To': os.path.join(out_dir, rel), 'Size': size})
            jobs[-1].update(Pic=os.path.join(src_dir, 'Cover Art', os.path.splitext(rel)[0] + '.png'), Dir=out_dir)
            discs = naomi_discs(s, f)
            if discs:   # (in a folder with the zip's name, beside it: where the emulator looks for it)
                game = jobs[-1]
                game['Discs'] = [(p, os.path.join(os.path.splitext(game['To'])[0], leaf(p))) for p in discs]
                # (before the zip: a zip that is there is a game that is there)
                jobs[-1:] = [{'System': s['Name'], 'Kind': 'extra', 'From': p, 'To': to, 'Size': sizes.of(p) or 0, 'Disc': True} for p, to in game['Discs']] + [game]
            if has_art and not a.no_art and not a.games_list and os.path.exists(jobs[-1]['Pic']):
                j = jobs[-1]
                to = art_to(s, j)
                if to.lower() not in art_seen:   # (both arcade systems share one folder on a MustardOS card)
                    art_seen.add(to.lower())
                    if a.device in ('AmberELEC', 'Knulli'):
                        lists.setdefault(out_dir, []).append((j['To'], to))
                    jobs.append({'System': s['Name'], 'Kind': 'art', 'From': j['Pic'], 'To': to, 'Size': os.path.getsize(j['Pic']), 'Of': j, 'Sys': s})
            j = jobs[-1]['Of'] if jobs[-1]['Kind'] == 'art' else jobs[-1]
            j['Book'] = books.of(f) if books else None
            if j['Book'] and not a.games_list:
                to = manual_to(s, j, j['Book'])
                if to.lower() not in art_seen:
                    art_seen.add(to.lower())
                    if a.device in ('AmberELEC', 'Knulli', 'Batocera'):
                        tagged.setdefault(out_dir, []).append((j['To'], to))
                    jobs.append({'System': s['Name'], 'Kind': 'manual', 'From': j['Book'], 'To': to, 'Size': os.path.getsize(j['Book']), 'Of': j, 'Sys': s})
        for t, count in moved.items():
            split.add(t)
            apart.append(f"{s['Name']}: {C.many(count, SPLIT_NAMES[t] + ' game')} in {by_type[t]}")
        # MAME 2003-Plus's sound samples: to the emulator's system folder (with the games on a Generic card)
        samples = os.path.join(src_dir, 'samples')
        if a.device == 'MustardOS' and muos_bios is None and s.get('Samples') and os.path.isdir(samples):
            say("  MAME: its sound samples are left out, as they belong in MUOS/bios on the first card and this card has no such folder")
        elif s.get('Samples') and os.path.isdir(samples) and (a.device in SAMPLES_DIR or a.device == 'Generic'):
            to_dir = (os.path.join(dest, *SAMPLES_DIR[a.device].split('/'), s['Samples'], 'samples') if a.device in SAMPLES_DIR
                      else os.path.join(main_dir, 'samples'))
            for n in sorted(os.listdir(samples)):
                jobs.append({'System': s['Name'], 'Kind': 'extra', 'From': os.path.join(samples, n), 'To': os.path.join(to_dir, n),
                             'Size': os.path.getsize(os.path.join(samples, n))})

    types.save()

    # Flycast looks for the BIOS of these in the dc folder of the device's BIOS folder, then beside the games. EmuDeck starts Naomi games with
    # the Flycast program instead, which looks only in its own folder: EmuDeck has a link to that one among its BIOS folders
    on_flycast = [n for n in FLYCAST if any(j['System'] == n and j['Kind'] == 'copy' for j in jobs)]
    dc_dir = os.path.join(dest, *SAMPLES_DIR[a.device].split('/'), 'dc') if a.device in SAMPLES_DIR and on_flycast else None
    fly_dir = os.path.join(dest, 'bios', 'flycast', 'bios') if a.device == 'EmuDeck' and {'NAOMI', 'NAOMI2'} & set(on_flycast) else None

    # Already there? (for unzipped Pocket ROMs, any file with that name and a ROM extension)
    listed = {}
    if srv:
        say(f'  Looking at what is on {shown}...')
        paths = list(srv.look({'/'.join(srv.rel(p).split('/')[:-1]) for j in jobs for p in [j['To']] + ([j['Other'][0]] if j.get('Other') else [])} | {srv.rel(d) for d in [*lists, *tagged]} | {srv.rel(p) for p in (dc_dir, fly_dir) if p} | ({'playlists'} if a.device == 'RetroArch' else set())
                      | ({d for s in layout for d in POCKET_BIOS.get(s['Pocket'], ([],))[0]} if a.device == 'Pocket' else set())
                              | ({target_of(s, a.device, prof) for s in layout if s['Name'] in everything} | set().union(*(
                                  BY_TYPE.get(a.device, {}).get(n, {}).values() for n in everything)) if everything else set())
                              | ({srv.rel(os.path.dirname(art_to(s, j))) for s in layout for j in jobs if j['System'] == s['Name'] and 'Pic' in j} if a.games_list and has_art else set())
                              | ({srv.rel(os.path.dirname(manual_to(s, j, j['Book']))) for s in layout for j in jobs if j['System'] == s['Name'] and j.get('Book')} if a.games_list else set())))

    def there(path):
        return srv.size(path) is not None if srv else sizes.of(path) is not None if a.games_list else os.path.exists(path)

    flycast_bios = lambda j: j['Kind'] == 'copy' and j['System'] in FLYCAST and is_flycast_bios(leaf(j['To']))
    fly_there = bool(fly_dir) and (any(p.startswith(srv.rel(fly_dir).lower() + '/') for p in srv.have) if srv else os.path.isdir(fly_dir))
    if fly_there and not a.games_list:
        jobs += [{'System': j['System'], 'Kind': 'extra', 'From': j['From'], 'To': os.path.join(fly_dir, leaf(j['To'])), 'Size': j['Size'], 'Disc': True}
                 for j in jobs if flycast_bios(j) and j['System'] != 'ATOMISWAVE']

    # A disc game that is there already, but unpacked where it would now be a .chd (or the other way round): it isn't copied a second time
    swapped = {}
    for j in jobs:
        if j.get('Other') and not a.force and not there(j['To']) and there(j['Other'][0]):
            swapped[j['To']] = j['Other'][0]
            j['To'], j['Mode'] = j['Other']
    if swapped:
        for j in jobs:
            if j['Kind'] in ('art', 'manual') and j['Of']['To'] in swapped.values():
                was, j['To'] = j['To'], art_to(j['Sys'], j['Of']) if j['Kind'] == 'art' else manual_to(j['Sys'], j['Of'], j['From'])
                for items in (lists if j['Kind'] == 'art' else tagged).values():
                    items[:] = [(swapped.get(g, g), j['To'] if p == was else p) for g, p in items]

    def size_at(path, ours=False):
        """A file's size on the device (ours: in the collection), or None."""
        return srv.size(path) if srv and not ours else sizes.of(path)

    def names_at(d):
        return srv.names(d) if srv else os.listdir(d) if os.path.isdir(d) else []

    def inside(paths):
        return [srv.rel(p) if srv else os.path.relpath(p, dest).replace(os.sep, '/') for p in paths]

    def done(j):
        if j['Kind'] == 'manual':   # (one that is there is never replaced: it may be another, or a better one)
            return there(j['To'])
        if a.force:
            return False
        if j['Kind'] == 'unzip':
            d = os.path.dirname(j['To'])
            if d not in listed:
                listed[d] = {os.path.splitext(n)[0].lower() for n in (srv.names(d) if srv else os.listdir(d) if os.path.isdir(d) else []) if ROM_EXT.search(n)}
            return leaf(j['To']).lower() in listed[d]
        if j['Kind'] == 'disc':
            return there(j['To'])
        if a.games_list:
            return there(j['To']) and (srv.size(j['To']) if srv else sizes.of(j['To'])) == sizes.of(j['From'])
        return there(j['To']) and (srv.size(j['To']) if srv else os.path.getsize(j['To'])) == os.path.getsize(j['From'])

    if a.games_list:
        def listing(target):
            """Every file in one of the device's folders: (path in it, size)."""
            if srv:
                t = target.lower() + '/'
                yield from ((p[len(t):], max(srv.have.get(p.lower(), 0), 0)) for p in paths if p.lower().startswith(t))
                return
            top_dir = os.path.join(dest, *target.split('/'))
            for r, dirs, fs in os.walk(top_dir):
                dirs.sort(key=str.upper)
                for n in sorted(fs, key=str.upper):
                    yield os.path.relpath(os.path.join(r, n), top_dir).replace(os.sep, '/'), os.path.getsize(os.path.join(r, n))
        for s in [s for s in layout if s['Name'] in everything]:   # a game in the other folder of a system the device splits in two
            others = [os.path.join(dest, *t.split('/')) for t in BY_TYPE.get(a.device, {}).get(s['Name'], {}).values()]
            main_dir = os.path.join(dest, *target_of(s, a.device, prof).split('/'))
            for j in [j for j in jobs if others and j['System'] == s['Name'] and j['Kind'] == 'copy' and not there(j['To'])]:
                for d in others:
                    p = os.path.join(d, os.path.relpath(j['To'], main_dir))
                    if there(p):
                        j['To'], j['Dir'] = p, d
                        break
        claimed = set()   # what the games that go there are made of, with their pictures: never removed with another game
        for s in layout:
            for j in [j for j in jobs if j['System'] == s['Name'] and j['Kind'] in ('copy', 'unzip', 'disc')]:
                i = info[j['From']]
                if i['Picked'] and (not i['Rule'] or i['Always']) and not i['Cant']:
                    mine = [j['To'], *(to for _, to in j.get('Discs', ()))] if j['Kind'] == 'copy' else device_files(j, size_at, names_at)[0] if done(j) else []
                    claimed |= {p.lower() for p in inside(mine + ([art_to(s, j)] if has_art else []) + ([manual_to(s, j, j['Book'])] if j.get('Book') else []))}

        def room_for(s, j):
            """(what copying it takes there, whether its picture goes along, whether its manual does)"""
            pic = has_art and not a.no_art and os.path.exists(j['Pic']) and size_at(art_to(s, j)) is None
            book = bool(j.get('Book')) and size_at(manual_to(s, j, j['Book'])) is None
            discs = sum(sizes.of(p) or 0 for p, to in j.get('Discs', ()) if size_at(to) != sizes.of(p))
            return (0 if done(j) else j['Size']) + discs + (sizes.of(j['Pic']) or 0 if pic else 0) + (os.path.getsize(j['Book']) if book else 0), pic, book

        def on_device(s, j):
            """The files there of a game that no longer goes there (its picture and manual too, when they are ours), and whether they are ours."""
            try:
                mine, same = device_files(j, size_at, names_at)
            except (OSError, ValueError, zipfile.BadZipFile):
                return [], False
            pic = art_to(s, j) if has_art and mine else None
            if pic and size_at(pic) is not None and size_at(pic) == sizes.of(j['Pic']):
                mine = mine + [pic]
            book = manual_to(s, j, j['Book']) if j.get('Book') and mine else None
            if book and size_at(book) is not None and size_at(book) == os.path.getsize(j['Book']):
                mine = mine + [book]
            paths = [p for p in inside(mine) if p.lower() not in claimed]
            return ([], False) if not paths or inside(mine[:1])[0].lower() in claimed else (paths, same)

        about = {'Free': srv.free() if srv else shutil.disk_usage(dest).free, 'Chdman': bool(chdman), 'Shown': shown, 'Themes': [], 'ThemeRoom': 0, 'Manuals': books.about() if books else None}
        if a.themes:
            from .themes import Sending
            t = Sending(a.themes, a.device, dest, srv)
            about.update(Themes=t.lines(), ThemeRoom=t.need if t.at and t.at.same else 0)
        return games_list(a, source, layout, prof, jobs, everything, info, done, there, listing, sizes, on_device, claimed, room_for, about)

    themes = None
    if a.themes and not a.no_copy:
        from .themes import Sending
        themes = Sending(a.themes, a.device, dest, srv)
    todo = [] if a.no_copy else [j for j in jobs if not done(j)]
    need = sum(j['Size'] for j in todo)
    free = srv.free() if srv else shutil.disk_usage(dest).free
    of_books = sum(j['Size'] for j in todo if j['Kind'] == 'manual')
    no_room = free is not None and need > free >= need - of_books
    if no_room:
        todo, need = [j for j in todo if j['Kind'] != 'manual'], need - of_books
    say(f"\n{prof['Name'] + ' (Generic)' if prof and prof.get('Name') else a.device} layout on {shown} (from {source})")
    if exactly is not None:
        say('  The games you ticked in the window, whatever the rules of this device say')
    for line in table(layout, jobs, todo, all_of, lambda s: target_of(s, a.device, prof)):
        say(line)
    for line in apart:
        say('  ' + line)
    off = [f'{told[k]:,} {w}' for k, w in (('Rules', 'by its rules'), ('Top', 'not among the best it gets')) if told.get(k)] + ([f'{unticked:,} you unticked'] if unticked else [])
    if told.get('Always'):
        say(f"  {C.many(told['Always'], 'game')} that the rules leave out always kept, as you chose")
    if off:
        say('  Left out: ' + ', '.join(off) + '. Which and why: On this device... in the window (--games-list)')
    if a.device_systems and not a.all_games and exactly is None:
        asked = [x.upper() for x in C.split_list(a.only)]   # (a run for some systems says nothing of the others)
        for name, n in picked_but_off(source, a.device_profile, a.device_systems, lambda s: target_of(s, a.device, prof) and (not asked or s['Name'] in asked)):
            say(f"  {name}: {C.many(n, 'picked game')} {'stays' if n == 1 else 'stay'} home, as the system is off for this device (Device rules...)")
    say(f'  Needs about {need / 2**30:,.1f} GB; ' + (f'{free / 2**30:,.1f} GB free' if free is not None else "the server doesn't say how much is free"))
    if books and not a.no_copy:
        for line in books.lines([j for j in jobs if j['Kind'] == 'manual'], [j for j in todo if j['Kind'] == 'manual']):
            say(line)
        if no_room:
            say(f'  Manuals: the games fit, but not the manuals as well ({in_words(of_books)}), so none are sent')
    if themes:
        for line in themes.lines():
            say(line)
        if themes.go and themes.at.same and free is not None and need <= free < need + themes.need:
            say('  Themes: the games fit, but not the themes as well')
    if any(j['Kind'] == 'disc' and j['Mode'] == 'folder' and j['System'] != 'PICO8' for j in jobs) and not chdman:
        say('  Disc games: chdman not found, so they are unpacked as a folder per game. For .chd, get chdman (romtools get-chdman, or the window that opens before an export).')
    if a.device == 'RetroArch':
        say(f"  Playlists: {'playlists' if srv else os.path.join(dest, 'playlists')}, games listed as {ra_path(ra_root, 'roms/...')}")

    def names_in(d):
        d = os.path.join(dest, *d.split('/'))
        return srv.names(d) if srv else os.listdir(d) if os.path.isdir(d) else []

    notes = (pocket_notes(layout, jobs, names_in) if a.device == 'Pocket' else
             muos_notes(layout, jobs, muos_bios, muos_art) if a.device == 'MustardOS' else
             games_card_notes(a.device, layout, jobs, card_bios, split, dest, srv) if a.device in CARD_BIOS else
             DK.notes(a.device, layout, jobs, deck_bios, split, DECK_BIOS) if a.device in DK.KINDS else
             android_notes(jobs) if a.device == 'Android' else [])
    for j in [j for j in jobs if j['System'] == 'PICO8' and j['Kind'] == 'disc'][:8]:
        d = os.path.dirname(j['To'])
        notes.append(f'  PICO-8: {os.path.basename(d)} is made of several carts, in a folder of its own. The one to start is {os.path.relpath(j["To"], d)}.')
    if any(j['System'] == 'PICO8' for j in jobs):
        if a.device in ('Android', *DK.KINDS):
            notes.append(f"  PICO-8: ES-DE starts Lexaloffle's own PICO-8 for these, a program you buy. Without it, choose {'Fake-08' if a.device == 'Android' else 'Retro8'} for this system under "
                         'Other settings > Alternative emulators.')
        if a.device == 'Pocket':
            notes.append("  PICO-8: the Pocket's core for it (zenibako.pico8) is a first test version. Try one game before you copy them all.")
    if a.device == 'RetroPie' and on_flycast:
        them = ' and '.join(', '.join(FLYCAST[n] for n in on_flycast).rsplit(', ', 1))
        notes.append(f'  {them}: install lr-flycast, and pick it for these games in the arcade folder (press a key while a game starts).')
    for n in on_flycast:
        mine = [leaf(j['To']).lower() for j in jobs if j['System'] == n and j['Kind'] == 'copy']
        need_bios = bios_of_sets({x[:-4] for x in mine})
        for b in sorted(x for x in need_bios if x + '.zip' not in mine and not (dc_dir and there(os.path.join(dc_dir, x + '.zip')))):
            k = need_bios[b]
            them = 'None of them starts' if k == sum(need_bios.values()) else f"{C.many(k, 'game')} {'does' if k == 1 else 'do'} not start"
            notes.append(f"  {FLYCAST[n]}: its emulator also needs {b}.zip in {target_of(next(s for s in layout if s['Name'] == n), a.device, prof)}, beside the games. {them} without it. "
                         'Put it with the games you got: it is added to your collection, and sent along.')
    if fly_dir and not fly_there:
        notes.append('  Naomi: on EmuDeck these start in the Flycast program, which looks for naomi.zip and naomi2.zip in its own folder. Install Flycast in EmuDeck and start it '
                     'once, then export again: they are put there too.')
    if a.plan:
        for n in notes:
            say(n)
        say('  Preview only: nothing was copied.')
        return 0
    if free is not None and need > free:
        raise SystemExit(f'Not enough space on {shown}: needs about {need / 2**30:,.1f} GB, {free / 2**30:,.1f} GB free. Use --only to copy fewer systems.')

    ok = failed = 0
    sent, pics, read = {}, {}, {}   # {system: [its games that went]}, {system: how many pictures}, {system: how many manuals}
    whole = SL.Slow('Preparing' if srv else 'Copying', need, eta=not srv)   # (over Wi-Fi the sending is what takes long, and it has a count of its own)
    if srv:
        srv.total = need
    def finished(name):
        """A system is done: what is still waiting of it goes (Wi-Fi), and what came of it is said."""
        if srv:
            srv.send(now=True)
        words = [C.many(sent_now[0], 'game')] * bool(sent_now[0]) + [C.many(pics.get(name, 0), 'picture')] * bool(pics.get(name)) + [C.many(read.get(name, 0), 'manual')] * bool(read.get(name)) + [C.many(sent_now[1], 'sound sample')] * bool(sent_now[1])
        if words:
            say('  Added ' + ', '.join(words))

    def carry(j, into):
        C.mkdir(os.path.dirname(j['To']))
        if j['Kind'] in ('copy', 'art', 'manual', 'extra'):
            SL.copy(j['From'], j['To'], into=into, size=j['Size'])
        elif j['Kind'] == 'unzip':
            part = j['To'] + '.part'   # a temporary name first, so an interrupted run leaves no half file
            if not j['From'].lower().endswith('.zip'):
                with open(j['From'], 'rb') as f:
                    data, ext = pocket_rom(j['System'], f.read(), ext_of(j['From']).lower())
                with open(part, 'wb') as f:
                    f.write(data)
            else:
                with zipfile.ZipFile(j['From']) as z, open(part, 'wb') as f, SL.watch(part, j['Size'], into=into):
                    roms = sorted([e for e in z.infolist() if ROM_EXT.search(leaf(e.filename))], key=lambda e: -e.file_size)
                    if not roms:
                        raise RuntimeError('no ROM inside')
                    ext = ext_of(roms[0].filename).lower()
                    if a.device == 'Pocket' and j['System'] in POCKET_CONVERTS:
                        data, ext = pocket_rom(j['System'], z.read(roms[0]), ext)
                        f.write(data)
                    else:   # as it is, bit by bit (DS games are up to 512 MB)
                        with z.open(roms[0]) as i:
                            shutil.copyfileobj(i, f, 1 << 20)
            os.replace(part, j['To'] + ext)
        elif j['Kind'] == 'disc' and j['Mode'] == 'discs':
            unpack_pocket_discs(j)
        elif j['Kind'] == 'disc':
            unpack_disc(j, chdman)

    def tried(j):
        try:
            carry(j, None)
        except Exception as e:
            return e

    def raised(e):
        if e:
            raise e

    def carried():
        """The files in their order, each with what does the work. From an SSD to an SSD the small ones go many at a time, so they are there already:
        a virus scanner looks at each new file, and waiting for that takes ten times as long as the copying."""
        quick = [j for j in todo if j['Kind'] in ('copy', 'art', 'manual', 'extra', 'unzip') and j['Size'] < SL.BIG]
        n = 0 if srv or len(quick) < 16 or not (TG.is_ssd(dest) and TG.is_ssd(source)) else C.readers([j['From'] for j in quick])
        done = C.pmap(tried, quick, n) if n > 1 else None
        those = {id(j) for j in quick} if done else ()
        for j in todo:
            yield j, (lambda: raised(next(done))) if id(j) in those else (lambda j=j: carry(j, whole))

    at, sent_now = None, [0, 0]
    for j, go in carried():
        if j['System'] != at:
            if at:
                finished(at)
            at, sent_now = j['System'], [0, 0]
            mine = [x for x in todo if x['System'] == at]
            C.box(at)
            say(f"  {C.many(len(mine), 'file')}, {in_words(sum(x['Size'] for x in mine))}")
        upto = whole.done + j['Size']
        try:
            go()
            ok += 1
            if j['Kind'] == 'art':
                pics[at] = pics.get(at, 0) + 1
            elif j['Kind'] == 'manual':
                read[at] = read.get(at, 0) + 1
            elif j['Kind'] == 'extra':
                sent_now[1] += not j.get('Disc')
            else:
                sent_now[0] += 1
                sent.setdefault(at, []).append(j['From'])
            if srv:
                srv.waiting += j['Size']
                srv.send()
        except Exception as e:
            failed += 1
            if j['Kind'] == 'unzip' and os.path.exists(j['To'] + '.part'):
                os.remove(j['To'] + '.part')
            warn(f"{j['From']}: {e}")
        whole.at(upto)
    if at:
        finished(at)
        say('')
    if srv:
        srv.send(last=True)
    say(f'  Copied {ok}, failed {failed}, already there {len(jobs) - len(todo)}')
    from .rollup import count, note
    with_themes, bad = themes.send() if themes else (0, 0)
    failed += bad
    there_now = sum(1 for j in jobs if j['Kind'] not in NOT_GAMES) - sum(1 for j in todo if j['Kind'] not in NOT_GAMES)
    source_of = {s['Name']: 'Arcade' if s.get('Arcade') else s['Source'] for s in layout}
    rows, names = {}, {}
    for s in [s['Name'] for s in layout if s['Name'] in sent or s['Name'] in pics]:
        r = rows.setdefault(source_of[s], [0, 0])
        r[0] += len(sent.get(s, ()))
        r[1] += pics.get(s, 0)
        mine = [titles.get(os.path.splitext(leaf(f))[0].lower(), (os.path.splitext(leaf(f))[0], '')) for f in sent.get(s, ())] if source_of[s] == 'Arcade' else [(os.path.splitext(leaf(f))[0], '') for f in sent.get(s, ())]
        names.setdefault(source_of[s], []).extend(n for n, kind in mine if kind != 'BIOS')
    games, art = sum(r[0] for r in rows.values()), sum(r[1] for r in rows.values())
    what = ', '.join([count(games, 'game')] * bool(games) + [count(art, 'picture')] * bool(art) + [count(sum(read.values()), 'manual')] * bool(read) + [count(with_themes, 'theme')] * bool(with_themes))
    what = ' and '.join(what.rsplit(', ', 1)) or (count(ok, 'file') if ok else '')
    to = RM.title(srv.r) if srv else a.device_profile or f'the {a.device} card or folder'
    note('sent', Text=(f'Sent {what} to {to}' if what else f'Nothing new for {to}') + (f'; {count(there_now, "game")} there already' if there_now else ''), Systems=rows, Names=names if games <= 24 else {})
    for n in notes:   # (a BIOS that is missing, for a system that just got games)
        m = re.match(r'\s*(.+?): its (?:emulator|core) also needs (.+?) in \S+[,.]', n)
        if m and (m[1] in rows or m[1] == 'Famicom Disk System' and 'NES' in rows or m[1] in FLYCAST.values() and 'Arcade' in rows):
            note('look', Text=f'{m[1]}: needs {m[2]}')
    if failed:
        note('look', Text=f"{count(failed, 'file')} could not be copied to the device")
    for n in notes:
        say(n)
    if a.device == 'RetroArch':
        # one playlist per system: every game that is now on the destination
        root = ra_root
        for s in layout:
            items = [(ra_path(root, os.path.relpath(j['To'], dest)), label_of(s, j['From'], titles))
                     for j in jobs if j['System'] == s['Name'] and j['Kind'] not in NOT_GAMES and there(j['To'])
                     and not (s.get('Arcade') and titles.get(os.path.splitext(leaf(j['From']))[0].lower(), ('', ''))[1] == 'BIOS')]
            if items or any(p.startswith(f"roms/{s['Playlist']}/".lower()) for p in gone):
                if srv:
                    srv.fetch(os.path.join(dest, 'playlists', s['Playlist'] + '.lpl'))
                write_playlist(os.path.join(dest, 'playlists', s['Playlist'] + '.lpl'), s['Playlist'], sorted(items, key=lambda i: i[1].upper()),
                               ra_path(root, 'roms/' + s['Playlist']))
                say(f"  Playlist: {s['Playlist']}.lpl ({len(items)} games)")
    # AmberELEC and Knulli find box art by each folder's gamelist.xml, and these and Batocera the manuals
    for d in dict.fromkeys([*lists, *tagged]):
        pics, mine = ({os.path.relpath(g, d).replace(os.sep, '/'): os.path.relpath(p, d).replace(os.sep, '/') for g, p in items.get(d, ()) if there(g) and there(p)} for items in (lists, tagged))
        if pics or mine:
            path = os.path.join(d, 'gamelist.xml')
            if srv:
                srv.fetch(path)
            C.mkdir(d)
            try:
                changed = add_gamelist_art(path, pics, a.device == 'Knulli', mine)
            except (OSError, UnicodeDecodeError) as e:
                changed = None
                warn(f'{srv.rel(path) if srv else path}: {e}')
            if changed is None:
                warn(f'{srv.rel(path) if srv else path} could not be read as a game list, so it is left as it is: {"its manuals" if not pics else "the box art and manuals" if mine else "the box art"} of that system will not show')
            if srv and not changed and os.path.exists(path):
                os.remove(path)   # (only fetched to look at)
    # Onion shows arcade games by their short names (sf2) unless a miyoogamelist.xml gives the full ones; and for PICO-8 it looks for
    # pictures among the games, where each would be listed as a game too, unless the list says where they are
    if a.device == 'Onion':
        for s in layout:
            t = target_of(s, a.device, prof)
            if (s.get('Arcade') or s['Name'] == 'PICO8') and t:   # (Onion has no Atomiswave)
                g = [j for j in jobs if j['System'] == s['Name'] and (j['Kind'] == 'copy' or s['Name'] == 'PICO8' and j['Kind'] == 'disc') and there(j['To'])]
                left = {'./' + p[len(t) + 1:] for p in gone if p.startswith(t.lower() + '/')}
                if g or left:
                    d = os.path.join(dest, *t.split('/'))
                    if srv:
                        srv.fetch(os.path.join(d, 'miyoogamelist.xml'))
                    C.mkdir(d)
                    write_onion_gamelist(d, g, titles, there, left, [n for n in names_in(t) if re.search(r'\.(p8|png)$', n, re.I)] if s['Name'] == 'PICO8' else ())
    if srv:
        srv.send(last=True)
        say(f'  Sent to {shown}: {srv.sent} files')
    if any(s.get('Arcade') for s in layout) and any(j['System'] == 'MAME' for j in jobs):
        if a.device == 'Batocera':
            say('  Batocera: its "mame" system starts current MAME by default. Set MAME 2003-Plus for it once: '
                'Game settings -> Per system advanced configuration -> Arcade (MAME) -> Emulator: libretro/mame078plus.')
        elif a.device == 'RetroPie':
            say('  RetroPie: install lr-mame2003-plus and pick it as the default emulator for mame-libretro (press a key while a game starts).')
        elif a.device == 'MustardOS':
            say('  MustardOS: it starts the MAME folder with FinalBurn Neo by default. Set MAME 2003-Plus for it once: highlight the folder, press X, '
                'then Core, Arcade, MAME 2003-Plus, Directory.')
        elif a.device == 'RetroArch':
            say('  RetroArch: install the FinalBurn Neo and MAME 2003-Plus cores; each playlist asks for its core on the first game.')
    if ok and not failed:
        from . import handheld
        handheld.show(ok, len(jobs) - len(todo), sum(1 for j in jobs if j['Kind'] not in NOT_GAMES), kind='export')
    if jobs and not failed:
        from .badges import earn
        earn('export', *(['wifi'] if srv else []))
    return 1 if failed else 0
