#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Copies a curated ROM collection to a device's SD card (or any drive), or
    for RetroArch, RetroPie or Batocera, in the folders that device expects.

.DESCRIPTION
    Reads a collection made by these tools (one folder per system:
    NES, SNES, Game Boy, Game Boy Color, Game Boy Advance, Mega Drive (Genesis),
    Nintendo 64, TurboGrafx-16, WonderSwan Color, Nintendo DS, Atari Lynx, Atari 2600, Atari 5200, Game Gear,
    Commodore 64, Virtual Boy, Neo Geo Pocket, PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD, Arcade) and writes it to
    -Destination in the layout of -Device. Systems not built yet are skipped.

    Arcade (built by Clean-Arcade.ps1): FinalBurn Neo games to Onion's Roms\FBNEO, RetroArch's
    "FBNeo - Arcade Games", RetroPie's fba, Batocera's, AmberELEC's and Knulli's fbneo, MustardOS's FBNEO and BananaOS's arcade; MAME 2003-Plus games to Onion's
    Roms\ARCADE (with a miyoogamelist.xml of full names), "MAME 2003-Plus", mame-libretro and mame.
    Its sound samples go to the device's BIOS or system folder (mame2003-plus\samples). Zips are
    copied as they are, with their short names.

    Onion   (OnionOS)
            Roms\FC, Roms\SFC, Roms\GB, Roms\GBC, Roms\GBA, Roms\MD,
            Roms\THIRTYTWOX (32X games, split out of the Mega Drive folder),
            Roms\PCE, Roms\SGFX (SuperGrafx games, split out of TurboGrafx-16),
            Roms\WS (WonderSwan and Color), Roms\NDS (Nintendo DS, DraStic) (Nintendo 3DS: only RetroArch and front ends),
            Roms\LYNX (Atari Lynx), Roms\ATARI (Atari 2600), Roms\FIFTYTWOHUNDRED (Atari 5200), Roms\GG (Game Gear), Roms\MS
            (Master System), Roms\SEGASGONE (SG-1000), Roms\SEVENTYEIGHTHUNDRED
            (Atari 7800), Roms\COLECO, Roms\INTELLIVISION, Roms\VECTREX, Roms\FAIRCHILD (Channel F),
            Roms\POKE (Pokemon Mini), Roms\COMMODORE
            (Commodore 64), Roms\VB (Virtual Boy), Roms\NGP (Neo Geo Pocket),
            Roms\FBNEO and Roms\ARCADE (arcade), Roms\PS and Roms\PCECD (TurboGrafx-CD; put
            syscard3.pce in BIOS). ROMs stay zipped: Onion's emulators read .zip. Cover
            art goes to Roms\<system>\Imgs\<game>.png, where Onion shows it.
            PlayStation games are unpacked (see DISC GAMES). Nintendo 64,
            PlayStation 2, PSP, Saturn and Dreamcast are skipped: Onion has no
            emulator for them.

    Pocket  (Analogue Pocket, openFPGA cores)
            Assets\nes\common, Assets\snes\common, Assets\gb\common,
            Assets\gbc\common, Assets\gba\common, Assets\genesis\common,
            Assets\pce\common (agg23's PC Engine core), Assets\wonderswan\common
            (agg23's WonderSwan core), and the community cores' folders:
            Assets\gg, sms, sg1000, 32x, lynx, 2600, 5200, 7800, coleco, intv, vectrex,
            channel_f, poke_mini, c64 (cartridges), virtualboy, ngpc, n64, nds,
            pcecd (TurboGrafx-CD) and playstation, each \common.
            ROMs are unzipped, because the cores load plain ROM files.
            Mega Drive .smd files are converted to plain .bin, PC Engine copier
            headers are removed, and SuperGrafx games get the .sgx extension
            the core needs. Nintendo 64 games are written in the .z64 byte
            order. PlayStation and TurboGrafx-CD games are unpacked as .cue and
            .bin, a folder per disc; a .chd is left out, with a warning.
            PlayStation goes to Assets\playstation\common (GuardianSoul's
            core), or to Assets\psx\common when the card has only
            akoaysigod's core. It then needs its game files, which the core's
            plugin for Pocket Sync or pupdate makes. Nintendo 3DS, PlayStation
            2, PSP, Saturn, Dreamcast and arcade games are skipped, and so is
            cover art (the Pocket does not use it). Install the cores themselves and
            their BIOS files separately: the GBA core's gba_bios.bin, the
            WonderSwan core's bw.rom and color.rom (both needed) and the Lynx
            core's lynxboot.img, the Intellivision core's exec.bin and grom.bin,
            the Channel F core's cfbios.bin and the ColecoVision core's
            coleco.bin (in Assets\coleco\Spiritualized.Coleco) (optional: the
            7800 core's 7800bios.bin, the Neo Geo Pocket core's
            boot0.rom/boot1.rom, the 32X core's 32X_G/M/S_BIOS.BIN).
            Also needed: bios9.bin, bios7.bin and firmware.bin for Nintendo DS,
            bios_3_0_usa.pce or bios_3_0_jap.pce for TurboGrafx-CD, and a
            PlayStation BIOS (scph5501.bin; scph1001.bin for akoaysigod's
            core), each with the games. The export says which are missing.
            Games a device's emulator can't load (SC-3000 .sc files, on the
            Pocket and Onion) are left out there, with a warning naming them.

    RetroArch
            Games go to roms\<system>, named as RetroArch names its playlists
            ("Nintendo - Game Boy"), and a ready playlist for each system to
            playlists\<system>.lpl, so no scan is needed. Each game's core is
            picked the first time it is started (or set a default core for the
            playlist in RetroArch's Manage Playlists). Box art goes to
            thumbnails\<system>\Named_Boxarts, where RetroArch shows it.
            -Destination is RetroArch's own folder (the one holding playlists\
            and thumbnails\). Entries already in a playlist that are not ours
            are kept. ROMs stay zipped; disc games are unpacked.

    RetroPie, Batocera
            Games go to roms\<system> in their own folder names (nes, snes,
            megadrive, sega32x, pcengine, psx, ...); both find the games there
            themselves. ROMs stay zipped; disc games are unpacked. No art: use
            their scrapers.

    MustardOS (muOS)
            Games go to ROMS\<system>: in a folder already there whose name muOS
            knows for the system, else a new one it knows (NES, SFC, GBA, PS...),
            so it picks the emulator by itself. ROMs stay zipped; disc games are
            unpacked. Box art goes to MUOS\info\catalogue\<muOS's name for the
            system>\box. -Destination is the card itself (the drive with ROMS on
            it). BIOS files go in MUOS\bios on the first card; the export says
            which are missing. It never makes a MUOS\bios folder: on a second
            card that would hide the first card's BIOS files.

    BananaOS
            Games go to roms\<system> in its own folder names (Famicom Disk
            System games to fds, apart from nes), box art to
            roms\<system>\media\box. ROMs stay zipped; disc games are unpacked.
            -Destination is the card itself (the BANANA drive, with roms on it).
            BIOS files go in bios; the export says which are missing.

    AmberELEC
            Games go to <system> in its own folder names, on the games card
            itself (-Destination is the STORAGE drive; over Wi-Fi,
            /storage/roms). Famicom Disk System, WonderSwan and Neo Geo Pocket
            games that aren't Color go to fds, wonderswan and ngp. ROMs stay
            zipped; disc games are unpacked. Box art goes to <system>\images,
            and into <system>\gamelist.xml, where it looks for it. BIOS files go
            in bios; the export says which are missing.

    Knulli
            Games go to roms\<system> in its own folder names (Batocera's, with
            Famicom Disk System, WonderSwan and Neo Geo Pocket games that aren't
            Color in fds, wswan and ngp). ROMs stay zipped; disc games are
            unpacked. -Destination is the drive that holds roms and bios (SHARE,
            or the second card; over Wi-Fi, /userdata). Box art goes to
            roms\<system>\images, and into roms\<system>\gamelist.xml. BIOS
            files go in bios; the export says which are missing.

    Generic
            Any other front end or card. Looks on the destination for folders
            named after systems (nes, FC, Game Boy, psx, Nintendo - Game Boy...)
            and copies each system into the folder it found, or a new one
            named the same way; zipped or not, .chd or not, and box art into a
            picture folder (Imgs, boxart...) as the folders it found do. The
            first time it lists what it will do and asks, then saves that as a
            profile (tools\roms\export-profiles.json) that later runs to the
            same place use without asking. -ProfileName uses a saved profile;
            -NoPrompt goes ahead with the best guess.

    DISC GAMES (Onion PlayStation and TurboGrafx-CD; RetroArch, RetroPie, Batocera, MustardOS, BananaOS, AmberELEC, Knulli and Generic)
            Emulators don't read zipped discs, so each game is unpacked: one
            .chd per disc when chdman.exe is found (on PATH or in
            tools\roms\bin), plus an .m3u for a multi-disc game; otherwise a
            folder per game holding its .cue/.bin or .gdi files and .m3u.
            PS2 and PSP .iso files are copied out as they are.

    Nothing at the destination is ever deleted. Files already there are
    skipped, so running it again only copies what is new (see -Force). The
    destination's free space is checked before anything is copied.

.PARAMETER Destination
    The root of the device's SD card or drive, e.g. E:\ . Required. Or, over
    Wi-Fi, server:NAME: one of your saved servers (Sync-Remote.ps1 Add; an
    OnionOS handheld with SSH on, a phone, a PC with RetroArch). The games are
    sent there over SFTP in the same layout; server:NAME/folder, to a folder in
    it. RetroArch there needs -RetroArchPath.

.PARAMETER Device
    The layout to write: Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, RetroArch, RetroPie, Batocera or
    Generic (fits the folders already there; see DESCRIPTION). Required.

.PARAMETER ProfileName
    With -Device Generic: export with this saved profile, without asking.

.PARAMETER SaveProfile
    With -Device Generic: don't ask; save what it finds under this name.

.PARAMETER NoPrompt
    With -Device Generic: don't ask; go ahead with the best guess (or the
    profile saved for -Destination), and save it as a profile.

.PARAMETER RetroArchPath
    With -Device RetroArch: the folder as RetroArch will see it, when that is
    not -Destination (the paths written into the playlists). For a card used
    by Android, e.g. /storage/emulated/0/RetroArch. Default: -Destination.

.PARAMETER DeviceProfile
    A saved device (see -SaveDevice): its kind, destination, -RetroArchPath,
    -NoHacks and -NoArt, and its own game picks ("_export picks (<name>).csv",
    from the window's Pick games... with the device picked). Options given as
    well win. -Destination and -Device are then not needed.

.PARAMETER SaveDevice
    Save this export (-Device, -Destination, -RetroArchPath, -NoHacks, -NoArt,
    -Only or -DeviceOnly, -LeaveOut, -Top; for Generic, its layout profile) as a device with this name, to use later
    with -DeviceProfile. Saved in tools\roms\devices.json (personal).

.PARAMETER ListDevices
    List the saved devices and stop.

.PARAMETER Source
    The collection to copy from. Default: your target (the window's choice,
    or ROM_TARGET).

.PARAMETER Only
    Systems to copy: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), 32X, WSC, NDS, 3DS, LYNX (Atari Lynx), A2600 (Atari 2600), A5200 (Atari 5200),
    GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), VECTREX (Vectrex),
    CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket), PSP, N64, PCE, SGX (SuperGrafx), PS1, PS2, SAT (Saturn), DC, PCECD (TurboGrafx-CD), SCD (Sega CD),
    FBNEO and MAME (the arcade's two emulators). Default: all. (Onion and the Pocket run no
    PS2, PSP, Saturn or Dreamcast games; they are skipped there.)
    Example: -Only GBA,SNES

.PARAMETER LeaveOut
    Kinds of games this device does not get, whatever your collection holds:
    board, puzzle, quiz, racing, educational, sports, hardware, multipacks,
    translations, prototypes, unlicensed, homebrew, regions (released in none of
    your regions: -RegionOrder, else those ticked in the window); all: every
    category (not regions). Games
    on your exceptions list stay. none: nothing left out, also when the saved
    device does. The collection itself never changes.

.PARAMETER RegionOrder
    Your regions, best first, for -LeaveOut regions. -Region: the first one.

.PARAMETER Top
    Only the best-rated N games of each system you have (needs internet;
    0: all). For some systems only: "PS1=50,SAT=25", or "discs=50" for every
    disc system; the rest go whole. Both: "200,discs=50".

.PARAMETER Exact
    Exact copy: before copying, lists the games on the device that it no longer
    gets (left out, or unticked since) and asks to remove them there. They stay
    in your collection; games only the device has are never removed this way.
    With -Plan: only lists them. Kept with -SaveDevice.

.PARAMETER NoExact
    Removes nothing, also when the saved device is an exact copy.

.PARAMETER Yes
    With -Exact: don't ask, remove them.

.PARAMETER DeviceOnly
    The systems this device gets, as -Only names them (all: every one); kept
    with -SaveDevice, and used within -Only.

.PARAMETER NoHacks
    Leave out the "Hacks" folders.

.PARAMETER AllGames
    Copy every game, also where a system's "_export picks.csv" (the games you
    picked in the window with Pick games...) leaves some out. Without it, a
    system with picks exports only the games ticked there.

.PARAMETER GamesList
    Copies nothing: lists every game with whether it is on the device, not
    copied yet or left out, and why, and the games that are only on the device.
    In the window (On this device...) you can tick left-out games there: they
    become exceptions of that device, kept in "_export always (NAME).csv" in
    each system folder.

.PARAMETER NoArt
    Do not copy cover art (Onion, RetroArch, Generic).

.PARAMETER Force
    Overwrite files already at the destination.

.PARAMETER Plan
    Only report what would be copied, how much space it needs and how much is
    free. Copies nothing.

.EXAMPLE
    .\Export-Roms.ps1 -Destination E:\ -Device Onion -Plan
    See what would go onto the OnionOS card in E:.

.EXAMPLE
    .\Export-Roms.ps1 -Destination F:\ -Device Pocket -Only GB,GBC,GBA
    Put the Game Boy games, unzipped, onto the Pocket card in F:.

.EXAMPLE
    .\Export-Roms.ps1 -Destination "$env:APPDATA\RetroArch" -Device RetroArch
    Everything into RetroArch on this PC, with playlists and box art.

.EXAMPLE
    .\Export-Roms.ps1 -Destination server:miyoo -Device Onion -LeaveOut sports,quiz -Top 100
    The best 100 games of each system, without sports and quizzes, over Wi-Fi to the saved server "miyoo".

.EXAMPLE
    .\Export-Roms.ps1 -Destination E:\ -Device Onion -NoArt -SaveDevice "Handheld"
    .\Export-Roms.ps1 -DeviceProfile "Handheld"
    Save the handheld as a device, then export to it again later by name, with its own game picks.
#>
param(
    [string]$Destination,
    [ValidateSet('Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'RetroArch', 'RetroPie', 'Batocera', 'Generic')][string]$Device,
    [string]$DeviceProfile, [string]$SaveDevice, [switch]$ListDevices,
    [string]$RetroArchPath,
    [string]$Source,
    [string[]]$Only = @(),
    [string[]]$DeviceOnly, [string[]]$LeaveOut, [string]$Top, [string]$Region, [string[]]$RegionOrder,
    [switch]$NoHacks, [switch]$GamesList, [switch]$AllGames, [switch]$NoArt, [switch]$Force, [switch]$Plan,
    [switch]$Exact, [switch]$NoExact, [switch]$Yes, [string]$RemoveList, [switch]$NoCopy,   # (the last two: the window, for the games ticked there)
    # Generic: use this saved profile / don't ask, save what it finds under this name / don't ask, go with the best guess
    [string]$ProfileName, [string]$SaveProfile, [switch]$NoPrompt,
    [switch]$DetectOnly,   # the window: prints the plan as JSON
    [string]$ReadFolders   # -FromDevice of the other scripts: where the card has each system's games, into this file
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"   # Read-ExportPicks, Import-AnyCsv
. "$PSScriptRoot\ExportRules.ps1"
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$SevenZip = Get-SevenZip

# ------------------------------------------------------------------ saved devices
if ($ListDevices) {
    $devices = @(Read-Devices)
    if (-not $devices.Count) { Write-Host "No saved devices yet ($DevicesFile). Save one with -SaveDevice NAME." }
    foreach ($d in $devices) {
        Write-Host ("  $($d.Name): $($d.Device)" + $(if ($d.Layout) { " ($($d.Layout))" } else { '' }) + " at $($d.Destination)" +
                    $(if ($d.NoHacks) { ', no hacks' } else { '' }) + $(if ($d.NoArt) { ', no cover art' } else { '' }) + $(if ($d.Exact) { ', exact copy' } else { '' }) +
                    $(if ($d.Systems) { "; only $(@($d.Systems) -join ', ')" } else { '' }) + $(if ($d.LeaveOut) { "; leaves out $(@($d.LeaveOut) -join ', ')" } else { '' }) +
                    $(if ($d.Top -or $d.TopBy) { $t = New-Top $d.Top $d.TopBy; if (Test-Top $t) { "; $(Get-TopWords $t)" } }))
    }
    exit 0
}
$DeviceSystems = @()
if ($DeviceProfile) {
    # fills in what the command line leaves out
    $dev = Get-Device $DeviceProfile
    if (-not $dev) {
        $names = @(Read-Devices | ForEach-Object { $_.Name }) -join ', '
        throw "No saved device named '$DeviceProfile'. Saved devices: $(if ($names) { $names } else { 'none yet' })"
    }
    $DeviceProfile = $dev.Name
    if (-not $Destination) { $Destination = $dev.Destination }
    if (-not $Device -and $dev.Device) { $Device = @('Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'RetroArch', 'RetroPie', 'Batocera', 'Generic') | Where-Object { $_ -eq $dev.Device } | Select-Object -First 1 }
    if ($Device -eq 'Generic' -and -not $ProfileName -and $dev.Layout) { $ProfileName = $dev.Layout }
    if (-not $RetroArchPath -and $dev.RetroArchPath) { $RetroArchPath = $dev.RetroArchPath }
    if ($dev.NoHacks) { $NoHacks = [switch]$true }
    if ($dev.NoArt) { $NoArt = [switch]$true }
    if ($dev.Exact -and -not $PSBoundParameters.ContainsKey('Exact')) { $Exact = [switch]$true }
    $DeviceSystems = @($dev.Systems | Where-Object { $_ })
    if (-not $PSBoundParameters.ContainsKey('LeaveOut')) { $LeaveOut = @($dev.LeaveOut | Where-Object { $_ }) }
    if (-not $PSBoundParameters.ContainsKey('Top')) { $Top = Get-TopText (New-Top $dev.Top $dev.TopBy) }
    Write-Host "Device '$DeviceProfile': $Device at $Destination"
}
if ($NoExact) { $Exact = [switch]$false }
if (-not $Destination -or -not $Device) { throw 'Say where to copy to: -Destination and -Device, or -DeviceProfile NAME (a saved device).' }
foreach ($d in 'Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'RetroArch', 'RetroPie', 'Batocera', 'Generic') { if ($Device -eq $d) { $Device = $d } }   # as written in the layouts

# Where each system goes on each device. A folder of $null means the device gets none.
# Source: the system's folder in the collection. Filter: which of its files belong.
# Playlist: RetroArch's name for the system (its playlists, thumbnails and our roms\<name> folder).
$Layout = @(
    @{ Name = 'NES';  Source = 'NES';              Onion = 'Roms\FC';         Pocket = 'Assets\nes\common'
       Playlist = 'Nintendo - Nintendo Entertainment System'; RetroPie = 'nes'; Batocera = 'nes' }
    @{ Name = 'SNES'; Source = 'SNES';             Onion = 'Roms\SFC';        Pocket = 'Assets\snes\common'
       Playlist = 'Nintendo - Super Nintendo Entertainment System'; RetroPie = 'snes'; Batocera = 'snes' }
    @{ Name = 'GB';   Source = 'Game Boy';         Onion = 'Roms\GB';         Pocket = 'Assets\gb\common'
       Playlist = 'Nintendo - Game Boy'; RetroPie = 'gb'; Batocera = 'gb' }
    @{ Name = 'GBC';  Source = 'Game Boy Color';   Onion = 'Roms\GBC';        Pocket = 'Assets\gbc\common'
       Playlist = 'Nintendo - Game Boy Color'; RetroPie = 'gbc'; Batocera = 'gbc' }
    @{ Name = 'GBA';  Source = 'Game Boy Advance'; Onion = 'Roms\GBA';        Pocket = 'Assets\gba\common'
       Playlist = 'Nintendo - Game Boy Advance'; RetroPie = 'gba'; Batocera = 'gba' }
    @{ Name = 'MD';   Source = 'Mega Drive';       Onion = 'Roms\MD';         Pocket = 'Assets\genesis\common'; Filter = { $_.Name -notmatch '\(32X\)' }
       Playlist = 'Sega - Mega Drive - Genesis'; RetroPie = 'megadrive'; Batocera = 'megadrive' }
    @{ Name = '32X';  Source = 'Mega Drive';       Onion = 'Roms\THIRTYTWOX'; Pocket = 'Assets\32x\common';                  Filter = { $_.Name -match '\(32X\)' }
       Playlist = 'Sega - 32X'; RetroPie = 'sega32x'; Batocera = 'sega32x' }
    @{ Name = 'N64';  Source = 'Nintendo 64';      Onion = $null;             Pocket = 'Assets\n64\common'
       Playlist = 'Nintendo - Nintendo 64'; RetroPie = 'n64'; Batocera = 'n64' }
    @{ Name = 'PCE';  Source = 'TurboGrafx-16';    Onion = 'Roms\PCE';        Pocket = 'Assets\pce\common'; Filter = { $_.Name -notmatch '\(SuperGrafx\)' }
       Playlist = 'NEC - PC Engine - TurboGrafx 16'; RetroPie = 'pcengine'; Batocera = 'pcengine' }
    @{ Name = 'SGX';  Source = 'TurboGrafx-16';    Onion = 'Roms\SGFX';       Pocket = 'Assets\pce\common'; Filter = { $_.Name -match '\(SuperGrafx\)' }
       Playlist = 'NEC - PC Engine SuperGrafx'; RetroPie = 'pcengine'; Batocera = 'supergrafx' }
    @{ Name = 'WSC';  Source = 'WonderSwan Color'; Onion = 'Roms\WS';         Pocket = 'Assets\wonderswan\common'
       Playlist = 'Bandai - WonderSwan Color'; RetroPie = 'wonderswancolor'; Batocera = 'wswanc' }
    @{ Name = 'NDS';  Source = 'Nintendo DS';      Onion = 'Roms\NDS';        Pocket = 'Assets\nds\common'
       Playlist = 'Nintendo - Nintendo DS'; RetroPie = 'nds'; Batocera = 'nds' }
    @{ Name = '3DS';  Source = 'Nintendo 3DS';     Onion = $null;             Pocket = $null
       Playlist = 'Nintendo - Nintendo 3DS'; RetroPie = '3ds'; Batocera = '3ds' }
    @{ Name = 'LYNX'; Source = 'Atari Lynx';       Onion = 'Roms\LYNX';       Pocket = 'Assets\lynx\common'
       Playlist = 'Atari - Lynx'; RetroPie = 'atarilynx'; Batocera = 'lynx' }
    @{ Name = 'A2600'; Source = 'Atari 2600';     Onion = 'Roms\ATARI';      Pocket = 'Assets\2600\common'
       Playlist = 'Atari - 2600'; RetroPie = 'atari2600'; Batocera = 'atari2600' }
    @{ Name = 'A5200'; Source = 'Atari 5200';     Onion = 'Roms\FIFTYTWOHUNDRED'; Pocket = 'Assets\5200\common'
       Playlist = 'Atari - 5200'; RetroPie = 'atari5200'; Batocera = 'atari5200' }
    @{ Name = 'GG';   Source = 'Game Gear';        Onion = 'Roms\GG';         Pocket = 'Assets\gg\common'
       Playlist = 'Sega - Game Gear'; RetroPie = 'gamegear'; Batocera = 'gamegear' }
    @{ Name = 'SMS';  Source = 'Master System';    Onion = 'Roms\MS';         Pocket = 'Assets\sms\common'
       Playlist = 'Sega - Master System - Mark III'; RetroPie = 'mastersystem'; Batocera = 'mastersystem' }
    # Takes: the ROM types a device's emulator for the system loads, where some of ours aren't among them (from the
    # emulators' own lists: Onion's Gearsystem core, the Pocket's SG-1000 cores). Others are left out there, and listed.
    @{ Name = 'SG1000'; Source = 'SG-1000';        Onion = 'Roms\SEGASGONE';  Pocket = 'Assets\sg1000\common'
       Takes = @{ Onion = @('.sms', '.gg', '.sg', '.mv', '.bin', '.rom'); Pocket = @('.sg'); MustardOS = @('.sg', '.sms', '.gg', '.bin')
                  BananaOS = @('.sg', '.sms', '.gg', '.bin'); AmberELEC = @('.sms', '.gg', '.sg', '.mv', '.bin', '.rom')
                  Knulli = @('.sg', '.sms', '.gg', '.bin') }
       Playlist = 'Sega - SG-1000'; RetroPie = 'sg-1000'; Batocera = 'sg1000' }
    @{ Name = 'A7800'; Source = 'Atari 7800'; Onion = 'Roms\SEVENTYEIGHTHUNDRED'; Pocket = 'Assets\7800\common'
       Playlist = 'Atari - 7800'; RetroPie = 'atari7800'; Batocera = 'atari7800' }
    @{ Name = 'COLECO'; Source = 'ColecoVision'; Onion = 'Roms\COLECO'; Pocket = 'Assets\coleco\common'
       Playlist = 'Coleco - ColecoVision'; RetroPie = 'coleco'; Batocera = 'colecovision' }
    @{ Name = 'INTV'; Source = 'Intellivision'; Onion = 'Roms\INTELLIVISION'; Pocket = 'Assets\intv\common'
       Playlist = 'Mattel - Intellivision'; RetroPie = 'intellivision'; Batocera = 'intellivision' }
    @{ Name = 'VECTREX'; Source = 'Vectrex'; Onion = 'Roms\VECTREX'; Pocket = 'Assets\vectrex\common'
       Playlist = 'GCE - Vectrex'; RetroPie = 'vectrex'; Batocera = 'vectrex' }
    @{ Name = 'CHANF'; Source = 'Channel F'; Onion = 'Roms\FAIRCHILD'; Pocket = 'Assets\channel_f\common'
       Playlist = 'Fairchild - Channel F'; RetroPie = 'channelf'; Batocera = 'channelf' }
    @{ Name = 'POKEMINI'; Source = 'Pokemon Mini'; Onion = 'Roms\POKE'; Pocket = 'Assets\poke_mini\common'
       Playlist = 'Nintendo - Pokemon Mini'; RetroPie = 'pokemini'; Batocera = 'pokemini' }
    @{ Name = 'C64';  Source = 'Commodore 64';     Onion = 'Roms\COMMODORE';  Pocket = 'Assets\c64\common'
       Playlist = 'Commodore - 64'; RetroPie = 'c64'; Batocera = 'c64' }
    @{ Name = 'VB';   Source = 'Virtual Boy';      Onion = 'Roms\VB';         Pocket = 'Assets\virtualboy\common'
       Playlist = 'Nintendo - Virtual Boy'; RetroPie = 'virtualboy'; Batocera = 'virtualboy' }
    @{ Name = 'NGP';  Source = 'Neo Geo Pocket';   Onion = 'Roms\NGP';        Pocket = 'Assets\ngpc\common'
       Playlist = 'SNK - Neo Geo Pocket Color'; RetroPie = 'ngpc'; Batocera = 'ngpc' }
    @{ Name = 'PS1';  Source = 'PlayStation';      Onion = 'Roms\PS';         Pocket = 'Assets\playstation\common'; Disc = $true
       Playlist = 'Sony - PlayStation'; RetroPie = 'psx'; Batocera = 'psx' }
    @{ Name = 'PS2';  Source = 'PlayStation 2';    Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sony - PlayStation 2'; RetroPie = 'ps2'; Batocera = 'ps2' }
    @{ Name = 'PSP';  Source = 'PlayStation Portable'; Onion = $null;         Pocket = $null; Disc = $true
       Playlist = 'Sony - PlayStation Portable'; RetroPie = 'psp'; Batocera = 'psp' }
    @{ Name = 'SAT';  Source = 'Saturn';           Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sega - Saturn'; RetroPie = 'saturn'; Batocera = 'saturn' }
    @{ Name = 'DC';   Source = 'Dreamcast';        Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sega - Dreamcast'; RetroPie = 'dreamcast'; Batocera = 'dreamcast' }
    @{ Name = 'PCECD'; Source = 'TurboGrafx-CD';   Onion = 'Roms\PCECD';      Pocket = 'Assets\pcecd\common'; Disc = $true
       Playlist = 'NEC - PC Engine CD - TurboGrafx-CD'; RetroPie = 'pcengine'; Batocera = 'pcenginecd' }
    @{ Name = 'SCD'; Source = 'Sega CD';           Onion = 'Roms\SEGACD';     Pocket = 'Assets\megacd\common'; Disc = $true
       Playlist = 'Sega - Mega-CD - Sega CD'; RetroPie = 'segacd'; Batocera = 'segacd' }
    # arcade (built by Clean-Arcade.ps1): one folder per emulator. Zips keep MAME's short names; never unzipped.
    @{ Name = 'FBNEO'; Source = 'Arcade\FBNeo';   Onion = 'Roms\FBNEO';      Pocket = $null; Arcade = $true
       Playlist = 'FBNeo - Arcade Games'; RetroPie = 'fba'; Batocera = 'fbneo' }
    @{ Name = 'MAME'; Source = 'Arcade\MAME 2003-Plus'; Onion = 'Roms\ARCADE'; Pocket = $null; Arcade = $true; Samples = 'mame2003-plus'
       Playlist = 'MAME 2003-Plus'; RetroPie = 'mame-libretro'; Batocera = 'mame' }
)
# MustardOS (muOS), from its own system list (share/info/manifest/core.json): its folder in ROMS, muOS's name for the system (its folder
# in MUOS\info\catalogue, for box art), and other folder names muOS knows it by, used when the card has one. PS2: no emulator there.
$MuosSystems = @{
    NES = @('NES', 'Nintendo NES - Famicom', 'fc famicom nintendones nintendoentertainmentsystem nintendonintendoentertainmentsystem')
    SNES = @('SFC', 'Nintendo SNES - SFC', 'snes supernintendo superfamicom supernintendoentertainmentsystem nintendosnes nintendosupernintendoentertainmentsystem')
    GB = @('GB', 'Nintendo Game Boy', 'gameboy nintendogameboy nintendogb')
    GBC = @('GBC', 'Nintendo Game Boy Color', 'gameboycolor nintendogameboycolor nintendogbc')
    GBA = @('GBA', 'Nintendo Game Boy Advance', 'gameboyadvance nintendogameboyadvance nintendogba')
    MD = @('MD', 'Sega Mega Drive - Genesis', 'megadrive genesis gen segamegadrive segagenesis')
    '32X' = @('32X', 'Sega 32X', 'sega32x thirtytwox s32x')
    N64 = @('N64', 'Nintendo N64', 'nintendo64 nintendon64 nintendonintendo64')
    PCE = @('PCE', 'NEC PC Engine', 'pcengine tg16 turbografx16 turbografx necpcengine necturbografx16')
    SGX = @('SGFX', 'NEC PC Engine SuperGrafx', 'supergrafx necsupergrafx necsgfx')
    WSC = @('WSC', 'Bandai WonderSwan Color', 'ws wonderswancolor wonderswan bandaiwonderswancolor bandaiwonderswan')
    NDS = @('NDS', 'Nintendo DS', 'ds nintendods')
    '3DS' = @('3DS', 'Nintendo 3DS', 'n3ds nintendo3ds')
    LYNX = @('LYNX', 'Atari Lynx', 'atarilynx')
    A2600 = @('ATARI2600', 'Atari 2600', 'a2600 2600 atari twentysixhundred')
    A5200 = @('ATARI5200', 'Atari 5200', 'a5200 5200 fiftytwohundred')
    GG = @('GG', 'Sega Game Gear', 'gamegear segagamegear segagg')
    SMS = @('MS', 'Sega Master System', 'sms mastersystem segamastersystem segasms segams')
    SG1000 = @('SG1000', 'Sega SG-1000', 'segasg1000 segasgone')
    A7800 = @('ATARI7800', 'Atari 7800', 'a7800 7800 seventyeighthundred')
    COLECO = @('COLECO', 'ColecoVision', 'colecovision')
    INTV = @('INTELLIVISION', 'Mattel Intellivision', 'intv mattelintellivision')
    VECTREX = @('VECTREX', 'GCE Vectrex', 'gcevectrex gce')
    CHANF = @('CHANNELF', 'Fairchild Channel F', 'fairchild fairchildchannelf')
    POKEMINI = @('POKEMINI', 'Nintendo Pokemon Mini', 'pokemonmini poke nintendopokemonmini nintendopokemini')
    C64 = @('C64', 'Commodore C64', 'commodore64 commodore commodorec64')
    VB = @('VB', 'Nintendo Virtual Boy', 'virtualboy nintendovb')
    NGP = @('NGPC', 'SNK Neo Geo Pocket - Color', 'ngp neogeopocketcolor neogeopocket snkneogeopocketcolor snkneogeopocket')
    PS1 = @('PS', 'Sony PlayStation', 'psx ps1 playstation sonyplaystation sonypsx sonyps1')
    PSP = @('PSP', 'Sony PlayStation Portable', 'playstationportable sonypsp sonyplaystationportable')
    SAT = @('SATURN', 'Sega Saturn', 'segasaturn sat ss')
    DC = @('DC', 'Sega Dreamcast', 'dreamcast segadreamcast segadc')
    PCECD = @('PCECD', 'NEC PC Engine CD', 'pcenginecd turbografxcd tgcd necpcenginecd necturbografxcd')
    SCD = @('SEGACD', 'Sega Mega CD - Sega CD', 'megacd segamegacd segasegacd segamcd segascd scd megadrivecd mdsegacd mdcd genesiscd gencd')
    FBNEO = @('FBNEO', 'Arcade', 'fba')
    MAME = @('MAME', 'Arcade', '')
}
foreach ($s in $Layout) { $s.MustardOS = $(if ($MuosSystems.ContainsKey($s.Name)) { 'ROMS\' + $MuosSystems[$s.Name][0] } else { $null }) }
# BIOS files its default emulators can't do without (in MUOS\bios): name to show, pattern
$MuosBiosNeed = @{
    COLECO = @(, @('colecovision.rom', 'colecovision\.rom')); INTV = @(@('exec.bin', 'exec\.bin'), @('grom.bin', 'grom\.bin'))
    SCD = @(, @('bios_CD_U.bin (for European and Japanese games bios_CD_E.bin and bios_CD_J.bin)', 'bios_CD_[UEJ]\.bin'))
    PCECD = @(, @('syscard3.pce', 'syscard3\.pce')); CHANF = @(@('sl31253.bin (or sl90025.bin)', 'sl(31253|90025)\.bin'), @('sl31254.bin', 'sl31254\.bin'))
}
# BananaOS and AmberELEC, from their own system lists (systems.conf, es_systems.cfg): the folder of each system they run
$BananaSystems = @{
    NES = 'nes'; SNES = 'snes'; GB = 'gb'; GBC = 'gbc'; GBA = 'gba'; MD = 'megadrive'; '32X' = 'sega32x'; N64 = 'n64'; PCE = 'pcengine'
    WSC = 'wonderswancolor'; NDS = 'nds'; LYNX = 'atarilynx'; A2600 = 'atari2600'; A5200 = 'atari5200'; GG = 'gamegear'; SMS = 'mastersystem'; SG1000 = 'sg-1000'
    A7800 = 'atari7800'; COLECO = 'coleco'; INTV = 'intellivision'; VECTREX = 'vectrex'; POKEMINI = 'pokemini'; C64 = 'c64'; VB = 'virtualboy'; NGP = 'ngpc'
    PS1 = 'psx'; PSP = 'psp'; DC = 'dreamcast'; PCECD = 'pcenginecd'; SCD = 'megacd'; FBNEO = 'arcade'
}
$AmberSystems = $BananaSystems.Clone()
$AmberSystems.SCD = 'segacd'; $AmberSystems.SGX = 'sgfx'; $AmberSystems.CHANF = 'channelf'; $AmberSystems.SAT = 'saturn'; $AmberSystems.FBNEO = 'fbneo'; $AmberSystems.MAME = 'mame'
foreach ($s in $Layout) {
    $s.BananaOS = $(if ($BananaSystems.ContainsKey($s.Name)) { 'roms\' + $BananaSystems[$s.Name] } else { $null })
    $s.AmberELEC = $AmberSystems[$s.Name]
    $s.Knulli = 'roms\' + $s.Batocera   # (its own system list, es_systems.yml, has Batocera's names)
}
# Systems these split in two where the collection has one folder: ROM type -> the folder it goes to
$ByType = @{
    BananaOS = @{ NES = [ordered]@{ '.fds' = 'roms\fds' } }
    AmberELEC = @{ NES = [ordered]@{ '.fds' = 'fds' }; WSC = [ordered]@{ '.ws' = 'wonderswan' }; NGP = [ordered]@{ '.ngp' = 'ngp' } }
    Knulli = @{ NES = [ordered]@{ '.fds' = 'roms\fds' }; WSC = [ordered]@{ '.ws' = 'roms\wswan' }; NGP = [ordered]@{ '.ngp' = 'roms\ngp' } }
}
$SplitNames = @{ '.fds' = 'Famicom Disk System'; '.ws' = 'WonderSwan'; '.ngp' = 'Neo Geo Pocket' }
# BIOS files their default emulators can't do without (in bios); FDS: when such games go along
$FdsBios = @(, @('disksys.rom', 'disksys\.rom'))
$LynxBios = @(, @('lynxboot.img', 'lynxboot\.img'))
$CardBiosNeed = @{
    BananaOS = @{ FDS = $FdsBios; COLECO = $MuosBiosNeed.COLECO; INTV = $MuosBiosNeed.INTV; PCECD = $MuosBiosNeed.PCECD; SCD = $MuosBiosNeed.SCD; LYNX = $LynxBios }
    AmberELEC = @{ FDS = $FdsBios; INTV = $MuosBiosNeed.INTV; PCECD = $MuosBiosNeed.PCECD; SCD = $MuosBiosNeed.SCD; CHANF = $MuosBiosNeed.CHANF; LYNX = $LynxBios
                   COLECO = @(, @('Machines and Databases (the folders of blueMSX)', 'machines')) }
    # (Knulli brings blueMSX's folders itself)
    Knulli = @{ FDS = $FdsBios; INTV = $MuosBiosNeed.INTV; PCECD = $MuosBiosNeed.PCECD; SCD = $MuosBiosNeed.SCD; CHANF = $MuosBiosNeed.CHANF; LYNX = $LynxBios }
}
# Where each device's emulators look for MAME 2003-Plus's sound samples (under -Destination)
$SamplesDir = @{ Onion = 'BIOS'; MustardOS = 'MUOS\bios'; AmberELEC = 'bios'; Knulli = 'bios'; RetroArch = 'system'; RetroPie = 'BIOS'; Batocera = 'bios' }
# The Pocket has two PlayStation cores, each with a folder of its own: psx is used when the card has only that one
$PsxCore = 'Cores\akoaysigod.PSX'; $PlayStationCore = 'Cores\GuardianSoul.PlayStation'
# Pocket systems whose ROMs may need converting for the core
$PocketConverts = @('MD', 'N64', 'PCE', 'SGX')
# BIOS files the Pocket's cores need, by the system's folder: the folders they may be in, and what (name to show, pattern), all needed
$PocketBios = @{
    'Assets\nds\common' = @{ In = @('Assets\nds\common'); Need = @(@('bios9.bin', 'bios9\.bin'), @('bios7.bin', 'bios7\.bin'), @('firmware.bin', 'firmware\.bin')) }
    'Assets\5200\common' = @{ In = @('Assets\5200\common'); Need = @(, @('5200.rom', '5200\.rom')) }
    'Assets\vectrex\common' = @{ In = @('Assets\vectrex\common'); Need = @(, @('vectrex.bin', 'vectrex\.bin')) }
    'Assets\megacd\common' = @{ In = @('Assets\megacd\common'); Need = @(, @('a Sega CD BIOS (any name, .bin)', '.+\.bin')) }
    'Assets\pcecd\common' = @{ In = @('Assets\pcecd\common', 'Assets\pcecd\frazilpop.PCEngineCD')
                               Need = @(, @("bios_3_0_usa.pce (Mazamars312's core) or bios_3_0_jap.pce (Frazilpop's)", 'bios_\d_\d_(usa|jap)\.pce')) }
    'Assets\playstation\common' = @{ In = @('Assets\playstation\common'); Need = @(, @('scph5501.bin (or another PlayStation BIOS, named like that)', 'scph\d+\.bin')) }
    'Assets\psx\common' = @{ In = @('Assets\psx\common'); Need = @(, @('scph1001.bin', 'scph1001\.bin')) }
}

# A system's folder on the destination for the chosen device, or $null when it has none
function Get-Target ($Sys) {
    if ($Device -eq 'Generic') {
        $f = $GenProf.Folders.($Sys.Name)
        if (-not $f) { return $null }
        return $(if ($GenProf.Root) { ($GenProf.Root -replace '/', '\') + '\' + $f } else { $f })
    }
    switch ($Device) {
        'RetroArch' { return "roms\$($Sys.Playlist)" }
        { $_ -in 'RetroPie', 'Batocera' } { return "roms\$($Sys[$Device])" }
        default { return $Sys[$Device] }
    }
}
$RomExt = '\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|rom|min|chf|crt|vb|ngp|ngc|npc)$'
$AllLayout = $Layout   # every system (Generic names folders for all of them)

$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) {
    $names = @($Layout | ForEach-Object { $_.Name })
    foreach ($o in $Only) { if ($o -notin $names) { throw "-Only: unknown system '$o'. Use: $($names -join ', ')" } }
    $Layout = @($Layout | Where-Object { $Only -contains $_.Name })
}
if ($PSBoundParameters.ContainsKey('DeviceOnly')) {
    $DeviceSystems = @($DeviceOnly -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ -and $_ -ne 'all' })
    foreach ($o in $DeviceSystems) { if (@($AllLayout | ForEach-Object { $_.Name }) -notcontains $o) { throw "-DeviceOnly: unknown system '$o'. Use: $(@($AllLayout | ForEach-Object { $_.Name }) -join ', ')" } }
}
$Kinds = @(Get-DeviceKinds $LeaveOut)
$RegionOrder = if ($PSBoundParameters['Region'] -or $PSBoundParameters['RegionOrder']) { @(Resolve-RegionOrder $PSBoundParameters) } else { @(Get-GuiRegions) }
$Tops = ConvertTo-Top $Top
if ($DeviceSystems.Count) {   # (the saved device's own, within -Only)
    $Layout = @($Layout | Where-Object { $DeviceSystems -contains $_.Name })
    if (-not $Layout.Count) { Write-Host "Nothing to export: $(if ($DeviceProfile) { $DeviceProfile } else { 'this device' }) takes only $($DeviceSystems -join ', ')."; exit 0 }
}
$Source = Assert-Target $Source -Quiet   # the collection: -Source, ROM_TARGET or the window's choice
if (-not (Test-Path -LiteralPath $Source)) { throw "Source not found: $Source" }
$Srv = $null
$Given = $Destination   # as the plan, profiles and saved devices name it
$OnServer = $Destination -like 'server:*'
if ($OnServer -or $Kinds.Count -or $Exact -or $RemoveList -or (Test-Top $Tops)) { foreach ($f in 'RemoteTools', 'Steps', 'RemoteLogin', 'PullGames', 'ExportServer') { . "$PSScriptRoot\$f.ps1" } }
if (-not $OnServer) {
    if (-not (Test-Path -LiteralPath $Destination)) { throw "Destination not found: $Destination (is the card attached?)" }
    $Destination = (Resolve-Path -LiteralPath $Destination).Path
    $ownDir = @{ MustardOS = 'MUOS'; BananaOS = 'banana'; Knulli = 'bios' }[$Device]
    if ($ownDir -and $Destination -match '[\\/]roms[\\/]?$') {   # its ROMS folder picked instead of the card itself: the card is meant
        $card = Split-Path $Destination.TrimEnd('\') -Parent
        if (Test-Path -LiteralPath (Join-Path $card $ownDir)) {
            Write-Host "  $($Destination.TrimEnd('\')) is the games folder of a $Device card, so the export goes to the card itself: $card"
            $Destination = $card
        }
    }
    $Given = $Destination
}
$chdman = @((Get-Command chdman.exe -ErrorAction SilentlyContinue).Source, (Join-Path (Split-Path $PSScriptRoot -Parent) 'bin\chdman.exe')) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

# ------------------------------------------------------------------ Generic: fit an existing layout
$ProfilesFile = Get-UserFile 'export-profiles.json'
# Folder names front ends use for each system, besides the devices' own (compared in lower case, letters and digits only)
$Aliases = @{
    NES = @('fc', 'famicom', 'nintendo entertainment system', 'nintendo'); SNES = @('sfc', 'super famicom', 'super nintendo')
    GB = @('game boy', 'gameboy'); GBC = @('game boy color', 'gameboy color'); GBA = @('game boy advance', 'gameboy advance')
    MD = @('genesis', 'sega genesis', 'mega drive', 'sega mega drive', 'megadrive', 'md'); '32X' = @('32x', 'sega 32x', 'thirtytwox')
    N64 = @('n64', 'nintendo 64'); PCE = @('tg16', 'turbografx 16', 'turbografx', 'pc engine', 'pce'); SGX = @('sgx', 'sgfx', 'supergrafx')
    WSC = @('ws', 'wsc', 'wonderswan', 'wonderswan color', 'wswan'); NDS = @('ds', 'nds', 'nintendo ds'); '3DS' = @('3ds', 'n3ds', 'nintendo 3ds', 'citra', 'azahar'); LYNX = @('lynx', 'atari lynx')
    A2600 = @('2600', 'a2600', 'atari 2600', 'atari', 'vcs'); A5200 = @('5200', 'a5200', 'atari 5200'); VECTREX = @('vectrex', 'gce vectrex')
    GG = @('gg', 'gamegear', 'game gear', 'sega game gear')
    SMS = @('sms', 'ms', 'mastersystem', 'master system', 'sega master system', 'mark iii', 'sega mark iii'); SG1000 = @('sg1000', 'sg 1000', 'sega sg 1000', 'segasgone', 'sc3000', 'sg')
    A7800 = @('7800', 'a7800', 'atari 7800', 'atari7800', 'prosystem', 'seventyeighthundred'); COLECO = @('coleco', 'colecovision', 'cv'); INTV = @('intv', 'intellivision', 'mattel intellivision'); CHANF = @('channelf', 'channel f', 'fairchild', 'fairchild channel f', 'chanf'); POKEMINI = @('pokemini', 'pokemon mini', 'poke', 'pm')
    C64 = @('c64', 'commodore', 'commodore 64', 'commodore64', 'vice'); VB = @('vb', 'virtualboy', 'virtual boy', 'nintendo virtual boy')
    NGP = @('ngp', 'ngpc', 'neo geo pocket', 'neogeo pocket', 'neo geo pocket color', 'neogeo pocket color'); PS1 = @('ps1', 'ps', 'psx', 'playstation'); PS2 = @('ps2', 'playstation 2')
    PSP = @('psp', 'playstation portable'); SAT = @('saturn', 'sega saturn', 'ss'); DC = @('dc', 'dreamcast', 'sega dreamcast')
    PCECD = @('pcecd', 'pce cd', 'pc engine cd', 'tgcd', 'turbografx cd', 'pcenginecd'); SCD = @('segacd', 'sega cd', 'megacd', 'mega cd', 'sega mega cd', 'scd', 'mcd')
    FBNEO = @('fbneo', 'fba', 'fbalpha', 'finalburn', 'finalburn neo', 'final burn neo')
    MAME = @('mame', 'arcade', 'mame2003', 'mame 2003 plus', 'mame2003plus', 'mame libretro')
}
$Styles = @('Batocera', 'RetroPie', 'Onion', 'RetroArch')
$ArtDirs = @('Imgs', 'boxart', 'covers', 'images', 'media', 'box2dfront')
# folders that are never a system's games
$NotSystems = @('imgs', 'images', 'media', 'thumbnails', 'bios', 'saves', 'states', 'screenshots', 'cores', 'system volume information')

function Get-NameKey ([string]$Name) { return ($Name.ToLower() -replace '[^a-z0-9]', '') }
# A system's folder name in one device's style ($null when that device has none)
function Get-StyleName ($Sys, [string]$Style) {
    if ($Style -eq 'RetroArch') { return $Sys.Playlist }
    $v = $Sys[$Style]
    if ($v) { return ($v -split '[\\/]')[-1] } else { return $null }
}
# Folder name key -> systems it can mean, in order of preference (a system's own names first)
function Get-SystemKeys {
    $out = @{}
    foreach ($s in $AllLayout) {
        $names = @(foreach ($st in 'Batocera', 'RetroArch', 'Onion', 'RetroPie') { Get-StyleName $s $st }) + @($Aliases[$s.Name]) + @($s.Name)
        foreach ($n in $names) {
            if (-not $n) { continue }
            $k = Get-NameKey $n
            if (-not $out.ContainsKey($k)) { $out[$k] = New-Object System.Collections.Generic.List[string] }
            if (-not $out[$k].Contains($s.Name)) { $out[$k].Add($s.Name) }
        }
    }
    return $out
}
# A device these tools know, from the files at the top of the destination (a hint for the plan)
function Get-LooksLike ([string]$Dest) {
    $top = @(Get-ChildItem -LiteralPath $Dest -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.Name.ToLower() })
    if (($top -contains 'playlists' -and $top -contains 'thumbnails') -or $top -contains 'retroarch.cfg') { return 'RetroArch' }
    if ($top -contains '.tmp_update' -or $top -contains 'miyoo') { return 'Onion' }
    if ($top -contains 'assets' -and $top -contains 'cores' -and $top -contains 'platforms') { return 'Pocket' }
    if ($top -contains 'muos' -and $top -contains 'roms') { return 'MustardOS' }
    if ($top -contains 'banana' -and $top -contains 'roms') { return 'BananaOS' }
    if ($top -contains 'gamedata' -and $top -contains 'bios') { return 'AmberELEC' }
    if ($top -contains 'roms' -and (Test-Path -LiteralPath (Join-Path $Dest 'system\knulli.conf'))) { return 'Knulli' }
    if ($top -contains 'batocera-boot.conf' -or $top -contains 'batocera') { return 'Batocera' }
    if ($top -contains 'retropie' -or $top -contains 'retropiemenu') { return 'RetroPie' }
    return $null
}
# What is on the destination, and how our systems best fit it: a profile (without a name)
function Find-GenericLayout ([string]$Dest) {
    $keys = Get-SystemKeys
    $byParent = @{}
    foreach ($d in @(Get-ChildItem -LiteralPath $Dest -Directory -Recurse -Depth 2 -Force -ErrorAction SilentlyContinue)) {
        $rel = $d.FullName.Substring($Dest.TrimEnd('\').Length + 1)
        if (@($rel -split '\\' | Where-Object { $_ -match '^[.$]' -or $NotSystems -contains $_.ToLower() }).Count) { continue }
        $k = Get-NameKey $d.Name
        if (-not $keys.ContainsKey($k)) { continue }
        $parent = Split-Path $d.FullName -Parent
        if (-not $byParent.ContainsKey($parent)) { $byParent[$parent] = New-Object System.Collections.Generic.List[object] }
        $byParent[$parent].Add(@{ Path = $d.FullName; Name = $d.Name; Systems = $keys[$k] })
    }
    # the games folder: the parent holding the most system folders (on a tie the shallowest, then by name)
    $root = $null
    if ($byParent.Count) {
        $root = @($byParent.Keys | Sort-Object @{ e = { -$byParent[$_].Count } }, @{ e = { ($_ -split '\\').Count } }, @{ e = { $_.ToUpperInvariant() } })[0]
    }
    $found = @{}
    if ($root) {
        foreach ($c in @($byParent[$root] | Sort-Object @{ e = { $_.Path.ToUpperInvariant() } })) {
            # a folder goes to the first of its systems that has none yet ('pcengine': PCE, then PC Engine CD)
            foreach ($s in $c.Systems) { if (-not $found.ContainsKey($s)) { $found[$s] = $c.Name; break } }
        }
    } else {
        $roms = @(Get-ChildItem -LiteralPath $Dest -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'roms' } | Select-Object -First 1)
        $root = Join-Path $Dest $(if ($roms) { $roms[0].Name } else { 'roms' })
    }
    # naming style: the device whose names match the folders found best
    $best = 'Batocera'; $bestScore = 0
    foreach ($st in $Styles) {
        $score = @($AllLayout | Where-Object { $found.ContainsKey($_.Name) -and "$(Get-StyleName $_ $st)".ToLower() -eq $found[$_.Name].ToLower() }).Count
        if ($score -gt $bestScore) { $best = $st; $bestScore = $score }
    }
    $folders = [ordered]@{}
    foreach ($s in $AllLayout) {
        $folders[$s.Name] = if ($found.ContainsKey($s.Name)) { $found[$s.Name] } elseif (Get-StyleName $s $best) { Get-StyleName $s $best } else { Get-StyleName $s 'Batocera' }
    }
    # zipped or not, discs as .chd or folders, box art: as the folders found hold them
    $zips = 0; $raw = 0; $chd = 0; $cue = 0; $art = [ordered]@{}
    foreach ($s in $AllLayout) {
        if (-not $found.ContainsKey($s.Name)) { continue }
        foreach ($e in @(Get-ChildItem -LiteralPath (Join-Path $root $found[$s.Name]) -Force -ErrorAction SilentlyContinue)) {
            $low = $e.Name.ToLower()
            if ($e.PSIsContainer) {
                $inside = @(Get-ChildItem -LiteralPath $e.FullName -File -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.Name.ToLower() })
                if (@($ArtDirs | Where-Object { $_.ToLower() -eq $low }).Count -and @($inside | Where-Object { $_.EndsWith('.png') }).Count) {
                    $art[$e.Name] = 1 + $(if ($art.Contains($e.Name)) { $art[$e.Name] } else { 0 })
                } elseif ($s.Disc -and @($inside | Where-Object { $_ -match '\.(cue|gdi|cdi)$' }).Count) { $cue++ }
            }
            elseif ($low -match '\.(zip|7z)$') { $zips++ }
            elseif ($low.EndsWith('.chd')) { $chd++ }
            elseif ($low -match $RomExt -or $low -match '\.(a26|nds|lnx)$') { $raw++ }
            elseif ($low -match '\.(cue|gdi|cdi)$') { $cue++ }
        }
    }
    $artDir = $null; $artMost = 0
    foreach ($k in $art.Keys) { if ($art[$k] -gt $artMost) { $artDir = $k; $artMost = $art[$k] } }
    $order = @($AllLayout | ForEach-Object { $_.Name })
    return [ordered]@{
        Destination = $Dest; Root = $(if ($root.TrimEnd('\') -ne $Dest.TrimEnd('\')) { $root.Substring($Dest.TrimEnd('\').Length + 1) -replace '\\', '/' } else { '' })
        Folders = $folders; Found = @($order | Where-Object { $found.ContainsKey($_) }); Style = $best
        Unzip = ($raw -gt $zips); Discs = $(if ($cue -gt $chd -or -not $chdman) { 'folder' } else { 'chd' }); Art = $artDir; LooksLike = (Get-LooksLike $Dest)
    }
}
function Read-ExportProfiles {
    if (-not (Test-Path -LiteralPath $ProfilesFile)) { return @() }
    try { return @((Get-Content -LiteralPath $ProfilesFile -Raw -Encoding UTF8 | ConvertFrom-Json).Profiles) } catch { return @() }
}
function Save-ExportProfile ($Prof) {
    $all = @(Read-ExportProfiles | Where-Object { $_.Name -ne $Prof.Name }) + @($Prof)
    $json = ConvertTo-Json @{ Profiles = $all } -Depth 6
    [IO.File]::WriteAllText($ProfilesFile + '.part', $json, (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath ($ProfilesFile + '.part') -Destination $ProfilesFile -Force
}
# A destination, to compare with others
function Get-DestKey ([string]$Dest) { if ($Dest -like 'server:*') { $Dest.Replace('\', '/').TrimEnd('/') } else { ([IO.Path]::GetFullPath($Dest)).TrimEnd('\') } }
# A saved profile, by its name or by the destination it was made for
function Get-ExportProfile ([string]$Name, [string]$Dest) {
    foreach ($p in Read-ExportProfiles) {
        if ($Name -and $p.Name -eq $Name) { return $p }
        if (-not $Name -and $Dest -and $p.Destination -and (Get-DestKey $p.Destination) -eq (Get-DestKey $Dest)) { return $p }
    }
    return $null
}
function Get-DefaultProfileName ([string]$Dest) {
    $base = [IO.Path]::GetFileName($Dest.TrimEnd('\', '/'))
    if (-not $base) { $base = $Dest.TrimEnd('\', '/') }
    return "$base ($((Get-Date).ToString('yyyy-MM-dd')))"
}
# The plan, as lines for the person to read
function Get-PlanLines ($Prof, $Systems) {
    $root = ($Prof.Root -replace '/', '\')
    $out = New-Object System.Collections.Generic.List[string]
    if ($Prof.LooksLike) {
        $a = if ('AEIOU'.Contains($Prof.LooksLike.Substring(0, 1))) { 'an' } else { 'a' }
        $out.Add("This looks like $a $($Prof.LooksLike) card or folder: -Device $($Prof.LooksLike) fits it exactly.")
    }
    $found = @($Prof.Found)
    $where = if ($root -and $Prof.Destination -like 'server:*') { $Prof.Destination.TrimEnd('/') + '/' + $Prof.Root } elseif ($root) { Join-Path $Prof.Destination $root } else { $Prof.Destination }
    if ($found.Count) { $out.Add("Games folder: $where ($($found.Count) system folders there, named like $($Prof.Style))") }
    else { $out.Add("No system folders found: games go to $where, in folders named like $($Prof.Style)") }
    foreach ($s in $Systems) {
        $f = $Prof.Folders.($s.Name)
        if ($f) { $out.Add(("  {0,-6} -> {1}{2}" -f $s.Name, $(if ($root) { "$root\$f" } else { $f }), $(if ($found -contains $s.Name) { '' } else { '   (new folder)' }))) }
    }
    $out.Add('  ROMs: ' + $(if ($Prof.Unzip) { 'unzipped (as the folders found hold them)' } else { 'zipped' + $(if ($found.Count) { ' (as the folders found hold them)' } else { '' }) }))
    $out.Add('  Disc games: ' + $(if ($Prof.Discs -eq 'chd') { '.chd per disc' } else { 'a folder per game (.cue/.bin)' }))
    $out.Add('  Box art: ' + $(if ($Prof.Art) { "<system folder>/$($Prof.Art)/<game>.png" } else { 'none (no picture folders found; most front ends fetch their own)' }))
    return $out
}

# Where a card has the games of each system: the collection's folder -> folders on the card. Looks like the device that was
# chosen first, then like any other, so that a wrong choice still finds them. (Read-FromDevice in RomDats.ps1 asks for it.)
if ($ReadFolders) {
    $GenProf = $null; $like = Get-LooksLike $Destination
    if ($like -and $like -ne $Device) { Write-Host "The card looks like $like, so it is read as that (not $Device)"; $Device = $like }
    if ($Device -eq 'Generic') { $GenProf = Get-ExportProfile -Dest $Destination }
    $chose = $Device; $found = [ordered]@{}
    $devices = @(if ($Device -ne 'Generic' -or $GenProf) { $Device } else { 'Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'RetroArch', 'RetroPie', 'Batocera' })
    foreach ($s in $AllLayout) {
        $name = @{ '32X' = 'MD'; SGX = 'PCE'; FBNEO = 'ARCADE'; MAME = 'ARCADE' }[$s.Name]; if (-not $name) { $name = $s.Name }
        $folder = @($AcquiredNames | Where-Object { $_[0] -eq $name })[0][1]
        foreach ($Device in $devices) {
            $t = Get-Target $s; $p = if ($t) { Join-Path $Destination $t }
            if ($p -and [IO.Directory]::Exists($p) -and @($found[$folder]) -notcontains $p) { $found[$folder] = @(@($found[$folder]) + $p | Where-Object { $_ }) }
        }
    }
    if (-not $found.Count) { Write-Host "No $chose game folders found on $Destination. Choose the card itself, not a folder on it, and check the kind of device." -ForegroundColor Red; exit 1 }
    [IO.File]::WriteAllText($ReadFolders, (ConvertTo-Json @{ Device = $chose; Folders = $found } -Depth 4 -Compress))
    exit 0
}

try {   # (to the end: a server is closed however this ends)
if ($OnServer) { $Srv = Open-ExportServer $Destination; $Destination = $Srv.Stage }
$Shown = if ($Srv) { $Srv.Label } else { $Destination }

# Generic: the saved profile to use, or the detected layout (asked about, then saved)
$GenProf = $null
if ($Device -eq 'Generic') {
    if ($ProfileName) {
        $GenProf = Get-ExportProfile -Name $ProfileName
        if (-not $GenProf) {
            $names = @(Read-ExportProfiles | ForEach-Object { $_.Name }) -join ', '
            throw "No export profile named '$ProfileName'. Saved profiles: $(if ($names) { $names } else { 'none yet' })"
        }
        Write-Host "Using your export profile '$($GenProf.Name)'"
    } else {
        $saved = if ($SaveProfile) { $null } else { Get-ExportProfile -Dest $Given }
        if ($saved -and $DetectOnly) {
            $saved | Add-Member -NotePropertyName Saved -NotePropertyValue $true -Force
            $saved | Add-Member -NotePropertyName Lines -NotePropertyValue @(Get-PlanLines $saved $AllLayout) -Force
            Write-Output ('PLAN-JSON ' + (ConvertTo-Json $saved -Depth 6 -Compress)); exit 0
        }
        if ($saved) { $GenProf = $saved; Write-Host "Using your export profile '$($saved.Name)' (saved for $Given; -ProfileName picks another)" }
        else {
            if ($Srv) {   # its folders and file names, looked at as a local folder
                $look = New-ServerSkeleton $Srv
                try { $GenProf = Find-GenericLayout $look } finally { Remove-Item -LiteralPath $look -Recurse -Force -ErrorAction SilentlyContinue }
                $GenProf.Destination = $Given
            } else { $GenProf = Find-GenericLayout $Destination }
            $name = if ($SaveProfile) { $SaveProfile } else { Get-DefaultProfileName $Given }
            if ($DetectOnly) {
                $GenProf['Name'] = $name; $GenProf['Saved'] = $false; $GenProf['Lines'] = @(Get-PlanLines $GenProf $AllLayout)
                Write-Output ('PLAN-JSON ' + (ConvertTo-Json $GenProf -Depth 6 -Compress)); exit 0
            }
            Write-Host ''
            foreach ($l in (Get-PlanLines $GenProf $Layout)) { Write-Host $l }
            if (-not $Plan) {
                if (-not $NoPrompt -and -not $SaveProfile) {
                    if ([Console]::IsInputRedirected) { throw 'A Generic export asks first: run it in a console, or add -NoPrompt (go with the plan above) or -ProfileName NAME.' }
                    if ((Read-Host 'Go ahead? [Y/n]').Trim().ToLower().StartsWith('n')) { Write-Host 'Cancelled: nothing was copied.'; exit 1 }
                    $typed = (Read-Host "Name for these choices, to use them again (Enter for `"$name`")").Trim()
                    if ($typed) { $name = $typed }
                }
                $GenProf['Name'] = $name; $GenProf['Created'] = (Get-Date).ToString('yyyy-MM-dd')
                Save-ExportProfile $GenProf
                Write-Host "Saved as export profile '$name' ($ProfilesFile): later exports to $Given use it without asking."
            }
        }
    }
    if ($GenProf.Discs -eq 'folder') { $chdman = $null }
}
if ($SaveDevice) {
    $saved = Save-Device @{ Name = $SaveDevice; Device = $Device; Layout = $(if ($Device -eq 'Generic' -and $GenProf -and $GenProf.Name) { $GenProf.Name } else { '' })
                            Destination = $Given; RetroArchPath = $RetroArchPath; NoHacks = [bool]$NoHacks; NoArt = [bool]$NoArt
                            Systems = $(if ($DeviceSystems.Count) { $DeviceSystems } elseif ($Only) { @($Layout | ForEach-Object { $_.Name }) } else { @() }); LeaveOut = $Kinds; Top = $Tops.Base; TopBy = $Tops.By; Exact = [bool]$Exact }
    $DeviceProfile = $saved.Name
    Write-Host "Saved as device '$($saved.Name)' ($DevicesFile): later, -DeviceProfile `"$($saved.Name)`" exports the same way, with its own game picks."
}

$RaRoot = if ($RetroArchPath) { $RetroArchPath } elseif ($Srv) { [string]$Srv.Path } else { $Destination }
if ($Srv -and $Device -eq 'RetroArch' -and -not $RaRoot.StartsWith('/')) {
    throw 'RetroArch on a server: say where it sees that folder there, with -RetroArchPath (for example /storage/emulated/0/RetroArch).'
}

# ------------------------------------------------------------------ helpers
# A file at the destination: is it there, how big is it ($null: not there), the names in a folder
function Test-There ([string]$Path) { if ($Srv) { $Srv.Have.ContainsKey((Get-ServerRel $Srv $Path)) } else { [IO.File]::Exists($Path) -or [IO.Directory]::Exists($Path) } }
function Get-SizeThere ([string]$Path) { if ($Srv) { $Srv.Have[(Get-ServerRel $Srv $Path)] } elseif ([IO.File]::Exists($Path)) { (New-Object IO.FileInfo $Path).Length } }
function Get-NamesThere ([string]$Dir) {
    if (-not $Srv) { if (Test-Path -LiteralPath $Dir) { Get-ChildItem -LiteralPath $Dir -File | ForEach-Object { $_.Name } }; return }
    $d = (Get-ServerRel $Srv $Dir) + '/'
    foreach ($p in $Srv.Have.Keys) { if ($p.StartsWith($d, [StringComparison]::OrdinalIgnoreCase) -and -not $p.Substring($d.Length).Contains('/')) { $p.Substring($d.Length) } }
}

# The ROM inside a zip: the largest entry with a ROM extension
function Get-RomEntry ($Zip) {
    return @($Zip.Entries | Where-Object { $_.Name -match $RomExt } | Sort-Object Length -Descending)[0]
}

function Read-Entry ($Entry) {
    $ms = New-Object IO.MemoryStream; $s = $Entry.Open(); $s.CopyTo($ms); $s.Dispose(); return , $ms.ToArray()   # (the comma: as one array, not byte by byte)
}

function Test-SegaHeader ([byte[]]$b, [int]$at) {
    return $b.Length -ge $at + 4 -and $b[$at] -eq 0x53 -and $b[$at + 1] -eq 0x45 -and $b[$at + 2] -eq 0x47 -and $b[$at + 3] -eq 0x41   # "SEGA"
}

Add-Type -TypeDefinition @'
public static class SmdTool {
    // .smd copier dump -> plain ROM: drop the 512-byte header, un-interleave each 16 KB block
    public static byte[] FromSmd(byte[] d) {
        int n = (d.Length - 512) / 16384;
        if (d[0] > 0 && d[0] < n) n = d[0];   // the header's block count; anything after it is junk
        byte[] o = new byte[n * 16384];
        for (int b = 0; b < n; b++) {
            int src = 512 + b * 16384, dst = b * 16384;
            for (int i = 0; i < 8192; i++) { o[dst + i * 2] = d[src + 8192 + i]; o[dst + i * 2 + 1] = d[src + i]; }
        }
        return o;
    }
    // N64 .v64 (byte-swapped) and .n64 (little-endian) dumps -> the .z64 byte order
    public static byte[] ToZ64(byte[] d) {
        byte[] o = new byte[d.Length - d.Length % 4];
        bool v64 = d[0] == 0x37;
        for (int i = 0; i + 3 < o.Length; i += 4) {
            if (v64) { o[i] = d[i + 1]; o[i + 1] = d[i]; o[i + 2] = d[i + 3]; o[i + 3] = d[i + 2]; }
            else { o[i] = d[i + 3]; o[i + 1] = d[i + 2]; o[i + 2] = d[i + 1]; o[i + 3] = d[i]; }
        }
        return o;
    }
}
'@

# A Mega Drive ROM as a plain .bin: un-interleave .smd copier dumps, drop copier headers
function ConvertTo-PlainMd ([byte[]]$b, [string]$Ext) {
    if ((Test-SegaHeader $b 0x100) -or (Test-SegaHeader $b 0x101)) { return , $b }
    # .smd copier dump: 512-byte header with AA BB at bytes 8-9
    if ($b.Length -gt 16896 -and ($Ext -eq '.smd' -or ($b[8] -eq 0xAA -and $b[9] -eq 0xBB))) { return , [SmdTool]::FromSmd($b) }
    if (($b.Length % 16384) -eq 512) {
        $o = [SmdTool]::FromSmd($b)
        if (Test-SegaHeader $o 0x100) { return , $o }
        if (Test-SegaHeader $b 0x300) { $p = New-Object byte[] ($b.Length - 512); [Array]::Copy($b, 512, $p, 0, $p.Length); return , $p }
    }
    return , $b
}

# A ROM as the Pocket's core for its system loads it: Bytes and Ext
function ConvertTo-PocketRom ([string]$System, [byte[]]$b, [string]$Ext) {
    if ($System -eq 'MD') { return @{ Bytes = (ConvertTo-PlainMd $b $Ext); Ext = '.bin' } }
    if ($System -eq 'N64') {   # the core reads the .z64 byte order only
        $first = if ($b.Length -ge 4) { [BitConverter]::ToString($b, 0, 4) } else { '' }
        if ($first -in '37-80-40-12', '40-12-37-80') { return @{ Bytes = [SmdTool]::ToZ64($b); Ext = '.z64' } }
        return @{ Bytes = $b; Ext = $(if ($first -eq '80-37-12-40') { '.z64' } else { $Ext }) }
    }
    # PC Engine: no copier header; SuperGrafx games must be .sgx for the core to run them as such
    if ($b.Length % 8192 -eq 512) { $h = New-Object byte[] ($b.Length - 512); [Array]::Copy($b, 512, $h, 0, $h.Length); $b = $h }
    return @{ Bytes = $b; Ext = $(if ($System -eq 'SGX') { '.sgx' } else { '.pce' }) }
}

# RetroArch's thumbnail file name for a playlist label: these characters become _
function Get-ArtLabel ([string]$Name) { return ($Name -replace '[&*/:`<>?\\|"]', '_') }

# Arcade set name -> @(full title, genre), from the Arcade folder's report (empty when there is none)
$ArcadeTitles = @{}
$arcReport = Join-Path $Source 'Arcade\_cleanup report.csv'
if (Test-Path -LiteralPath $arcReport) {
    foreach ($r in (Import-Csv -LiteralPath $arcReport)) {
        if ($r.Action -eq 'kept' -and $r.Set) { $ArcadeTitles[$r.Set.ToLower()] = @($(if ($r.Title) { $r.Title } elseif ($r.Game) { $r.Game } else { $r.Set }), $r.Genre) }
    }
}
# A game's name in a playlist: its file name, or for an arcade set its full title
function Get-GameLabel ($Sys, [string]$Path) {
    $base = [IO.Path]::GetFileNameWithoutExtension($Path)
    if ($Sys.Arcade -and $ArcadeTitles.ContainsKey($base.ToLower())) { return $ArcadeTitles[$base.ToLower()][0] }
    return $base
}
function Test-ArcadeBios ([string]$Path) {
    $k = [IO.Path]::GetFileNameWithoutExtension($Path).ToLower()
    return ($ArcadeTitles.ContainsKey($k) -and $ArcadeTitles[$k][1] -eq 'BIOS')
}
function ConvertTo-XmlText ([string]$Text) { return $Text.Replace('&', '&amp;').Replace('<', '&lt;').Replace('>', '&gt;') }
# Onion's miyoogamelist.xml for an arcade folder: full names for our sets; other entries already there are kept
# ($Gone: the arcade sets just removed, as ./name.zip: their entries go too)
function Write-OnionGamelist ([string]$Dir, $Jobs, [string[]]$Gone) {
    $path = Join-Path $Dir 'miyoogamelist.xml'
    $ours = [ordered]@{}
    foreach ($j in $Jobs) {
        $base = [IO.Path]::GetFileNameWithoutExtension($j.To)
        $k = $base.ToLower()
        $title = if ($ArcadeTitles.ContainsKey($k)) { $ArcadeTitles[$k][0] } else { $base }
        if ($ArcadeTitles.ContainsKey($k) -and $ArcadeTitles[$k][1] -eq 'BIOS') { continue }
        $name = $title -replace '\s*\([^)]*\)\s*$', ''
        if (-not $name) { $name = $title }
        $ours['./' + [IO.Path]::GetFileName($j.To)] = @($name, $base)
    }
    $keep = @()
    if (Test-Path -LiteralPath $path) {
        foreach ($m in [regex]::Matches([IO.File]::ReadAllText($path), '(?s)<game>.*?</game>')) {
            $p = [regex]::Match($m.Value, '<path>(.*?)</path>')
            if ($p.Success -and -not $ours.Contains($p.Groups[1].Value) -and $Gone -notcontains [Net.WebUtility]::HtmlDecode($p.Groups[1].Value)) { $keep += $m.Value }
        }
    }
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add('<?xml version="1.0"?>'); $lines.Add('<gameList>')
    foreach ($k in $keep) { $lines.Add("`t$k") }
    $paths = [string[]]@($ours.Keys)
    $i = 0
    $sortKeys = [string[]]@($paths | ForEach-Object { $ours[$_][0].ToUpperInvariant() + [char]0 + ($i++).ToString('D7') })
    [Array]::Sort($sortKeys, $paths, [StringComparer]::Ordinal)
    foreach ($p in $paths) {
        $name, $base = $ours[$p]
        $img = if (Test-There (Join-Path $Dir "Imgs\$base.png")) { "`n`t`t<image>./Imgs/$(ConvertTo-XmlText $base).png</image>" } else { '' }
        $lines.Add("`t<game>`n`t`t<path>$(ConvertTo-XmlText $p)</path>`n`t`t<name>$(ConvertTo-XmlText $name)</name>$img`n`t</game>")
    }
    $lines.Add('</gameList>')
    [IO.File]::WriteAllText("$path.part", (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$path.part" -Destination $path -Force
}

# How a curated disc game (one zip) is unpacked: @(load file, mode); mode: chd | iso | folder
function Get-DiscPlan ([string]$Zip, [string]$OutDir) {
    $game = [IO.Path]::GetFileNameWithoutExtension($Zip)
    $z = [IO.Compression.ZipFile]::OpenRead($Zip)
    try { $names = @($z.Entries | Where-Object { $_.Name } | ForEach-Object { $_.Name }) } finally { $z.Dispose() }
    $desc = @($names | Where-Object { $_ -match '\.(cue|gdi)$' })
    $isos = @($names | Where-Object { $_ -match '\.(iso|cdi)$' })
    $m3u = @($names | Where-Object { $_ -match '\.m3u$' })
    if ($desc.Count -and $chdman) {
        $load = if ($desc.Count -gt 1) { "$game.m3u" } else { [IO.Path]::GetFileNameWithoutExtension($desc[0]) + '.chd' }
        return @((Join-Path $OutDir $load), 'chd')
    }
    if ($isos.Count -eq 1 -and -not $desc.Count) { return @((Join-Path $OutDir $isos[0]), 'iso') }
    $first = @($m3u + $desc + $isos + $names + $game)[0]
    return @((Join-Path (Join-Path $OutDir $game) $first), 'folder')
}

# The .cue files in a zip, in order
function Get-CueEntries ($Zip) {
    $c = @($Zip.Entries | Where-Object { $_.Name -match '\.cue$' })
    if ($c.Count -lt 2) { return $c }
    [string[]]$k = @($c | ForEach-Object { $_.Name.ToUpperInvariant() }); $c = [object[]]$c
    [Array]::Sort($k, $c, [StringComparer]::Ordinal); return $c
}

# Get-DiscPlan for the Pocket: .cue/.bin, a folder per disc. The load file is the last disc's .cue, which is written last.
function Get-PocketDiscPlan ([string]$Zip, [string]$OutDir) {
    $z = [IO.Compression.ZipFile]::OpenRead($Zip)
    try { $cues = @(Get-CueEntries $z | ForEach-Object { $_.Name }) } finally { $z.Dispose() }
    if (-not $cues.Count) { throw "left out: it has no .cue, which the Pocket's cores need" }
    $last = $cues[-1]
    return @((Join-Path (Join-Path $OutDir ([IO.Path]::GetFileNameWithoutExtension($last))) $last), 'discs')
}

# Unpacks a curated disc game for the Pocket: each .cue, with its tracks (and .sbi), in a folder of its own
function Expand-PocketDiscs ($j) {
    function Save-Entry ($Entry, [string]$Path) {
        [IO.Compression.ZipFileExtensions]::ExtractToFile($Entry, "$Path.part", $true)
        Move-Item -LiteralPath "$Path.part" -Destination $Path -Force
    }
    $z = [IO.Compression.ZipFile]::OpenRead($j.From)
    try {
        $entries = @{}
        foreach ($e in $z.Entries) { if ($e.Name) { $entries[$e.Name] = $e } }
        foreach ($cue in @(Get-CueEntries $z)) {
            $stem = [IO.Path]::GetFileNameWithoutExtension($cue.Name)
            [byte[]]$raw = Read-Entry $cue
            try { $text = (New-Object Text.UTF8Encoding $false, $true).GetString($raw) } catch { $text = [Text.Encoding]::GetEncoding(28591).GetString($raw) }
            $tracks = @([regex]::Matches($text, '(?im)^[ \t\uFEFF]*FILE[ \t]+(?:"([^"\r\n]+)"|(\S+))') | ForEach-Object {
                ($(if ($_.Groups[1].Success) { $_.Groups[1].Value } else { $_.Groups[2].Value }) -split '[\\/]')[-1] } | Select-Object -Unique)
            if (-not $tracks.Count) { throw "$($cue.Name) names no tracks" }
            foreach ($t in $tracks) { if (-not $entries.ContainsKey($t)) { throw "$($cue.Name) names $t, which is not in the zip" } }
            $folder = Join-Path $j.Out $stem
            $null = [IO.Directory]::CreateDirectory($folder)
            foreach ($t in $tracks) { Save-Entry $entries[$t] (Join-Path $folder $t) }
            if ($entries.ContainsKey("$stem.sbi")) { Save-Entry $entries["$stem.sbi"] (Join-Path $folder "$stem.sbi") }
            Save-Entry $cue (Join-Path $folder $cue.Name)   # last: a disc with its .cue is complete
        }
    } finally { $z.Dispose() }
}

# What the Pocket's cores still need for the systems exported: BIOS files not on the card, PlayStation's game files
function Get-PocketNotes {
    foreach ($sys in $Layout) {
        if (-not @($jobs | Where-Object { $_.System -eq $sys.Name }).Count) { continue }
        if ($sys.Pocket -and $PocketBios.ContainsKey($sys.Pocket)) {
            $bios = $PocketBios[$sys.Pocket]
            $have = @($bios.In | ForEach-Object { Get-NamesThere (Join-Path $Destination $_) })
            $missing = @(foreach ($n in $bios.Need) { if (-not @($have | Where-Object { $_ -match ('^(' + $n[1] + ')$') }).Count) { $n[0] } })
            if ($missing.Count) { "  $($sys.Source): its core also needs $($missing -join ', ') in $($sys.Pocket), from your own console. Not there yet." }
        }
        if ($sys.Name -eq 'PS1') {
            if ($sys.Pocket -eq 'Assets\psx\common') { '  PlayStation: next, make its game files, with the card in this computer: Pocket Sync (Games, Instance JSONs) or pupdate (instance JSON files).' }
            else { "  PlayStation: next, make its game files, with the card in this computer: the core's plugin (GuardianSoul/openfpga-PlayStation-plugin) in Pocket Sync or pupdate. Without them, open a disc by its .cue; discs of one game then do not share a memory card." }
        }
    }
}

# How a MustardOS card is laid out: puts the system folders already in ROMS into the layout; returns its MUOS\bios files ($null when it has
# no such folder) and whether it has a place for box art
function Read-MuosCard {
    $notCard = 'MustardOS: give the card itself as the destination, not its ROMS folder.'
    $names = $null
    if ($Srv) {
        Read-ExportServer $Srv @('ROMS', 'MUOS/bios', 'MUOS/info/catalogue')
        if (-not $Srv.Have.Count -and "$($Srv.Path)" -match '(^|/)roms/?$') { throw $notCard }
        $folders = @($Srv.Have.Keys | Where-Object { $_ -match '^roms/[^/]+/' } | ForEach-Object { ($_ -split '/')[1] } | Select-Object -Unique)
        $in = @($Srv.Have.Keys | Where-Object { $_ -match '^muos/bios/' } | ForEach-Object { ($_ -split '/')[2] })
        if ($in.Count) { $names = $in }
        $art = [bool]($in.Count -or @($Srv.Have.Keys | Where-Object { $_ -match '^muos/info/' }).Count)
    } else {
        $romDir = Join-Path $Destination 'ROMS'; $biosDir = Join-Path $Destination 'MUOS\bios'
        if ($Destination -match '[\\/]roms[\\/]?$' -and -not (Test-Path -LiteralPath $romDir)) { throw $notCard }
        $folders = @(if (Test-Path -LiteralPath $romDir) { Get-ChildItem -LiteralPath $romDir -Directory -Force | ForEach-Object { $_.Name } })
        if (Test-Path -LiteralPath $biosDir) { $names = @(Get-ChildItem -LiteralPath $biosDir -Force | ForEach-Object { $_.Name }) }
        $art = Test-Path -LiteralPath (Join-Path $Destination 'MUOS\info\catalogue')
    }
    [string[]]$folders = $folders; if ($folders.Count) { [Array]::Sort($folders, [StringComparer]::Ordinal); [Array]::Reverse($folders) }
    $known = @{}
    foreach ($d in $folders) { $known[($d.ToLower() -replace '[ _+-]', '')] = $d }   # (as muOS compares names: lower case, without spaces, - _ and +)
    foreach ($sys in $Layout) {
        if (-not $MuosSystems.ContainsKey($sys.Name)) { continue }
        $m = $MuosSystems[$sys.Name]
        $mine = @(@($m[0].ToLower()) + @($m[2] -split ' ' | Where-Object { $_ }) | Where-Object { $known.ContainsKey($_) } | ForEach-Object { $known[$_] })
        $sys.MustardOS = 'ROMS\' + $(if ($mine.Count) { $mine[0] } else { $m[0] })
    }
    @{ HasBios = ($null -ne $names); Bios = @($names | Where-Object { $_ }); Art = $art }
}

# What MustardOS still needs for the systems exported, and what a new artwork folder means
function Get-MuosNotes {
    $names = @($jobs | ForEach-Object { $_.System } | Select-Object -Unique)
    foreach ($sys in $Layout) {
        if ($names -notcontains $sys.Name -or -not $MuosBiosNeed.ContainsKey($sys.Name)) { continue }
        $missing = @(foreach ($n in $MuosBiosNeed[$sys.Name]) { if (-not @($Muos.Bios | Where-Object { $_ -match ('^(' + $n[1] + ')$') }).Count) { $n[0] } })
        if ($missing.Count) {
            "  $($sys.Source): its emulator also needs $($missing -join ', ') in MUOS\bios, from your own console. " +
            $(if ($Muos.HasBios) { 'Not there yet.' } else { 'This card has no MUOS\bios: it goes on the first card.' })
        }
    }
    if ($names -contains '3DS') { '  Nintendo 3DS: muOS has an emulator for it only on the RG Vita Pro.' }
    if (-not $Muos.Art -and @($jobs | Where-Object { $_.Kind -eq 'art' }).Count) {
        "  Box art: this card had no MUOS\info\catalogue, so the export makes it. In the second slot, muOS then shows the artwork on this card and no longer the first card's. To keep the first card's, leave out cover art."
    }
}

# Adds pictures (game -> picture, both from the folder) to an EmulationStation gamelist.xml. Everything already in it stays; a game that
# has a picture there keeps it. $true when the file changed; $null when it isn't a game list (then it is left alone).
function Add-GamelistArt ([string]$Path, $Pics) {
    $text = ''
    $utf8 = New-Object Text.UTF8Encoding $false, $true
    if (Test-Path -LiteralPath $Path) { $text = $utf8.GetString([IO.File]::ReadAllBytes($Path)).TrimStart([char]0xFEFF) }
    if (-not $text.Trim()) { $text = "<?xml version=`"1.0`"?>`n<gameList>`n</gameList>`n" }
    $text = [regex]::Replace($text, '<gameList\s*/>', "<gameList>`n</gameList>")
    if (-not $text.Contains('</gameList>')) { return $null }
    $left = New-Object 'System.Collections.Generic.Dictionary[string,object]' ([StringComparer]::Ordinal)
    foreach ($g in $Pics.Keys) { $left[('./' + $g).ToLower()] = @($g, $Pics[$g]) }
    $folder = '/' + (Split-Path (Split-Path $Path -Parent) -Leaf).ToLower() + '/'
    $sb = New-Object Text.StringBuilder; $pos = 0
    foreach ($m in [regex]::Matches($text, '(?s)<game(?:\s[^>]*)?>.*?</game>')) {
        $body = $m.Value
        $where = [regex]::Match($body, '(?s)<path>(.*?)</path>')
        $key = if ($where.Success) { [Net.WebUtility]::HtmlDecode($where.Groups[1].Value.Trim()).ToLower() } else { '' }
        if ($key.StartsWith('/') -and $key.Contains($folder)) { $key = './' + $key.Substring($key.IndexOf($folder) + $folder.Length) }   # (a full path there: /storage/roms/nes/Game.zip)
        if ($left.ContainsKey($key)) {
            $g = $left[$key]; [void]$left.Remove($key)
            if ($body -notmatch '<image>[^<]*[^<\s]') {
                $body = [regex]::Replace($body, '[ \t]*<image>\s*</image>\r?\n?|[ \t]*<image\s*/>\r?\n?', '')
                $body = $body.Substring(0, $body.Length - 7).TrimEnd() + "`n`t`t<image>./$(ConvertTo-XmlText $g[1])</image>`n`t</game>"
            }
        }
        [void]$sb.Append($text.Substring($pos, $m.Index - $pos)).Append($body); $pos = $m.Index + $m.Length
    }
    $new = $sb.Append($text.Substring($pos)).ToString()
    [string[]]$rest = @($left.Keys); [Array]::Sort($rest, [StringComparer]::Ordinal)
    $more = New-Object Text.StringBuilder
    foreach ($k in $rest) { [void]$more.Append("`t<game>`n`t`t<path>./$(ConvertTo-XmlText $left[$k][0])</path>`n`t`t<image>./$(ConvertTo-XmlText $left[$k][1])</image>`n`t</game>`n") }
    $new = $new.Insert($new.LastIndexOf('</gameList>', [StringComparison]::Ordinal), $more.ToString())
    if ($new -ceq $text -and (Test-Path -LiteralPath $Path)) { return $false }
    [IO.File]::WriteAllText("$Path.part", $new, (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$Path.part" -Destination $Path -Force
    return $true
}

# Checks that the destination is a BananaOS, AmberELEC or Knulli games card; returns the files in its bios folder and whether it has one
function Read-GamesCard {
    if ($Device -eq 'BananaOS') {
        $wrong = "BananaOS: give the card itself as the destination, not its roms folder$(if ($Srv) { ' (over Wi-Fi, the folder is /banana, or /sd2 for the second card).' } else { '.' })"
        $inside = @('banana/roms', 'banana/bios')
        $bad = $(if ($Srv) { "$($Srv.Path)" -match '(^|/)roms/?$' } else { $Destination -match '[\\/]roms[\\/]?$' -and -not (Test-Path -LiteralPath (Join-Path $Destination 'roms')) })
    } elseif ($Device -eq 'Knulli') {
        $wrong = "Knulli: give the folder that holds roms and bios as the destination: $(if ($Srv) { 'over Wi-Fi, /userdata.' } else { 'the SHARE drive, or the second card if the handheld keeps its games there.' })"
        $inside = @('userdata/roms', 'share/roms')
        $bad = $(if ($Srv) { "$($Srv.Path)" -match '(^|/)roms/?$' } else { $Destination -match '[\\/]roms[\\/]?$' -and -not (Test-Path -LiteralPath (Join-Path $Destination 'roms')) })
        # (its start-up partition, which Windows shows as a drive too)
        if (-not $Srv -and @('knulli-boot.conf', 'batocera-boot.conf' | Where-Object { Test-Path -LiteralPath (Join-Path $Destination $_) }).Count) {
            throw "$Destination is Knulli's start-up drive, where games don't go. Pick the card's other drive, named SHARE (or the second card, if the handheld keeps its games there)."
        }
    } else {
        $wrong = "AmberELEC: give the folder that holds the system folders (nes, snes...) as the destination: $(if ($Srv) { 'over Wi-Fi, /storage/roms.' } else { 'the STORAGE drive itself.' })"
        $inside = @('roms/bios', 'roms/gamedata', 'roms/nes')
        $bad = -not $Srv -and (Test-Path -LiteralPath (Join-Path $Destination 'roms'))
    }
    $names = $null
    if (-not $bad -and $Srv) {
        Read-ExportServer $Srv (@('bios') + $inside)
        $bad = [bool]@($Srv.Have.Keys | Where-Object { $inside -contains ((@($_ -split '/') | Select-Object -First 2) -join '/') }).Count
        $in = @($Srv.Have.Keys | Where-Object { $_ -match '^bios/' } | ForEach-Object { ($_ -split '/')[1] })
        if ($in.Count) { $names = $in }
    }
    if ($bad) { throw $wrong }
    if (-not $Srv) {
        $dir = Join-Path $Destination 'bios'
        if (Test-Path -LiteralPath $dir) { $names = @(Get-ChildItem -LiteralPath $dir -Force | ForEach-Object { $_.Name }) }
    }
    @{ HasBios = ($null -ne $names); Bios = @($names | Where-Object { $_ }) }
}

# What a BananaOS, AmberELEC or Knulli card still needs for the systems exported, and what to know there
function Get-GamesCardNotes {
    $names = @($jobs | ForEach-Object { $_.System } | Select-Object -Unique)
    $ask = @(if ($Split.Contains('.fds')) { , @('Famicom Disk System', 'FDS') }) + @(foreach ($sys in $Layout) { if ($names -contains $sys.Name) { , @($sys.Source, $sys.Name) } })
    foreach ($a in $ask) {
        if (-not $CardBiosNeed[$Device].ContainsKey($a[1])) { continue }
        $missing = @(foreach ($n in $CardBiosNeed[$Device][$a[1]]) { if (-not @($GamesCard.Bios | Where-Object { $_ -match ('^(' + $n[1] + ')$') }).Count) { $n[0] } })
        if ($missing.Count) {
            "  $($a[0]): its emulator also needs $($missing -join ', ') in bios$(if ($missing[0] -notmatch 'blueMSX') { ', from your own console' }). " +
            $(if (-not $GamesCard.HasBios -and $Device -eq 'BananaOS') { 'This card has no bios folder: it goes on the first card.' } else { 'Not there yet.' })
        }
    }
    if ($Device -eq 'Knulli') {   # it makes a folder for every system the handheld can run, with a file in each
        $folders = [ordered]@{}
        foreach ($sys in $Layout) { if ($names -contains $sys.Name) { $folders[$sys.Knulli.Replace('\', '/')] = $sys.Source } }
        foreach ($n in $ByType.Knulli.Keys) { foreach ($t in $ByType.Knulli[$n].Keys) { if ($Split.Contains($t)) { $folders[$ByType.Knulli[$n][$t].Replace('\', '/')] = $SplitNames[$t] } } }
        if ($Srv) { $known = $Srv.Have; Read-ExportServer $Srv (@('roms/nes', 'roms/gb') + @($folders.Keys)); $have = @($Srv.Have.Keys | ForEach-Object { (@($_ -split '/') | Select-Object -First 2) -join '/' } | Select-Object -Unique); $Srv.Have = $known }
        else { $have = @(Get-ChildItem -LiteralPath (Join-Path $Destination 'roms') -Force -ErrorAction SilentlyContinue | ForEach-Object { "roms/$($_.Name)" }) }
        if ($have -notcontains 'roms/nes' -and $have -notcontains 'roms/gb') { '  Knulli has not made its folders there yet. Start the handheld with this card once first, so it does; the games can go on now as well.' }
        else {
            [string[]]$none = @($folders.Keys | Where-Object { $have -notcontains $_ } | ForEach-Object { $folders[$_] }); [Array]::Sort($none, [StringComparer]::Ordinal)
            if ($none.Count) { "  No folder there yet for $($none -join ', '): Knulli makes one for each system a handheld can run, so this one probably can't." }
        }
        if (@($jobs | Where-Object { $_.System -eq 'PCECD' -and $_.To -like '*.m3u' }).Count) { '  TurboGrafx-CD games on several discs are listed by disc.' }
    }
    elseif (@($jobs | Where-Object { $_.Kind -eq 'disc' -and $_.To -like '*.m3u' }).Count) {
        if ($Device -eq 'BananaOS') { '  Games on several discs: BananaOS also lists each disc. Start the entry without a disc number to be able to swap discs.' }
        else { '  Games on several discs: AmberELEC also lists each disc. Start the entry without a disc number to be able to swap discs. Saturn games are listed only by disc.' }
    }
    if ($Device -in 'AmberELEC', 'Knulli' -and @($jobs | Where-Object { $_.Kind -eq 'art' }).Count) {
        "  Box art: $Device shows it after a restart, or after Update gamelists in its game settings."
    }
}

. "$PSScriptRoot\DeviceFiles.ps1"
$ZipTypes = New-Object RomTypes (Get-UserFile 'rom types.json'), $RomExt

# Where a game's picture goes on the device; $null: it shows none
$ArtDir = if ($Device -eq 'Onion') { 'Imgs' } elseif ($GenProf) { $GenProf.Art } else { $null }
$HasArt = [bool]$ArtDir -or $Device -in 'RetroArch', 'MustardOS' -or $CardBiosNeed.ContainsKey($Device)
function Get-ArtTo ($Sys, $Job) {
    if ($Device -eq 'MustardOS') {   # by the name muOS lists: the file's, or the game's own folder's
        $shows = if ($Job.Kind -eq 'disc' -and $Job.Mode -eq 'folder') { Split-Path (Split-Path $Job.To -Parent) -Leaf } else { [IO.Path]::GetFileNameWithoutExtension($Job.To) }
        return Join-Path $Destination "MUOS\info\catalogue\$($MuosSystems[$Sys.Name][1])\box\$shows.png"
    }
    if ($CardBiosNeed.ContainsKey($Device)) {   # by the name of the file listed, in the system's folder (also for games deeper in it)
        return Join-Path $Job.Dir ($(if ($Device -eq 'BananaOS') { 'media\box\' } else { 'images\' }) + [IO.Path]::GetFileNameWithoutExtension($Job.To) + '.png')
    }
    # Onion shows Roms\<system>\Imgs\<game>.png; RetroArch thumbnails\<playlist>\Named_Boxarts\<label>.png
    if ($ArtDir) { return Join-Path (Join-Path $Job.Dir $ArtDir) ([IO.Path]::GetFileName($Job.Pic)) }
    Join-Path $Destination ("thumbnails\$($Sys.Playlist)\Named_Boxarts\" + (Get-ArtLabel (Get-GameLabel $Sys $Job.From)) + '.png')
}

# Unpacks one curated disc game: .chd per disc (and an .m3u), the .iso, or a folder of its files
function Expand-Disc ($j) {
    $tmp = Join-Path $env:TEMP ('export-disc-' + [guid]::NewGuid().ToString('n'))
    try {
        [IO.Compression.ZipFile]::ExtractToDirectory($j.From, $tmp)
        $files = @(Get-ChildItem -LiteralPath $tmp -Recurse -File | Sort-Object Name)
        $null = [IO.Directory]::CreateDirectory($j.Out)
        switch ($j.Mode) {
            'chd' {
                $made = @()
                foreach ($d in @($files | Where-Object { $_.Extension -in '.cue', '.gdi' })) {
                    $chd = Join-Path $j.Out ($d.BaseName + '.chd')
                    & $chdman createcd -i $d.FullName -o $chd -f | Out-Null
                    if ($LASTEXITCODE -ne 0) { throw "chdman could not convert $($d.Name)" }
                    $made += ($d.BaseName + '.chd')
                }
                if ($made.Count -gt 1) { [IO.File]::WriteAllText($j.To, (($made -join "`n") + "`n")) }
            }
            'iso' {
                $iso = @($files | Where-Object { $_.Extension -in '.iso', '.cdi' })[0]
                Copy-Item -LiteralPath $iso.FullName -Destination ($j.To + '.part') -Force
                Move-Item -LiteralPath ($j.To + '.part') -Destination $j.To -Force
            }
            default {
                $gameDir = Split-Path $j.To -Parent
                $null = [IO.Directory]::CreateDirectory($gameDir)
                foreach ($f in $files) { Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $gameDir $f.Name) -Force }
            }
        }
    } finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force } }
}

# A path as RetroArch will see it: the root (-Destination, or -RetroArchPath) joined with a relative path
function Get-RaPath ([string]$Root, [string]$Rel) {
    if ($Root.StartsWith('/')) { return $Root.TrimEnd('/') + '/' + $Rel.Replace('\', '/') }
    return $Root.TrimEnd('\', '/') + '\' + $Rel.Replace('/', '\')
}

# Writes a RetroArch playlist (JSON): our games, plus any entries already there that are not under ours
function Write-Playlist ([string]$Path, [string]$Name, $Items, [string]$Ours) {
    $keep = @()
    if (Test-Path -LiteralPath $Path) {
        try {
            $old = [IO.File]::ReadAllText($Path) | ConvertFrom-Json
            $keep = @($old.items | Where-Object { -not ([string]$_.path).StartsWith($Ours, [StringComparison]::OrdinalIgnoreCase) })
        } catch {
            Copy-Item -LiteralPath $Path -Destination "$Path.old" -Force
            Write-Warning "  $(Split-Path $Path -Leaf) could not be read as a playlist; saved as $(Split-Path $Path -Leaf).old and replaced"
        }
    }
    $list = @($keep) + @($Items | ForEach-Object {
        [ordered]@{ path = $_.Path; label = $_.Label; core_path = 'DETECT'; core_name = 'DETECT'; crc32 = 'DETECT'; db_name = "$Name.lpl" } })
    $data = [ordered]@{ version = '1.5'; default_core_path = ''; default_core_name = ''; label_display_mode = 0
        right_thumbnail_mode = 0; left_thumbnail_mode = 0; sort_mode = 0; items = $list }
    $null = [IO.Directory]::CreateDirectory((Split-Path $Path -Parent))
    [IO.File]::WriteAllText("$Path.part", ($data | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$Path.part" -Destination $Path -Force
}

function Get-FreeBytes ([string]$Path) {
    return (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Path))).AvailableFreeSpace
}

# ------------------------------------------------------------------ what to copy
# -GamesList: a file with every game of the collection for this device, and those only on it
$GamesListFile = Get-UserFile 'device games.csv'
$GameFile = $RomExt + '|\.(zip|7z|chd|cue|gdi|cdi|iso|cso|pbp|m3u|3ds|cci|cia|dsi)$'
# A file or folder name in lower case, without its disc number's part
function Get-NoDisc ([string]$Name) { $n = $Name.ToLowerInvariant(); if ($n.Contains('(disc ')) { $n -replace '\s*\(disc \d.*$', '' } else { $n } }
# Every file in one of the device's folders: its path in it (with /) and size
function Get-FilesThere ([string]$Target) {
    if ($Srv) {
        $t = $Target.Replace('\', '/').Trim('/') + '/'
        foreach ($p in @($Srv.Have.Keys)) { if ($p.StartsWith($t, [StringComparison]::OrdinalIgnoreCase)) { [pscustomobject]@{ Rel = $p.Substring($t.Length); Size = [Math]::Max(0L, [long]$Srv.Have[$p]) } } }
        return
    }
    $dir = Join-Path $Destination $Target
    if (Test-Path -LiteralPath $dir) { $n = (Get-Item -LiteralPath $dir).FullName.TrimEnd('\').Length + 1; Get-ChildItem -LiteralPath $dir -Recurse -File -Force | ForEach-Object { [pscustomobject]@{ Rel = $_.FullName.Substring($n).Replace('\', '/'); Size = $_.Length } } }
}
# The games there that aren't ours ($Ours: the names our games have there)
function Get-OnlyThere ([string]$Target, $Ours, [bool]$Discs) {
    foreach ($f in @(Get-FilesThere $Target | Sort-Object Rel)) {
        if (-not $f.Rel.Contains('/') -and $Ours.Contains((Get-NoDisc ([IO.Path]::GetFileNameWithoutExtension($f.Rel))))) { continue }   # (most of them)
        if ($f.Rel -notmatch $GameFile) { continue }
        $parts = @($f.Rel -split '/'); $dirs = @($parts | Select-Object -First ($parts.Count - 1))
        if (@($dirs | Where-Object { $_.StartsWith('.') -or $NotSystems -contains $_ }).Count) { continue }
        if ($Discs -and $dirs.Count -and $f.Rel -like '*.bin') { continue }   # (a disc's tracks: its .cue stands for it)
        if (@($dirs + [IO.Path]::GetFileNameWithoutExtension($parts[-1]) | Where-Object { $Ours.Contains((Get-NoDisc $_)) }).Count) { continue }
        $f
    }
}
# The files there of a game that no longer goes there (its picture too, when it is ours), and whether they are ours
function Get-LeftThere ($Sys, $Job, $Claimed) {
    $none = @{ Paths = @(); Same = $false }
    try { $got = Get-DeviceFiles $Job } catch { return $none }
    $mine = @($got.Paths); if (-not $mine.Count) { return $none }
    if ($HasArt) { $pic = Get-ArtTo $Sys $Job; $size = Get-SizeBefore $pic; if ($null -ne $size -and $size -eq $Sizes.Of($Job.Pic)) { $mine += $pic } }
    $all = @($mine | ForEach-Object { Get-Inside $_ })
    if ($Claimed.Contains($all[0])) { return $none }
    @{ Paths = @($all | Where-Object { -not $Claimed.Contains($_) }); Same = $got.Same }
}
# $Everything: system -> Dir, Files; $Info: a file's full name -> Hack, Picked, Rule, Always, Cant
function Write-GamesList ($Everything, $Info, $Claimed) {
    $rows = New-Object System.Collections.Generic.List[object]; $byFile = @{}; $seenDirs = @{}; $sameDir = @{}
    foreach ($j in $jobs) { if ($j.Kind -notin 'art', 'extra') { $byFile[$j.From] = $j } }
    Write-Host ''
    foreach ($s in $AllLayout) {   # (also the systems not asked for, where several share a folder there)
        $t = Get-Target $s
        if ($t) { if (-not $sameDir.ContainsKey($t)) { $sameDir[$t] = @() }; $sameDir[$t] += $s }
    }
    $statuses = 'On the device', 'Not copied yet', 'Left out', 'Only on the device'
    foreach ($s in @($Layout | Where-Object { $Everything.ContainsKey($_.Name) })) {
        $at = Get-DeviceFolder $Source $s.Source; $dir = $Everything[$s.Name].Dir; $regions = @{}; $count = @{}; foreach ($k in $statuses) { $count[$k] = 0 }
        $report = Join-Path $at.Folder '_cleanup report.csv'; $system = $s.Source.Replace('\', '/'); $base2 = (Get-Target $s).Replace('\', '/')
        if (Test-Path -LiteralPath $report) { foreach ($x in (Import-Csv -LiteralPath $report -Encoding UTF8)) { if ($x.Output) { $regions[@($x.Output -split '[\\/]')[-1]] = $x.Region } } }
        $ours = New-Object 'System.Collections.Generic.HashSet[string]'
        foreach ($f in $Everything[$s.Name].Files) {
            $i = $Info[$f.FullName]; $j = $byFile[$f.FullName]
            $base = $f.BaseName; [void]$ours.Add((Get-NoDisc $base))
            if ($j) { $to = [IO.Path]::GetFileNameWithoutExtension($j.To); if ($to -ne $base) { [void]$ours.Add((Get-NoDisc $to)) } }
            $rule = ''; if ($i.Rule) { $rule = $i.Rule -replace '\s*\(--?[\w-]+\)', ''; $short = @($rule -split ' \(|;| #|: ')[0].Trim() }
            $goes = $i.Picked -and (-not $rule -or $i.Always) -and -not $i.Cant -and $j
            if ($i.Cant -or -not $j) { $why = $(if ($i.Cant) { $i.Cant } else { 'It could not be read' }); $reason = "Can't run there" }
            elseif (-not $i.Picked) { $why = 'Unticked by you'; $reason = $why }
            elseif ($rule) { $why = $(if ($i.Always) { 'Your exception: ' } else { 'Left out: ' }) + $rule; $reason = $short.Substring(0, 1).ToUpper() + $short.Substring(1) }
            else { $why = ''; $reason = '' }
            $on = $j -and $(if ($j.Kind -ne 'copy') { Test-Done $j } else { $null -ne (Get-SizeBefore $j.To) })   # (also one of another size)
            $status = if ($on) { $statuses[0] } elseif ($goes) { $statuses[1] } else { $statuses[2] }; $count[$status]++
            $mine = if ($on -and -not $goes) { Get-LeftThere $s $j $Claimed } else { @{ Paths = @(); Same = $false } }
            $rows.Add([pscustomobject]@{ System = $system; Game = $base; Region = [string]$regions[$f.Name]
                Type = $(if ($s.Arcade) { 'Arcade' } elseif ($i.Hack) { 'Hack' } elseif ($s.Name -eq '32X') { '32X' } elseif ($s.Name -eq 'SGX') { 'SuperGrafx' } else { 'Game' }); Size = $f.Length
                Status = $status; Why = $why; Reason = $reason; Rule = $rule; Ticked = $(if ($goes) { 'X' } else { '' }); Locked = $(if ($i.Cant -or -not $j) { 'X' } else { '' })
                Folder = $at.Name; File = $at.Prefix + $f.FullName.Substring($dir.Length + 1).Replace('\', '/')
                There = @($mine.Paths) -join '|'; Same = $(if ($mine.Same) { 'X' } else { '' }); Base = $base2 })
        }
        $dirs = @(Get-Target $s) + @(if ($ByType[$Device] -and $ByType[$Device][$s.Name]) { $ByType[$Device][$s.Name].Values })
        foreach ($t in @($dirs | Sort-Object -Unique)) {
            if ($seenDirs.ContainsKey($t)) { continue }
            $seenDirs[$t] = $true; $discs = [bool]$s.Disc; $names = New-Object 'System.Collections.Generic.HashSet[string]' $ours
            foreach ($other in @($sameDir[$t] | Where-Object { $_ })) {
                if ($other.Disc) { $discs = $true }
                $d = Join-Path $Source $other.Source
                if ($other.Name -ne $s.Name -and (Test-Path -LiteralPath $d)) { foreach ($x in @(Get-ChildItem -LiteralPath $d -Recurse -File)) { [void]$names.Add((Get-NoDisc $x.BaseName)) } }
            }
            foreach ($f in @(Get-OnlyThere $t $names $discs)) {
                $count['Only on the device']++; $path = $t.Replace('\', '/') + '/' + $f.Rel
                # (arcade sets need each other, so none is offered for removal)
                $can = -not ($s.Arcade -or ($discs -and $f.Rel -like '*.bin') -or @($f.Rel -split '/')[-1] -match $BiosFile -or $Claimed.Contains($path))
                $rows.Add([pscustomobject]@{ System = $system; Game = [IO.Path]::GetFileNameWithoutExtension(@($f.Rel -split '/')[-1]); Region = ''; Type = 'Game'; Size = $f.Size
                    Status = 'Only on the device'; Why = 'Not in your collection'; Reason = 'Not in your collection'; Rule = ''; Ticked = ''; Locked = 'X'; Folder = $at.Name; File = $path
                    There = $(if ($can) { $path } else { '' }); Same = ''; Base = $t.Replace('\', '/') })
            }
        }
        Write-Host ("  {0,-8} {1}" -f $s.Name, (@($statuses | ForEach-Object { "$($count[$_]) $($_.Substring(0, 1).ToLower() + $_.Substring(1))" }) -join ', '))
    }
    if ($rows.Count) { $rows | Export-Csv -LiteralPath "$GamesListFile.part" -NoTypeInformation -Encoding UTF8 }
    else { [IO.File]::WriteAllText("$GamesListFile.part", '"System","Game","Region","Type","Size","Status","Why","Reason","Rule","Ticked","Locked","Folder","File","There","Same","Base"' + "`r`n", (New-Object Text.UTF8Encoding $true)) }
    Move-Item -LiteralPath "$GamesListFile.part" -Destination $GamesListFile -Force
    $script:ListRows = $rows
    Write-Host "  List: $GamesListFile"
    Write-Host '  -GamesList: nothing copied.'
}

# The run itself (from here to the }  above $GoneThere): done once to copy or to list, and for an exact copy once more before that, to
# look at what is there
$Export = {
# One job per file: Kind = copy | unzip | disc | art; From; To; Size (estimate)
$jobs = New-Object System.Collections.Generic.List[object]
$chosen = @{}; $Sizes = New-Object FolderSizes   # (as they are before the copy)
$everything = @{}; $info = @{}   # -GamesList: every file of each system, and what is known of it
$always = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)   # the files this device always gets
$Muos = if ($Device -eq 'MustardOS') { Read-MuosCard } else { $null }
$GamesCard = if ($CardBiosNeed.ContainsKey($Device)) { Read-GamesCard } else { $null }
$Split = New-Object System.Collections.Generic.HashSet[string]   # the ROM types that went to a folder of their own
$GameLists = [ordered]@{}   # AmberELEC, Knulli: a system's folder -> its games with a picture, for its gamelist.xml
$artSeen = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
if ($Device -eq 'Pocket') {
    $ps1 = @($Layout | Where-Object { $_.Name -eq 'PS1' })
    if ($ps1.Count) {
        if ($Srv) { Read-ExportServer $Srv @($PsxCore.Replace('\', '/'), $PlayStationCore.Replace('\', '/')) }
        if ((Test-There (Join-Path $Destination "$PsxCore\core.json")) -and -not (Test-There (Join-Path $Destination "$PlayStationCore\core.json"))) {
            Write-Host "  PlayStation: the card has akoaysigod's core, so games go to its folder, Assets\psx\common"
            $ps1[0].Pocket = 'Assets\psx\common'
        }
    }
}
foreach ($sys in $Layout) {
    $target = Get-Target $sys
    $srcDir = Join-Path $Source $sys.Source
    if (-not $target) { Write-Host "  $($sys.Name): skipped, $Device has no folder for it" -ForegroundColor DarkGray; continue }
    if (-not (Test-Path -LiteralPath $srcDir)) { Write-Host "  $($sys.Name): no $srcDir" -ForegroundColor DarkGray; continue }

    # (-NoHacks: also the ROM hacks Add-RomHacks.ps1 patched into the system folder itself, listed in its _hacks.csv)
    $patched = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    $hackList = Join-Path $srcDir '_hacks.csv'
    $ownDirs = New-Object System.Collections.Generic.List[string]   # (and MSU-1 hacks' own folders)
    if (($NoHacks -or $GamesList) -and (Test-Path -LiteralPath $hackList)) {
        foreach ($h in @(Import-Csv -LiteralPath $hackList)) {
            if (-not $h.File) { continue }
            if ($h.File.Contains('/')) { $ownDirs.Add((Join-Path $srcDir ($h.File.Split('/')[0])) + '\') } else { [void]$patched.Add((Join-Path $srcDir $h.File)) }
        }
    }
    $files = @(Get-ChildItem -LiteralPath $srcDir -Recurse -File | Where-Object {
        $_.FullName -notlike "$srcDir\Cover Art\*" -and $_.FullName -notlike "$srcDir\samples\*" -and $_.Name -notlike '_*' })
    if ($sys.Filter) { $files = @($files | Where-Object -FilterScript $sys.Filter) }
    $at = Get-DeviceFolder $Source $sys.Source; $keep = Read-ExportAlways $at.Folder $DeviceProfile
    if ($keep.Count) { foreach ($f in $files) { if ($keep.ContainsKey(($at.Prefix + $f.FullName.Substring($srcDir.Length + 1).Replace('\', '/')).ToLowerInvariant())) { [void]$always.Add($f.FullName) } } }
    if ($NoHacks -or $GamesList) {
        $hacks = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase); $hackDirs = @("$srcDir\Hacks\") + $ownDirs.ToArray()
        foreach ($f in $files) {
            if ($patched.Contains($f.FullName)) { [void]$hacks.Add($f.FullName); continue }
            foreach ($d in $hackDirs) { if ($f.FullName.StartsWith($d, [StringComparison]::OrdinalIgnoreCase)) { [void]$hacks.Add($f.FullName); break } }
        }
    }
    if ($GamesList) {
        foreach ($f in $files) { $h = $hacks.Contains($f.FullName); $info[$f.FullName] = @{ Hack = $h; Picked = $true; Rule = $(if ($NoHacks -and $h) { 'hack' } else { '' }); Always = $always.Contains($f.FullName); Cant = '' } }
        $everything[$sys.Name] = @{ Dir = $srcDir; Files = $files }
    }
    if ($NoHacks) { $files = @($files | Where-Object { -not $hacks.Contains($_.FullName) -or $always.Contains($_.FullName) }) }
    $takes = if ($sys.Takes) { $sys.Takes[$Device] } else { $null }
    if ($takes) {
        $ok = New-Object System.Collections.Generic.List[object]; $cant = New-Object System.Collections.Generic.List[object]
        $inside = Get-RomTypes $files $sys.Name
        foreach ($f in $files) {
            $ext = $inside[$f.FullName]
            if ($takes -contains $ext -or $ext -eq '.zip') { $ok.Add($f) } else { $cant.Add($f) }
        }
        $files = $ok.ToArray()
        if ($GamesList) { foreach ($f in $cant) { $info[$f.FullName].Cant = "Its emulator there can't load it (only $((@($takes) | Sort-Object) -join ', '))" } }
        elseif ($cant.Count) {
            $names = @($cant.ToArray() | ForEach-Object { $_.BaseName })
            $more = if ($names.Count -gt 10) { " and $($names.Count - 10) more" } else { '' }
            Write-Warning "$($sys.Name): $($cant.Count) games left out for $Device, as its emulator for them loads only $((@($takes) | Sort-Object) -join ', '): $(@($names | Select-Object -First 10) -join ', ')$more"
        }
    }
    if ($Device -eq 'Pocket' -and $sys.Disc) {
        if ($GamesList) { foreach ($f in $files) { if ($f.Extension -ne '.zip') { $info[$f.FullName].Cant = 'Its cores load only .cue and .bin, not .chd' } } }
        $cant = @(if (-not $GamesList) { $files | Where-Object { $_.Extension -ne '.zip' } | ForEach-Object { $_.BaseName } })
        $files = @($files | Where-Object { $_.Extension -eq '.zip' })
        if ($cant.Count) {
            $more = if ($cant.Count -gt 10) { " and $($cant.Count - 10) more" } else { '' }
            Write-Warning "$($sys.Name): $($cant.Count) games left out for Pocket, as its cores load only .cue and .bin (not .chd): $(@($cant | Select-Object -First 10) -join ', ')$more"
        }
    }
    $picks = if ($AllGames) { $null } else { Read-ExportPicks $at.Folder $DeviceProfile }
    if ($null -ne $picks) {
        $before = $files.Count
        $files = @($files | Where-Object { Test-ExportPicked $picks ($at.Prefix + $_.FullName.Substring($srcDir.Length + 1)) })
        if ($GamesList) { foreach ($f in $everything[$sys.Name].Files) { $info[$f.FullName].Picked = Test-ExportPicked $picks ($at.Prefix + $f.FullName.Substring($srcDir.Length + 1)) } }
        $used = Get-PicksFile $DeviceProfile
        if (-not (Test-Path -LiteralPath (Join-Path $at.Folder $used))) { $used = $ExportPicksFile }
        Write-Host "  $($sys.Name): $($files.Count) of $before games picked ($used; -AllGames ignores it)"
    }
    $chosen[$sys.Name] = @{ Dir = $srcDir; Files = $files }
}
$Layout = @($Layout)
$chosenNames = @($Layout | Where-Object { $chosen.ContainsKey($_.Name) } | ForEach-Object { $_.Name })
if ($GamesList) {   # (the ones unticked don't count for the best N; their rules are worked out apart)
    $rest = @{}; $reasons = @{}
    foreach ($n in $chosenNames) {
        $took = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase); foreach ($f in $chosen[$n].Files) { [void]$took.Add($f.FullName) }
        $rest[$n] = @{ Dir = $chosen[$n].Dir; Files = @($everything[$n].Files | Where-Object { -not $took.Contains($_.FullName) }) }
    }
    Select-DeviceGames $Source $rest $chosenNames $Kinds (New-Top 0) $always $reasons -Quiet
    Select-DeviceGames $Source $chosen $chosenNames $Kinds $Tops $always $reasons
    foreach ($f in $reasons.Keys) { if (-not $info[$f].Rule) { $info[$f].Rule = $reasons[$f] } }
    $chosen = @{}; foreach ($n in $everything.Keys) { $chosen[$n] = @{ Dir = $everything[$n].Dir; Files = $everything[$n].Files } }
} else { Select-DeviceGames $Source $chosen $chosenNames $Kinds $Tops $always }
foreach ($sys in @($Layout | Where-Object { $chosen.ContainsKey($_.Name) })) {
    $srcDir = $chosen[$sys.Name].Dir; $files = @($chosen[$sys.Name].Files); $mainDir = Join-Path $Destination (Get-Target $sys)
    $types = if ($GamesCard) { $ByType[$Device][$sys.Name] } else { $null }
    $moved = [ordered]@{}
    $inside = if ($types) { Get-RomTypes $files $sys.Name }
    foreach ($f in $files) {
        $outDir = $mainDir
        if ($types) {
            $kind = $inside[$f.FullName]
            if ($types.Contains($kind)) { $outDir = Join-Path $Destination $types[$kind]; $moved[$kind] = 1 + $moved[$kind] }
        }
        $rel = $f.FullName.Substring($srcDir.Length + 1)
        if ($sys.Disc -and $f.Extension -eq '.zip') {
            $out = Split-Path (Join-Path $outDir $rel) -Parent
            try { $to, $mode = $(if ($Device -eq 'Pocket') { Get-PocketDiscPlan $f.FullName $out } else { Get-DiscPlan $f.FullName $out }) } catch { $m = $_.Exception.Message; if ($GamesList) { $info[$f.FullName].Cant = $m.Substring(0, 1).ToUpper() + $m.Substring(1) } else { Write-Warning "$($f.FullName): $m" }; continue }
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'disc'; From = $f.FullName; To = $to; Size = $f.Length * 3; Out = $out; Mode = $mode; Pic = ''; Dir = $outDir })
        }
        elseif (-not $sys.Arcade -and $f.Extension -eq '.zip' -and ($Device -eq 'Pocket' -or ($GenProf -and $GenProf.Unzip))) {
            # name decided when unzipping; estimate size as twice the zip
            $to = Join-Path $outDir ([IO.Path]::ChangeExtension($rel, $null).TrimEnd('.'))
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'unzip'; From = $f.FullName; To = $to; Size = $f.Length * 2; Out = ''; Mode = ''; Pic = ''; Dir = $outDir })
        }
        elseif ($Device -eq 'Pocket' -and $PocketConverts -contains $sys.Name -and $f.Name -match $RomExt) {   # kept unpacked: may still need converting
            $to = Join-Path $outDir ([IO.Path]::ChangeExtension($rel, $null).TrimEnd('.'))
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'unzip'; From = $f.FullName; To = $to; Size = $f.Length; Out = ''; Mode = ''; Pic = ''; Dir = $outDir })
        }
        else {
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'copy'; From = $f.FullName; To = (Join-Path $outDir $rel); Size = $f.Length; Out = ''; Mode = ''; Pic = ''; Dir = $outDir })
        }
        $j = $jobs[$jobs.Count - 1]; $j.Pic = Join-Path (Join-Path $srcDir 'Cover Art') ([IO.Path]::ChangeExtension($rel, '.png'))
        if (-not $HasArt -or $NoArt -or $GamesList) { continue }
        $picSize = $Sizes.Of($j.Pic); if ($picSize -lt 0) { continue }
        $to = Get-ArtTo $sys $j
        if ($artSeen.Add($to)) {   # (both arcade systems share one folder on a MustardOS card)
            if ($Device -in 'AmberELEC', 'Knulli') {
                if (-not $GameLists.Contains($outDir)) { $GameLists[$outDir] = New-Object System.Collections.Generic.List[object] }
                $GameLists[$outDir].Add(@($j.To, $to))
            }
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'art'; From = $j.Pic; To = $to; Size = $picSize })
        }
    }
    foreach ($k in $moved.Keys) { [void]$Split.Add($k); Write-Host "  $($sys.Name): $($moved[$k]) $($SplitNames[$k]) games go to $($types[$k])" }
    # MAME 2003-Plus's sound samples: to the emulator's system folder (with the games on a Generic card)
    $samples = Join-Path $srcDir 'samples'
    if ($Muos -and -not $Muos.HasBios -and $sys.Samples -and (Test-Path -LiteralPath $samples)) {
        Write-Host '  MAME: its sound samples are left out, as they belong in MUOS\bios on the first card and this card has no such folder'
    }
    elseif ($sys.Samples -and (Test-Path -LiteralPath $samples) -and ($SamplesDir.ContainsKey($Device) -or $Device -eq 'Generic')) {
        $toDir = if ($SamplesDir.ContainsKey($Device)) { Join-Path $Destination "$($SamplesDir[$Device])\$($sys.Samples)\samples" } else { Join-Path $mainDir 'samples' }
        foreach ($f in @(Get-ChildItem -LiteralPath $samples -File | Sort-Object Name)) {
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'extra'; From = $f.FullName; To = (Join-Path $toDir $f.Name); Size = $f.Length })
        }
    }
}
if (-not $ZipTypes.Save()) { Write-Warning "What is in the zips could not be remembered: $($ZipTypes.Error)" }

if ($Srv) {
    Write-Host "  Looking at what is on $Shown..."
    Read-ExportServer $Srv (@($jobs | ForEach-Object { (Get-ServerRel $Srv (Split-Path $_.To -Parent)) }) + @($GameLists.Keys | ForEach-Object { Get-ServerRel $Srv $_ }) + @(if ($Device -eq 'RetroArch') { 'playlists' }) +
        @(foreach ($sys in $Layout) { if ($everything.ContainsKey($sys.Name)) { (Get-Target $sys).Replace('\', '/'); if ($ByType[$Device] -and $ByType[$Device][$sys.Name]) { $ByType[$Device][$sys.Name].Values | ForEach-Object { $_.Replace('\', '/') } } } }) +
        @(if ($GamesList -and $HasArt) { foreach ($sys in $Layout) { foreach ($j in $jobs) { if ($j.System -eq $sys.Name -and $j.Kind -ne 'extra') { Get-ServerRel $Srv (Split-Path (Get-ArtTo $sys $j) -Parent) } } } }) +
        @(if ($Device -eq 'Pocket') { foreach ($sys in $Layout) { if ($sys.Pocket -and $PocketBios.ContainsKey($sys.Pocket)) { $PocketBios[$sys.Pocket].In | ForEach-Object { $_.Replace('\', '/') } } } }))
}
# Already there? (for unzipped Pocket ROMs, any file with that name and a ROM extension)
$Listed = @{}
function Test-Done ($j) {
    if ($Force) { return $false }
    switch ($j.Kind) {
        'unzip' {
            # names (without extension) of the ROMs already in that folder, listed once per folder
            $dir = Split-Path $j.To -Parent
            if (-not $Listed.ContainsKey($dir)) {
                $set = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
                Get-NamesThere $dir | Where-Object { $_ -match $RomExt } | ForEach-Object { [void]$set.Add([IO.Path]::GetFileNameWithoutExtension($_)) }
                $Listed[$dir] = $set
            }
            return $Listed[$dir].Contains((Split-Path $j.To -Leaf))
        }
        'disc'  { return $null -ne (Get-SizeBefore $j.To) }
        default { return (Get-SizeBefore $j.To) -eq $j.Size }
    }
}
if ($GamesList) {
    $claimed = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)   # what the games that go there are made of, with their pictures: never removed with another game
    $bySys = @{}; foreach ($sys in $Layout) { $bySys[$sys.Name] = $sys }
    foreach ($j in $jobs) {
        if ($j.Kind -eq 'extra') { continue }
        $i = $info[$j.From]; if (-not $i.Picked -or ($i.Rule -and -not $i.Always) -or $i.Cant) { continue }
        $mine = @(if ($j.Kind -eq 'copy') { $j.To } elseif (Test-Done $j) { (Get-DeviceFiles $j).Paths }) + @(if ($HasArt) { Get-ArtTo $bySys[$j.System] $j })
        foreach ($p in $mine) { [void]$claimed.Add((Get-Inside $p)) }
    }
    Write-GamesList $everything $info $claimed; return
}
$todo = @(if (-not $NoCopy) { $jobs | Where-Object { -not (Test-Done $_) } })
$need = ($todo | Measure-Object Size -Sum).Sum; if (-not $need) { $need = 0 }
$free = if ($Srv) { Get-ServerFree $Srv } else { Get-FreeBytes $Destination }

Write-Host "`n$(if ($GenProf -and $GenProf.Name) { "$($GenProf.Name) (Generic)" } else { $Device }) layout on $Shown (from $Source)" -ForegroundColor Cyan
foreach ($g in ($jobs | Group-Object System)) {
    $new = @($todo | Where-Object { $_.System -eq $g.Name })
    $games = @($g.Group | Where-Object { $_.Kind -notin 'art', 'extra' }).Count
    $art = @($g.Group | Where-Object { $_.Kind -eq 'art' }).Count
    $extra = @($g.Group | Where-Object { $_.Kind -eq 'extra' }).Count
    Write-Host ("  {0,-8} {1,5} games{2}  -> {3}   to copy: {4}" -f $g.Name, $games, ($(if ($art) { ", $art pictures" } else { '' }) + $(if ($extra) { ", $extra sound samples" } else { '' })), $(Get-Target @($Layout | Where-Object { $_.Name -eq $g.Name })[0] | ForEach-Object { if ($Srv) { $_.Replace('\', '/') } else { Join-Path $Destination $_ } }), $new.Count)
}
Write-Host $(if ($null -ne $free) { "  Needs about {0:N1} GB; {1:N1} GB free" -f ($need / 1GB), ($free / 1GB) } else { "  Needs about {0:N1} GB; the server doesn't say how much is free" -f ($need / 1GB) })
if ($Kinds.Count -or (Test-Top $Tops)) { Write-Host '  What this device does not get, and why: On this device... in the window (-GamesList)' }
if (@($jobs | Where-Object { $_.Kind -eq 'disc' -and $_.Mode -eq 'folder' }).Count -and -not $chdman) {
    Write-Host '  Disc games: chdman.exe not found, so they are unpacked as a folder per game. For .chd, put chdman.exe in tools\roms\bin.' -ForegroundColor Yellow
}
if ($Device -eq 'RetroArch') { Write-Host "  Playlists: $(if ($Srv) { 'playlists' } else { Join-Path $Destination 'playlists' }), games listed as $(Get-RaPath $RaRoot 'roms\...')" }
$notes = @(if ($Device -eq 'Pocket') { Get-PocketNotes } elseif ($Muos) { Get-MuosNotes } elseif ($GamesCard) { Get-GamesCardNotes })
if ($Plan) { foreach ($n in $notes) { Write-Host $n }; Write-Host '  -Plan: nothing copied.'; return }
if ($null -ne $free -and $need -gt $free) { throw ("Not enough space on {0}: needs about {1:N1} GB, {2:N1} GB free. Use -Only to copy fewer systems." -f $Shown, ($need / 1GB), ($free / 1GB)) }

# ------------------------------------------------------------------ copy
$done = 0; $failed = 0; $i = 0
foreach ($j in $todo) {
    $i++
    if ($i % 200 -eq 0) { Write-Host "  $i of $($todo.Count)..." }
    try {
        $null = [IO.Directory]::CreateDirectory((Split-Path $j.To -Parent))
        switch ($j.Kind) {
            'copy' { Copy-Item -LiteralPath $j.From -Destination $j.To -Force }
            'art'  { Copy-Item -LiteralPath $j.From -Destination $j.To -Force }
            'extra' { Copy-Item -LiteralPath $j.From -Destination $j.To -Force }
            'unzip' {
                $part = $j.To + '.part'   # a temporary name first, so an interrupted run leaves no half file
                if ($j.From -notmatch '\.zip$') {
                    $rom = ConvertTo-PocketRom $j.System ([IO.File]::ReadAllBytes($j.From)) ([IO.Path]::GetExtension($j.From).ToLower())
                    $ext = $rom.Ext
                    [IO.File]::WriteAllBytes($part, $rom.Bytes)
                } else {
                    $z = [IO.Compression.ZipFile]::OpenRead($j.From)
                    try {
                        $e = Get-RomEntry $z
                        if (-not $e) { throw 'no ROM inside' }
                        $ext = [IO.Path]::GetExtension($e.Name).ToLower()
                        if ($Device -eq 'Pocket' -and $PocketConverts -contains $j.System) {
                            $rom = ConvertTo-PocketRom $j.System (Read-Entry $e) $ext
                            $ext = $rom.Ext
                            [IO.File]::WriteAllBytes($part, $rom.Bytes)
                        }
                        else { [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $part, $true) }   # as it is, bit by bit (DS games are up to 512 MB)
                    } finally { $z.Dispose() }
                }
                Move-Item -LiteralPath $part -Destination ($j.To + $ext) -Force
            }
            'disc' { if ($j.Mode -eq 'discs') { Expand-PocketDiscs $j } else { Expand-Disc $j } }
        }
        $done++
        if ($Srv) { $Srv.Waiting += $j.Size }
    } catch {
        $failed++; Write-Warning "$($j.From): $($_.Exception.Message)"
        if ($j.Kind -eq 'unzip' -and [IO.File]::Exists($j.To + '.part')) { [IO.File]::Delete($j.To + '.part') }
    }
    if ($Srv) { Send-ExportFiles $Srv }
}
if ($Srv) { Send-ExportFiles $Srv -Last }
Write-Host "  Copied $done, failed $failed, already there $($jobs.Count - $todo.Count)" -ForegroundColor Green
foreach ($n in $notes) { Write-Host $n }
if ($Device -eq 'RetroArch') {
    # one playlist per system: every game that is now on the destination
    foreach ($sys in $Layout) {
        $items = @($jobs | Where-Object { $_.System -eq $sys.Name -and $_.Kind -notin 'art', 'extra' -and (Test-There $_.To) -and
                                          -not ($sys.Arcade -and (Test-ArcadeBios $_.From)) } | ForEach-Object {
            [pscustomobject]@{ Path = (Get-RaPath $RaRoot $_.To.Substring($Destination.TrimEnd('\').Length + 1)); Label = (Get-GameLabel $sys $_.From) } })
        # by label, character by character (Sort-Object would skip hyphens); ties keep their order
        [string[]]$labelKeys = @(for ($i = 0; $i -lt $items.Count; $i++) { $items[$i].Label.ToUpperInvariant() + [char]0 + $i.ToString('D7') })
        [int[]]$order = @(0..($items.Count - 1))
        if ($items.Count -gt 1) { [Array]::Sort($labelKeys, $order, [StringComparer]::Ordinal); $items = @(foreach ($i in $order) { $items[$i] }) }
        if ($items.Count -or @($GoneThere | Where-Object { $_ -like "roms/$($sys.Playlist)/*" }).Count) {
            if ($Srv) { Get-ServerFile $Srv (Join-Path $Destination "playlists\$($sys.Playlist).lpl") }
            Write-Playlist (Join-Path $Destination "playlists\$($sys.Playlist).lpl") $sys.Playlist $items (Get-RaPath $RaRoot "roms\$($sys.Playlist)")
            Write-Host "  Playlist: $($sys.Playlist).lpl ($($items.Count) games)"
        }
    }
}
# AmberELEC and Knulli find box art by each folder's gamelist.xml
foreach ($dir in @($GameLists.Keys)) {
    $pics = [ordered]@{}
    foreach ($g in $GameLists[$dir]) { if ((Test-There $g[0]) -and (Test-There $g[1])) { $pics[$g[0].Substring($dir.Length + 1).Replace('\', '/')] = $g[1].Substring($dir.Length + 1).Replace('\', '/') } }
    if (-not $pics.Count) { continue }
    $path = Join-Path $dir 'gamelist.xml'
    $name = if ($Srv) { Get-ServerRel $Srv $path } else { $path }
    if ($Srv) { Get-ServerFile $Srv $path }
    $null = [IO.Directory]::CreateDirectory($dir)
    $changed = $null
    try { $changed = Add-GamelistArt $path $pics } catch { Write-Warning "$($name): $($_.Exception.Message)" }
    if ($null -eq $changed) { Write-Warning "$name could not be read as a game list, so it is left as it is: the box art of that system will not show" }
    if ($Srv -and -not $changed -and (Test-Path -LiteralPath $path)) { Remove-Item -LiteralPath $path -Force }   # (only fetched to look at)
}
# Onion shows arcade games by their short names (sf2) unless a miyoogamelist.xml gives the full ones
if ($Device -eq 'Onion') {
    foreach ($sys in @($Layout | Where-Object { $_.Arcade })) {
        $g = @($jobs | Where-Object { $_.System -eq $sys.Name -and $_.Kind -eq 'copy' -and (Test-There $_.To) })
        $d = Get-Target $sys; $left = @($GoneThere | Where-Object { $_ -like "$($d.Replace('\', '/'))/*" } | ForEach-Object { './' + @($_ -split '/')[-1] }); $d = Join-Path $Destination $d
        if (-not $g.Count -and -not $left.Count) { continue }
        if ($Srv) { Get-ServerFile $Srv (Join-Path $d 'miyoogamelist.xml') }
        $null = [IO.Directory]::CreateDirectory($d); Write-OnionGamelist $d $g $left
    }
}
if ($Srv) { Send-ExportFiles $Srv -Last; Write-Host "  Sent to $($Shown): $($Srv.Sent) files" }
if (@($Layout | Where-Object { $_.Arcade }).Count -and @($jobs | Where-Object { $_.System -eq 'MAME' }).Count) {
    switch ($Device) {
        'Batocera' { Write-Host '  Batocera: its "mame" system starts current MAME by default. Set MAME 2003-Plus for it once: Game settings -> Per system advanced configuration -> Arcade (MAME) -> Emulator: libretro/mame078plus.' }
        'RetroPie' { Write-Host '  RetroPie: install lr-mame2003-plus and pick it as the default emulator for mame-libretro (press a key while a game starts).' }
        'MustardOS' { Write-Host '  MustardOS: it starts the MAME folder with FinalBurn Neo by default. Set MAME 2003-Plus for it once: highlight the folder, press X, then Core, Arcade, MAME 2003-Plus, Directory.' }
        'RetroArch' { Write-Host '  RetroArch: install the FinalBurn Neo and MAME 2003-Plus cores; each playlist asks for its core on the first game.' }
    }
}
if ($failed) { exit 1 }
}

$GoneThere = New-Object 'System.Collections.Generic.HashSet[string]'
if (($Exact -or $RemoveList) -and -not $GamesList) {
    Write-Host '  Looking for games on the device that no longer go there...'
    $forced = $Force; $GamesList = [switch]$true; $Force = [switch]$false; $said = @()   # (the copy says it all again)
    try { . $Export 3>&1 6>&1 | ForEach-Object { $said += "$_" } } catch { foreach ($x in $said) { Write-Host $x }; throw }
    $GamesList = [switch]$false; $Force = $forced
    $GoneThere = Invoke-ExactCopy $ListRows.ToArray()
}
. $Export
} finally { Clear-DeviceRanks; if ($Srv) { Close-ExportServer $Srv } }
