#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Makes clean copies of your disc game sets (PlayStation, PlayStation 2,
    PSP, Saturn, Dreamcast, TurboGrafx-CD): one version of each game, plain names, one .zip per game, in
    D:\Curated ROMs\<system>. Your originals are only read, never changed.

.DESCRIPTION
    The disc counterpart of Clean-Roms.ps1, with the same rules and switches.
    Update-Collection.ps1 runs it for you; run it on its own for one system or
    to check a plan first.

    WHERE IT READS
      PS1  D:\Playstation          -> D:\Curated ROMs\PlayStation
      PS2  D:\PS2 ROMs             -> D:\Curated ROMs\PlayStation 2
      PSP  (none yet)              -> D:\Curated ROMs\PlayStation Portable
      SAT  (none yet)              -> D:\Curated ROMs\Saturn
      DC   D:\Dreamcast ROMs       -> D:\Curated ROMs\Dreamcast
      PCECD (none yet)             -> D:\Curated ROMs\TurboGrafx-CD
    plus D:\Acquired ROMs\<system folder> for each, and any -Source you give.
    Change the folders in the $Systems table near the top of this script.

    WHAT COUNTS AS A GAME
    A zip/7z/rar, a .cue or .gdi with its track files, an .iso, or a .chd,
    loose or in folders. Each is identified by the checksums of its tracks
    against the Redump database (downloaded for you and refreshed after
    -MaxAgeDays), or by its file name for .chd files, which carry no track
    checksums.

    WHICH VERSION IS KEPT
    For each game: released before preproduction, then your region order
    (-Region / -RegionOrder), then the latest revision. Every disc of the
    chosen release is kept. Demos, coverdiscs, applications, videos, bonus
    discs and add-ons are left out; so are any categories you drop.

    NAMES AND OUTPUT
    Plain names, with "The" moved to the end ("Getaway, The") and the region
    added when it is not your first choice. Each game becomes one .zip holding
    all its files: the .cue or .gdi with its tracks (renamed after the game,
    the .cue/.gdi rewritten to match), or the .iso. A multi-disc game has every
    disc in its one zip, plus an .m3u playlist. Each zip is tested before it is
    kept. Zips are preferred; a game you only have as .chd stays .chd (one file
    per disc, an .m3u beside them), and when you have both the zip-able copy is
    used.

    Writes "_cleanup report.csv" in each system folder (what happened to every
    source file), which Find-MissingGames.ps1 and Get-CoverArt.ps1 read.

.PARAMETER Mode
    Plan  (default) Dry run: decide everything and write
          tools\roms\reports\<system>.csv. Copies nothing.
    Copy  Build the system folder. Refuses if the folder already exists.
          A system with no games in its sources is skipped (no empty folder).
    Add   Add the kept games that are not in the folder yet: new discs in the
          sources, games you acquired. Find-MissingGames.ps1 runs this for the
          games you mark with an X.

.PARAMETER Only
    Systems to do: PS1, PS2, PSP, SAT (Saturn), DC, PCECD (TurboGrafx-CD)
    (comma-separated). Default: all.

.PARAMETER Source
    Another folder or archive to read too, this run only. Needs -Only with one
    system. To read it every time, add it to that system's Sources in $Systems.

.PARAMETER AcquiredPath
    The folder where you put games you acquire from the missing lists, each
    system's in a folder named after it ("PlayStation", "PlayStation 2",
    "Dreamcast"). Remembered for later runs of every script (user environment
    variable ROM_ACQUIRED). Default: Acquired ROMs in your game sets folder (ROM_SETS, default D:\). Several folders: give
    them all (comma-separated, or one string separated by ;).

.PARAMETER DeleteLeftOut
    With -Mode Add: also delete games in the collection that the rules now leave
    out (a category or exclusion you added, or a better version found). Only games
    whose file this run read and left out are deleted. With -Mode Plan: lists them.
    Off unless given.

.PARAMETER QuickAdd
    With -Mode Add: look only in the acquired folder (see -AcquiredPath), not
    in the full sets, so adding doesn't hash every disc you own again.
    Find-MissingGames.ps1 uses this unless given -SearchAllSources.
.PARAMETER Region
    Your preferred region. Default: USA (World and Canada releases count as
    USA). Any No-Intro/Redump region works: Japan, Europe (or PAL), Germany,
    France, Korea... The others follow in the order USA, Japan, Europe (for a
    European country: Europe, USA, Japan).

.PARAMETER RegionOrder
    The whole order of preference, e.g. -RegionOrder Europe,USA,Japan. With
    -Region, that region goes first and this list follows.

.PARAMETER DropPrototypes
    Leave out preproduction discs (betas, prototypes) even when no released
    version exists. By default they are kept only when nothing else exists.

.PARAMETER DropUnlicensed
    Leave out unlicensed discs, marked (Unl).

.PARAMETER DropHomebrew
    Accepted so the same switches work on every script; disc sets here have no
    homebrew to leave out.

.PARAMETER NoZip
    Accepted so the same switches work on every script; disc games are always
    zipped (or kept as .chd).

.PARAMETER DropBoard
    Leave out board, card and casino games (mahjong, pachinko, shogi, chess...).
    Redump has no genres, so all the category switches go by words in the
    title; check "_missing games (skipped).csv" and use -KeepTitle for any game
    wrongly left out.

.PARAMETER DropPuzzle
    Leave out puzzle games (by title words).

.PARAMETER DropQuiz
    Leave out quiz and trivia games (by title words).

.PARAMETER DropRacing
    Leave out racing games (by title words). Kart and combat racers stay.

.PARAMETER DropEducational
    Leave out learning games: Redump's Educational category and title words.

.PARAMETER DropSports
    Leave out sports games (by title words). Arcade and character sports stay.

.PARAMETER DropHardware
    Leave out games that need an accessory to play: a light gun (Zapper, Super
    Scope, Menacer), Power Pad, R.O.B., microphone, camera, buzzers, piano
    keyboard or guitar grip. Light-gun games that also play with a controller
    (Operation Wolf, T2 - The Arcade Game) stay.

.PARAMETER DropMultiPacks
    Accepted so the same switches work on every script (it applies to
    cartridge multi-game carts).

.PARAMETER DropAll
    All the category switches above.

.PARAMETER KeepTitle
    Games never left out for their kind, e.g. -KeepTitle "Typing of the Dead".
    Whole words, case ignored. Added to your exceptions file, so they apply to
    every later run of every script.

.PARAMETER KeepTitleFile
    Your exceptions file: one title per line, # for notes. Default:
    tools\roms\keep-titles.txt. A path you give is remembered
    (ROM_KEEP_TITLES).

.PARAMETER DatPath
    Where the game databases are kept. Remembered for every script
    (ROM_DAT_PATH). Default: tools\roms\dat.

.PARAMETER MaxAgeDays
    Download the databases again once they are older than this. Default: 30.

.PARAMETER RefreshDats
    Download all the databases again now, whatever their age.

.PARAMETER ExtraDat
    Another database to use too, as "SYS=link-or-path" with SYS one of PS1,
    PS2, DC, e.g. -ExtraDat "DC=D:\dats\my-dc.dat". Logiqx XML, or a zip of
    them. Added to your extra-databases file for every later run. It never
    overrides Redump, only identifies discs Redump doesn't know.

.PARAMETER ExtraDatFile
    Your list of extra databases: one "SYS link-or-path" per line. Default:
    tools\roms\extra-dats.txt. A path you give is remembered (ROM_EXTRA_DATS).

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS2 -DropAll
    Dry run for PlayStation 2: read tools\roms\reports\PS2.csv to see what
    would be kept, renamed or left out, and why.

.EXAMPLE
    .\Clean-Discs.ps1 -Only DC -DropAll -Mode Copy
    Build D:\Curated ROMs\Dreamcast.

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS1 -DropAll -Mode Add
    Add new discs you put in D:\Playstation to the existing PlayStation folder.

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS2 -Source "E:\Old PS2 backups" -DropAll
    Plan including an extra folder, this run only.

.NOTES
    Needs 7-Zip (C:\Program Files\7-Zip). Run in Windows PowerShell
    (powershell.exe). Temporary files go to D:\_rom-cleanup-staging\discs and
    are removed afterwards.
#>
param(
    [ValidateSet('Plan', 'Copy', 'Add')][string]$Mode = 'Plan',
    [string[]]$Only = @(), [string[]]$Source = @(), [string[]]$AcquiredPath, [switch]$QuickAdd, [switch]$DeleteLeftOut,
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropPrototypes, [switch]$DropUnlicensed,
    [switch]$DropHomebrew, [switch]$NoZip,   # accepted for the other scripts; nothing to do for discs
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
Set-AcquiredOption $PSBoundParameters
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"
$Staging = Join-Path $WorkRoot 'discs'
if ($QuickAdd) { $Staging = Join-Path $WorkRoot "discs-quick-add-$PID" }
if ($DeleteLeftOut -and $QuickAdd) { throw '-DeleteLeftOut reads the full sets, so it cannot go with -QuickAdd' }
$ReportDir = Join-Path $ToolsRoot 'reports'

$Systems = @(
    @{ Name = 'PS1'; Dat = 'Sony - PlayStation (Redump)';   Out = (Join-Path $CuratedRoot 'PlayStation');   Sources = @(Join-SetsPath 'Playstation') }
    @{ Name = 'PS2'; Dat = 'Sony - PlayStation 2 (Redump)'; Out = (Join-Path $CuratedRoot 'PlayStation 2'); Sources = @(Join-SetsPath 'PS2 ROMs') }
    @{ Name = 'PSP'; Dat = 'Sony - PlayStation Portable (Redump)'; Out = (Join-Path $CuratedRoot 'PlayStation Portable'); Sources = @() }
    @{ Name = 'SAT'; Dat = 'Sega - Saturn (Redump)';        Out = (Join-Path $CuratedRoot 'Saturn');       Sources = @() }
    @{ Name = 'DC';  Dat = 'Sega - Dreamcast (Redump)';     Out = (Join-Path $CuratedRoot 'Dreamcast');    Sources = @(Join-SetsPath 'Dreamcast ROMs') }
    @{ Name = 'PCECD'; Dat = 'NEC - PC Engine CD & TurboGrafx CD (Redump)'; Out = (Join-Path $CuratedRoot 'TurboGrafx-CD'); Sources = @() }
)
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-AcquiredFolder (Split-Path $s.Out -Leaf)) }
# ...and the extra sources in your sources file (tools\roms\sources.txt; Sort-Sources.ps1 adds to it)
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-ExtraSources $s.Name) }
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }
if (-not $Systems.Count) { throw '-Only: use PS1, PS2, PSP, SAT, DC and/or PCECD' }
if ($Source) {
    if ($Systems.Count -ne 1) { throw '-Source needs -Only with one system' }
    foreach ($src in $Source) { if (-not (Test-Path -LiteralPath $src)) { throw "-Source not found: $src" } }
    $Systems[0].Sources = @($Systems[0].Sources) + @($Source)
}
# -QuickAdd (with -Mode Add): read only the acquired folder, not the full sets
if ($QuickAdd) {
    if ($Mode -ne 'Add') { throw '-QuickAdd needs -Mode Add' }
    foreach ($s in $Systems) { $s.Sources = @(Get-AcquiredFolder (Split-Path $s.Out -Leaf)) + @($Source) }
}

if (-not ('DiscCrc' -as [type])) {
    Add-Type -TypeDefinition @'
using System.IO;
public static class DiscCrc {
    static uint[] t;
    public static string OfFile(string path) {
        if (t == null) { t = new uint[256]; for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; t[i] = c; } }
        uint r = 0xFFFFFFFFu; byte[] buf = new byte[1 << 20]; int n;
        using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20)) {
            while ((n = f.Read(buf, 0, buf.Length)) > 0) for (int i = 0; i < n; i++) r = t[(r ^ buf[i]) & 0xFF] ^ (r >> 8);
        }
        return (r ^ 0xFFFFFFFFu).ToString("x8");
    }
}
'@
}

# ------------------------------------------------------------------ helpers

# -DeleteLeftOut: deletes the games in the folder that this run's rules leave out (with -Mode Plan, lists them)
function Remove-LeftOutDiscs ([string]$Out, $Report, [string]$FolderReport) {
    $lo = Get-LeftOutNow $Out $Report
    foreach ($g in $lo.Gone) {
        $rel = Get-RelOut $g.Old.Output $Out
        if ($Mode -eq 'Add') {
            $base = [IO.Path]::ChangeExtension($rel, $null).TrimEnd('.')
            $game = $base -replace '\s*\(Disc \d+\)', ''
            foreach ($f in @($rel, "$game.m3u", "Cover Art\$base.png", "Cover Art\$game.png") | Select-Object -Unique) {
                $p = Join-Path $Out $f
                if ([IO.File]::Exists($p)) { Remove-Item -LiteralPath $p -Force }
            }
        }
        Write-Host "  $(if ($Mode -eq 'Add') { 'deleted' } else { 'would delete' }) $rel ($($g.Now.Reason))"
    }
    Write-Host "  -DeleteLeftOut: $($lo.Gone.Count) disc(s) $(if ($Mode -eq 'Add') { 'deleted' } else { 'would be deleted' })"
    if ($Mode -eq 'Add' -and $lo.Gone.Count) {
        $cols = 'Join', 'Action', 'Reason', 'Source', 'Output', 'NoIntro', 'Region', 'Entry'
        $deleted = @{}
        foreach ($g in $lo.Gone) { $deleted["$($g.Old.Source)|$($g.Old.Output)"] = $g.Now }
        $rows = foreach ($r in (Import-Csv -LiteralPath $FolderReport)) {
            $k = "$($r.Source)|$($r.Output)"
            if ($deleted.ContainsKey($k)) { $n = $deleted[$k] | Select-Object $cols; $n.Source = $r.Source; $n.Output = ''; $n } else { $r }
        }
        @($rows) | Select-Object $cols | Export-Csv -LiteralPath $FolderReport -NoTypeInformation -Encoding UTF8
    }
}

function Get-SafeName ([string]$Name) {
    $n = $Name -replace ':', ' -' -replace '[?*"<>|]', '' -replace '[/\\]', '-' -replace '\s+', ' '
    return $n.Trim().TrimEnd('.')
}

# Files a .cue or .gdi refers to, as full paths
function Get-DescriptorFiles ([string]$Path) {
    $dir = Split-Path $Path -Parent
    $names = foreach ($l in [IO.File]::ReadAllLines($Path)) {
        if ($Path -match '\.cue$') { if ($l -match '^\s*FILE\s+"([^"]+)"' -or $l -match '^\s*FILE\s+(\S+)') { $Matches[1] } }
        elseif ($l -match '^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))') { if ($Matches[1]) { $Matches[1] } else { $Matches[2] } }
    }
    return @($names | ForEach-Object { Join-Path $dir $_ })
}

# Name, size and CRC of each file in an archive (7-Zip listing; no unpacking)
function Get-ArchiveList ([string]$Path) {
    $list = New-Object System.Collections.Generic.List[object]; $name = $null; $size = 0
    foreach ($l in (& $SevenZip l -slt -ba $Path)) {
        if ($l -match '^Path = (.+)$') { $name = $Matches[1]; $size = 0 }
        elseif ($l -match '^Size = (\d+)$') { $size = [long]$Matches[1] }
        elseif ($l -match '^CRC = (\w+)$' -and $name) { $list.Add([pscustomobject]@{ Name = $name; Size = $size; Crc = $Matches[1].ToLower() }) }
    }
    return $list
}

# The game units in a set of source files: archives, .cue/.gdi sets, .chd/.cso (kept as they are), .iso
function Get-Units ([string[]]$Roots) {
    $files = @(foreach ($r in $Roots) { if (Test-Path -LiteralPath $r -PathType Container) { Get-ChildItem -LiteralPath $r -Recurse -File } elseif (Test-Path -LiteralPath $r) { Get-Item -LiteralPath $r } })
    $used = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    foreach ($f in @($files | Where-Object { $_.Extension -match '^\.(cue|gdi)$' })) {
        $tracks = @(Get-DescriptorFiles $f.FullName)
        $missing = @($tracks | Where-Object { -not (Test-Path -LiteralPath $_) })
        if ($missing.Count) { Write-Warning "  $($f.Name): missing $(Split-Path $missing[0] -Leaf); skipped"; continue }
        [void]$used.Add($f.FullName); foreach ($t in $tracks) { [void]$used.Add($t) }
        [pscustomobject]@{ Kind = 'set'; Path = $f.FullName; Files = @($f.FullName) + $tracks }
    }
    foreach ($f in $files) {
        if ($used.Contains($f.FullName)) { continue }
        switch -Regex ($f.Extension.ToLower()) {
            '^\.(zip|7z|rar)$' { if ($f.Name -match '\.part0*(\d+)\.rar$' -and [int]$Matches[1] -ne 1) { break }; [pscustomobject]@{ Kind = 'archive'; Path = $f.FullName; Files = @($f.FullName) } }
            '^\.(chd|cso)$'    { [pscustomobject]@{ Kind = 'chd'; Path = $f.FullName; Files = @($f.FullName) } }
            '^\.(iso|bin|img)$' { [pscustomobject]@{ Kind = 'single'; Path = $f.FullName; Files = @($f.FullName) } }
        }
    }
}

# The Redump database (plus your extra ones): by CRC:size -> games, by title key -> games
function Read-DiscDb ($System) {
    $byCrc = @{}; $byKey = @{}; $all = New-Object System.Collections.Generic.List[object]
    $files = @(Get-ChildItem -LiteralPath $DatDir -Filter "pc - $($System.Dat)*.dat" | Select-Object -First 1) + @(Get-ExtraDatFiles $System.Name)
    foreach ($f in $files) {
        $text = [IO.File]::ReadAllText($f.FullName) -replace '<!DOCTYPE[^>]*>', ''
        try { [xml]$x = $text } catch { Write-Warning "Could not read $($f.Name)"; continue }
        foreach ($g in $x.datafile.game) {
            $name = $g.name
            $regions = if ($name -match '^[^(]*\(([^)]+)\)') { @($Matches[1] -split ',\s*') } else { @() }
            $e = [pscustomobject]@{
                Name = $name; Title = ($name -replace '\s*\(.*$', '').Trim(); Regions = $regions
                Disc = $(if ($name -match '\(Disc (\d+)\)') { [int]$Matches[1] } else { 0 })
                Release = ($name -replace '\s*\(Disc \d+\)', '')          # the same for every disc of one release
                Category = $(if ("$($g.category)") { "$($g.category)" } else { 'Games' })
                Revision = $(if ($name -match '\(Rev (\d+)\)') { [int]$Matches[1] } else { 0 })
                Tracks = @($g.rom | Where-Object { $_.name -notmatch '\.(cue|gdi)$' }).Count
            }
            $all.Add($e)
            foreach ($rom in @($g.rom)) {
                if (-not $rom.crc) { continue }
                $k = "$($rom.crc.ToLower()):$($rom.size)"
                if (-not $byCrc.ContainsKey($k)) { $byCrc[$k] = New-Object System.Collections.Generic.List[object] }
                $byCrc[$k].Add($e)
            }
            $key = ConvertTo-Key $e.Title
            if (-not $byKey.ContainsKey($key)) { $byKey[$key] = New-Object System.Collections.Generic.List[object] }
            $byKey[$key].Add($e)
        }
    }
    return @{ ByCrc = $byCrc; ByKey = $byKey; All = $all }
}

# Which Redump entry a unit is: by track checksums (most matching tracks wins), else by name
function Find-Entry ($Db, $Unit) {
    $sums = @()
    switch ($Unit.Kind) {
        'archive' { $sums = @(Get-ArchiveList $Unit.Path | ForEach-Object { "$($_.Crc):$($_.Size)" }) }
        'chd'     { }
        default   { $sums = @($Unit.Files | ForEach-Object { "{0}:{1}" -f [DiscCrc]::OfFile($_), (Get-Item -LiteralPath $_).Length }) }
    }
    $score = @{}
    foreach ($s in $sums) { if ($Db.ByCrc.ContainsKey($s)) { foreach ($e in $Db.ByCrc[$s]) { $score[$e.Name] = 1 + [int]$score[$e.Name] } } }
    if ($score.Count) {
        $best = @($score.Keys | Sort-Object { - $score[$_] }, { $_ })[0]
        return @(@($Db.All | Where-Object { $_.Name -eq $best })[0], 'checksum')
    }
    # by name: same title, then the same region and disc
    $base = [IO.Path]::GetFileNameWithoutExtension($Unit.Path)
    $cands = $Db.ByKey[(ConvertTo-Key ($base -replace '\s*\(.*$', ''))]
    if ($cands) {
        $disc = if ($base -match '\(Disc (\d+)\)') { [int]$Matches[1] } else { 0 }
        $pick = @($cands | Sort-Object { $_.Disc -ne $disc }, { -not ($base -like "*$(($_.Regions -join ', '))*") }, { $_.Name })[0]
        return @($pick, 'name')
    }
    return @($null, 'unknown')
}

# Region shown in a name: none for your first region choice
function Get-RegionTag ($Regions) {
    if (-not @($Regions).Count -or (Test-RegionToken @($Regions) $RegionOrder[0])) { return '' }
    $pal = @($Regions | Where-Object { $_ -match "^($PalCountries)$" })
    if ($pal.Count -eq @($Regions).Count) { if ($pal -contains 'Europe') { return 'Europe' } else { return $pal[0] } }
    if ($Regions -match '^(USA|World|Canada)$') { return 'USA' }
    return ($Regions -join ', ')
}

# ------------------------------------------------------------------ one system
function Invoke-System ($System) {
    Write-Host "`n=== $($System.Name)" -ForegroundColor Cyan
    Update-Dats
    $db = Read-DiscDb $System
    if (-not $db.All.Count) { Write-Warning "No database for $($System.Name)"; return }
    $roots = @($System.Sources | Where-Object { Test-Path -LiteralPath $_ })
    $units = @(Get-Units $roots)
    Write-Host "  $($units.Count) games found in $($roots.Count) source(s)"

    $cands = New-Object System.Collections.Generic.List[object]
    $report = New-Object System.Collections.Generic.List[object]
    $i = 0
    foreach ($u in $units) {
        $i++; if ($i % 25 -eq 0) { Write-Host "  identifying $i of $($units.Count)..." }
        try { $e, $how = Find-Entry $db $u } catch { Write-Warning "  $($u.Path): $($_.Exception.Message)"; continue }
        $cands.Add([pscustomobject]@{ Unit = $u; Entry = $e; How = $how })
    }

    # Unknown discs (not in Redump): kept under a cleaned file name
    $groups = @{}
    foreach ($c in $cands) {
        $title = if ($c.Entry) { $c.Entry.Title } else { [IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '' }
        $k = ConvertTo-Key $title
        if (-not $groups.ContainsKey($k)) { $groups[$k] = New-Object System.Collections.Generic.List[object] }
        $groups[$k].Add($c)
    }
    $noGenres = @{ ByName = @{}; ByKey = @{} }
    $kept = New-Object System.Collections.Generic.List[object]
    $drop = { param($c, $why) $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = $why; Source = $c.Unit.Path; Output = ''; NoIntro = $(if ($c.Entry) { $c.Entry.Name } else { '' }); Region = $(if ($c.Entry) { $c.Entry.Regions -join ', ' } else { '' }); Entry = '' }) }
    foreach ($k in $groups.Keys) {
        $list = $groups[$k].ToArray()
        $ok = @()
        foreach ($c in $list) {
            $e = $c.Entry
            $title = if ($e) { $e.Title } else { [IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '' }
            if ($e -and $e.Category -notin 'Games', 'Educational', 'Preproduction') { & $drop $c "not a game ($($e.Category))"; continue }
            if ($e -and $DropUnlicensed -and $e.Name -match '\(Unl\)') { & $drop $c 'unlicensed (-DropUnlicensed)'; continue }
            if ($e -and $e.Category -eq 'Preproduction' -and $DropPrototypes) { & $drop $c 'prototype (-DropPrototypes)'; continue }
            if ($e -and $e.Category -eq 'Educational' -and $DropCategories -contains 'Educational' -and -not ($title -match $NotBoardWords)) { & $drop $c 'educational (Redump category)'; continue }
            $why = Get-BoardReason $noGenres @() $title
            if ($why) { & $drop $c "left out ($why)"; continue }
            $ok += $c
        }
        if (-not $ok.Count) { continue }
        # released before preproduction, then region, revision, checksum-identified, name
        $rank = { param($c) if ($c.Entry) { Get-RegionIndex @($c.Entry.Regions) } else { 99 } }
        $best = @($ok | Sort-Object { $_.Entry -and $_.Entry.Category -eq 'Preproduction' }, { & $rank $_ }, { if ($_.Entry) { - $_.Entry.Revision } else { 0 } }, { $_.How -ne 'checksum' }, { $_.Unit.Path })[0]
        $release = if ($best.Entry) { $best.Entry.Release } else { $null }
        $seenDisc = @{}
        foreach ($c in @($ok | Sort-Object { $_.How -ne 'checksum' }, { $_.Unit.Kind -eq 'chd' }, { $_.Unit.Path })) {
            $same = if ($release) { $c.Entry -and $c.Entry.Release -eq $release } else { $c -eq $best }
            if (-not $same) { & $drop $c "other version of $(if ($best.Entry) { $best.Entry.Name } else { Split-Path $best.Unit.Path -Leaf })"; continue }
            $d = if ($c.Entry) { $c.Entry.Disc } else { 0 }
            if ($seenDisc.ContainsKey($d)) { & $drop $c "another copy of $(Split-Path $seenDisc[$d] -Leaf)"; continue }
            $seenDisc[$d] = $c.Unit.Path
            $kept.Add($c)
        }
    }

    # Names: one zip per game, holding every disc
    $out = $System.Out
    foreach ($c in $kept) {
        $e = $c.Entry
        if ($e) {
            $tags = @(); $r = Get-RegionTag $e.Regions; if ($r) { $tags += $r }
            if ($e.Category -eq 'Preproduction') { $tags += $(if ($e.Name -match '\((Beta|Demo|Sample)') { $Matches[1] } else { 'Prototype' }) }
            if ($e.Revision) { $tags += "Rev $($e.Revision)" }
            $c | Add-Member NoteProperty Game (Get-SafeName ((Format-Title $e.Title) + $(if ($tags) { ' (' + ($tags -join ') (') + ')' } else { '' })))
            $c | Add-Member NoteProperty Base ($c.Game + $(if ($e.Disc) { " (Disc $($e.Disc))" } else { '' }))
        } else {
            $c | Add-Member NoteProperty Game (Get-SafeName (Format-Title ([IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '')))
            $c | Add-Member NoteProperty Base $c.Game
        }
    }
    # A zip per game (preferred); a game you only have as .chd (or .cso) stays as it is, one file per disc
    foreach ($g in @($kept | Group-Object Game)) {
        $chd = -not @($g.Group | Where-Object { $_.Unit.Kind -ne 'chd' }).Count
        foreach ($c in $g.Group) { $c | Add-Member NoteProperty Output $(if ($chd) { Join-Path $out ($c.Base + [IO.Path]::GetExtension($c.Unit.Path).ToLower()) } else { Join-Path $out ($c.Game + '.zip') }) }
    }
    foreach ($c in $kept) {
        $e = $c.Entry
        $report.Add([pscustomobject]@{ Join = ''; Action = 'kept'; Reason = $(if ($c.How -eq 'name') { 'identified by name' } elseif (-not $e) { 'not in Redump' } else { '' })
            Source = $c.Unit.Path; Output = $c.Output; NoIntro = $(if ($e) { $e.Name } else { '' }); Region = $(if ($e) { $e.Regions -join ', ' } else { '' }); Entry = '' })
    }
    $games = @($kept | Group-Object Game)
    Write-Host ("  kept {0} games ({1} discs), dropped {2}; identified by checksum {3}, by name {4}, unknown {5}" -f $games.Count, $kept.Count,
        @($report | Where-Object Action -eq 'dropped').Count, @($cands | Where-Object How -eq 'checksum').Count, @($cands | Where-Object How -eq 'name').Count, @($cands | Where-Object How -eq 'unknown').Count)

    $null = [IO.Directory]::CreateDirectory($ReportDir)
    $rows = @($report | Sort-Object Action, Output, Source)
    $rows | Export-Csv -LiteralPath (Join-Path $ReportDir "$($System.Name).csv") -NoTypeInformation -Encoding UTF8
    $folderReport = Join-Path $out '_cleanup report.csv'
    if ($DeleteLeftOut -and $Mode -in 'Plan', 'Add' -and (Test-Path -LiteralPath $folderReport)) { Remove-LeftOutDiscs $out $report $folderReport }
    if ($Mode -eq 'Plan') { Write-Host "  plan: $(Join-Path $ReportDir "$($System.Name).csv")"; return }

    if ($Mode -eq 'Copy' -and -not $kept.Count) { Write-Host "  nothing to copy: no games found in its sources, so $out was not created" -ForegroundColor Yellow; return }
    $null = [IO.Directory]::CreateDirectory($out)
    $todo = @($games | Where-Object { @($_.Group | Where-Object { -not (Test-Path -LiteralPath $_.Output) }).Count })
    if ($Mode -eq 'Add' -and (Test-Path -LiteralPath $folderReport)) {
        # a game the collection already has in another version (region, revision) is not added again
        $haveFiles = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
        $haveKeys = New-Object System.Collections.Generic.HashSet[string]
        foreach ($r in (Import-Csv -LiteralPath $folderReport | Where-Object { $_.Action -like 'kept*' -and $_.Output })) {
            [void]$haveFiles.Add($r.Output); [void]$haveKeys.Add((ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($r.Output) -replace '\s*\(.*$', '')))
        }
        $todo = @($todo | Where-Object {
            $g = $_
            $other = $haveKeys.Contains((ConvertTo-Key ($g.Name -replace '\s*\(.*$', ''))) -and -not @($g.Group | Where-Object { $haveFiles.Contains($_.Output) }).Count
            if ($other) { foreach ($r in $rows) { if (@($g.Group | ForEach-Object { $_.Output }) -contains $r.Output) { $r.Action = 'dropped'; $r.Reason = 'you have another version of this game' } } }
            -not $other
        })
        $rows = @($rows | Where-Object { $_.Action -ne 'dropped' -or $_.Reason -ne 'you have another version of this game' })
    }
    if ($Mode -eq 'Add') { Write-Host "  adding $($todo.Count) not in the folder yet" }
    $n = 0
    foreach ($g in $todo) {
        $n++; Write-Host "  [$n/$($todo.Count)] $($g.Name)"
        $discs = @($g.Group | Sort-Object { if ($_.Entry) { $_.Entry.Disc } else { 0 } })
        try {
            if ($discs[0].Output -match '\.(chd|cso)$') {
                foreach ($c in $discs) { if (-not (Test-Path -LiteralPath $c.Output)) { Copy-Item -LiteralPath $c.Unit.Path -Destination "$($c.Output).part"; Move-Item -LiteralPath "$($c.Output).part" -Destination $c.Output } }
                if ($discs.Count -gt 1) { [IO.File]::WriteAllLines((Join-Path $out "$($g.Name).m3u"), [string[]]@($discs | ForEach-Object { Split-Path $_.Output -Leaf })) }
            } else { New-GameZip $discs[0].Output $discs }
        } catch {
            Write-Warning "  $($g.Name): $($_.Exception.Message)"
            $outs = @($discs | ForEach-Object { $_.Output })
            foreach ($r in $rows) { if ($outs -contains $r.Output) { $r.Action = 'failed'; $r.Reason = $_.Exception.Message } }
        }
    }
    if ($Mode -eq 'Add' -and (Test-Path -LiteralPath $folderReport)) {
        $srcs = New-Object System.Collections.Generic.HashSet[string]; foreach ($r in $rows) { [void]$srcs.Add($r.Source) }
        $rows = @(@(Import-Csv -LiteralPath $folderReport | Where-Object { -not $srcs.Contains($_.Source) }) + $rows | Sort-Object Action, Output, Source)
    }
    $rows | Export-Csv -LiteralPath $folderReport -NoTypeInformation -Encoding UTF8
}

# Puts one disc's files in $Dir, named after it (descriptor rewritten to match). Returns the file to load.
function Add-DiscFiles ($c, [string]$Dir, [string]$Work) {
    $unit = $c.Unit
    if ($unit.Kind -eq 'archive') {
        $x = Join-Path $Work ('x' + [guid]::NewGuid().ToString('n').Substring(0, 6))
        & $SevenZip x $unit.Path "-o$x" -y -bso0 -bsp0
        if ($LASTEXITCODE) { throw "7-Zip could not unpack $(Split-Path $unit.Path -Leaf)" }
        $inner = @(Get-Units @($x) | Where-Object { $_.Kind -ne 'archive' } | Sort-Object { $_.Kind -ne 'set' })
        if (-not $inner.Count) { throw "no disc image inside $(Split-Path $unit.Path -Leaf)" }
        $unit = $inner[0]
    }
    $first = $unit.Files[0]
    if ($unit.Kind -ne 'set') {
        $name = $c.Base + [IO.Path]::GetExtension($first).ToLower()
        Copy-Item -LiteralPath $first -Destination (Join-Path $Dir $name)
        return $name
    }
    $tracks = @($unit.Files | Select-Object -Skip 1)
    $map = @{}; $t = 0
    foreach ($f in $tracks) {
        $t++
        $newName = if ($tracks.Count -eq 1) { $c.Base + [IO.Path]::GetExtension($f) } else { '{0} (Track {1:D2}){2}' -f $c.Base, $t, [IO.Path]::GetExtension($f) }
        $map[(Split-Path $f -Leaf)] = $newName
        Copy-Item -LiteralPath $f -Destination (Join-Path $Dir $newName)
    }
    $text = [IO.File]::ReadAllText($first)
    foreach ($old in $map.Keys) {
        $new = $map[$old]
        if ($first -match '\.gdi$') { $text = [regex]::Replace($text, '(?m)(^\s*\d+\s+\d+\s+\d+\s+\d+\s+)(?:"' + [regex]::Escape($old) + '"|' + [regex]::Escape($old) + ')(?=\s)', ('${1}"' + $new.Replace('$', '$$') + '"')) }
        else { $text = [regex]::Replace($text, '(?m)(^\s*FILE\s+)(?:"' + [regex]::Escape($old) + '"|' + [regex]::Escape($old) + ')(?=\s)', ('${1}"' + $new.Replace('$', '$$') + '"')) }
    }
    $name = $c.Base + [IO.Path]::GetExtension($first).ToLower()
    [IO.File]::WriteAllText((Join-Path $Dir $name), $text)
    return $name
}

# One zip with all of a game's discs (and an .m3u when there are several), checked before it is kept
function New-GameZip ([string]$Zip, $Discs) {
    if (-not (Test-Path $SevenZip)) { throw '7-Zip is needed' }
    $work = Join-Path $Staging ([guid]::NewGuid().ToString('n').Substring(0, 8))
    $pack = Join-Path $work 'pack'
    $null = [IO.Directory]::CreateDirectory($pack)
    try {
        $load = @(foreach ($c in $Discs) { Add-DiscFiles $c $pack $work })
        if ($load.Count -gt 1) { [IO.File]::WriteAllLines((Join-Path $pack ([IO.Path]::GetFileNameWithoutExtension($Zip) + '.m3u')), [string[]]$load) }
        $part = "$Zip.part"
        if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part }
        & $SevenZip a -tzip -mx=5 $part "$pack\*" -bso0 -bsp0
        if ($LASTEXITCODE) { throw '7-Zip could not write the zip' }
        & $SevenZip t $part -bso0 -bsp0
        if ($LASTEXITCODE) { Remove-Item -LiteralPath $part; throw 'the new zip failed its test' }
        Move-Item -LiteralPath $part -Destination $Zip
    } finally { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
}

# ------------------------------------------------------------------ main
if ($Mode -eq 'Copy') { foreach ($s in $Systems) { if (Test-Path -LiteralPath $s.Out) { throw "$($s.Out) already exists. Remove it first, or use -Mode Add." } } }
if ($Mode -eq 'Add') { $Systems = @($Systems | Where-Object { Test-Path -LiteralPath (Join-Path $_.Out '_cleanup report.csv') }) }
foreach ($s in $Systems) { $null = [IO.Directory]::CreateDirectory((Join-Path $AcquiredRoot (Split-Path $s.Out -Leaf))) }
foreach ($s in $Systems) { Invoke-System $s }
if ($Mode -ne 'Plan' -and (Test-Path -LiteralPath $Staging)) { Remove-Item -LiteralPath $Staging -Recurse -Force }
