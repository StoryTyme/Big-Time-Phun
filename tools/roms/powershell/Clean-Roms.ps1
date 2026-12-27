#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Makes clean copies of ROM sets: one version of each game, plain names,
    sorted into <target>\<system>. The original sets are only read.

.DESCRIPTION
    Every ROM is identified by checksum against the No-Intro databases. For each
    game one version is kept, picked by region (see -RegionOrder), then quality
    (verified dumps, latest revision, no pirate or patched copies). It gets a
    plain name, with its region added when it is not from the USA, e.g.
    "Mother 2 (Japan).zip". Unzipped ROMs are stored zipped (see -NoZip).

    By default it also:
    - replaces a Japan-only game with an English fan translation, when there is one;
    - keeps prototypes, unlicensed games and homebrew when nothing else exists;
    - puts fan hacks in a "Hacks" folder;
    - drops bad dumps, overdumps and translations to other languages;
    - drops files from GoodTools NonGood sets (NonGoodNES...) unless No-Intro
      knows them by checksum: they are unidentified hacks and pirate carts;
    - joins SNES cartridges stored as separate chip files into one ROM;

    Nothing is left out for its kind unless you ask: build the collection your
    way with -DropBoard, -DropPuzzle, -DropQuiz, -DropRacing, -DropEducational,
    -DropSports, -DropHardware and -DropMultiPacks, or -DropAll for all of them. Exceptions such
    as F-Zero, Mario Kart and Mario Paint (bottom of RomDats.ps1), and your own
    list (-KeepTitle), stay even then.

    Each system folder gets "_cleanup report.csv", saying what happened to
    every source file and why.

    Edit $Systems below for your own folders. A source can be a folder, or an
    archive (zip, rar, 7z) of ROMs, which is unpacked with 7-Zip (must be
    installed) into the workspace (ROM_WORKSPACE). Every system also reads
    <acquired folder>\<system folder name>, for games you acquire later.

.PARAMETER Mode
    Plan  (default) Decide everything and write the reports to romtools\reports;
          copy nothing.
    Copy  Copy the kept games. The system folders must not exist yet.
    Add   Copy only the games marked with an X in the "Manually Acquired" column
          of a system's "_missing games.csv", once found in a source folder.
          Find-MissingGames.ps1 runs this for you when it sees an X.

.PARAMETER Only
    Systems to do, by name: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64,
    PCE (TurboGrafx-16 / PC Engine, SuperGrafx included), WSC (WonderSwan Color,
    WonderSwan included), NDS (Nintendo DS), 3DS (Nintendo 3DS, kept unzipped), LYNX (Atari Lynx), A2600 (Atari 2600), A5200 (Atari 5200), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), VECTREX (Vectrex), CHANF (Channel F), POKEMINI (Pokemon Mini),
    C64 (Commodore 64 cartridges), VB (Virtual Boy),
    NGP (Neo Geo Pocket and Pocket Color). Default: all.
    Example: -Only NES,SNES
    Disc systems (PS1, PS2, DC) are built by Clean-Discs.ps1. To run every
    step for every system at once, use Update-Collection.ps1.

.PARAMETER Source
    Another folder or archive to read ROMs from, this run only, for the one
    system given with -Only. Example: -Only N64 -Source "E:\My N64 set".
    To read it every time, add it to that system's Sources in $Systems.

.PARAMETER AddSource
    With -Mode Add: files or folders whose games are added to the curated
    folder whether or not they are marked in the missing list (hacks too),
    with the usual rules and names. Needs -Only with one system.
    Import-Links.ps1 uses this for what it downloads.

.PARAMETER AcquiredPath
    The folder where you put games you acquire from the missing lists: in a
    folder named after the system (e.g. "Game Boy"), or loose at the top.
    With -Mode Add, every game in it that the collection doesn't have is added,
    marked X or not. Remembered for later runs of every script (user
    environment variable ROM_ACQUIRED). Default: Acquired ROMs in your game sets folder (ROM_SETS; none until you choose one). Several folders: give
    them all (comma-separated, or one string separated by ;).

.PARAMETER QuickAdd
    With -Mode Add: look only in the acquired folder (see -AcquiredPath), not
    in the full sets, so adding takes seconds instead of a full rescan. Loose
    files at the top of it count only when their checksum identifies them as
    this system's games. Find-MissingGames.ps1 uses this unless given
    -SearchAllSources.

.PARAMETER SwapBetter
    With -Mode Add: an acquired game that is a better version of one in the
    collection (recognised, a region you prefer, a newer revision) takes its
    place. The old file is moved to "<collection> replaced".

.PARAMETER ListFound
    With -Mode Add (not -QuickAdd): list the games your full sets have that
    the folder doesn't, in its "_found games.csv", even when nothing is
    marked. Find-MissingGames.ps1 -SearchAllSources uses it to tag those
    games "In your sets" in the missing list.

.PARAMETER DeleteLeftOut
    With -Mode Add: also delete games in the collection that the rules now
    leave out (a category or exclusion you added, a game found to be a cheat
    cartridge or utility, or a better version found); a game replaced by a
    better version of it gets that version. Only games whose file this run read
    and left out are deleted: a game whose source is gone stays. With -Mode
    Plan: lists what would be deleted. Off unless given.

.PARAMETER Region
    The region whose releases you want most, e.g. -Region Germany. Default:
    USA. Any No-Intro region works (USA, Japan, Europe/PAL, Germany, France,
    Spain, Italy, UK, Australia, Korea, Brazil, China, Asia...). The others
    follow in the default order (USA, Japan, Europe); for a PAL country,
    Europe comes second. Games from your region get no region in their name.
.PARAMETER RegionOrder
    The full order of preference, best first, when -Region is not enough.
    Default: USA,Japan,Europe. USA includes World and Canada releases; Europe
    (or PAL) includes every PAL country. Example: -RegionOrder France,Europe,USA

.PARAMETER DropHacks
    Leave out fan hacks (by default they are kept, in a "Hacks" folder).

.PARAMETER DropTranslations
    Leave out English fan translations; keep the original Japanese game instead.

.PARAMETER DropPrototypes
    Leave out prototypes, betas and demos, even when no released version exists.

.PARAMETER DropUnlicensed
    Leave out unlicensed games (released without the console maker's licence).

.PARAMETER DropHomebrew
    Leave out homebrew (new games made by fans or small studios).

.PARAMETER DropBoard
    Leave out board, card and casino games (mahjong, chess, poker, pachinko...).

.PARAMETER DropPuzzle
    Leave out puzzle games (Tetris, Dr. Mario, Puyo Puyo, sudoku, crosswords...).

.PARAMETER DropQuiz
    Leave out quiz and trivia games (Jeopardy!, Wheel of Fortune...).

.PARAMETER DropRacing
    Leave out racing games. Kart and combat racers (Mario Kart, Biker Mice from
    Mars, Rock n' Roll Racing...) and F-Zero stay even then.

.PARAMETER DropEducational
    Leave out educational games. Art tools (Mario Paint, Art Alive...), Rex
    Ronan and Bronkie stay even then.

.PARAMETER DropSports
    Leave out sports games, fishing and hunting included. Arcade, fantasy and
    character sports stay even then (Mario Tennis, NFL Blitz, NBA Jam, Mutant
    League, Speedball 2, Kunio-kun, Captain Tsubasa...); the list is Sports.Keep
    in RomDats.ps1.

.PARAMETER DropHardware
    Leave out games that need an accessory to play: a light gun (Zapper, Super
    Scope, Menacer), Power Pad, R.O.B., microphone, camera, buzzers, piano
    keyboard or guitar grip. Light-gun games that also play with a controller
    (Operation Wolf, T2 - The Arcade Game) stay.

.PARAMETER OnlyRegions
    Leave out games released in none of the regions of your order (without it, a
    game that exists only elsewhere is kept). Your exceptions stay, and so do
    translations into English, hacks and games of no known region.

.PARAMETER DropMultiPacks
    Leave out multi-packs ("2 Games in 1 - A + B") when you have A and B on
    their own, and unlicensed N-in-1 multicarts ("52-in-1", and games split
    out of them). Official compilations stay.

.PARAMETER DropAll
    All of the category switches above together.

.PARAMETER KeepTitle
    Your own exceptions: games never left out for their kind (board, puzzle,
    quiz, racing, educational, sports, multi-pack), e.g.
    -KeepTitle "Tecmo Bowl","Tetris". Matched as whole words, case ignored, so
    "Tetris" also keeps Tetris 2. Each title is added to your exceptions file
    (see -KeepTitleFile) and applies to every later run of every script.

.PARAMETER KeepTitleFile
    Your exceptions file: one title per line, # for notes. Created on the first
    run; edit it by hand or with -KeepTitle. Personal, never committed (it is in
    .gitignore). Giving a path moves it there and is remembered (user
    environment variable ROM_KEEP_TITLES). Default: tools\roms\keep-titles.txt.

.PARAMETER NoZip
    Copy unzipped ROMs as they are instead of zipping them. (Messy zips are
    still rewritten as clean zips.)

.PARAMETER NoCache
    Read every file again instead of using the fingerprints saved by earlier
    runs (romtools\reports\fingerprints.tsv). They are saved afresh.

.PARAMETER DatPath
    Folder for the downloaded game databases (No-Intro, genres, Homebrew Hub).
    Remembered for later runs of every script (user environment variable
    ROM_DAT_PATH). Databases already downloaded are copied over the first time.
    Default: the remembered folder, else tools\roms\dat.

.PARAMETER MaxAgeDays
    Download the No-Intro and genre databases again once they are older than
    this many days. Default: 30. (The Homebrew Hub index: 7 days.)

.PARAMETER ExtraDat
    Add a game database besides No-Intro, as <system>=<link or path>, e.g.
    -ExtraDat "N64=https://example.com/n64-homebrew.dat". Logiqx XML DATs
    (.dat/.xml, or a .zip of them) from DAT-o-matic, Redump, TOSEC, a
    translation group or your own. Used to identify and name games No-Intro
    does not list. Added to your extra-databases file, so it applies to every
    later run. Links are downloaded and refreshed like the other databases.

.PARAMETER ExtraDatFile
    Your extra-databases file: one "<system> <link or path>" per line, # for
    notes. Created on the first run. Personal, never committed (in .gitignore).
    Giving a path moves it there and is remembered (user environment variable
    ROM_EXTRA_DATS). Default: tools\roms\extra-dats.txt. Any .dat/.xml put in
    <DatPath>\extra\<system>\ is read too.

.PARAMETER RefreshDats
    Download all the databases again now, whatever their age.

.PARAMETER ReportDir
    Where to write the plan reports. Default: romtools\reports.

.EXAMPLE
    .\Clean-Roms.ps1
    Dry run for every system; read romtools\reports\*.csv before copying.

.EXAMPLE
    .\Clean-Roms.ps1 -Mode Copy -Only GBA -DropBoard -DropPuzzle -DropHacks
    Build the Game Boy Advance folder without board games, puzzle games or hacks.

.NOTES
    Find-MissingGames.ps1 and Get-FreeHomebrew.ps1 take the same -Drop and -KeepTitle switches.
    Use the same ones each time, or the lists and folders will disagree.
#>
param(
    [ValidateSet('Plan', 'Copy', 'Add')][string]$Mode = 'Plan',
    [string[]]$Only = @(), [string[]]$Source = @(), [string[]]$AddSource = @(), [string[]]$AcquiredPath, [switch]$QuickAdd, [switch]$SwapBetter, [switch]$ListFound, [switch]$DeleteLeftOut,
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [switch]$NoZip, [switch]$NoCache,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile, [string]$ReportDir,
    # for Add-Arrivals.ps1: nothing of a region that isn't in the region order; an unidentified game too only when no game has its title
    [switch]$OnlyRegions, [Parameter(DontShow)][switch]$OnlyMissing
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\Swap.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-AcquiredOption $PSBoundParameters
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters

$Staging = $WorkRoot
# a quick add unpacks into a folder of its own, so it never touches another run's files
if ($QuickAdd) { $Staging = Join-Path $WorkRoot "quick-add-$PID" }
if ($DeleteLeftOut -and $QuickAdd) { throw '-DeleteLeftOut reads the full sets, so it cannot go with -QuickAdd' }
$Unpacked = New-Object System.Collections.Generic.List[string]   # the folders this run unpacked to (removed after a copy or add)
$PerGameOf = @{}   # a per-game unpack folder -> the archive it came from (for -AddSource)
$ReportDir = if ($ReportDir) { [IO.Path]::GetFullPath($ReportDir) } else { $ReportsHome }
$SevenZip = Get-SevenZip

$Systems = @(
    @{ Name = 'GBA'; Kind = 'plain'; Dats = @('Game Boy Advance (Parent'); Out = (Join-Path $CuratedRoot 'Game Boy Advance'); Genres = @('Nintendo - Game Boy Advance')
       Sources = @(Join-SetsPath 'GAMEBOY ADVANCE COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GBA') }
    @{ Name = 'GBC'; Kind = 'plain'; Dats = @('Game Boy Color (Parent', 'Game Boy (Parent'); Out = (Join-Path $CuratedRoot 'Game Boy Color'); Genres = @('Nintendo - Game Boy Color', 'Nintendo - Game Boy')
       Sources = @(Join-SetsPath 'GAMEBOY COLOR COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GBC') }
    @{ Name = 'GB'; Kind = 'plain'; Dats = @('Game Boy (Parent', 'Game Boy Color (Parent'); Out = (Join-Path $CuratedRoot 'Game Boy'); Genres = @('Nintendo - Game Boy', 'Nintendo - Game Boy Color')
       Sources = @(Join-SetsPath 'GAMEBOY COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GB') }
    @{ Name = 'NES'; Kind = 'nes'; Dats = @('Nintendo Entertainment System (Headerless)'); Out = (Join-Path $CuratedRoot 'NES'); Genres = @('Nintendo - Nintendo Entertainment System')
       Sources = @(Join-SetsPath 'NES COMPLETE (U) [!] ROMSET', 'NES ROMs', 'Homebrew Downloads\NES') }
    @{ Name = 'SNES'; Kind = 'snes'; Dats = @('Super Nintendo Entertainment System (Parent'); Out = (Join-Path $CuratedRoot 'SNES'); Genres = @('Nintendo - Super Nintendo Entertainment System')
       Sources = @(Join-SetsPath 'snes9x_SNes_Complete.zip') }
    @{ Name = 'MD'; Kind = 'md'; Dats = @('Mega Drive - Genesis (Parent', '32X (Parent'); Out = (Join-Path $CuratedRoot 'Mega Drive'); Genres = @('Sega - Mega Drive - Genesis', 'Sega - 32X')
       Sources = @(Join-SetsPath 'MEGADRIVE_ROMS_FULL_COLLECTION\MEGADRIVE_ROMS_FULL_COLLECTION.part01.rar', 'MEGADRIVE_ROMS_FULL_COLLECTION\md_20240311\MD.zip') }
    # .z64, .v64 and .n64 byte orders are all recognised; copied as they are
    @{ Name = 'N64'; Kind = 'n64'; Dats = @('Nintendo 64 (BigEndian) (Parent'); Out = (Join-Path $CuratedRoot 'Nintendo 64'); Genres = @('Nintendo - Nintendo 64')
       Sources = @(Join-SetsPath 'ALL N64 ROMS and EMUs\n64\ROMS.7z') }
    # HuCards, SuperGrafx included (tagged "(SuperGrafx)"); copier headers recognised
    @{ Name = 'PCE'; Kind = 'pce'; Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'); Out = (Join-Path $CuratedRoot 'TurboGrafx-16'); Genres = @('NEC - PC Engine - TurboGrafx 16', 'NEC - PC Engine SuperGrafx')
       # PCERen set: the good dumps, hacks, translations and public domain (not BadDumps, OverDumps, Trained or SoundRips)
       Sources = @(Join-SetsPath 'PCERen\USA.rar', 'PCERen\Japan.rar', 'PCERen\Hacks.rar', 'PCERen\NewestTranslations.rar', 'PCERen\OlderTranslations.rar', 'PCERen\PD.rar') }
    # WonderSwan Color, original WonderSwan games included (the Color plays them)
    @{ Name = 'WSC'; Kind = 'plain'; Ext = '.wsc'; Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent'); Out = (Join-Path $CuratedRoot 'WonderSwan Color'); Genres = @('Bandai - WonderSwan Color', 'Bandai - WonderSwan')
       Sources = @(Join-SetsPath 'Bandai - WonderSwan Color [95 ROMs]') }
    # Nintendo DS: No-Intro's decrypted set, the usual dump format
    @{ Name = 'NDS'; Kind = 'plain'; Ext = '.nds'; Dats = @('Nintendo DS (Decrypted) (Parent'); Out = (Join-Path $CuratedRoot 'Nintendo DS'); Genres = @('Nintendo - Nintendo DS')
       Sources = @() }
    # Nintendo 3DS: No-Intro's decrypted cartridge set (.3ds / .cci), then the New 3DS's. Kept unzipped (NoZip): 3DS
    # emulators can't open zips, and a game is up to 4 GB. Encrypted dumps (straight off a cartridge) are recognised
    # by the encrypted sets and left out, as no emulator plays them until they are decrypted. .cia files (installable
    # titles) are not handled yet.
    @{ Name = '3DS'; Kind = '3ds'; Ext = '.3ds'; Dats = @('Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent')
       Encrypted = @('Nintendo - Nintendo 3DS (Encrypted) (Parent', 'Nintendo - New Nintendo 3DS (Encrypted) (Parent')
       Out = (Join-Path $CuratedRoot 'Nintendo 3DS'); Genres = @('Nintendo - Nintendo 3DS'); Sources = @(Join-SetsPath 'Nintendo 3DS'); NoZip = $true }
    # Atari Lynx: No-Intro's headerless .lyx set (the commercial games), then its .lnx set (mostly aftermarket);
    # a .lnx file is also checked without its 64-byte LYNX header. Files keep their extension (.lnx or .lyx)
    @{ Name = 'LYNX'; Kind = 'lynx'; Dats = @('Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent'); Out = (Join-Path $CuratedRoot 'Atari Lynx'); Genres = @('Atari - Lynx')
       Sources = @() }
    # Atari 2600: No-Intro's set, as .a26 (no header: emulators such as Stella detect the bank switching)
    # (DropDemos: a file No-Intro doesn't know with "demo" in its title is a homebrew developer's demo, not a game)
    @{ Name = 'A2600'; Kind = 'plain'; Ext = '.a26'; Dats = @('Atari - Atari 2600 (Parent'); Out = (Join-Path $CuratedRoot 'Atari 2600'); Genres = @('Atari - 2600')
       Sources = @(); DropDemos = $true }
    # Game Gear: No-Intro's set (.gg); Master System games made for the Game Gear's SMS mode are in it too
    @{ Name = 'GG'; Kind = 'plain'; Ext = '.gg'; Dats = @('Sega - Game Gear (Parent'); Out = (Join-Path $CuratedRoot 'Game Gear'); Genres = @('Sega - Game Gear')
       Sources = @(Join-SetsPath 'gg_20240312\GG.zip') }
    # Master System: No-Intro's Master System / Mark III set (.sms)
    @{ Name = 'SMS'; Kind = 'plain'; Ext = '.sms'; Dats = @('Sega - Master System - Mark III (Parent'); Out = (Join-Path $CuratedRoot 'Master System'); Genres = @('Sega - Master System - Mark III')
       Sources = @() }
    # SG-1000: No-Intro's SG-1000 / SC-3000 set; files keep their extension (.sg, or .sc for the SC-3000 computer's games)
    @{ Name = 'SG1000'; Kind = 'plain'; Ext = '.sg'; Dats = @('Sega - SG-1000 - SC-3000 (Parent'); Out = (Join-Path $CuratedRoot 'SG-1000'); Genres = @('Sega - SG-1000')
       Sources = @() }
    # Atari 7800: No-Intro's headerless set (.bin, all the games), then its headered .a78 set; a file with the 128-byte
    # ATARI7800 header is also checked without it, so both match. Files keep their extension (Onion's emulator wants .a78)
    @{ Name = 'A7800'; Kind = 'a7800'; Dats = @('Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent'); Out = (Join-Path $CuratedRoot 'Atari 7800'); Genres = @('Atari - 7800')
       Sources = @() }
    # ColecoVision: No-Intro's set (.col)
    @{ Name = 'COLECO'; Kind = 'plain'; Ext = '.col'; Dats = @('Coleco - ColecoVision (Parent'); Out = (Join-Path $CuratedRoot 'ColecoVision'); Genres = @('Coleco - ColecoVision')
       Sources = @() }
    # Intellivision: No-Intro's set (.int, some .bin or .rom); files keep their extension
    # Atari 5200: No-Intro's set (.a52); Vectrex: No-Intro's set (.vec)
    @{ Name = 'A5200'; Kind = 'plain'; Ext = '.a52'; Dats = @('Atari - Atari 5200 (Parent'); Out = (Join-Path $CuratedRoot 'Atari 5200'); Genres = @('Atari - 5200')
       Sources = @() }
    @{ Name = 'VECTREX'; Kind = 'plain'; Ext = '.vec'; Dats = @('GCE - Vectrex (Parent'); Out = (Join-Path $CuratedRoot 'Vectrex'); Genres = @('GCE - Vectrex')
       Sources = @() }
    @{ Name = 'INTV'; Kind = 'plain'; Ext = '.int'; Dats = @('Mattel - Intellivision (Parent'); Out = (Join-Path $CuratedRoot 'Intellivision'); Genres = @('Mattel - Intellivision')
       Sources = @() }
    # Channel F: No-Intro's set (.bin)
    @{ Name = 'CHANF'; Kind = 'plain'; Ext = '.bin'; Dats = @('Fairchild - Channel F (Parent'); Out = (Join-Path $CuratedRoot 'Channel F'); Genres = @('Fairchild - Channel F')
       Sources = @() }
    # Pokemon Mini: No-Intro's set (.min). No genre list exists for it
    @{ Name = 'POKEMINI'; Kind = 'plain'; Ext = '.min'; Dats = @('Nintendo - Pokemon Mini (Parent'); Out = (Join-Path $CuratedRoot 'Pokemon Mini'); Genres = @()
       Sources = @() }
    # Commodore 64: No-Intro's cartridge set, as .crt (the cartridge header tells the emulator its type). No genre list
    # exists for it, so the genre rules only catch it by title words. Disks and tapes (.d64, .t64) are other sets.
    @{ Name = 'C64'; Kind = 'plain'; Ext = '.crt'; Dats = @('Commodore - Commodore 64 (Parent'); Out = (Join-Path $CuratedRoot 'Commodore 64'); Genres = @()
       Sources = @(Join-SetsPath 'commodore-64-romset-us') }
    # Virtual Boy: No-Intro's set (.vb)
    @{ Name = 'VB'; Kind = 'plain'; Ext = '.vb'; Dats = @('Nintendo - Virtual Boy (Parent'); Out = (Join-Path $CuratedRoot 'Virtual Boy'); Genres = @('Nintendo - Virtual Boy')
       Sources = @() }
    # Neo Geo Pocket: No-Intro's Color set, then the original's (.ngc / .ngp); the Color plays both
    @{ Name = 'NGP'; Kind = 'plain'; Ext = '.ngc'; Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'); Out = (Join-Path $CuratedRoot 'Neo Geo Pocket'); Genres = @('SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket')
       Sources = @() }
)
# Every system also reads <acquired folder>\<its folder name>, for games acquired later
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-AcquiredFolder (Split-Path $s.Out -Leaf)) }
# ...and the extra sources in your sources file (tools\roms\sources.txt; Sort-Sources.ps1 adds to it)
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-ExtraSources $s.Name) }
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }
if ($Source) {
    if ($Systems.Count -ne 1) { throw '-Source needs -Only with one system, e.g. -Only N64 -Source "E:\My N64 set"' }
    foreach ($src in $Source) { if (-not (Test-Path -LiteralPath $src)) { throw "-Source not found: $src" } }
    $Systems[0].Sources = @($Systems[0].Sources) + @($Source)
}
# -AddSource (with -Mode Add): files or folders whose games are added whether marked or not
$AddRoots = @($AddSource | Where-Object { $_ } | ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd('\') })
if ($AddRoots.Count) {
    if ($Mode -ne 'Add' -or $Systems.Count -ne 1) { throw '-AddSource needs -Mode Add and -Only with one system' }
    foreach ($a in $AddRoots) {
        if (-not (Test-Path -LiteralPath $a)) { throw "-AddSource not found: $a" }
        # read it too, unless a source folder already covers it
        $covered = @($Systems[0].Sources | Where-Object { $a -eq $_ -or $a.StartsWith($_.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) }).Count
        if (-not $covered) { $Systems[0].Sources = @($Systems[0].Sources) + $a }
    }
}
# -QuickAdd (with -Mode Add): read only the acquired folder, not the full sets: the system's own
# folder in it, and loose files at its top ("<folder>\*": top level only)
if ($QuickAdd) {
    if ($Mode -ne 'Add') { throw '-QuickAdd needs -Mode Add' }
    foreach ($s in $Systems) { $s.Sources = @(Get-AcquiredFolder (Split-Path $s.Out -Leaf)) + @($(if ($AcquiredRoot) { "$AcquiredRoot\*" })) + @($AddRoots) }
} elseif ((Test-AddingAcquired) -and $AcquiredRoot) {
    foreach ($s in $Systems) { $s.Sources = @($s.Sources) + "$AcquiredRoot\*" }
}

if (-not ('RomTool' -as [type]) -or -not ('Rom3ds' -as [type])) {
    Add-Type -ReferencedAssemblies System.IO.Compression, System.IO.Compression.FileSystem -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
public static class RomTool {
    static uint[] table;
    public static uint Crc(byte[] d, int off, int len) {
        if (table == null) {
            table = new uint[256];
            for (uint i = 0; i < 256; i++) {
                uint c = i;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1;
                table[i] = c;
            }
        }
        uint r = 0xFFFFFFFF;
        for (int i = off; i < off + len; i++) r = table[(r ^ d[i]) & 0xFF] ^ (r >> 8);
        return r ^ 0xFFFFFFFF;
    }
    // Entries of a zip from its central directory: name, size, crc. No unpacking.
    public static List<string[]> ZipEntries(string path) {
        var list = new List<string[]>();
        byte[] b;
        using (var f = File.OpenRead(path)) {
            // the end-of-directory record is in the last 64 KB; it says where the directory starts
            long size = f.Length;
            int tail = (int)Math.Min(size, 65557);
            byte[] t = new byte[tail];
            f.Seek(size - tail, SeekOrigin.Begin);
            ReadAll(f, t);
            int e = -1;
            for (int i = tail - 22; i >= 0; i--)
                if (t[i] == 0x50 && t[i + 1] == 0x4B && t[i + 2] == 5 && t[i + 3] == 6) { e = i; break; }
            if (e < 0) return list;
            long cd = BitConverter.ToUInt32(t, e + 12), p0 = BitConverter.ToUInt32(t, e + 16);
            if (p0 > size) return list;
            long len = cd > 0 ? Math.Min(cd, size - p0) : size - p0;
            b = new byte[len];
            f.Seek(p0, SeekOrigin.Begin);
            ReadAll(f, b);
            int count0 = BitConverter.ToUInt16(t, e + 10);
            Parse(b, count0, list);
        }
        return list;
    }
    static void ReadAll(Stream s, byte[] b) {
        int got = 0, n;
        while (got < b.Length && (n = s.Read(b, got, b.Length - got)) > 0) got += n;
    }
    static void Parse(byte[] b, int count, List<string[]> list) {
        Encoding cp = Encoding.GetEncoding(437);
        int p = 0;
        for (int n = 0; n < count && p + 46 <= b.Length; n++) {
            if (BitConverter.ToUInt32(b, p) != 0x02014B50) break;
            uint crc = BitConverter.ToUInt32(b, p + 16);
            uint size = BitConverter.ToUInt32(b, p + 24);
            int nl = BitConverter.ToUInt16(b, p + 28), xl = BitConverter.ToUInt16(b, p + 30), cl = BitConverter.ToUInt16(b, p + 32);
            int flags = BitConverter.ToUInt16(b, p + 8);
            string name = ((flags & 0x800) != 0 ? Encoding.UTF8 : cp).GetString(b, p + 46, Math.Min(nl, b.Length - p - 46));
            list.Add(new string[] { name, size.ToString(), crc.ToString("x8") });
            p += 46 + nl + xl + cl;
        }
    }
    static string HeaderText(byte[] d, int off, int len) {
        var sb = new StringBuilder();
        for (int i = off; i < off + len && i < d.Length; i++) sb.Append(d[i] >= 32 && d[i] < 127 ? (char)d[i] : ' ');
        return System.Text.RegularExpressions.Regex.Replace(sb.ToString(), @"\s+", " ").Trim();
    }
    // "V:<internal title>" when the data carries the header of a real ROM of this kind, else "".
    // Tells a usable dump stored under a chip name (.u1, "binary") from junk. (Game Boy, GBA: not checked.)
    public static string RomHeader(string kind, byte[] d) {
        int n = d.Length;
        if (kind == "snes") {
            // the checksum and its complement, in the LoROM, HiROM or ExHiROM header (after a copier header, if any)
            int[] skips = n % 1024 == 512 ? new int[] { 0, 512 } : new int[] { 0 };
            foreach (int skip in skips)
                foreach (int b in new int[] { 0x7FC0, 0xFFC0, 0x40FFC0 }) {
                    int o = skip + b;
                    if (n >= o + 0x40 && (BitConverter.ToUInt16(d, o + 0x1C) ^ BitConverter.ToUInt16(d, o + 0x1E)) == 0xFFFF) return "V:" + HeaderText(d, o, 21);
                }
        } else if (kind == "nes") {
            if (n >= 4 && d[0] == 0x4E && d[1] == 0x45 && d[2] == 0x53 && d[3] == 0x1A) return "V:";
        } else if (kind == "md") {
            byte[] m = n > 512 && n % 16384 == 512 && d[8] == 0xAA && d[9] == 0xBB ? FromSmd(d) : d;
            if (m.Length >= 0x180 && m[0x100] == 0x53 && m[0x101] == 0x45 && m[0x102] == 0x47 && m[0x103] == 0x41) {
                string t = HeaderText(m, 0x150, 48);
                return "V:" + (t.Length > 0 ? t : HeaderText(m, 0x120, 48));
            }
        } else if (kind == "n64") {
            if (n >= 0x40 && ((d[0] == 0x80 && d[1] == 0x37 && d[2] == 0x12 && d[3] == 0x40) || (d[0] == 0x37 && d[1] == 0x80 && d[2] == 0x40 && d[3] == 0x12) || (d[0] == 0x40 && d[1] == 0x12 && d[2] == 0x37 && d[3] == 0x80))) {
                byte[] h = new byte[0x40]; Array.Copy(d, h, 0x40);
                byte[] z = d[0] == 0x80 ? h : ToZ64(h);
                return "V:" + HeaderText(z, 0x20, 20);
            }
        }
        return "";
    }
    // What a file's contents say: crc and length, crc and length without a header / in .z64 order /
    // un-split from .smd (blank if none applies), and the ROM size used when nothing matches
    public static string[] Fingerprint(string kind, byte[] d, string inner) {
        int n = d.Length, off = 0, plen = 0, rom = n;
        byte[] probe = null;
        if (kind == "nes" && n > 16 && d[0] == 0x4E && d[1] == 0x45 && d[2] == 0x53 && d[3] == 0x1A) { off = 16; plen = rom = n - 16; }
        else if (kind == "lynx" && n > 64 && d[0] == 0x4C && d[1] == 0x59 && d[2] == 0x4E && d[3] == 0x58) { off = 64; plen = rom = n - 64; }
        else if (kind == "a7800" && n > 128 && Encoding.ASCII.GetString(d, 1, 9) == "ATARI7800") { off = 128; plen = rom = n - 128; }
        else if ((kind == "snes" && n % 1024 == 512) || (kind == "pce" && n % 8192 == 512)) { off = 512; plen = rom = n - 512; }
        else if (kind == "n64" && n >= 4096 && (d[0] == 0x37 || d[0] == 0x40)) probe = ToZ64(d);   // 37 80 = .v64, 40 12 = .n64
        else if (kind == "md" && (inner.EndsWith(".smd", StringComparison.OrdinalIgnoreCase) || (n % 16384 == 512 && d[8] == 0xAA && d[9] == 0xBB))) probe = FromSmd(d);
        string pc = "", pl = "";
        if (off > 0) { pc = Crc(d, off, plen).ToString("x8"); pl = plen.ToString(); }
        else if (probe != null) { pc = Crc(probe, 0, probe.Length).ToString("x8"); pl = probe.Length.ToString(); }
        return new string[] { Crc(d, 0, n).ToString("x8"), n.ToString(), pc, pl, rom.ToString() };
    }
    // Joins the chip files of a split cartridge, in the order given
    public static byte[] JoinEntries(string zip, int[] order) {
        using (var a = ZipFile.OpenRead(zip)) using (var m = new MemoryStream()) {
            foreach (int i in order) using (var s = a.Entries[i].Open()) s.CopyTo(m);
            return m.ToArray();
        }
    }
    public static void WriteZip(string path, string entryName, byte[] data) {
        using (var f = new FileStream(path, FileMode.CreateNew)) using (var a = new ZipArchive(f, ZipArchiveMode.Create)) {
            var e = a.CreateEntry(entryName, CompressionLevel.Optimal);
            using (var s = e.Open()) s.Write(data, 0, data.Length);
        }
    }
    public static string EntryName(string zip, int index) {
        using (var a = ZipFile.OpenRead(zip)) { return a.Entries[index].Name; }
    }
    public static byte[] ReadEntry(string zip, int index) {
        using (var a = ZipFile.OpenRead(zip)) {
            var en = a.Entries[index];
            using (var s = en.Open()) using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
        }
    }
    // N64 ROMs: .v64 (byte-swapped) and .n64 (little-endian) to the .z64 byte order No-Intro lists
    public static byte[] ToZ64(byte[] d) {
        byte[] o = new byte[d.Length - d.Length % 4];
        bool v64 = d[0] == 0x37;
        for (int i = 0; i + 3 < o.Length; i += 4) {
            if (v64) { o[i] = d[i + 1]; o[i + 1] = d[i]; o[i + 2] = d[i + 3]; o[i + 3] = d[i + 2]; }
            else { o[i] = d[i + 3]; o[i + 1] = d[i + 2]; o[i + 2] = d[i + 1]; o[i + 3] = d[i]; }
        }
        return o;
    }
    // Genesis .smd files are split into odd/even halves per 16 KB block
    public static byte[] FromSmd(byte[] d) {
        int n = (d.Length - 512) / 16384;
        byte[] o = new byte[n * 16384];
        for (int b = 0; b < n; b++) {
            int src = 512 + b * 16384, dst = b * 16384;
            for (int i = 0; i < 8192; i++) { o[dst + i * 2] = d[src + 8192 + i]; o[dst + i * 2 + 1] = d[src + i]; }
        }
        return o;
    }
}
// Nintendo 3DS games, read a piece at a time (they are up to 4 GB)
public static class Rom3ds {
    static uint[] table;
    static uint Update(uint r, byte[] d, int n) {
        if (table == null) {
            table = new uint[256];
            for (uint i = 0; i < 256; i++) {
                uint c = i;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1;
                table[i] = c;
            }
        }
        for (int i = 0; i < n; i++) r = table[(r ^ d[i]) & 0xFF] ^ (r >> 8);
        return r;
    }
    static Stream Open(string path, int entry, out ZipArchive zip) {
        zip = null;
        if (entry < 0) return new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20);
        zip = ZipFile.OpenRead(path);
        return zip.Entries[entry].Open();
    }
    static string Text(byte[] d, int off, int len) {
        var b = new StringBuilder();
        for (int i = off; i < off + len; i++) b.Append(d[i] >= 32 && d[i] < 127 ? (char)d[i] : ' ');
        return System.Text.RegularExpressions.Regex.Replace(b.ToString(), @"\s+", " ").Trim();
    }
    static uint U32(byte[] d, int o) { return (uint)(d[o] | d[o + 1] << 8 | d[o + 2] << 16 | d[o + 3] << 24); }
    // The five values of RomTool.Fingerprint, then the header ('V:<product code>', ' (encrypted)' when it is). The
    // probe is the game padded back to its full cartridge size: a trimmed dump (its unused end cut off) has the
    // checksum No-Intro lists once padded with 0xFF again. (entry: the zip entry, or -1 for a plain file)
    public static string[] Fingerprint(string path, int entry, long size) {
        byte[] buf = new byte[1 << 22], head = new byte[0x4200];
        int have = 0; uint r = 0xFFFFFFFF;
        ZipArchive zip;
        using (Stream s = Open(path, entry, out zip)) {
            int n;
            while ((n = s.Read(buf, 0, buf.Length)) > 0) {
                if (have < head.Length) { int k = Math.Min(n, head.Length - have); Array.Copy(buf, 0, head, have, k); have += k; }
                r = Update(r, buf, n);
            }
        }
        if (zip != null) zip.Dispose();
        string[] o = { (r ^ 0xFFFFFFFF).ToString("x8"), size.ToString(), "", "", size.ToString(), "" };
        if (have >= 0x4200 && head[0x100] == 'N' && head[0x101] == 'C' && head[0x102] == 'S' && head[0x103] == 'D') {
            long unit = 0x200L << head[0x18E];
            long full = U32(head, 0x104) * unit;
            if (size < full && full <= (8L << 30)) {
                for (int i = 0; i < buf.Length; i++) buf[i] = 0xFF;
                uint p = r; long left = full - size;
                while (left > 0) { int k = (int)Math.Min(left, 1 << 20); p = Update(p, buf, k); left -= k; }
                o[2] = (p ^ 0xFFFFFFFF).ToString("x8"); o[3] = full.ToString();
            }
            long p0 = U32(head, 0x120) * unit;
            if (p0 + 0x200 <= have) {
                int b = (int)p0;
                if (head[b + 0x100] == 'N' && head[b + 0x101] == 'C' && head[b + 0x102] == 'C' && head[b + 0x103] == 'H')
                    o[5] = "V:" + Text(head, b + 0x150, 0x10) + ((head[b + 0x18F] & 0x04) != 0 ? "" : " (encrypted)");
            }
        }
        return o;
    }
    // One zip entry to a file, a piece at a time
    public static void ExtractEntry(string zip, int index, string to) {
        string tmp = to + ".part";
        using (var a = ZipFile.OpenRead(zip)) using (var s = a.Entries[index].Open()) using (var f = File.Create(tmp)) s.CopyTo(f, 1 << 22);
        File.Move(tmp, to);
    }
}
// The fingerprints of earlier runs (romtools\reports\fingerprints.tsv, shared with the Python version).
// One line per file, tab-separated: path, size, modified (UTC ticks), system kind, the five values of
// Fingerprint, crc and length of joined chip files, and RomHeader. Only checksums, never matches: new databases still apply.
public class FpCache {
    const string Header = "# romtools fingerprints v2";
    readonly string path; readonly bool use;
    readonly Dictionary<string, string[]> items, fresh = new Dictionary<string, string[]>();
    public int Known, Read;
    public FpCache(string path, bool use) { this.path = path; this.use = use; try { items = Load(); } catch (IOException) { items = new Dictionary<string, string[]>(); } }
    static string Key(string p, string kind) { return p.ToLowerInvariant() + "\t" + kind; }
    Dictionary<string, string[]> Load() {
        var d = new Dictionary<string, string[]>();
        if (!File.Exists(path)) return d;
        foreach (string line in File.ReadAllLines(path, Encoding.UTF8)) {
            if (line.StartsWith("#")) continue;
            string[] p = line.Split('\t');
            if (p.Length == 12) d[Key(p[0], p[3])] = p;
        }
        return d;
    }
    public string[] Get(string p, long size, long ticks, string kind) {
        string[] r;
        if (use && items.TryGetValue(Key(p, kind), out r) && r[1] == size.ToString() && r[2] == ticks.ToString()) return (string[])r.Clone();
        return null;
    }
    public void Put(string[] r) {
        if (r[0].IndexOf('\t') >= 0 || r[0].IndexOf('\n') >= 0) return;
        string k = Key(r[0], r[3]); items[k] = r; fresh[k] = r;
    }
    // Merges into the file as it is now (another run may have saved since), dropping deleted files. Another run may be
    // reading or saving it this moment: tried for 2 seconds, then left (it only saves time, and never stops a run)
    public void Save() {
        string tmp = path + "." + System.Diagnostics.Process.GetCurrentProcess().Id + ".tmp";
        for (int n = 0; n < 20 && fresh.Count > 0; n++) {
            try { SaveOnce(tmp); return; }
            catch (IOException) { System.Threading.Thread.Sleep(100); }
            catch (UnauthorizedAccessException) { System.Threading.Thread.Sleep(100); }
        }
        try { File.Delete(tmp); } catch (Exception) { }
    }
    void SaveOnce(string tmp) {
        DateTime was = File.GetLastWriteTimeUtc(path);
        var all = Load();
        foreach (var kv in fresh) all[kv.Key] = kv.Value;
        var keep = new List<string[]>();
        foreach (string[] r in all.Values) {
            string dir = Path.GetDirectoryName(r[0]);
            if (File.Exists(r[0]) || dir == null || !Directory.Exists(dir)) keep.Add(r);
        }
        keep.Sort((x, y) => { int c = string.CompareOrdinal(x[0].ToLowerInvariant(), y[0].ToLowerInvariant()); return c != 0 ? c : string.CompareOrdinal(x[3], y[3]); });
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        using (var w = new StreamWriter(tmp, false, new UTF8Encoding(false))) {
            w.NewLine = "\n";
            w.WriteLine(Header);
            foreach (string[] r in keep) w.WriteLine(string.Join("\t", r));
        }
        if (File.GetLastWriteTimeUtc(path) != was) throw new IOException("saved by another run meanwhile");   // (merged again)
        if (File.Exists(path)) File.Replace(tmp, path, null); else File.Move(tmp, path);
        fresh.Clear();
    }
}
'@
}

# ------------------------------------------------------------------ names

# USA (with World and Canada), Japan, Europe (any PAL country), Other or None
function Get-RegionClass ([string[]]$Regions) {
    if ($Regions -match '^(USA|World|Canada)$') { return 'USA' }
    if ($Regions -contains 'Japan') { return 'Japan' }
    if ($Regions -match "^($PalCountries)$") { return 'Europe' }
    if ($Regions.Count) { return 'Other' }
    return 'None'
}

# Lower is better, following -RegionOrder; regions not in it come after
function Get-RegionRank ([string[]]$Regions) { return Get-RegionIndex $Regions }

$GoodRegions = [ordered]@{ 'Unl' = $null; 'PD' = $null; 'Sw' = 'Sweden'; 'Ch' = 'China'; 'Nl' = 'Netherlands'; 'HK' = 'Hong Kong'
    'U' = 'USA'; 'J' = 'Japan'; 'E' = 'Europe'; 'W' = 'World'; 'A' = 'Australia'; 'F' = 'France'; 'G' = 'Germany'
    'S' = 'Spain'; 'I' = 'Italy'; 'K' = 'Korea'; 'B' = 'Brazil'; 'C' = 'China'; 'R' = 'Russia'; 'Unk' = $null
    '1' = 'Japan'; '4' = 'USA'; '5' = 'USA'; '8' = 'Europe' }

# Region codes in a GoodTools group such as (JUE) or (U)
function Get-GoodRegions ([string]$Code) {
    $out = @(); $rest = $Code
    while ($rest) {
        $hit = $false
        foreach ($k in $GoodRegions.Keys) {
            if ($rest.StartsWith($k, 'Ordinal')) {
                if ($GoodRegions[$k]) { $out += $GoodRegions[$k] }
                $rest = $rest.Substring($k.Length); $hit = $true; break
            }
        }
        if (-not $hit) { return $null }
    }
    return , $out
}

function Get-Revision ([string]$Name) {
    if ($Name -match '\((?:Rev|REV|PRG|V|v)\s?0*([0-9]+(?:\.[0-9]+)?|[A-Z])\)') {
        $v = $Matches[1]
        if ($v -match '^[A-Z]$') { return [double]([int][char]$v - 64) }
        return [double]$v
    }
    return 0.0
}

function Get-SafeName ([string]$Name) {
    $n = $Name -replace ':', ' -' -replace '[?*"<>|]', '' -replace '/', '-' -replace '\\', '-' -replace '\s+', ' '
    $n = $n.Trim().TrimEnd('.')
    if ($n -match '^(CON|PRN|AUX|NUL|COM\d|LPT\d)$') { $n = "_$n" }
    return $n
}

# Reads what a GoodTools-style file name says about a ROM
function Read-GoodName ([string]$Base, [string]$Folder) {
    $i = $Base.IndexOfAny([char[]]'([')
    $title = if ($i -gt 0) { $Base.Substring(0, $i).Trim() } else { $Base.Trim() }
    # Loose files such as "GhengisKhan.nes": put the spaces back (not for Homebrew Hub
    # downloads, which are already named by their real title, e.g. "GbBBS95")
    $fromHub = $Folder -and $HomebrewRoot -and ($Folder + '\').StartsWith($HomebrewRoot + '\', [StringComparison]::OrdinalIgnoreCase)
    if (-not $fromHub -and $title -notmatch '\s' -and $title -cmatch '\p{Ll}\p{Lu}') { $title = $title -creplace '(?<=\p{Ll})(?=\p{Lu})', ' ' }
    $info = @{ Title = $title; Regions = @(); Bad = $false; Overdump = $false; Hack = $false; Translation = $null
               Proto = $false; Pirate = $false; Trained = $false; Alt = $false; Verified = $false; Unl = $false; HackName = ''; Patched = $false; PD = $false }
    foreach ($m in [regex]::Matches($Base, '\[([^\]]+)\]')) {
        $f = $m.Groups[1].Value
        switch -Regex ($f) {
            '^!'                 { $info.Verified = $true; break }
            '^b\d*'              { $info.Bad = $true; break }
            '^o\d*'              { $info.Overdump = $true; break }
            '^x$'                { $info.Bad = $true; break }
            '^T([+-])\s?([A-Za-z]{2,4})' {
                $info.Translation = @{ Lang = $Matches[2]; Complete = $Matches[1] -eq '+'; Text = $f }; break }
            '^tr\s'              { $info.Translation = @{ Lang = ($f -split '\s')[1]; Complete = $false; Text = $f }; break }
            '^h'                 { $info.Patched = $true; break }
            '^p\d*$'             { $info.Pirate = $true; break }
            '^t\d*$'             { $info.Trained = $true; break }
            '^(a|f)\d*'          { $info.Alt = $true; break }
        }
    }
    foreach ($m in [regex]::Matches($Base, '\(([^)]+)\)')) {
        $g = $m.Groups[1].Value
        if ($g -match '^(Hack|.*\bHack\b.*)$') { $info.Hack = $true; if ($g -ne 'Hack') { $info.HackName = $g }; continue }
        if ($g -eq 'Translated' -and -not $info.Translation) { $info.Translation = @{ Lang = 'Eng'; Complete = $true; Text = 'T+Eng' }; continue }   # as these tools name one
        if ($g -match '^(beta|Beta|Prototype|Proto|Sample|Demo|Unreleased|Pre-Release)') { $info.Proto = $true; continue }
        if ($g -eq 'Unl' -or $g -eq 'PD') { $info.Unl = $true; if ($g -eq 'PD') { $info.PD = $true }; continue }
        $r = Get-GoodRegions $g
        if ($null -ne $r -and -not $info.Regions.Count) { $info.Regions = $r }
    }
    switch -Regex ($Folder) {
        '\\Hacks(\\|$)'                     { $info.Hack = $true }
        '\\Translations(\\|$)'              { if (-not $info.Translation) { $info.Translation = @{ Lang = 'Eng'; Complete = $true; Text = 'T+Eng' } } }
        '\\Unreleased(\\|$)'                { $info.Proto = $true }
        '\\(Homebrew & Unlicensed|Unlicensed)(\\|$)' { $info.Unl = $true }
    }
    return $info
}

# ------------------------------------------------------------------ No-Intro data
# No-Intro first; then your extra databases (extra-dats.txt), which only add games No-Intro lacks
function Read-Dats ([string[]]$Patterns, $Extra = @()) {
    $byCrc = @{}; $byKey = @{}; $sizes = @{}; $byName = @{}
    $list = @(foreach ($pat in $Patterns) {
        $file = Get-ChildItem $DatDir -Filter "pc - *$pat*" | Select-Object -First 1
        if (-not $file) { throw "No database for $pat" }
        [pscustomobject]@{ Pat = $pat; Path = $file.FullName; Extra = $false }
    }) + @(foreach ($f in $Extra) { [pscustomobject]@{ Pat = "extra:$($f.BaseName)"; Path = $f.FullName; Extra = $true } })
    foreach ($src in $list) {
        $pat = $src.Pat
        try { [xml]$x = [IO.File]::ReadAllText($src.Path) } catch { Write-Warning "Could not read database $($src.Path): $($_.Exception.Message)"; continue }
        if (-not $x.datafile) { Write-Warning "Not a Logiqx XML database, skipped: $($src.Path)"; continue }
        if ($src.Extra) { Write-Host "  Extra database: $(Split-Path $src.Path -Leaf)" -ForegroundColor Gray }
        foreach ($g in $x.datafile.game) {
            $name = $g.name
            if ($src.Extra -and $byName.ContainsKey($name)) { continue }
            $parent = if ($g.GetAttribute('cloneof')) { $g.GetAttribute('cloneof') } else { $name }
            $regions = @()
            if ($name -match '^[^(]*\(([^)]+)\)') { $regions = @($Matches[1] -split ',\s*') }
            $entry = @{ Name = $name; Parent = "$pat|$parent"; Regions = $regions; ParentKey = (ConvertTo-Key ($parent -replace '\s*\(.*$', ''))
                        Title = ($name -replace '\s*\(.*$', '').Trim()
                        Proto = $name -match '\((Proto|Beta|Demo|Sample|Possible Proto)[^)]*\)'
                        Pirate = $name -match '\(Pirate\)'
                        Rerelease = $name -match '\((Virtual Console|Switch Online|Classic Mini|GameCube|Wii|3DS|Evercade|Retro-Bit|Collection|Genesis Mini|Mega Drive Mini|Steam|Arcade|LodgeNet|e-Reader)[^)]*\)'
                        Unl = $name -match '\((Unl|Aftermarket)\)'
                        Bad = $false; Revision = (Get-Revision $name) }
            $byName[$name] = $entry
            foreach ($rom in @($g.rom)) {
                if ($rom.GetAttribute('status') -eq 'baddump' -or -not $rom.GetAttribute('crc')) { continue }
                $ck = "$($rom.crc.ToLower()):$($rom.size)"
                if ($src.Extra -and $byCrc.ContainsKey($ck)) { continue }
                $byCrc[$ck] = $entry
                if (-not $sizes.ContainsKey($entry.Parent)) { $sizes[$entry.Parent] = New-Object System.Collections.Generic.HashSet[long] }
                [void]$sizes[$entry.Parent].Add([long]$rom.size)
            }
            $key = ConvertTo-Key $entry.Title
            if (-not $byKey.ContainsKey($key)) { $byKey[$key] = New-Object System.Collections.Generic.HashSet[string] }
            [void]$byKey[$key].Add($entry.Parent)
        }
    }
    return @{ ByCrc = $byCrc; ByKey = $byKey; Sizes = $sizes; ByName = $byName }
}

# Unzipped ROM files, which are zipped on the way into the curated folder
# Public domain (PD) files that are not games: tech demos, tests, sound rips, slideshows, tools
$PdNotAGame = '(?i)\b(demo|test|samples?|slide ?show|artshow|sound|rips?|music|mml|player|generator|adjuster|viewer|pal edit|paint|logo|intro|tutorial|plotter|print(ing)?|scroll(ing)?|collision|fade-in|fibonacci|fractal|echo|resolution|palette|pixel|speech|procedures|clear water|rotating|remix|clock|display|kernel)\b'
# One chip of a cartridge dumped in pieces ("128-in-1 Junior Console (Chip 1 of 4)"): not playable on its own
$ChipPiece = '(?i)\(Chip \d+ o[fr] \d+\)'
# "Krunch V1.0 by Frank Caputo" -> "Krunch"; versions of one PD game are one game
function Get-PdKey ([string]$Title) { return (ConvertTo-Key ($Title -replace '\s+by\s+.*$', '' -replace '\s+V(\d|\.|x).*$', '')) }
function Get-PdVersion ([string]$Title) {
    if ($Title -match '\bV\.(\d+)') { return [double]("0." + $Matches[1]) }
    if ($Title -match '\bV(\d+(?:\.\d+)?)') { return [double]$Matches[1] }
    if ($Title -match '\bV\.?x') { return -1 }
    return 0
}
$ZipExt = '\.(nes|fds|gb|gbc|gba|sfc|smc|md|smd|gen|bin|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|rom|min|chf|crt|vb|ngp|ngc|npc|3ds|cci)$'
# The ROM extension to give a game taken from a chip-named zip entry, by system kind
$DefaultExt = @{ snes = '.sfc'; nes = '.nes'; md = '.bin'; n64 = '.z64'; pce = '.pce'; lynx = ''; a7800 = ''; plain = ''; '3ds' = '.3ds' }
$TextExt = '^\.(txt|nfo|diz|sfv|png|jpg|htm|html|url|exe|dll|hlp|ini|cfg|conf|bml|ext|done)$'

function Find-Match ($Db, [string]$Crc, [long]$Size) {
    $k = "${Crc}:$Size"
    if ($Db.ByCrc.ContainsKey($k)) { return $Db.ByCrc[$k] }
    return $null
}

# Identifies one file: which No-Intro entry it is, if any
function Get-Candidate ($System, $Db, $File, [string]$Root) {
    $ext = $File.Extension.ToLower()
    if (-not $ext -or $ext -match $TextExt) { return $null }   # no extension: LICENSE, README...
    $c = @{ Source = $File.FullName; Ext = $ext; Size = $File.Length; Folder = $File.DirectoryName; Match = $null; Crc = '' }
    $rawCrc = $null; $index = -1; $entrySize = 0; $romSize = 0
    $kind = $System.Kind; $order = $null; $joined = $null; $learned = $false
    $c.Kind = $kind
    $ticks = $File.LastWriteTimeUtc.Ticks
    $rec = $Fingerprints.Get($File.FullName, $File.Length, $ticks, $kind)
    if (-not $rec) { $rec = [string[]]@($File.FullName, "$($File.Length)", "$ticks", $kind, '', '', '', '', '', '', '', '') }
    if ($ext -eq '.zip') {
        $entries = @([RomTool]::ZipEntries($File.FullName))
        $best = -1
        for ($i = 0; $i -lt $entries.Count; $i++) {
            if ([IO.Path]::GetExtension($entries[$i][0]).ToLower() -match $TextExt -or $entries[$i][0].EndsWith('/')) { continue }
            if ($best -lt 0 -or [long]$entries[$i][1] -gt [long]$entries[$best][1]) { $best = $i }
        }
        if ($best -lt 0) { return $null }
        $index = $best; $rawCrc = $entries[$best][2]; $entrySize = [long]$entries[$best][1]
        $c.Inner = $entries[$best][0]; $c.Entry = $best; $c.EntryCount = @($entries | Where-Object { [long]$_[1] -gt 0 }).Count
        # MAME-style sets keep a cartridge as separate chip files: join them
        $chips = @(for ($i = 0; $i -lt $entries.Count; $i++) {
            $en = $entries[$i][0]
            if ($en -notmatch '[\\/]' -and [long]$entries[$i][1] -ge 65536 -and $en -match '(\.u\d+|\bp\d\b)' -and
                [IO.Path]::GetExtension($en).ToLower() -notmatch '^\.(sfc|smc|fig|swc|bin|nes|gb|gbc|gba|md|smd|gen)$') { $i }
        })
        if ($chips.Count -gt 1 -and $System.Kind -eq 'snes') {
            $order = [int[]]@($chips | Sort-Object { $entries[$_][0] })
            if ($rec[9]) { $jcrc = $rec[9]; $jlen = [long]$rec[10] }
            else {
                $joined = [RomTool]::JoinEntries($File.FullName, $order)
                $jcrc = [RomTool]::Crc($joined, 0, $joined.Length).ToString('x8'); $jlen = $joined.Length
                $rec[9] = $jcrc; $rec[10] = "$jlen"; $learned = $true
            }
            $c.Join = ($order -join ' ')
            $c.Crc = $jcrc
            $c.Match = Find-Match $Db $jcrc $jlen
            $rawCrc = $jcrc; $entrySize = $jlen
            if (-not $c.Match) { $index = -1 }
        }
    } elseif ($ext -match '^\.(7z|rar)$') {
        return $null
    } else {
        $entrySize = $File.Length
    }
    if ($rawCrc -and -not $c.ContainsKey('Join')) { $c.Match = Find-Match $Db $rawCrc $entrySize; $c.Crc = $rawCrc }

    if (-not $c.Match) {
        # Headers and formats No-Intro leaves out: unpack and check without them (or use what an earlier run saw)
        if (-not $rec[4] -and $kind -eq '3ds') {
            $six = [Rom3ds]::Fingerprint($File.FullName, $index, $(if ($index -ge 0) { $entrySize } else { $File.Length }))
            for ($i = 0; $i -lt 5; $i++) { $rec[4 + $i] = $six[$i] }
            $rec[11] = $six[5]
            $learned = $true; $Fingerprints.Read++
        } elseif (-not $rec[4]) {
            # assigned in each branch: "$bytes = if ..." would unroll the array into one object per byte (very slow)
            if ($null -ne $order) { if ($null -ne $joined) { $bytes = $joined } else { $bytes = [RomTool]::JoinEntries($File.FullName, $order) } }
            elseif ($index -ge 0) { $bytes = [RomTool]::ReadEntry($File.FullName, $index) }
            else { $bytes = [IO.File]::ReadAllBytes($File.FullName) }
            $inner = if ($c.ContainsKey('Inner')) { $c.Inner } else { $File.Name }
            $five = [RomTool]::Fingerprint($kind, $bytes, $inner)
            for ($i = 0; $i -lt 5; $i++) { $rec[4 + $i] = $five[$i] }
            $rec[11] = [RomTool]::RomHeader($kind, $bytes)
            $learned = $true; $Fingerprints.Read++
        } else { $Fingerprints.Known++ }
        if (-not $rawCrc) { $c.Crc = $rec[4]; $c.Match = Find-Match $Db $rec[4] ([long]$rec[5]) }
        if (-not $c.Match) {
            if ($rec[6]) { $c.Match = Find-Match $Db $rec[6] ([long]$rec[7]) }
            $romSize = [long]$rec[8]
        }
    }
    if ($learned) { $Fingerprints.Put($rec) }
    $c.RawSize = $(if ($rawCrc) { $entrySize } elseif ($rec[5]) { [long]$rec[5] } else { $File.Length })
    $c.Probe = $(if ($rec[6]) { @($rec[6], [long]$rec[7]) } else { $null })
    $c.Encrypted = ($kind -eq '3ds' -and $rec[11].EndsWith('(encrypted)'))

    # A dump under a chip name (.u1, 'binary') that has a real ROM header: named from another version in the
    # same zip that No-Intro knows, else from its header title (the No-Intro spelling when there is one)
    # (files named in your exceptions list keep their names and place as they are; joined chip sets are
    # left out: their extra chips can be a co-processor's program, which no emulator reads appended)
    $innerName = if ($c.ContainsKey('Inner')) { $c.Inner } else { $File.Name }
    $c.RomHeader = ($kind -ne '3ds' -and -not $c.Match -and -not $c.ContainsKey('Join') -and $innerName -notmatch $ZipExt -and $rec[11].StartsWith('V:'))
    $chip = $c.RomHeader -and -not (Test-KeepTitle ([IO.Path]::GetFileNameWithoutExtension($File.Name)))
    $sibling = $null
    if ($chip -and $ext -eq '.zip') {
        for ($i = 0; $i -lt $entries.Count; $i++) {
            $en = $entries[$i][0]
            if ($i -ne $c.Entry -and [long]$entries[$i][1] -gt 0 -and -not $en.EndsWith('/') -and [IO.Path]::GetExtension($en).ToLower() -notmatch $TextExt) {
                $sibling = Find-Match $Db $entries[$i][2] ([long]$entries[$i][1])
                if ($sibling) { break }
            }
        }
    }
    $htitle = if ($chip) { $rec[11].Substring(2) } else { '' }
    $label = [IO.Path]::GetFileNameWithoutExtension($File.Name)
    if ($sibling) {
        $label = $sibling.Title
    } elseif ($chip -and ([regex]::Matches($htitle, '[A-Za-z]')).Count -ge 3 -and $label -notmatch '\s') {
        $hk = ConvertTo-Key $htitle
        $ps = @(if ($Db.ByKey.ContainsKey($hk)) { $Db.ByKey[$hk] })
        $label = if ($ps.Count -eq 1) { ($ps[0] -split '\|', 2)[1] -replace '\s*\(.*$', '' } else { (Get-Culture).TextInfo.ToTitleCase($htitle.ToLower()) }
    } elseif ($label -notmatch '\s' -and $c.ContainsKey('Inner') -and [IO.Path]::GetFileNameWithoutExtension($c.Inner) -match '\s') {
        $label = [IO.Path]::GetFileNameWithoutExtension(($c.Inner -split '[\\/]')[-1])
        # "(usa)" in these lower-case names is the GoodTools (U); (no script-block -replace: Windows PowerShell 5.1 has none)
        $label = (Get-Culture).TextInfo.ToTitleCase($label) -replace '\(Usa\)', '(U)' -replace '\(Jpn\)', '(J)' -replace '\(Eur\)', '(E)'
    }
    $good = Read-GoodName $label $File.DirectoryName
    $c.Good = $good
    $m = $c.Match
    if ($m) {
        $c.Title = $m.Title; $c.Regions = $m.Regions; $c.Proto = $m.Proto
        $c.Pirate = $m.Pirate; $c.Unl = $m.Unl -or $good.Unl; $c.Revision = $m.Revision
        $c.Group = $m.Parent; $c.Rerelease = $m.Rerelease
        # No-Intro files unlicensed knock-offs under the game they copy. Under
        # their own title they are games of their own.
        if (($m.Unl -or $m.Pirate) -and (ConvertTo-Key $m.Title) -ne $m.ParentKey) { $c.Group = "own|$($m.Name)" }
    } else {
        $c.Title = $good.Title; $c.Regions = $good.Regions; $c.Proto = $good.Proto
        $c.Pirate = $good.Pirate; $c.Unl = $good.Unl; $c.Revision = Get-Revision $File.Name; $c.Rerelease = $false
        $key = ConvertTo-Key $good.Title
        $parents = @(if ($Db.ByKey.ContainsKey($key)) { $Db.ByKey[$key] })
        if ($parents.Count -gt 1) {
            # Several games share this title: prefer licensed (or unlicensed, to
            # match the file), then USA/World
            $narrow = @($parents | Where-Object { $Db.Sizes.ContainsKey($_) -and $Db.Sizes[$_].Contains([long]$romSize) })
            if ($narrow.Count) { $parents = $narrow }
            $narrow = @($parents | Where-Object { ($_ -match '\((Unl|Aftermarket)\)') -eq [bool]$good.Unl })
            if ($narrow.Count) { $parents = $narrow }
            $usa = @($parents | Where-Object { $_ -match '\((USA|World)[,)]' })
            if ($usa.Count) { $parents = @($usa[0]) }
        }
        $c.Group = if ($parents.Count -eq 1) { $parents[0] } else { "title|$key" }
    }
    if ($sibling) { $c.Group = $sibling.Parent }   # another version of the game the zip's other file is
    $c.Rank = Get-RegionRank @($c.Regions); $c.Class = Get-RegionClass @($c.Regions)
    return $c
}

# ------------------------------------------------------------------ choosing
# Homebrew: an (Aftermarket) or WonderWitch No-Intro entry, or a file from Get-FreeHomebrew.ps1
function Test-Homebrew ($c) {
    return (($c.Match -and $c.Match.Name -match '\((Aftermarket|WonderWitch)\)') -or ($HomebrewRoot -and $c.Source.StartsWith($HomebrewRoot + '\', [StringComparison]::OrdinalIgnoreCase)))
}

# Whether a game is in English, by its No-Intro name ($true when that doesn't tell)
function Test-InEnglish ($c) {
    if (-not $c.Match) { return $true }
    if ($c.Match.Name -cmatch '\(((?:[A-Z][a-z](?:-[A-Z][a-z]+)?[,+])*[A-Z][a-z](?:-[A-Z][a-z]+)?)\)') { return (@($Matches[1] -split '[,+-]') -ccontains 'En') }
    return (-not @($c.Regions).Count -or @($c.Regions | Where-Object { $_ -match '^(USA|World|Canada|Europe|United Kingdom|Australia|New Zealand|Ireland|Asia|Unknown)$' }).Count -gt 0)
}
function Get-Score ($c) {
    # Lower is better. Region first, as asked; then quality.
    $s = $c.Rank * 1000
    # a file No-Intro doesn't know that GoodTools marks as hacked, pirated, trained or bad ("(JUE) [h1]") loses to
    # any clean version, whatever its region: the region in its name is often the hack's own claim
    if (-not $c.Match -and ($c.Good.Patched -or $c.Good.Pirate -or $c.Good.Trained -or $c.Good.Bad -or $c.Good.Overdump)) { $s += 100000 }
    if ($c.Pirate) { $s += 100000 }   # and a bootleg No-Intro lists as "(Pirate)"
    if ($c.Pirate -or $c.Good.Pirate) { $s += 300 }
    if ($c.Good.Trained) { $s += 300 }
    if ($c.Good.Patched) { $s += 500 }
    if ($c.Rerelease) { $s += 100 }
    # none of your regions, or somewhere in Europe: the one in English, when there is one
    if (($c.Rank -ge @($RegionOrder).Count -or @($RegionOrder)[[int][math]::Floor($c.Rank)] -eq 'Europe') -and -not (Test-InEnglish $c)) { $s += 200 }
    if (-not $c.Match) { $s += 50 }
    if ($c.Good.Alt) { $s += 20 }
    if (-not $c.Good.Verified -and -not $c.Match) { $s += 10 }
    $s -= [math]::Min($c.Revision, 9)
    if ($c.Ext -ne '.zip') { $s += 1 }                                 # same ROM in both NES folders
    # Atari 7800: a headered .a78 beats a headerless copy of the same game; every 7800 emulator reads .a78, while
    # some (Onion's, an older Pocket core) list nothing else. It outweighs a revision, not an (Alt) or unknown dump.
    if ($c.Kind -eq 'a7800' -and [IO.Path]::GetExtension($(if ($c.Inner) { $c.Inner } else { $c.Source })).ToLower() -ne '.a78') { $s += 10 }
    return $s
}

# The region shown in a game's name: none for your first -Region / -RegionOrder choice
function Get-RegionTag ($c) {
    if (@($c.Regions).Count -and (Test-RegionToken @($c.Regions) $RegionOrder[0])) { return '' }
    switch ($c.Class) {
        'USA'    { return $(if (@($c.Regions).Count) { 'USA' } else { '' }) }
        'Japan'  { return 'Japan' }
        'Europe' { $r = @($c.Regions | Where-Object { $_ -match "^($PalCountries)$" }); return $(if ($r -contains 'Europe') { 'Europe' } else { $r[0] }) }
        default { return ($(if (@($c.Regions).Count) { @($c.Regions) -join ', ' } else { '' })) }
    }
}

function Invoke-System ($System) {
    Write-Host "`n=== $($System.Name)" -ForegroundColor Cyan
    $wanted = @()
    if ($Mode -eq 'Add') {
        $wanted = @(Get-AcquiredNames (Join-Path $System.Out '_missing games.csv'))
        $acqFolder = @(Get-AcquiredFolder (Split-Path $System.Out -Leaf)) -join ', '
        $hasAcquired = Test-AcquiredFiles (Split-Path $System.Out -Leaf) -OwnOnly:(-not $QuickAdd -and -not (Test-AddingAcquired))   # (a build never reads loose files)
        if (-not $wanted.Count -and -not $AddRoots.Count -and -not $hasAcquired -and -not $DeleteLeftOut -and -not ($ListFound -and -not $QuickAdd)) { Write-Host "  Nothing marked as acquired, nothing in $acqFolder"; return }
        if ($QuickAdd) { Write-Host "  Looking only in $(Get-AcquiredWhere) (not the full sets)" }
        if ($wanted.Count) { Write-Host "  $($wanted.Count) marked as acquired; searching the sources" }
        if ($AddRoots.Count) { Write-Host "  Adding what is in: $($AddSource -join ', ')" }
    }
    $db = Read-Dats $System.Dats @(Get-ExtraDatFiles $System.Name)
    # files from the acquired folder: its games are added without an X (loose ones only when identified)
    $fromAcquired = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
    $fromLoose = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
    $ownAcquired = @(Get-AcquiredFolder (Split-Path $System.Out -Leaf) | ForEach-Object { $_.TrimEnd('\') })
    $files = @(foreach ($src in $System.Sources) {
        $loose = $src.EndsWith('\*')
        if ($loose) { $list = @(Get-LooseAcquired (Split-Path $System.Out -Leaf) | ForEach-Object { Get-Item -LiteralPath $_ }) }
        elseif (Test-Path -LiteralPath $src) { $list = @(Get-ChildItem -LiteralPath (Get-SourceFolder $src) -Recurse -File) }
        else { continue }
        $isAcq = -not $loose -and $Mode -eq 'Add' -and ($ownAcquired -contains $src.TrimEnd('\'))
        foreach ($f in $list) {
            # one archive per game (common for N64 sets): unpack each once; skip later parts of split RARs
            $got = if ($f.Extension -match '^\.(7z|rar)$') {
                if ($f.Name -match '\.part0*(\d+)\.rar$' -and [int]$Matches[1] -ne 1) { continue }
                @(Get-ChildItem -LiteralPath (Get-SourceFolder $f.FullName -PerGame) -Recurse -File)
            } else { @($f) }
            foreach ($g in $got) { if ($isAcq) { [void]$fromAcquired.Add($g.FullName) } elseif ($loose) { [void]$fromLoose.Add($g.FullName) } }
            $got
        }
    })
    Write-Host "  $($files.Count) files"
    $report = New-Object System.Collections.Generic.List[object]
    $cands = New-Object System.Collections.Generic.List[object]
    $n = 0; $tick = [Diagnostics.Stopwatch]::StartNew()
    foreach ($f in $files) {
        $n++
        # a count every 100 files or 3 seconds, so a window showing progress never looks stuck
        if ($n % 100 -eq 0 -or $tick.ElapsedMilliseconds -ge 3000) { Write-Host "  Identified $n of $($files.Count)"; $tick.Restart() }
        try { $c = Get-Candidate $System $db $f } catch {
            $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = "unreadable: $($_.Exception.Message)"; Source = $f.FullName; Output = ''; NoIntro = ''; Region = ''; Entry = '' })
            continue
        }
        if (-not $c) { continue }
        $cands.Add($c)
    }
    if ($Fingerprints.Known -or $Fingerprints.Read) { Write-Host "  $($Fingerprints.Known) files known from earlier runs, $($Fingerprints.Read) read" }
    $Fingerprints.Known = 0; $Fingerprints.Read = 0
    $Fingerprints.Save()

    $plan = New-Object System.Collections.Generic.List[object]          # output name, candidate, why
    $dropped = New-Object System.Collections.Generic.HashSet[string]
    $drop = { param($c, $why) [void]$dropped.Add($c.Source); $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = $why; Source = $c.Source; Output = ''
        NoIntro = $(if ($c.Match) { $c.Match.Name } else { '' }); Region = (@($c.Regions) -join ', '); Entry = '' }) }

    # Files that are not ROMs; alternates and pirate copies whose GoodTools title is
    # spelled differently from No-Intro's (they join the game a matched copy of the same
    # title belongs to); public domain demos and tools, and versions of one PD game
    $alias = @{}; $programs = @{}
    # (32X games, .32x, never join a Mega Drive game of the same name, and the other way round)
    $aliasKey = { param($c) $in = if ($c.ContainsKey('Inner')) { $c.Inner } else { $c.Source }; $(if ($in -match '\.32x$') { '32x|' } else { '' }) + (ConvertTo-Key (Format-Title $c.Good.Title)) }   # with the spelling fixes, e.g. 007 - GoldenEye
    foreach ($c in $cands) {
        if ($c.Match -and $c.Good) {
            $k = & $aliasKey $c; if (-not $alias.ContainsKey($k)) { $alias[$k] = $c.Group }
            if ($c.Match.Name -match '\(Program\)') { $programs[$k] = $true }
        }
    }
    $encDb = if ($System.Encrypted) { Read-Dats $System.Encrypted } else { $null }
    $cands = @(foreach ($c in $cands) {
        $inner = if ($c.ContainsKey('Inner')) { $c.Inner } else { $c.Source }
        if ($System.Kind -eq '3ds' -and -not $c.Match) {
            $enc = if ($encDb -and $c.Crc) { Find-Match $encDb $c.Crc $c.RawSize } else { $null }
            if (-not $enc -and $encDb -and $c.Probe) { $enc = Find-Match $encDb $c.Probe[0] $c.Probe[1] }
            if ($enc -or $c.Encrypted) {
                & $drop $c "encrypted$(if ($enc) { ' dump of ' + $enc.Name } else { ' 3DS game' }): decrypt it first (no emulator plays encrypted 3DS games; GodMode9 on a 3DS can decrypt it)"
                continue
            }
            if ($inner -match '(?i)\.(cia|cxi|cfa|3dsx)$') { & $drop $c 'a .cia / .cxi file (an installable 3DS title): not handled yet, only cartridge dumps (.3ds, .cci)'; continue }
        }
        # (kept anyway: a chip dump with a real ROM header, and a file named in your exceptions list)
        if (-not $c.Match -and $inner -notmatch $ZipExt -and -not $c.RomHeader -and -not (Test-KeepTitle ([IO.Path]::GetFileNameWithoutExtension($c.Source)))) { & $drop $c 'not a ROM file'; continue }
        if (($c.Match -and $c.Match.Name -match '^\[BIOS\]') -or (-not $c.Match -and $c.Good.Title -match '(?i)^(\[BIOS\]|(Super )?CD-ROM2? System|Games Express CD Card|Arcade Card)')) { & $drop $c 'BIOS, not a game'; continue }
        # (an unmatched dump with the title of a matched program, e.g. an older Game Genie, is one too)
        $isProgram = if ($c.Match) { $c.Match.Name -match '\(Program\)' } else { $c.Good -and $programs.ContainsKey((& $aliasKey $c)) }
        if ($isProgram -and -not (Test-KeepTitle ([IO.Path]::GetFileNameWithoutExtension($c.Source)))) { & $drop $c 'not a game (a program: cheat cartridge, utility or test)'; continue }
        $bare = [IO.Path]::GetFileNameWithoutExtension($inner)
        if (-not $c.Match -and $bare -match $ChipPiece) { & $drop $c 'one chip of a cartridge dumped in pieces, not playable on its own'; continue }
        if (-not $c.Match -and $System.DropDemos -and ($bare -replace '\([^)]*\)|\[[^\]]*\]', ' ') -match '(?i)\bdemo\b') { & $drop $c 'not a game (a demo)'; continue }
        if (-not $c.Match -and $c.Good.PD) {
            # the title, and the whole name without its (tags) and [flags]: "Airman (Megaman2) Sound Demo" is a demo, "Pong (MML Hack)" a game
            if ($c.Good.Title -match $PdNotAGame -or ([IO.Path]::GetFileNameWithoutExtension($inner) -replace '\([^)]*\)|\[[^\]]*\]', ' ') -match $PdNotAGame) { & $drop $c 'not a game (public domain demo, test or tool)'; continue }
            $c.Group = 'pd|' + (Get-PdKey $c.Good.Title); $c.PdVersion = Get-PdVersion $c.Good.Title
        } elseif (-not $c.Match -and "$($c.Group)" -like 'title|*') {
            $k = & $aliasKey $c
            if ($alias.ContainsKey($k)) { $c.Group = $alias[$k] }
        }
        $c
    })

    # Same ROM data twice (e.g. in both NES folders): keep one
    $seen = @{}
    # (a copy outside a NonGood set first: the NonGood one may be left out as unverified)
    $unique = foreach ($c in @($cands | Sort-Object { $_.Source -match '[\\/]NonGood[^\\/]*[\\/]' }, { Get-Score $_ }, { Get-OrdinalKey $_.Source })) {
        $id = if ($c.Match) { "m:$($c.Match.Name)" } else { "c:$($c.Crc)" }
        if ($seen.ContainsKey($id)) { & $drop $c "identical copy of $([IO.Path]::GetFileName($seen[$id]))"; continue }
        $seen[$id] = $c.Source; $c
    }

    foreach ($group in @($unique | Group-Object { $_.Group })) {
        $all = @($group.Group)
        $hacks = @(); $trans = @(); $retail = @(); $protos = @()
        foreach ($c in $all) {
            $g = $c.Good
            if (-not $c.Match -and ($g.Bad -or $g.Overdump)) { & $drop $c $(if ($g.Bad) { 'bad dump' } else { 'overdump' }); continue }
            # GoodTools' NonGood sets are the files it could not identify: unlabelled hacks, translations, pirate carts
            # and bad dumps. Only those No-Intro knows by checksum are kept.
            if (-not $c.Match -and $c.Source -match '[\\/]NonGood[^\\/]*[\\/]') { & $drop $c 'unverified: in a NonGood set, and not in No-Intro'; continue }
            $spare = Test-KeepTitle $c.Title
            if ($OnlyRegions -and -not $spare -and -not $g.Translation -and -not ($g.Hack -and -not $c.Match)) { $why = Get-RegionLeftOut @($c.Regions); if ($why) { & $drop $c $why; continue } }
            if ($DropUnlicensed -and $c.Unl -and -not (Test-Homebrew $c) -and -not $spare) { & $drop $c 'unlicensed (-DropUnlicensed)'; continue }
            if ($DropHomebrew -and (Test-Homebrew $c) -and -not $spare) { & $drop $c 'homebrew (-DropHomebrew)'; continue }
            if (-not $c.Match -and $g.Hack -and -not $g.Translation) {
                if ($DropHacks) { & $drop $c 'hack (-DropHacks)' } else { $hacks += $c }
                continue
            }
            if (-not $c.Match -and $g.Translation) {
                if ($DropTranslations) { & $drop $c 'translation (-DropTranslations)' }
                elseif ($g.Translation.Lang -match '^(Eng|En)$') { $trans += $c } else { & $drop $c "translation to $($g.Translation.Lang), not English" }
                continue
            }
            if ($c.Proto) { if ($DropPrototypes -and -not $spare) { & $drop $c 'prototype (-DropPrototypes)' } else { $protos += $c } } else { $retail += $c }
        }
        $pick = $null; $why = ''
        $sorted = @($retail | Sort-Object { Get-Score $_ }, { - [double]$_.PdVersion }, { Get-OrdinalKey $_.Source })
        if ($sorted.Count) { $pick = $sorted[0] }
        $bestTrans = @($trans | Sort-Object { if ($_.Good.Translation.Complete) { 0 } else { 1 } },
            { - [double]("0" + ($_.Good.Translation.Text -replace '^[^\d]*([\d.]+).*$', '$1' -replace '[^\d.]', '' -replace '^(\d+\.\d+).*$', '$1')) },
            { Get-OrdinalKey $_.Source })
        $useTrans = $bestTrans.Count -and (-not $pick -or $pick.Class -notin 'USA', 'Europe')
        if ($useTrans) {
            if ($pick) { & $drop $pick "replaced by an English translation" }
            $pick = $bestTrans[0]; $pick.Translated = $true
            $sorted = @()
        } elseif (-not $pick -and $protos.Count) {
            $pick = @($protos | Sort-Object { Get-Score $_ }, { Get-OrdinalKey $_.Source })[0]
        }
        foreach ($c in $all) {
            if ($c -eq $pick -or $hacks -contains $c) { continue }
            if ($dropped.Contains($c.Source)) { continue }
            if ($pick) { & $drop $c "other version of $([IO.Path]::GetFileName($pick.Source))" }
        }
        if ($pick) { $plan.Add(@{ C = $pick; Hack = $false }) }
        foreach ($h in $hacks) { $plan.Add(@{ C = $h; Hack = $true }) }
    }

    # Games left out by genre (see the -Keep switches), then multi-packs whose games are all kept on their own or left out
    $genres = Read-Genres $System.Genres
    if ($DropCategories.Count) {
        $plan = @($plan | Where-Object {
            $c = $_.C
            $why = Get-BoardReason $genres @($(if ($c.Match) { $c.Match.Name })) $c.Title
            if ($why) { & $drop $c "left out ($why)" } else { $true }
        })
    }
    if ($DropMultiPacks) {
        $keptTitles = New-Object System.Collections.Generic.HashSet[string]
        foreach ($item in $plan) { if (-not $item.Hack) { [void]$keptTitles.Add((ConvertTo-Key $item.C.Title)) } }
        $plan = @($plan | Where-Object {
            $parts = Get-PackContents $_.C.Title
            if (Test-Multicart $_.C.Title $(if ($_.C.Match) { $_.C.Match.Name } else { '' }) $_.C.Good) { & $drop $_.C 'left out (unlicensed multicart (N-in-1), or a game split out of one)' }
            elseif ($parts.Count -ge 2 -and @($parts | Where-Object { -not $keptTitles.Contains((ConvertTo-Key $_)) -and -not (Get-BoardReason $genres @() $_) }).Count -eq 0) {
                & $drop $_.C "multi-pack of games kept on their own or left out ($($parts -join ', '))"
            } else { $true }
        })
    }

    # A top-games run (experimental): only the best-rated games are kept. A hack is known only by its own name.
    if ($null -ne (Get-TopRanks $System.Name)) {
        $topNames = {
            param($item)
            $c = $item.C
            if ($item.Hack) { $h = $c.Good.HackName; if ($h) { "$($c.Title): $h"; "$($c.Title) $h" } }
            elseif (Test-Compilation $c.Title) { }   # a pack of games is not ranked: its games are, on their own
            else { $c.Title; $(if ($c.Good) { $c.Good.Title } else { '' }); $(if ($c.Match) { $c.Match.Name -replace '\s*\(.*$', '' } else { '' }) }
        }
        $plan = Select-TopGames $System.Name $plan $topNames { param($item, $why) & $drop $item.C $why }   # an array, as one object
    }

    # Names
    $taken = @{}; $script:Picks = @{}   # (Picks: a kept row -> what it was made from, for -SwapBetter)
    foreach ($item in @($plan | Sort-Object { $_.C.Rank }, { $_.C.Source })) {
        $c = $item.C
        $title = Format-Title $c.Title
        $tags = @()
        if ($item.Hack) { if ($c.Good.HackName) { $tags += $c.Good.HackName } elseif ($title -notmatch 'hack') { $tags += 'Hack' } }
        elseif ($c.ContainsKey('Translated')) { $tags += 'Translated' }
        else {
            if ($c.Group -like '32X (Parent|*' -or ($c.Match -and $c.Match.Parent -like '32X*')) { $tags += '32X' }
            if ($c.Group -like 'PC Engine SuperGrafx (Parent|*' -or ($c.Match -and $c.Match.Parent -like 'PC Engine SuperGrafx*')) { $tags += 'SuperGrafx' }
            $r = Get-RegionTag $c; if ($r) { $tags += $r }
            if ($c.Proto) { $tags += $(if ($c.Match -and $c.Match.Name -match '\((Beta|Demo|Sample)') { $Matches[1] } else { 'Prototype' }) }
        }
        $dir = if ($item.Hack) { Join-Path $System.Out 'Hacks' } else { $System.Out }
        $base = Get-SafeName ($title + $(if ($tags) { ' (' + ($tags -join ') (') + ')' } else { '' }))
        $name = $base
        if ($taken.ContainsKey("$dir|$name".ToLower())) {
            # Tell them apart with something from the original names, such as (VS) or (Tengen)
            $names = @([IO.Path]::GetFileNameWithoutExtension($c.Source)); if ($c.Match) { $names += $c.Match.Name }
            $extra = foreach ($nm in $names) {
                foreach ($m in [regex]::Matches($nm, '\(([^)]+)\)')) {
                    $v = $m.Groups[1].Value
                    if ($null -ne (Get-GoodRegions $v) -or $v -match '^(USA|Japan|Europe|World|En|!|Rev |PRG|V\d)|,' -or $base.Contains("($v)")) { continue }
                    $v
                }
            }
            $extra = @($extra | Select-Object -First 1)
            if ($extra.Count) { $name = Get-SafeName "$base ($($extra[0]))" }
            elseif ($c.Unl) { $name = "$base (Unl)" }
            elseif (-not $c.Match) { $name = "$base (Alternate)" }
        }
        $k = 2
        while ($taken.ContainsKey("$dir|$name".ToLower())) { $name = "$base ($k)"; $k++ }
        $taken["$dir|$name".ToLower()] = $true
        # Plain ROM files are stored zipped (every emulator these sets are for reads .zip)
        $outExt = if (-not $NoZip -and $c.Ext -match $ZipExt) { '.zip' } else { $c.Ext }
        # a whole game in a loose file under a chip name (shvc-pt-0.u1): stored as <name>.sfc etc., zipped like the rest
        $romExt = if ($System.Ext) { $System.Ext } else { $DefaultExt[$System.Kind] }
        if ($romExt -and -not $c.ContainsKey('Entry') -and -not $c.ContainsKey('Join') -and $c.Ext -notmatch $ZipExt -and $c.Ext -notmatch '^\.(zip|7z|rar)$' -and ($c.Match -or $c.RomHeader)) {
            $outExt = if ($NoZip) { $romExt } else { '.zip' }
        }
        $entry = $(if ($c.ContainsKey('Entry') -and -not $c.ContainsKey('Join') -and ($c.EntryCount -gt 1 -or [IO.Path]::GetExtension($c.Inner).ToLower() -notmatch $ZipExt)) { "$($c.Entry)" } else { '' })
        if ($System.NoZip) {
            # kept unzipped (out of its zip when it came in one), always as .3ds (a .cci is the same thing)
            $outExt = $romExt
            $entry = $(if ($c.ContainsKey('Entry')) { "$($c.Entry)" } else { '' })
        }
        $out = Join-Path $dir ($name + $outExt)
        $report.Add([pscustomobject]@{ Join = $(if ($c.ContainsKey('Join')) { $c.Join } else { '' }); Action = $(if ($item.Hack) { 'kept (hack)' } elseif ($c.ContainsKey('Translated')) { 'kept (translation)' } else { 'kept' })
            Reason = ''; Source = $c.Source; Output = $out; NoIntro = $(if ($c.Match) { $c.Match.Name } else { '' }); Region = (@($c.Regions) -join ', ')
            Entry = $entry })
        $script:Picks[$report[$report.Count - 1]] = $c
    }

    New-Dir $ReportDir
    $csv = Join-Path $ReportDir "$($System.Name).csv"
    $report | Sort-Object Action, Output, Source | Export-Csv -LiteralPath $csv -NoTypeInformation -Encoding UTF8
    $kept = @($report | Where-Object { $_.Action -like 'kept*' })
    Write-Host ("  Kept {0} ({1} hacks, {2} translations), dropped {3}, matched to No-Intro {4} of {5}" -f $kept.Count,
        @($kept | Where-Object { $_.Action -eq 'kept (hack)' }).Count, @($kept | Where-Object { $_.Action -eq 'kept (translation)' }).Count,
        @($report | Where-Object { $_.Action -eq 'dropped' }).Count, @($cands | Where-Object { $_.Match }).Count, $cands.Count)

    if ($Mode -eq 'Copy' -and -not $kept.Count) { Write-Host "  Nothing to copy: no games found in its sources, so $($System.Out) was not created" -ForegroundColor Yellow; return }
    if ($Mode -eq 'Copy') {
        foreach ($r in $kept) { Copy-Kept $r }
        Copy-Item -LiteralPath $csv -Destination (Join-Path $System.Out '_cleanup report.csv')
        Write-Host "  Copied to $($System.Out)" -ForegroundColor Green
    }
    if ($Mode -eq 'Plan' -and $DeleteLeftOut -and (Test-Path -LiteralPath (Join-Path $System.Out '_cleanup report.csv'))) {
        $lo = Get-LeftOutNow $System.Out $report; $lo.Gone = @($lo.Gone) + @(Get-SameTwice $System.Out $lo.Gone)
        foreach ($g in $lo.Gone) {
            $also = if ($lo.Swaps.ContainsKey($g.Old)) { "; and add $(Split-Path $lo.Swaps[$g.Old].Output -Leaf) in its place" } else { '' }
            Write-Host "  Would delete $(Get-RelOut $g.Old.Output $System.Out) ($($g.Now.Reason))$also"
        }
        Write-Host "  -DeleteLeftOut: $($lo.Gone.Count) game(s) in $($System.Out) would be deleted$(Get-RewindNote @($lo.Gone | ForEach-Object { Join-Path $System.Out (Get-RelOut $_.Old.Output $System.Out) }))"
    }

    if ($Mode -eq 'Add') {
        # The kept games that belong to a marked game (any version of it) and are not in the folder yet
        $parents = New-Object System.Collections.Generic.HashSet[string]
        $keys = New-Object System.Collections.Generic.HashSet[string]
        foreach ($n in $wanted) {
            if ($db.ByName.ContainsKey($n)) { [void]$parents.Add($db.ByName[$n].Parent) }
            [void]$keys.Add((ConvertTo-Key ($n -replace '\s*\(.*$', '')))
        }
        $isWanted = {
            param($r)
            if ($r.NoIntro -and $db.ByName.ContainsKey($r.NoIntro)) { return $parents.Contains($db.ByName[$r.NoIntro].Parent) }
            return $keys.Contains((ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($r.Output) -replace '\s*\(.*$', '')))
        }
        # -AddSource: everything kept from those files or folders, hacks included (an archive's files are read
        # from the folder it was unpacked to)
        $addDirs = @($AddRoots) + @($AddRoots | Where-Object { $_ -match '(?i)\.(7z|rar|zip)$' -and (Test-Path -LiteralPath $_ -PathType Leaf) } | ForEach-Object { Get-SourceFolder $_ })
        $perGameRoot = Join-Path $Staging 'per-game'
        $isAdded = {
            param($r)
            $src = $r.Source
            # a game unpacked from one .7z of a source folder (GoodNES's NESMerge): judged by that archive
            if ($src.StartsWith($perGameRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
                $pg = Join-Path $perGameRoot ($src.Substring($perGameRoot.Length + 1) -split '\\')[0]
                if ($PerGameOf.ContainsKey($pg)) { $src = $PerGameOf[$pg] }
            }
            foreach ($a in $addDirs) { if ($src -eq $a -or $src.StartsWith($a + '\', [StringComparison]::OrdinalIgnoreCase)) { return $true } }
            return $false
        }
        # the acquired folder: games the collection has no version of (any region) yet
        $haveParents = New-Object System.Collections.Generic.HashSet[string]; $haveKeys = New-Object System.Collections.Generic.HashSet[string]
        $folderRows = Join-Path $System.Out '_cleanup report.csv'
        if (Test-Path -LiteralPath $folderRows) {
            foreach ($r in (Import-Csv -LiteralPath $folderRows | Where-Object { $_.Action -like 'kept*' })) {
                if ($OnlyMissing -and $r.Output -and -not (Test-Path -LiteralPath (Join-Path $System.Out (Get-RelOut $r.Output $System.Out)))) { continue }   # (deleted by hand since: missing)
                if ($r.NoIntro -and $db.ByName.ContainsKey($r.NoIntro)) { [void]$haveParents.Add($db.ByName[$r.NoIntro].Parent) }
                if ($OnlyMissing -and $r.Action -in 'kept', 'kept (translation)' -and $r.Output) { [void]$haveKeys.Add((ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($r.Output) -replace '\s*\(.*$', ''))) }
            }
        }
        $mine = { param($r) $fromAcquired.Contains($r.Source) -or ($fromLoose.Contains($r.Source) -and [bool]$r.NoIntro) }
        $better = if ($OnlyMissing -or -not (Test-Path -LiteralPath $folderRows)) { @{} } else { Get-BetterOnes $System.Out $kept $mine $db.ByName }
        $toSwap = @{}; if ($SwapBetter) { foreach ($r in $better.Keys) { if ($better[$r].Why) { $toSwap[$r] = $better[$r] } } }
        $isAcquired = {
            param($r)
            if (-not (& $mine $r) -or $better.ContainsKey($r)) { return $false }
            # (not in No-Intro: told by its title)
            if ($OnlyMissing -and -not ($r.NoIntro -and $db.ByName.ContainsKey($r.NoIntro)) -and $r.Action -ne 'kept (hack)' -and
                $haveKeys.Contains((ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($r.Output) -replace '\s*\(.*$', '')))) { return $false }
            return -not ($r.NoIntro -and $db.ByName.ContainsKey($r.NoIntro) -and $haveParents.Contains($db.ByName[$r.NoIntro].Parent))
        }
        # -DeleteLeftOut: games in the folder that the rules now leave out are deleted; a game replaced by a
        # better version of it gets that version
        $lo = if ($DeleteLeftOut) { Get-LeftOutNow $System.Out $report } else { @{ Gone = @(); Swaps = @{} } }
        if ($DeleteLeftOut) { $lo.Gone = @($lo.Gone) + @(Get-SameTwice $System.Out $lo.Gone) }
        foreach ($g in $lo.Gone) {
            $rel = Get-RelOut $g.Old.Output $System.Out
            foreach ($f in @((Join-Path $System.Out $rel), (Join-Path $System.Out ('Cover Art\' + [IO.Path]::ChangeExtension($rel, '.png'))))) {
                if ([IO.File]::Exists($f)) { Remove-CollectionFile $f }
            }
            Write-Host "  Deleted $rel ($($g.Now.Reason))" -ForegroundColor Yellow
        }
        # (the same game may be in the folder under another name, and another game under this one: this run saw other files, so
        # it told the names apart differently)
        $haveNames = @{}; $fileGame = @{}
        if (Test-Path -LiteralPath $folderRows) {
            foreach ($r in (Import-Csv -LiteralPath $folderRows)) {
                if ($r.NoIntro -and $r.Output -and $r.Action -in 'kept', 'kept (version)' -and [IO.File]::Exists((Join-Path $System.Out (Get-RelOut $r.Output $System.Out)))) {
                    $haveNames[$r.NoIntro] = $true
                    if ($db.ByName.ContainsKey($r.NoIntro)) { $fileGame[(Get-RelOut $r.Output $System.Out)] = $db.ByName[$r.NoIntro].Parent }
                }
            }
        }
        $usedNames = @{}; foreach ($r in $kept) { $usedNames[$r.Output] = $true }
        foreach ($r in $kept) {
            if ($r.Action -ne 'kept' -or -not $r.NoIntro -or $haveNames.ContainsKey($r.NoIntro) -or -not $db.ByName.ContainsKey($r.NoIntro)) { continue }
            $theirs = $fileGame[(Get-RelOut $r.Output $System.Out)]
            if (-not $theirs -or $theirs -eq $db.ByName[$r.NoIntro].Parent -or -not ((& $isWanted $r) -or (& $isAdded $r) -or (& $isAcquired $r) -or $toSwap.ContainsKey($r))) { continue }
            $ext = [IO.Path]::GetExtension($r.Output); $base = $r.Output.Substring(0, $r.Output.Length - $ext.Length)
            $tags = @([regex]::Matches($r.NoIntro, '\(([^)]+)\)') | Select-Object -Skip 1 | ForEach-Object { $_.Groups[1].Value } | Where-Object { $_ -cnotmatch '^(([A-Z][a-z][,+-]?)+|Rev .*|V\d.*)$' -and -not $base.Contains("($_)") })
            foreach ($t in $tags + @(2..99)) {
                $name = "$base ($(Get-SafeName "$t"))$ext"
                if (-not $usedNames.ContainsKey($name) -and -not (Test-Path -LiteralPath $name)) { $r.Output = $name; $usedNames[$name] = $true; break }
            }
        }
        $new = @($kept | Where-Object { -not $toSwap.ContainsKey($_) -and -not ($_.Action -eq 'kept' -and $_.NoIntro -and $haveNames.ContainsKey($_.NoIntro)) -and (($_.Action -ne 'kept (hack)' -and (& $isWanted $_)) -or (& $isAdded $_) -or (& $isAcquired $_)) -and -not (Test-Path -LiteralPath $_.Output) })
        foreach ($s in $lo.Swaps.Values) { if (-not (Test-Path -LiteralPath $s.Output) -and -not ($new -contains $s)) { $new += $s } }
        foreach ($r in $new) { Copy-Kept $r; Write-Host "  Added $($r.Output)" -ForegroundColor Green }
        $todo = New-Object System.Collections.Generic.List[object]; $swapped = @()
        foreach ($r in $kept) {
            if (-not $toSwap.ContainsKey($r)) { continue }
            $old = $toSwap[$r].Old; $now = Join-Path $System.Out (Get-RelOut $old.Output $System.Out)
            if (((Test-Path -LiteralPath $r.Output) -and $r.Output -ne $now) -or @($todo | Where-Object { $_.Row.Output -eq $r.Output -or [object]::ReferenceEquals($_.Old, $old) }).Count) {
                Write-Warning "$(Split-Path $r.Output -Leaf): a better version was found, but another game has its name, so nothing was changed"
                continue
            }
            $todo.Add([pscustomobject]@{ Row = $r; Old = $old; Why = $toSwap[$r].Why })
        }
        $offered = @($better.Values | Where-Object { $_.Why }).Count
        if ($todo.Count) {
            $swapped = @(Invoke-SwapIn $System $todo)
            $new += @($swapped | ForEach-Object { $_.Row })
        } elseif (-not $SwapBetter -and $offered) { Write-Host "  $offered game(s) are better versions of games you have; not swapped in (that is turned off)" }
        foreach ($r in $kept) {
            if ($OnlyMissing -or $new -contains $r -or -not (& $mine $r)) { continue }
            # (in this run's report: kept is what is in the collection)
            $h = $better[$r]
            $r.Action = 'not added'
            $r.Reason = if ($h -and $h.Why) { "better than $(Split-Path $h.Old.Output -Leaf) ($($h.Why)), but not swapped in" }
                else { "you have it already: $(Split-Path $(if ($h) { $h.Old.Output } else { $r.Output }) -Leaf)" }
        }
        $unknown = @($report | Where-Object { $fromLoose.Contains($_.Source) -and -not $_.NoIntro -and -not ($new -contains $_) })
        foreach ($r in $unknown) { Write-Host "  $(Split-Path $r.Source -Leaf): not in the game database; to add it anyway, put it in a folder named $(Split-Path $System.Out -Leaf)" -ForegroundColor Gray }
        $already = @($report | Where-Object { ($fromAcquired.Contains($_.Source) -or $fromLoose.Contains($_.Source)) -and -not ($new -contains $_) -and -not ($unknown -contains $_) }).Count
        if ($already) { Write-Host "  $already file(s) in $(Get-AcquiredWhere) are games you already have, left out by your rules, or not this system's; left there" -ForegroundColor Gray }
        foreach ($r in @($report | Where-Object { (& $isAdded $_) -and -not ($new -contains $_) })) {
            $file = Split-Path $r.Source -Leaf
            if ($r.Action -like 'kept*') { Write-Host "  Already in the collection: $file -> $(Split-Path $r.Output -Leaf)" -ForegroundColor Gray }
            else { Write-Host "  Not added: $file ($($r.Reason))" -ForegroundColor Yellow }
        }

        if ($lo.Gone.Count) { Write-Host "  Deleted $($lo.Gone.Count) game(s) the rules now leave out" }
        if ($new.Count -or $lo.Gone.Count) {
            $folderReport = Join-Path $System.Out '_cleanup report.csv'
            $sources = New-Object System.Collections.Generic.HashSet[string]
            foreach ($r in $new) { [void]$sources.Add($r.Source) }
            $cols = 'Join', 'Action', 'Reason', 'Source', 'Output', 'NoIntro', 'Region', 'Entry'
            $deleted = @{}
            foreach ($g in $lo.Gone) { $deleted["$($g.Old.Source)|$($g.Old.Output)"] = $g.Now }
            foreach ($s in $swapped) { $now = $s.Old | Select-Object $cols; $now.Action = 'dropped'; $now.Reason = "replaced by $(Split-Path $s.Row.Output -Leaf): $($s.Why)"; $deleted["$($s.Old.Source)|$($s.Old.Output)"] = $now }
            $oldRows = foreach ($r in (Import-Csv -LiteralPath $folderReport)) {
                $k = "$($r.Source)|$($r.Output)"
                # a deleted game: now a dropped row, with this run's reason
                if ($deleted.ContainsKey($k)) { $n = $deleted[$k] | Select-Object $cols; $n.Source = $r.Source; $n.Output = ''; $r = $n }
                if (-not $sources.Contains($r.Source)) { $r }
            }
            $rows = @(@($oldRows) + $new | Select-Object $cols)
            $rows | Sort-Object Action, Output, Source | Export-Csv -LiteralPath $folderReport -NoTypeInformation -Encoding UTF8
        }
        if ($ListFound -and -not $QuickAdd) {
            # what your full sets hold that the folder doesn't (for the missing list's Where column)
            Write-FoundList $System.Out @($kept | Where-Object { $_.NoIntro -and $_.Action -ne 'kept (hack)' -and -not (Test-Path -LiteralPath $_.Output) } | ForEach-Object { $_.NoIntro })
        }
        $found = @($kept | Where-Object { $_.Action -ne 'kept (hack)' -and (Test-Path -LiteralPath $_.Output) -and (& $isWanted $_) })
        $notFound = @($wanted | Where-Object {
            $n = $_; $k = ConvertTo-Key ($n -replace '\s*\(.*$', '')
            $p = if ($db.ByName.ContainsKey($n)) { $db.ByName[$n].Parent } else { $null }
            @($found | Where-Object { ($p -and $_.NoIntro -and $db.ByName.ContainsKey($_.NoIntro) -and $db.ByName[$_.NoIntro].Parent -eq $p) -or
                                      ((ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($_.Output) -replace '\s*\(.*$', '')) -eq $k) }).Count -eq 0
        })
        Write-Host "  Added $($new.Count - $swapped.Count)$(if ($swapped.Count) { ", swapped $($swapped.Count) for a better version" })"
        if (($fromAcquired.Count -or $fromLoose.Count) -and -not $OnlyMissing) {
            # (the plan report again, now with what became of each file)
            $report | Sort-Object Action, Output, Source | Export-Csv -LiteralPath $csv -NoTypeInformation -Encoding UTF8
        }
        foreach ($n in $notFound) {
            $pn = if ($db.ByName.ContainsKey($n)) { $db.ByName[$n].Parent } else { $null }
            $why = @($report | Where-Object { $pn -and $_.Action -eq 'dropped' -and $_.Reason -notlike 'other version*' -and $_.Reason -notlike 'identical copy*' -and $_.NoIntro -and $db.ByName.ContainsKey($_.NoIntro) -and $db.ByName[$_.NoIntro].Parent -eq $pn } | Select-Object -First 1)
            if ($why) { Write-Warning "Found but left out by the rules: $n ($($why[0].Reason))" }
            elseif ($QuickAdd) { Write-Warning "Not in $acqFolder yet: $n. Put it there (or loose in $(Get-AcquiredWhere)), or search your full sets with Find-MissingGames.ps1 -SearchAllSources." }
            else { Write-Warning "Not found in the sources yet: $n. Put the ROM in $acqFolder" }
        }
    }
}

# Acquired games the collection has in another version: row -> @{ Old = the collection's row; Why = why ours is better, or '' }
function Get-BetterOnes ([string]$OutDir, $Kept, $Mine, $ByName) {
    $byGroup = @{}; $byTitle = @{}; $out = @{}
    $title = { param($n) $(if ($n -like '*(32X)*') { '32x|' } else { '' }) + (ConvertTo-Key ($n -replace '\s*\(.*$', '')) }
    foreach ($r in (Import-Csv -LiteralPath (Join-Path $OutDir '_cleanup report.csv'))) {
        if (-not $r.Output -or $r.Action -notin 'kept', 'kept (translation)' -or -not [IO.File]::Exists((Join-Path $OutDir (Get-RelOut $r.Output $OutDir)))) { continue }
        $m = if ($r.NoIntro) { $ByName[[string]$r.NoIntro] }
        if ($m) {
            $k = if (($m.Unl -or $m.Pirate) -and (ConvertTo-Key $m.Title) -ne $m.ParentKey) { "own|$($m.Name)" } else { $m.Parent }
            $byGroup[$k] = @(if ($byGroup.ContainsKey($k)) { $byGroup[$k] }) + $r
        } elseif (-not $r.NoIntro) {
            $k = & $title ([IO.Path]::GetFileNameWithoutExtension($r.Output))
            $byTitle[$k] = @(if ($byTitle.ContainsKey($k)) { $byTitle[$k] }) + $r
        }
    }
    foreach ($r in $Kept) {
        $c = $script:Picks[$r]
        if (-not $c -or $r.Action -eq 'kept (hack)' -or -not (& $Mine $r)) { continue }
        $same = @($byGroup[[string]$c.Group] | Where-Object { $_ })
        if (-not $same.Count) { $same = @($byTitle[(& $title ([IO.Path]::GetFileNameWithoutExtension($r.Output)))] | Where-Object { $_ }) }
        if (-not $same.Count) { continue }
        $whys = @($same | ForEach-Object { Get-WhyBetter $c $_ $ByName })
        $out[$r] = @{ Old = $same[0]; Why = $(if ($whys -contains '') { '' } else { $whys[0] }) }   # (better than every copy there)
    }
    return $out
}

# Puts better versions in the place of the old ones ($Todo: Row, Old, Why). Returns those that worked.
function Invoke-SwapIn ($System, $Todo) {
    $tmp = New-SwapFolder $System.Out; $where = ''; $n = 0
    try {
        foreach ($t in $Todo) {
            $r = $t.Row; $rel = Get-RelOut $t.Old.Output $System.Out
            try {
                $made = $r | Select-Object *; $made.Output = Join-Path $tmp (Split-Path $r.Output -Leaf)
                Copy-Kept $made
                if ($made.Output -like '*.zip' -and -not (Test-ZipWhole $made.Output)) { throw 'the new zip failed its test' }
                $where = Switch-Files $System.Out @($rel) @(@{ Made = $made.Output; Final = $r.Output })
            } catch {
                Write-Warning "$(Split-Path $r.Output -Leaf): the better version could not be put in, so the old one stays ($($_.Exception.Message))"
                continue
            }
            Move-SwappedArt $System.Out ($rel -replace '\.[^.\\]*$', '') ([IO.Path]::GetFileNameWithoutExtension($r.Output))
            $wasName = Split-Path $rel -Leaf
            Write-Host "  Swapped in $(Split-Path $r.Output -Leaf): $($t.Why)$(if ($wasName -ne (Split-Path $r.Output -Leaf)) { " (was $wasName)" })" -ForegroundColor Green
            $n++; $t
        }
    } finally { Clear-SwapFolder }
    if ($n) { Write-Host "  The $n old version(s) are in $where" }
}
# Every file in a zip read to its end, against the checksums it carries
function Test-ZipWhole ([string]$Path) {
    try {
        $n = 0
        foreach ($e in [RomTool]::ZipEntries($Path)) {
            $d = [RomTool]::ReadEntry($Path, $n); $n++
            if ($d.Length -ne [long]$e[1] -or [RomTool]::Crc($d, 0, $d.Length) -ne [Convert]::ToUInt32($e[2], 16)) { return $false }
        }
        return $n -gt 0
    } catch { return $false }
}

# Copies one kept game to its place in the curated folder
function Copy-Kept ($r) {
    New-Dir (Split-Path $r.Output -Parent)
    if ($System.NoZip) {
        # kept as it is, unzipped (3DS): out of its zip a piece at a time, or copied
        if (Test-Path -LiteralPath $r.Output) { throw "Already exists: $($r.Output)" }
        if ("$($r.Entry)" -ne '') { [Rom3ds]::ExtractEntry($r.Source, [int]$r.Entry, $r.Output) }
        else { Copy-Item -LiteralPath $r.Source -Destination $r.Output }
        return
    }
    if ($r.Join) {
        $data = [RomTool]::JoinEntries($r.Source, [int[]]@($r.Join -split ' '))
        [RomTool]::WriteZip($r.Output, ([IO.Path]::GetFileNameWithoutExtension($r.Output) + '.sfc'), $data)
    } elseif ("$($r.Entry)" -ne '') {
        # A zip holding other versions or chip-named files: keep only the game, as <name>.sfc etc.
        $inner = [RomTool]::EntryName($r.Source, [int]$r.Entry)
        $ext = [IO.Path]::GetExtension($inner).ToLower()
        if ($ext -notmatch $ZipExt) { $ext = $(if ($System.Ext) { $System.Ext } else { $DefaultExt[$System.Kind] }) }
        [RomTool]::WriteZip($r.Output, ([IO.Path]::GetFileNameWithoutExtension($r.Output) + $ext), [RomTool]::ReadEntry($r.Source, [int]$r.Entry))
    } elseif ($r.Output.EndsWith('.zip') -and $r.Source -match $ZipExt) {
        $entry = [IO.Path]::GetFileNameWithoutExtension($r.Output) + [IO.Path]::GetExtension($r.Source).ToLower()
        [RomTool]::WriteZip($r.Output, $entry, [IO.File]::ReadAllBytes($r.Source))
    } elseif ($r.Output.EndsWith('.zip') -and $r.Source -notmatch '\.(zip|7z|rar)$') {
        # a whole game under a chip name: zipped as <name>.sfc etc.
        $ext = $(if ($System.Ext) { $System.Ext } else { $DefaultExt[$System.Kind] })
        [RomTool]::WriteZip($r.Output, ([IO.Path]::GetFileNameWithoutExtension($r.Output) + $ext), [IO.File]::ReadAllBytes($r.Source))
    } else { Copy-Item -LiteralPath $r.Source -Destination $r.Output }
}

# A folder of ROMs for a source: the folder itself, or an archive unpacked once
function Get-SourceFolder ([string]$Source, [switch]$PerGame) {
    if (Test-Path -LiteralPath $Source -PathType Container) { return $Source }
    if (-not (Test-Path $SevenZip)) { throw "7-Zip is needed to unpack $Source" }
    $name = [IO.Path]::GetFileNameWithoutExtension($Source) -replace '\.part\d+$', ''
    if ($PerGame) {
        # one game's .7z/.rar inside a source folder: its own folder, told apart by path
        $md5 = [Security.Cryptography.MD5]::Create()
        $id = -join ($md5.ComputeHash([Text.Encoding]::UTF8.GetBytes($Source.ToLower()))[0..3] | ForEach-Object { $_.ToString('x2') })
        $dest = Join-Path $Staging "per-game\$id"
        $script:PerGameOf[$dest] = $Source
        if (-not $Unpacked.Contains((Join-Path $Staging 'per-game'))) { $Unpacked.Add((Join-Path $Staging 'per-game')) }
    } else {
        # named after the archive, and told apart by its path: two sets may both be called ROMs.rar / ROMS.7z
        $md5 = [Security.Cryptography.MD5]::Create()
        $id = -join ($md5.ComputeHash([Text.Encoding]::UTF8.GetBytes($Source.ToLower()))[0..2] | ForEach-Object { $_.ToString('x2') })
        $dest = Join-Path $Staging "$name-$id"
        if (-not $Unpacked.Contains($dest)) { $Unpacked.Add($dest) }
    }
    # Unpacked folders are kept for the next run. .done records the archive's size and date and how many
    # files came out; if any of that no longer matches (a new archive, files gone), it is unpacked again.
    $marker = Join-Path $dest '.done'
    $fi = Get-Item -LiteralPath $Source
    $stamp = "$($fi.Length) $($fi.LastWriteTimeUtc.Ticks)"
    $ok = $false
    if (Test-Path -LiteralPath $marker) {
        $ok = (([IO.File]::ReadAllText($marker).Trim()) -split '\s+' -join ' ') -eq "$stamp $(Get-UnpackedCount $dest)"
    }
    if (-not $ok) {
        if (-not $PerGame) { Write-Host "  Unpacking $Source (this can take a while)" -ForegroundColor Gray }
        if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force -ErrorAction SilentlyContinue }
        & $SevenZip x $Source "-o$dest" -y -bso0 -bsp0
        if ($LASTEXITCODE -ne 0) { throw "7-Zip could not unpack $Source" }
        [IO.File]::WriteAllText($marker, "$stamp $(Get-UnpackedCount $dest)")
    }
    return $dest
}

# Files under an unpacked folder, not counting its .done marker
function Get-UnpackedCount ([string]$Folder) {
    $n = [IO.Directory]::GetFiles($Folder, '*', 'AllDirectories').Count
    if ([IO.File]::Exists((Join-Path $Folder '.done'))) { $n-- }
    return $n
}

function New-Dir ([string]$Path) { if ($Path) { $null = [IO.Directory]::CreateDirectory($Path) } }


if ($Mode -eq 'Copy') {
    foreach ($s in $Systems) { if (Test-Path -LiteralPath $s.Out) { throw "$($s.Out) already exists. Remove it first." } }
}
if ($Mode -eq 'Add') {
    $Systems = @($Systems | Where-Object { Test-Path -LiteralPath (Join-Path $_.Out '_cleanup report.csv') })
}
Update-Dats
# the fingerprints of earlier runs (see Get-Candidate)
$Fingerprints = [FpCache]::new((Join-Path $ReportsHome 'fingerprints.tsv'), [bool](-not $NoCache))
foreach ($s in $Systems) { Invoke-System $s }
# unpacked sets are removed after a copy or add (only this run's: the workspace also holds other tools' folders)
if ($Mode -ne 'Plan') {
    foreach ($d in @($Unpacked) + @($(if ($Staging -ne $WorkRoot) { $Staging }))) {
        if ($d -and (Test-Path -LiteralPath $d)) { Remove-Item -LiteralPath $d -Recurse -Force }
    }
}
