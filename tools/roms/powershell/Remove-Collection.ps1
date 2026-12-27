#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Wipes a collection made by these scripts, to start fresh, removing only
    what the scripts made and nothing else.

.DESCRIPTION
    For each system folder in the target that has a "_cleanup report.csv"
    (the mark of a folder these scripts built), it deletes:

      - the games listed in that report (the zips, .chd files and the like),
        and the .m3u playlists of disc games;
      - the pictures in "Cover Art" named after those games, and its
        "_cover art report.csv";
      - "_cleanup report.csv", "_missing games.csv",
        "_missing games (skipped).csv" and the progress files
        "_missing games history.csv" and "_acquired games.csv", and
        "_export picks.csv" (the games you picked for exports);
      - the ROM hacks Add-RomHacks.ps1 patched into the folder (listed in
        its "_hacks.csv"), their cover art, and "_hacks.csv";

    then removes folders left empty ("Hacks", "Cover Art", the system folder).
    Anything else (files you added yourself, folders of other tools) is left
    where it is and listed, so you can see why a folder was not removed.
    Folders without a "_cleanup report.csv" are never touched.

    Before deleting it shows what it would remove and asks you to type YES,
    unless you give -Force. -Plan only shows it.

    Your original ROM sets, <acquired folder>, the databases, your exceptions
    and settings files are never touched. With -Workspaces it also removes the
    sorted views Sort-Sources.ps1 made (the _rom-workspace folders recorded in
    your sources file, which hold links to your files, not the files) and
    forgets them as sources.

.PARAMETER Target
    The collection to wipe. Default: your target (the window's choice, or
    ROM_TARGET); none chosen: nothing is done. A whole drive is refused.

.PARAMETER Only
    Wipe only these systems' folders: NES, SNES, GB, GBC, GBA,
    MD (Mega Drive / Genesis), N64, PCE, WSC, NDS, 3DS, LYNX, A2600, A5200, GG, SMS, SG1000, A7800, COLECO, INTV, VECTREX, CHANF, POKEMINI, C64, VB, NGP, PS1, PS2, PSP, SAT, DC, PCECD, SCD, ARCADE. Default: every system folder made by these scripts.

.PARAMETER Plan
    Only show what would be deleted.

.PARAMETER Force
    Delete without asking (the GUI asks first, then uses this).

.PARAMETER NoRewind
    Really delete the files, to free their space. Otherwise they are moved
    aside, and Rewind-Collection.ps1 puts them back.

.PARAMETER Workspaces
    Also remove the Sort-Sources.ps1 workspaces and forget them as sources.

.EXAMPLE
    .\Remove-Collection.ps1 -Plan
    See what a wipe of <target> would delete.

.EXAMPLE
    .\Remove-Collection.ps1 -Only N64,PCE
    Wipe the Nintendo 64 and TurboGrafx-16 folders (asks first), e.g. to build
    them again with other rules.

.EXAMPLE
    .\Remove-Collection.ps1 -Target "E:\Test collection" -Force
    Wipe a test collection without asking.
#>
param(
    [string]$Target,
    [string[]]$Only = @(),
    [switch]$Plan, [switch]$Force, [switch]$NoRewind, [switch]$Workspaces
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$Target = Assert-Target $Target   # stops when none is chosen; never a whole drive
$Folders = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; A5200 = 'Atari 5200'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; VECTREX = 'Vectrex'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; SCD = 'Sega CD'; ARCADE = 'Arcade' }
$Only = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
foreach ($o in $Only) { if (-not $Folders.Contains($o)) { throw "-Only: unknown system '$o'. Use: $($Folders.Keys -join ', ')" } }
if (-not (Test-Path -LiteralPath $Target)) { Write-Host "Nothing to wipe: $Target does not exist."; return }

function Join-Rel ([string]$A, [string]$B) { if ($A) { Join-Path $A $B } else { $B } }

$ourFiles = '_cleanup report.csv', '_missing games.csv', '_missing games (skipped).csv', '_missing games history.csv', '_acquired games.csv', '_export picks.csv', '_export always.csv',
    '_hacks.csv'
$delete = New-Object System.Collections.Generic.List[string]
$systems = @()
foreach ($dir in @(Get-ChildItem -LiteralPath $Target -Directory)) {
    $report = Join-Path $dir.FullName '_cleanup report.csv'
    if (-not (Test-Path -LiteralPath $report)) { continue }
    $sys = @($Folders.Keys | Where-Object { $Folders[$_] -eq $dir.Name })[0]
    if ($Only.Count -and $Only -notcontains $sys) { continue }
    $systems += $dir
    $root = $dir.FullName + '\'
    $games = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    foreach ($r in (Import-Csv -LiteralPath $report)) {
        if ($r.Action -notlike 'kept*' -or -not $r.Output) { continue }
        # the report may hold paths from before the folder was moved: use the part inside the system folder
        $rel = if ($r.Output.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { $r.Output.Substring($root.Length) } else {
            $parts = @($r.Output -split '[\\/]')
            $at = [array]::LastIndexOf([string[]]@($parts | ForEach-Object { $_.ToLower() }), $dir.Name.ToLower())
            if ($at -ge 0 -and $at -lt $parts.Count - 1) { $parts[($at + 1)..($parts.Count - 1)] -join '\' }   # e.g. Arcade\FBNeo\sf2.zip
            else {
                $leaf = Split-Path $r.Output -Leaf; $sub = Split-Path (Split-Path $r.Output -Parent) -Leaf
                if ($sub -eq 'Hacks') { "Hacks\$leaf" } else { $leaf } } }
        $path = Join-Path $dir.FullName $rel
        if ((Test-Path -LiteralPath $path -PathType Leaf) -and $games.Add($path)) { $delete.Add($path) }
        $base = [IO.Path]::GetFileNameWithoutExtension($rel)
        $folder = Split-Path $rel -Parent
        foreach ($name in @($base, ($base -replace '\s*\(Disc \d+\)', ''))) {
            $pic = Join-Path $dir.FullName (Join-Path 'Cover Art' (Join-Rel $folder "$name.png"))
            if ((Test-Path -LiteralPath $pic) -and $games.Add($pic)) { $delete.Add($pic) }
            $m3u = Join-Path $dir.FullName "$name.m3u"
            if ((Test-Path -LiteralPath $m3u) -and $games.Add($m3u)) { $delete.Add($m3u) }
            if ($folder) {   # the arcade's: Arcade\<emulator>\Cover Art
                $pic = Join-Path $dir.FullName (Join-Path $folder "Cover Art\$name.png")
                if ((Test-Path -LiteralPath $pic) -and $games.Add($pic)) { $delete.Add($pic) }
            }
        }
    }
    # the ROM hacks Add-RomHacks.ps1 patched into the folder (listed in its _hacks.csv), and their cover art
    $hackList = Join-Path $dir.FullName '_hacks.csv'
    if (Test-Path -LiteralPath $hackList) {
        foreach ($h in @(Import-Csv -LiteralPath $hackList)) {
            if (-not $h.File) { continue }
            if ($h.File.Contains('/')) {   # an MSU-1 hack's own folder: the game and its audio
                $own = Join-Path $dir.FullName ($h.File.Split('/')[0])
                if (Test-Path -LiteralPath $own -PathType Container) { foreach ($x in @(Get-ChildItem -LiteralPath $own -Recurse -File -Force)) { if ($games.Add($x.FullName)) { $delete.Add($x.FullName) } } }
            }
            foreach ($f in @((Join-Path $dir.FullName ($h.File -replace '/', '\')), (Join-Path $dir.FullName "Cover Art\$([IO.Path]::GetFileNameWithoutExtension($h.File)).png"))) {
                if ((Test-Path -LiteralPath $f -PathType Leaf) -and $games.Add($f)) { $delete.Add($f) }
            }
        }
    }
    $artReports = @('Cover Art', 'FBNeo\Cover Art', 'MAME 2003-Plus\Cover Art') | ForEach-Object { Join-Path $dir.FullName "$_\_cover art report.csv" }
    $devicePicks = @(Get-ChildItem -LiteralPath $dir.FullName -Filter '_export *.csv' -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^_export (picks|always) \(.+\)\.csv$' } | ForEach-Object { $_.FullName })   # each device's picks
    foreach ($f in @($ourFiles | ForEach-Object { Join-Path $dir.FullName $_ }) + $artReports + $devicePicks) {
        if ((Test-Path -LiteralPath $f) -and $games.Add($f)) { $delete.Add($f) }
    }
}

$wsDirs = @()
if ($Workspaces) {
    $wsDirs = @(Get-SourceList | ForEach-Object { if ($_.Where -match '^(.*\\_rom-workspace)\\') { $Matches[1] } } | Sort-Object -Unique | Where-Object { Test-Path -LiteralPath $_ })
}

if (-not $systems.Count -and -not $wsDirs.Count) { Write-Host "Nothing to wipe in $Target (no system folders made by these scripts$(if ($Only.Count) { " among $($Only -join ', ')" }))."; return }
$bytes = 0; foreach ($f in $delete) { $bytes += (Get-Item -LiteralPath $f).Length }
Write-Host "Wipe of $Target" -ForegroundColor Cyan
foreach ($d in $systems) {
    $n = @($delete | Where-Object { $_.StartsWith($d.FullName + '\', [StringComparison]::OrdinalIgnoreCase) }).Count
    $other = @(Get-ChildItem -LiteralPath $d.FullName -Recurse -File | Where-Object { -not $delete.Contains($_.FullName) })
    Write-Host ("  {0,-18} {1,6} files to delete{2}" -f $d.Name, $n, $(if ($other.Count) { "; $($other.Count) other files will be left" } else { '' }))
}
Write-Host ("  {0:N1} MB in all" -f ($bytes / 1MB))
foreach ($w in $wsDirs) { Write-Host "  Workspace (links to your files): $w" }
if ($Plan) { Write-Host "`n-Plan: nothing was deleted." -ForegroundColor Gray; return }
if (-not $Force) {
    $answer = Read-Host "Type YES to delete these files"
    if ($answer -cne 'YES') { Write-Host 'Nothing was deleted.'; return }
}

foreach ($f in $delete) { if ($NoRewind) { Remove-Item -LiteralPath $f -Force } else { Remove-CollectionFile $f } }
foreach ($d in $systems) {
    # empty folders, deepest first
    foreach ($sub in @(Get-ChildItem -LiteralPath $d.FullName -Recurse -Directory | Sort-Object { $_.FullName.Length } -Descending)) {
        if (-not @(Get-ChildItem -LiteralPath $sub.FullName -Force).Count) { Remove-Item -LiteralPath $sub.FullName }
    }
    if (-not @(Get-ChildItem -LiteralPath $d.FullName -Force).Count) { Remove-Item -LiteralPath $d.FullName }
    else {
        Write-Host "  $($d.Name) kept: it holds files these scripts did not make:" -ForegroundColor Yellow
        Get-ChildItem -LiteralPath $d.FullName -Recurse -File | Select-Object -First 10 | ForEach-Object { Write-Host "    $($_.FullName)" -ForegroundColor Yellow }
    }
}
foreach ($w in $wsDirs) { Remove-Item -LiteralPath $w -Recurse -Force; Write-Host "  Removed workspace $w" }
if ($wsDirs.Count) { Set-SourceList @(Get-SourceList | Where-Object { $e = $_; -not @($wsDirs | Where-Object { $e.Where.StartsWith($_ + '\', [StringComparison]::OrdinalIgnoreCase) }).Count }) }
if ($NoRewind) { Write-Host "Deleted $($delete.Count) files." -ForegroundColor Green }
else { Write-Host "$($delete.Count) files are gone from the collection. They are kept in $([RomRewind]::Home($Target)), so they take their space until you clear it (Rewind-Collection.ps1 -Clear)." -ForegroundColor Green }
