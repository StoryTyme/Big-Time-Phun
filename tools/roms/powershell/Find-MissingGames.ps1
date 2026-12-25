#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Lists the games each curated system folder does not have, and adds the ones
    you mark as acquired. Downloads no games.

.DESCRIPTION
    Compares each folder made by Clean-Roms.ps1 with No-Intro's list of every
    released game for that system, and writes "_missing games.csv" in the folder:
    one row per game you have no version of, with the version you would most
    likely want (see -RegionOrder), its region, and whether it is Licensed,
    Unlicensed or Homebrew.

    Never listed: prototypes, demos, betas, BIOS files, enhancement chips, test
    cartridges, cheat devices and re-releases (Virtual Console etc.).
    With the -Drop switches, as in Clean-Roms.ps1, board, card, casino, puzzle,
    quiz, racing, educational or sports games, and multi-packs whose games you
    have, are left off. Those go to "_missing games (skipped).csv" with the reason.

    Adding games you acquire: put them in your acquired folder (see
    -AcquiredPath; default Acquired ROMs in your game sets folder), in a folder named after the system
    ("Game Boy", "PlayStation 2"...) or, for cartridge games, loose at the top.
    The next run looks only there (not in your full sets, so it takes seconds),
    identifies each game by checksum, copies the ones you have no version of
    into the curated folder with the usual rules and names (Clean-Roms.ps1 or
    Clean-Discs.ps1 -Mode Add -QuickAdd), fetches their cover art and takes
    them off the list. You can also put an X in a game's "Manually Acquired"
    column; a marked game it cannot find keeps its X and gets a warning, and
    -SearchAllSources looks for it in your full sets too. Anything you write in
    the list's own columns, or in columns you add, is kept when the list is
    rebuilt. The Where column says "In your sets" when the last search of your
    full sets (-SearchAllSources) found a version of the game, so marking it
    brings it in, and "Get a copy first" otherwise. Lists re-saved by a spreadsheet with ; between fields are read and
    kept that way.

    Progress: each run adds a line to "_missing games history.csv" (games you
    have, missing, marked) and lists the games that left the list since the
    last run in "_acquired games.csv", and says how far you've come since your
    first list. "Marked on" in the list shows when you put each X, so you can
    pick up where you left off.

.PARAMETER Only
    Systems to do, by name: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64,
    PCE (TurboGrafx-16 and SuperGrafx), WSC (WonderSwan Color), NDS, 3DS, PS1, PS2,
    PSP, SAT (Saturn), DC, LYNX (Atari Lynx), A2600 (Atari 2600), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket), PCECD (TurboGrafx-CD). Default: all. Systems not built yet are
    skipped with a note. Disc systems are compared with the Redump database
    (every version of a title counts as one game) and their marked games are
    added by Clean-Discs.ps1.

.PARAMETER Region
    The region whose releases you want most, e.g. -Region Germany. Default:
    USA. Any No-Intro region works (USA, Japan, Europe/PAL, Germany, France,
    Spain, Italy, UK, Australia, Korea, Brazil, China, Asia...). The others
    follow in the default order (USA, Japan, Europe); for a PAL country,
    Europe comes second. Games from your region get no region in their name.
.PARAMETER RegionOrder
    Which region's version to suggest, best first: USA, Japan, Europe (PAL).
    Default: USA,Japan,Europe. Passed on to Clean-Roms.ps1 when adding games.

.PARAMETER DropUnlicensed
    Leave unlicensed games off the lists.

.PARAMETER DropHomebrew
    Leave homebrew off the lists.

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

.PARAMETER DropMultiPacks
    Leave out multi-packs ("2 Games in 1 - A + B") when you have A and B on
    their own.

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

.PARAMETER NoAdd
    Only rebuild the lists; do not look for games marked as acquired (so no
    rescan of the source sets).

.PARAMETER NoArt
    Don't fetch cover art for the games added from the acquired folder.

.PARAMETER NoZip
    When adding games, copy unzipped ROMs as they are (see Clean-Roms.ps1).

.PARAMETER AcquiredPath
    Your acquired folder: where you put games you get from the missing lists.
    Remembered for later runs of every script (user environment variable
    ROM_ACQUIRED). Default: Acquired ROMs in your game sets folder. Several folders: give them all
    (comma-separated, or one string separated by ;).

.PARAMETER SearchAllSources
    Games marked X that aren't in the acquired folder: look for them in your
    full sets too (every source, unpacked again: slow), and tag the missing
    games your sets hold "In your sets" (cartridge systems; the tags stay until
    the next search). Without it only the acquired folder is read.

.PARAMETER DatPath
    Folder for the downloaded game databases (No-Intro, genres, Homebrew Hub).
    Remembered for later runs of every script (user environment variable
    ROM_DAT_PATH). Databases already downloaded are copied over the first time.
    Default: the remembered folder, else tools\roms\dat.

.PARAMETER MaxAgeDays
    Download the No-Intro and genre databases again once they are older than
    this many days. Default: 30. (The Homebrew Hub index: 7 days.)

.PARAMETER RefreshDats
    Download all the databases again now, whatever their age.

.PARAMETER ExtraDat
    Add a game database besides No-Intro, as <system>=<link or path> (see
    Get-Help .\Clean-Roms.ps1 -Parameter ExtraDat). Kept in your
    extra-databases file for every later run.

.PARAMETER ExtraDatFile
    Your extra-databases file (default tools\roms\extra-dats.txt; personal,
    never committed). A path given here is remembered.
.EXAMPLE
    .\Find-MissingGames.ps1
    Add any games marked with an X, then rebuild every list.

.EXAMPLE
    .\Find-MissingGames.ps1 -AcquiredPath "E:\Got these"
    Add what is in E:\Got these (remembered for next time), then rebuild the lists.

.EXAMPLE
    .\Find-MissingGames.ps1 -Only SNES -NoAdd -DropAll
    Rebuild the SNES list only, leaving off every category of game.
#>
param(
    [string[]]$Only = @(),
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [switch]$NoAdd, [switch]$NoZip, [switch]$NoArt,
    [string[]]$AcquiredPath, [switch]$SearchAllSources,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
Set-AcquiredOption $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters
# What to pass on to Clean-Roms.ps1 when adding acquired games
$AddArgs = @(Get-KeepArgs $PSBoundParameters) + @('-RegionOrder', ($RegionOrder -join ',')) + @(Get-DatArgs)
foreach ($sw in 'DropUnlicensed', 'DropHomebrew', 'NoZip') { if ($PSBoundParameters[$sw]) { $AddArgs += "-$sw" } }
# (the acquired folder reaches them through ROM_ACQUIRED; passing it would save it again)
$AddArgs += @(if (-not $SearchAllSources) { '-QuickAdd' })
$Today = Get-Date -Format 'yyyy-MM-dd'
$MarkedColumn = 'Marked on'

$Systems = @(
    @{ Name = 'NES'; Folder = (Join-Path $CuratedRoot 'NES'); Dats = @('Nintendo Entertainment System (Headerless)'); Genres = @('Nintendo - Nintendo Entertainment System') }
    @{ Name = 'SNES'; Folder = (Join-Path $CuratedRoot 'SNES'); Dats = @('Super Nintendo Entertainment System (Parent'); Genres = @('Nintendo - Super Nintendo Entertainment System') }
    @{ Name = 'GB'; Folder = (Join-Path $CuratedRoot 'Game Boy'); Dats = @('Game Boy (Parent'); Genres = @('Nintendo - Game Boy') }
    @{ Name = 'GBC'; Folder = (Join-Path $CuratedRoot 'Game Boy Color'); Dats = @('Game Boy Color (Parent'); Genres = @('Nintendo - Game Boy Color') }
    @{ Name = 'GBA'; Folder = (Join-Path $CuratedRoot 'Game Boy Advance'); Dats = @('Game Boy Advance (Parent'); Genres = @('Nintendo - Game Boy Advance') }
    @{ Name = 'MD'; Folder = (Join-Path $CuratedRoot 'Mega Drive'); Dats = @('Mega Drive - Genesis (Parent', '32X (Parent'); Genres = @('Sega - Mega Drive - Genesis', 'Sega - 32X') }
    @{ Name = 'N64'; Folder = (Join-Path $CuratedRoot 'Nintendo 64'); Dats = @('Nintendo 64 (BigEndian) (Parent'); Genres = @('Nintendo - Nintendo 64') }
    @{ Name = 'PCE'; Folder = (Join-Path $CuratedRoot 'TurboGrafx-16'); Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'); Genres = @('NEC - PC Engine - TurboGrafx 16', 'NEC - PC Engine SuperGrafx') }
    @{ Name = 'WSC'; Folder = (Join-Path $CuratedRoot 'WonderSwan Color'); Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent'); Genres = @('Bandai - WonderSwan Color', 'Bandai - WonderSwan') }
    @{ Name = 'NDS'; Folder = (Join-Path $CuratedRoot 'Nintendo DS'); Dats = @('Nintendo DS (Decrypted) (Parent'); Genres = @('Nintendo - Nintendo DS') }
    @{ Name = '3DS'; Folder = (Join-Path $CuratedRoot 'Nintendo 3DS'); Dats = @('Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'); Genres = @('Nintendo - Nintendo 3DS') }
    @{ Name = 'LYNX'; Folder = (Join-Path $CuratedRoot 'Atari Lynx'); Dats = @('Atari Lynx (LYX) (Parent'); Genres = @('Atari - Lynx') }
    @{ Name = 'A2600'; Folder = (Join-Path $CuratedRoot 'Atari 2600'); Dats = @('Atari - Atari 2600 (Parent'); Genres = @('Atari - 2600') }
    @{ Name = 'GG'; Folder = (Join-Path $CuratedRoot 'Game Gear'); Dats = @('Sega - Game Gear (Parent'); Genres = @('Sega - Game Gear') }
    @{ Name = 'SMS'; Folder = (Join-Path $CuratedRoot 'Master System'); Dats = @('Sega - Master System - Mark III (Parent'); Genres = @('Sega - Master System - Mark III') }
    @{ Name = 'SG1000'; Folder = (Join-Path $CuratedRoot 'SG-1000'); Dats = @('Sega - SG-1000 - SC-3000 (Parent'); Genres = @('Sega - SG-1000') }
    @{ Name = 'A7800'; Folder = (Join-Path $CuratedRoot 'Atari 7800'); Dats = @('Atari - Atari 7800 (BIN) (Parent'); Genres = @('Atari - 7800') }
    @{ Name = 'COLECO'; Folder = (Join-Path $CuratedRoot 'ColecoVision'); Dats = @('Coleco - ColecoVision (Parent'); Genres = @('Coleco - ColecoVision') }
    @{ Name = 'INTV'; Folder = (Join-Path $CuratedRoot 'Intellivision'); Dats = @('Mattel - Intellivision (Parent'); Genres = @('Mattel - Intellivision') }
    @{ Name = 'CHANF'; Folder = (Join-Path $CuratedRoot 'Channel F'); Dats = @('Fairchild - Channel F (Parent'); Genres = @('Fairchild - Channel F') }
    @{ Name = 'POKEMINI'; Folder = (Join-Path $CuratedRoot 'Pokemon Mini'); Dats = @('Nintendo - Pokemon Mini (Parent'); Genres = @() }
    @{ Name = 'VB'; Folder = (Join-Path $CuratedRoot 'Virtual Boy'); Dats = @('Nintendo - Virtual Boy (Parent'); Genres = @('Nintendo - Virtual Boy') }
    @{ Name = 'NGP'; Folder = (Join-Path $CuratedRoot 'Neo Geo Pocket'); Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'); Genres = @('SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket') }
    @{ Name = 'C64'; Folder = (Join-Path $CuratedRoot 'Commodore 64'); Dats = @('Commodore - Commodore 64 (Parent'); Genres = @() }
    @{ Name = 'PS1'; Folder = (Join-Path $CuratedRoot 'PlayStation'); Dats = @('PlayStation (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PS2'; Folder = (Join-Path $CuratedRoot 'PlayStation 2'); Dats = @('PlayStation 2 (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PSP'; Folder = (Join-Path $CuratedRoot 'PlayStation Portable'); Dats = @('PlayStation Portable (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'SAT'; Folder = (Join-Path $CuratedRoot 'Saturn'); Dats = @('Saturn (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PCECD'; Folder = (Join-Path $CuratedRoot 'TurboGrafx-CD'); Dats = @('PC Engine CD & TurboGrafx CD (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'DC'; Folder = (Join-Path $CuratedRoot 'Dreamcast'); Dats = @('Dreamcast (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
)
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }

$NotAGame = '\((Proto|Beta|Demo|Sample|Possible Proto|Program|Test|Kiosk|Debug|Promo|Virtual Console|Switch Online|Classic Mini|GameCube|Wii|3DS|Evercade|Retro-Bit|Collection|Genesis Mini|Mega Drive Mini|Steam|LodgeNet|e-Reader|Enhancement Chip|Tech Demo|Auto Demo)[^)]*\)|^\[BIOS\]|\(Pirate\)|Controller Test|Control Deck Tester|Test Cartridge|Action Replay|Game Genie'

# Lower is better, following -RegionOrder
function Get-Preference ([string]$Name) {
    $regions = if ($Name -match '^[^(]*\(([^)]+)\)') { @($Matches[1] -split ',\s*') } else { @() }
    return (Get-RegionIndex $regions)
}

function Get-RegionCount ($Game) { return @($Game.Regions).Count }

Update-Dats
foreach ($sys in $Systems) {
    Write-Host "`n=== $($sys.Name)" -ForegroundColor Cyan
    $report = Join-Path $sys.Folder '_cleanup report.csv'
    if (-not (Test-Path -LiteralPath $report)) { Write-Host "  Not built yet: run $(if ($sys.Tool) { $sys.Tool } else { 'Clean-Roms.ps1' }) -Mode Copy -Only $($sys.Name) first" -ForegroundColor Gray; continue }
    $listPath = Join-Path $sys.Folder '_missing games.csv'

    # What you wrote in the list's own columns, kept by No-Intro name
    $delim = ','; $userCols = @($AcquiredColumn, $MarkedColumn); $userValues = @{}
    $hadList = Test-Path -LiteralPath $listPath
    if ($hadList) {
        $prev = Import-AnyCsv $listPath
        $delim = $prev.Delimiter
        if ($prev.Rows.Count) {
            $userCols = @($userCols + @($prev.Rows[0].PSObject.Properties.Name | Where-Object { $_ -notin 'Game', 'Region', 'Type', 'No-Intro name', 'Where' }) | Select-Object -Unique)
        }
        foreach ($r in $prev.Rows) { $userValues[$r.'No-Intro name'] = $r }
    }
    # Games you acquired (in the acquired folder, or marked X): add them to the folder
    $marked = if ($hadList) { @(Get-AcquiredNames $listPath).Count } else { 0 }
    $inFolder = Test-AcquiredFiles (Split-Path $sys.Folder -Leaf) -Disc:([bool]$sys.Tool)
    # a search of the full sets also lists what they hold that the folder doesn't (cartridge systems: a disc
    # system's add takes every new disc, so nothing it finds is left over)
    $listing = $SearchAllSources -and -not $sys.Tool
    if (-not $NoAdd -and ($marked -or $inFolder -or $listing)) {
        $tool = if ($sys.Tool) { $sys.Tool } else { 'Clean-Roms.ps1' }
        & "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot $tool) -Mode Add -Only $sys.Name @AddArgs @(if ($listing) { '-ListFound' })
        if (-not $NoArt) { & "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Get-CoverArt.ps1') -Only $sys.Name @(Get-DatArgs) | Out-Null }
    }

    $groups = @{}; $parentOf = @{}; $byKey = @{}
    foreach ($d in $sys.Dats) {
        foreach ($g in (Read-DatGames $d)) {
            $id = "$d|$($g.Parent)"
            $parentOf[$g.Name] = $id
            if (-not $groups.ContainsKey($id)) { $groups[$id] = New-Object System.Collections.Generic.List[object] }
            $groups[$id].Add($g)
            $key = ConvertTo-Key $g.Title
            if (-not $byKey.ContainsKey($key)) { $byKey[$key] = New-Object System.Collections.Generic.HashSet[string] }
            [void]$byKey[$key].Add($id)
        }
    }

    # Games you have: identified ones by name, the rest (translations etc.) by title
    $have = New-Object System.Collections.Generic.HashSet[string]
    foreach ($r in (Import-Csv -LiteralPath $report | Where-Object { $_.Action -in 'kept', 'kept (translation)' })) {
        if ($r.NoIntro -and $parentOf.ContainsKey($r.NoIntro)) { [void]$have.Add($parentOf[$r.NoIntro]); continue }
        $key = ConvertTo-Key (([IO.Path]::GetFileNameWithoutExtension($r.Output)) -replace '\s*\(.*$', '')
        if ($byKey.ContainsKey($key)) { foreach ($id in $byKey[$key]) { [void]$have.Add($id) } }
    }

    $genres = Read-Genres $sys.Genres
    $haveTitle = { param($t) $k = ConvertTo-Key $t; $byKey.ContainsKey($k) -and @($byKey[$k] | Where-Object { $have.Contains($_) }).Count -gt 0 }

    $missing = New-Object System.Collections.Generic.List[object]
    $skipped = New-Object System.Collections.Generic.List[object]
    foreach ($id in $groups.Keys) {
        if ($have.Contains($id)) { continue }
        $real = @($groups[$id] | Where-Object { $_.Name -notmatch $NotAGame -and (-not $_.Category -or $_.Category -in 'Games', 'Educational') })
        if (-not $real.Count) { continue }
        $best = @($real | Sort-Object { Get-Preference $_.Name }, { $_.Name -match '\(Unl\)|\(Aftermarket\)' }, { - (Get-RegionCount $_) }, { $_.Name })[0]
        $kind = if ($best.Name -match '\((Aftermarket|WonderWitch)\)') { 'Homebrew' } elseif ($best.Name -match '\(Unl\)') { 'Unlicensed' } else { 'Licensed' }
        $row = [pscustomobject]@{
            Game = Format-Title $best.Title
            Region = ($best.Regions -join ', ')
            Type = $kind
            'No-Intro name' = $best.Name
        }

        $why = $null
        if ($DropUnlicensed -and $kind -eq 'Unlicensed') { $why = 'unlicensed (-DropUnlicensed)' }
        elseif ($DropHomebrew -and $kind -eq 'Homebrew') { $why = 'homebrew (-DropHomebrew)' }
        else {
            $why = Get-BoardReason $genres @($groups[$id] | ForEach-Object { $_.Name }) $best.Title
            $parts = Get-PackContents $best.Title
            if ($why) { }
            elseif ($DropMultiPacks -and (Test-Multicart $best.Title $best.Name)) { $why = 'unlicensed multicart (N-in-1), or a game split out of one' }
            elseif ($DropMultiPacks -and $parts.Count -ge 2 -and @($parts | Where-Object { -not (& $haveTitle $_) -and -not (Get-BoardReason $genres @() $_) }).Count -eq 0) {
                $why = "multi-pack; you have " + ($parts -join ', ')
            }
        }
        if ($why) { $row | Add-Member NoteProperty Reason $why; $skipped.Add($row) } else { $missing.Add($row) }
    }
    $missing = @($missing | Sort-Object Type, Game, 'No-Intro name')   # (the name too: versions of one title in the same order every run)
    # Where: found in your sets by the last search of them (any version of the game), else you need a copy
    $foundIds = New-Object System.Collections.Generic.HashSet[string]
    foreach ($n in (Read-FoundList $sys.Folder)) { if ($parentOf.ContainsKey($n)) { [void]$foundIds.Add($parentOf[$n]) } }
    foreach ($row in $missing) {
        $row | Add-Member NoteProperty Where $(if ($parentOf.ContainsKey($row.'No-Intro name') -and $foundIds.Contains($parentOf[$row.'No-Intro name'])) { $WhereSets } else { $WhereGet })
    }
    foreach ($row in $missing) {
        $old = $userValues[$row.'No-Intro name']
        foreach ($c in $userCols) { $row | Add-Member NoteProperty $c $(if ($old) { "$($old.$c)" } else { '' }) }
        # when the X was put there (kept while it stays; cleared with it)
        $x = "$($row.$AcquiredColumn)" -match '^\s*x\s*$'
        if ($x -and -not "$($row.$MarkedColumn)".Trim()) { $row.$MarkedColumn = $Today } elseif (-not $x) { $row.$MarkedColumn = '' }
    }

    # Progress: the games that left the list since last time because you have them now
    $listed = New-Object System.Collections.Generic.HashSet[string]
    foreach ($r in $missing) { [void]$listed.Add($r.'No-Intro name') }
    foreach ($r in $skipped) { [void]$listed.Add($r.'No-Intro name') }
    $gotNow = @(foreach ($n in $userValues.Keys) {
        if ($listed.Contains($n) -or -not $parentOf.ContainsKey($n) -or -not $have.Contains($parentOf[$n])) { continue }
        $o = $userValues[$n]
        [pscustomobject]@{ Date = $Today; Game = $o.Game; Region = $o.Region; Type = $o.Type; 'No-Intro name' = $n
            How = $(if ("$($o.$AcquiredColumn)" -match '^\s*x\s*$') { 'marked X' } else { 'found' }) }
    })
    $acqLog = Join-Path $sys.Folder '_acquired games.csv'
    if ($gotNow.Count) { @($gotNow | Sort-Object Game, 'No-Intro name') | Export-Csv -LiteralPath $acqLog -NoTypeInformation -Encoding UTF8 -Append }
    $missing | Export-Csv -LiteralPath $listPath -NoTypeInformation -Encoding UTF8 -Delimiter $delim
    $stillMarked = @($missing | Where-Object { "$($_.$AcquiredColumn)" -match '^\s*x\s*$' })
    if ($stillMarked.Count) { Write-Host "  $($stillMarked.Count) marked as acquired but not in the folder yet (see the warnings above)" -ForegroundColor Yellow }
    $skipPath = Join-Path $sys.Folder '_missing games (skipped).csv'
    if ($skipped.Count) { @($skipped | Sort-Object Reason, Game, 'No-Intro name') | Export-Csv -LiteralPath $skipPath -NoTypeInformation -Encoding UTF8 }
    elseif (Test-Path -LiteralPath $skipPath) { Remove-Item -LiteralPath $skipPath }
    $missing | Group-Object Type | ForEach-Object { Write-Host ("  Missing {0,-11} {1}" -f $_.Name, $_.Count) }
    $inSets = @($missing | Where-Object { $_.Where -eq $WhereSets }).Count
    if ($inSets) { Write-Host "  $inSets of them are in your sets: tick them (or mark X) to add them" }
    if ($skipped.Count) {
        $s = @($skipped | Group-Object { if ($_.Reason -like 'multi-pack*') { 'multi-packs you have' } elseif ($_.Reason -like 'unlicensed multicart*') { 'bootleg multicarts' } elseif ($_.Reason -like '*(-Drop*') { 'by -Drop switches' } else { 'by genre' } } | ForEach-Object { "$($_.Count) $($_.Name)" }) -join ', '
        Write-Host "  Skipped $s"
    }
    Write-Host "  Have $($have.Count) games; list saved to $(Join-Path $sys.Folder '_missing games.csv')"

    # one line per run, to see how far you've come and pick up where you left off
    $histPath = Join-Path $sys.Folder '_missing games history.csv'
    $count = { param($t) @($missing | Where-Object Type -eq $t).Count }
    [pscustomobject]@{ Date = (Get-Date -Format 'yyyy-MM-dd HH:mm'); Have = $have.Count; Missing = $missing.Count
        Licensed = (& $count 'Licensed'); Unlicensed = (& $count 'Unlicensed'); Homebrew = (& $count 'Homebrew'); Skipped = $skipped.Count
        Marked = $stillMarked.Count; 'Acquired since last run' = $gotNow.Count } | Export-Csv -LiteralPath $histPath -NoTypeInformation -Encoding UTF8 -Append
    $hist = @(Import-Csv -LiteralPath $histPath)
    if ($hist.Count -gt 1) {
        $first = $hist[0]; $gained = $have.Count - [int]$first.Have; $total = @(if (Test-Path -LiteralPath $acqLog) { Import-Csv -LiteralPath $acqLog }).Count
        Write-Host ("  Progress: {0:+#;-#;0} games since your first list on {1} ({2} then, {3} now); {4} acquired in all, {5} this run" -f $gained, $first.Date.Substring(0, 10), $first.Have, $have.Count, $total, $gotNow.Count) -ForegroundColor Green
        foreach ($g in @($gotNow | Select-Object -First 5)) { Write-Host "    Got $($g.Game)" -ForegroundColor Green }
        if ($gotNow.Count -gt 5) { Write-Host "    ... and $($gotNow.Count - 5) more (see _acquired games.csv)" -ForegroundColor Green }
    } else { Write-Host "  Progress is tracked from today: each run is added to _missing games history.csv" -ForegroundColor Gray }
    if ($stillMarked.Count) {
        $oldest = @($stillMarked | ForEach-Object { "$($_.$MarkedColumn)" } | Where-Object { $_ } | Sort-Object)[0]
        if ($oldest) { Write-Host "  Still to find: $($stillMarked.Count) marked X, the oldest since $oldest" -ForegroundColor Yellow }
    }
}
