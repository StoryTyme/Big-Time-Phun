#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Copies a curated ROM collection to a device's SD card (or any drive), or
    for RetroArch, RetroPie or Batocera, in the folders that device expects.

.DESCRIPTION
    Reads a collection laid out like D:\Curated ROMs (one folder per system:
    NES, SNES, Game Boy, Game Boy Color, Game Boy Advance, Mega Drive (Genesis),
    Nintendo 64, TurboGrafx-16, WonderSwan Color, Nintendo DS, Atari Lynx,
    PlayStation, PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD) and writes it to -Destination in the layout
    of -Device. Systems not built yet are skipped.

    Onion   (Onion OS on the Miyoo Mini / Mini Plus)
            Roms\FC, Roms\SFC, Roms\GB, Roms\GBC, Roms\GBA, Roms\MD,
            Roms\THIRTYTWOX (32X games, split out of the Mega Drive folder),
            Roms\PCE, Roms\SGFX (SuperGrafx games, split out of TurboGrafx-16),
            Roms\WS (WonderSwan and Color), Roms\NDS (Nintendo DS, DraStic),
            Roms\LYNX (Atari Lynx), Roms\PS and Roms\PCECD (TurboGrafx-CD; put
            syscard3.pce in BIOS). ROMs stay zipped: Onion's emulators read .zip. Cover
            art goes to Roms\<system>\Imgs\<game>.png, where Onion shows it.
            PlayStation games are unpacked (see DISC GAMES). Nintendo 64,
            PlayStation 2, PSP, Saturn and Dreamcast are skipped: Onion has no
            emulator for them.

    Pocket  (Analogue Pocket, openFPGA cores)
            Assets\nes\common, Assets\snes\common, Assets\gb\common,
            Assets\gbc\common, Assets\gba\common, Assets\genesis\common,
            Assets\pce\common (agg23's PC Engine core), Assets\wonderswan\common
            (agg23's WonderSwan core).
            ROMs are unzipped, because the cores load plain ROM files.
            Mega Drive .smd files are converted to plain .bin, PC Engine copier
            headers are removed, and SuperGrafx games get the .sgx extension
            the core needs. 32X, Nintendo 64, Nintendo DS and disc games are
            skipped (no core for them is assumed), and so is cover art (the
            Pocket does not use it). Install the cores themselves, the GBA
            core's gba_bios.bin and the WonderSwan core's bw.rom and color.rom
            (both needed), separately.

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

    DISC GAMES (Onion PlayStation; RetroArch, RetroPie and Batocera)
            Emulators don't read zipped discs, so each game is unpacked: one
            .chd per disc when chdman.exe is found (on PATH or in
            tools\roms\bin), plus an .m3u for a multi-disc game; otherwise a
            folder per game holding its .cue/.bin or .gdi files and .m3u.
            PS2 and PSP .iso files are copied out as they are.

    Nothing at the destination is ever deleted. Files already there are
    skipped, so running it again only copies what is new (see -Force). The
    destination's free space is checked before anything is copied.

.PARAMETER Destination
    The root of the device's SD card or drive, e.g. E:\ . Required.

.PARAMETER Device
    The layout to write: Onion, Pocket, RetroArch, RetroPie or Batocera.
    Required.

.PARAMETER RetroArchPath
    With -Device RetroArch: the folder as RetroArch will see it, when that is
    not -Destination (the paths written into the playlists). For a card used
    by Android, e.g. /storage/emulated/0/RetroArch. Default: -Destination.

.PARAMETER Source
    The collection to copy from. Default: D:\Curated ROMs.

.PARAMETER Only
    Systems to copy: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), 32X, WSC, NDS, LYNX (Atari Lynx), PSP, N64,
    PCE, SGX (SuperGrafx), PS1, PS2, SAT (Saturn), DC, PCECD (TurboGrafx-CD). Default: all. (Onion and the Pocket run no
    PS2, PSP, Saturn or Dreamcast games; they are skipped there.)
    Example: -Only GBA,SNES

.PARAMETER NoHacks
    Leave out the "Hacks" folders.

.PARAMETER AllGames
    Copy every game, also where a system's "_export picks.csv" (the games you
    picked in the window with Pick games...) leaves some out. Without it, a
    system with picks exports only the games ticked there.

.PARAMETER NoArt
    Do not copy cover art (Onion, RetroArch).

.PARAMETER Force
    Overwrite files already at the destination.

.PARAMETER Plan
    Only report what would be copied, how much space it needs and how much is
    free. Copies nothing.

.EXAMPLE
    .\Export-Roms.ps1 -Destination E:\ -Device Onion -Plan
    See what would go onto the Miyoo Mini card in E:.

.EXAMPLE
    .\Export-Roms.ps1 -Destination F:\ -Device Pocket -Only GB,GBC,GBA
    Put the Game Boy games, unzipped, onto the Pocket card in F:.

.EXAMPLE
    .\Export-Roms.ps1 -Destination "$env:APPDATA\RetroArch" -Device RetroArch
    Everything into RetroArch on this PC, with playlists and box art.
#>
param(
    [Parameter(Mandatory = $true)][string]$Destination,
    [Parameter(Mandatory = $true)][ValidateSet('Onion', 'Pocket', 'RetroArch', 'RetroPie', 'Batocera')][string]$Device,
    [string]$RetroArchPath,
    [string]$Source = $(if ($env:ROM_TARGET) { $env:ROM_TARGET } else { 'D:\Curated ROMs' }),
    [string[]]$Only = @(),
    [switch]$NoHacks, [switch]$AllGames, [switch]$NoArt, [switch]$Force, [switch]$Plan
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"   # Read-ExportPicks, Import-AnyCsv
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"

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
    @{ Name = '32X';  Source = 'Mega Drive';       Onion = 'Roms\THIRTYTWOX'; Pocket = $null;                  Filter = { $_.Name -match '\(32X\)' }
       Playlist = 'Sega - 32X'; RetroPie = 'sega32x'; Batocera = 'sega32x' }
    @{ Name = 'N64';  Source = 'Nintendo 64';      Onion = $null;             Pocket = $null
       Playlist = 'Nintendo - Nintendo 64'; RetroPie = 'n64'; Batocera = 'n64' }
    @{ Name = 'PCE';  Source = 'TurboGrafx-16';    Onion = 'Roms\PCE';        Pocket = 'Assets\pce\common'; Filter = { $_.Name -notmatch '\(SuperGrafx\)' }
       Playlist = 'NEC - PC Engine - TurboGrafx 16'; RetroPie = 'pcengine'; Batocera = 'pcengine' }
    @{ Name = 'SGX';  Source = 'TurboGrafx-16';    Onion = 'Roms\SGFX';       Pocket = 'Assets\pce\common'; Filter = { $_.Name -match '\(SuperGrafx\)' }
       Playlist = 'NEC - PC Engine SuperGrafx'; RetroPie = 'pcengine'; Batocera = 'supergrafx' }
    @{ Name = 'WSC';  Source = 'WonderSwan Color'; Onion = 'Roms\WS';         Pocket = 'Assets\wonderswan\common'
       Playlist = 'Bandai - WonderSwan Color'; RetroPie = 'wonderswancolor'; Batocera = 'wswanc' }
    @{ Name = 'NDS';  Source = 'Nintendo DS';      Onion = 'Roms\NDS';        Pocket = $null
       Playlist = 'Nintendo - Nintendo DS'; RetroPie = 'nds'; Batocera = 'nds' }
    @{ Name = 'LYNX'; Source = 'Atari Lynx';       Onion = 'Roms\LYNX';       Pocket = $null
       Playlist = 'Atari - Lynx'; RetroPie = 'atarilynx'; Batocera = 'lynx' }
    @{ Name = 'PS1';  Source = 'PlayStation';      Onion = 'Roms\PS';         Pocket = $null; Disc = $true
       Playlist = 'Sony - PlayStation'; RetroPie = 'psx'; Batocera = 'psx' }
    @{ Name = 'PS2';  Source = 'PlayStation 2';    Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sony - PlayStation 2'; RetroPie = 'ps2'; Batocera = 'ps2' }
    @{ Name = 'PSP';  Source = 'PlayStation Portable'; Onion = $null;         Pocket = $null; Disc = $true
       Playlist = 'Sony - PlayStation Portable'; RetroPie = 'psp'; Batocera = 'psp' }
    @{ Name = 'SAT';  Source = 'Saturn';           Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sega - Saturn'; RetroPie = 'saturn'; Batocera = 'saturn' }
    @{ Name = 'DC';   Source = 'Dreamcast';        Onion = $null;             Pocket = $null; Disc = $true
       Playlist = 'Sega - Dreamcast'; RetroPie = 'dreamcast'; Batocera = 'dreamcast' }
    @{ Name = 'PCECD'; Source = 'TurboGrafx-CD';   Onion = 'Roms\PCECD';      Pocket = $null; Disc = $true
       Playlist = 'NEC - PC Engine CD - TurboGrafx-CD'; RetroPie = 'pcengine'; Batocera = 'pcenginecd' }
)

# A system's folder on the destination for the chosen device, or $null when it has none
function Get-Target ($Sys) {
    switch ($Device) {
        'RetroArch' { return "roms\$($Sys.Playlist)" }
        { $_ -in 'RetroPie', 'Batocera' } { return "roms\$($Sys[$Device])" }
        default { return $Sys[$Device] }
    }
}
$RomExt = '\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx)$'

$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) {
    $names = @($Layout | ForEach-Object { $_.Name })
    foreach ($o in $Only) { if ($o -notin $names) { throw "-Only: unknown system '$o'. Use: $($names -join ', ')" } }
    $Layout = @($Layout | Where-Object { $Only -contains $_.Name })
}
if (-not (Test-Path -LiteralPath $Source)) { throw "Source not found: $Source" }
if (-not (Test-Path -LiteralPath $Destination)) { throw "Destination not found: $Destination (is the card attached?)" }
$Destination = (Resolve-Path -LiteralPath $Destination).Path
$chdman = @((Get-Command chdman.exe -ErrorAction SilentlyContinue).Source, (Join-Path (Split-Path $PSScriptRoot -Parent) 'bin\chdman.exe')) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

# ------------------------------------------------------------------ helpers
# The ROM inside a zip: the largest entry with a ROM extension
function Get-RomEntry ($Zip) {
    return @($Zip.Entries | Where-Object { $_.Name -match $RomExt } | Sort-Object Length -Descending)[0]
}

function Read-Entry ($Entry) {
    $ms = New-Object IO.MemoryStream; $s = $Entry.Open(); $s.CopyTo($ms); $s.Dispose(); return $ms.ToArray()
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
}
'@

# A Mega Drive ROM as a plain .bin: un-interleave .smd copier dumps, drop copier headers
function ConvertTo-PlainMd ([byte[]]$b, [string]$Ext) {
    if ((Test-SegaHeader $b 0x100) -or (Test-SegaHeader $b 0x101)) { return $b }
    # .smd copier dump: 512-byte header with AA BB at bytes 8-9
    if ($b.Length -gt 16896 -and ($Ext -eq '.smd' -or ($b[8] -eq 0xAA -and $b[9] -eq 0xBB))) { return [SmdTool]::FromSmd($b) }
    if (($b.Length % 16384) -eq 512) {
        $o = [SmdTool]::FromSmd($b)
        if (Test-SegaHeader $o 0x100) { return $o }
        if (Test-SegaHeader $b 0x300) { $p = New-Object byte[] ($b.Length - 512); [Array]::Copy($b, 512, $p, 0, $p.Length); return $p }
    }
    return $b
}

# RetroArch's thumbnail file name for a playlist label: these characters become _
function Get-ArtLabel ([string]$Name) { return ($Name -replace '[&*/:`<>?\\|"]', '_') }

# How a curated disc game (one zip) is unpacked: @(load file, mode); mode: chd | iso | folder
function Get-DiscPlan ([string]$Zip, [string]$OutDir) {
    $game = [IO.Path]::GetFileNameWithoutExtension($Zip)
    $z = [IO.Compression.ZipFile]::OpenRead($Zip)
    try { $names = @($z.Entries | Where-Object { $_.Name } | ForEach-Object { $_.Name }) } finally { $z.Dispose() }
    $desc = @($names | Where-Object { $_ -match '\.(cue|gdi)$' })
    $isos = @($names | Where-Object { $_ -match '\.iso$' })
    $m3u = @($names | Where-Object { $_ -match '\.m3u$' })
    if ($desc.Count -and $chdman) {
        $load = if ($desc.Count -gt 1) { "$game.m3u" } else { [IO.Path]::GetFileNameWithoutExtension($desc[0]) + '.chd' }
        return @((Join-Path $OutDir $load), 'chd')
    }
    if ($isos.Count -eq 1 -and -not $desc.Count) { return @((Join-Path $OutDir $isos[0]), 'iso') }
    $first = @($m3u + $desc + $isos + $names + $game)[0]
    return @((Join-Path (Join-Path $OutDir $game) $first), 'folder')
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
                $iso = @($files | Where-Object { $_.Extension -eq '.iso' })[0]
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
# One job per file: Kind = copy | unzip | disc | art; From; To; Size (estimate)
$jobs = New-Object System.Collections.Generic.List[object]
foreach ($sys in $Layout) {
    $target = Get-Target $sys
    $srcDir = Join-Path $Source $sys.Source
    if (-not $target) { Write-Host "  $($sys.Name): skipped, $Device has no folder for it" -ForegroundColor DarkGray; continue }
    if (-not (Test-Path -LiteralPath $srcDir)) { Write-Host "  $($sys.Name): no $srcDir" -ForegroundColor DarkGray; continue }
    $outDir = Join-Path $Destination $target

    $files = @(Get-ChildItem -LiteralPath $srcDir -Recurse -File | Where-Object {
        $_.FullName -notlike "$srcDir\Cover Art\*" -and $_.Name -notlike '_*' -and
        -not ($NoHacks -and $_.FullName -like "$srcDir\Hacks\*") })
    if ($sys.Filter) { $files = @($files | Where-Object -FilterScript $sys.Filter) }
    $picks = if ($AllGames) { $null } else { Read-ExportPicks $srcDir }
    if ($null -ne $picks) {
        $before = $files.Count
        $files = @($files | Where-Object { Test-ExportPicked $picks $_.FullName.Substring($srcDir.Length + 1) })
        Write-Host "  $($sys.Name): $($files.Count) of $before games picked ($ExportPicksFile; -AllGames ignores it)"
    }

    foreach ($f in $files) {
        $rel = $f.FullName.Substring($srcDir.Length + 1)
        if ($sys.Disc -and $f.Extension -eq '.zip') {
            $out = Split-Path (Join-Path $outDir $rel) -Parent
            try { $to, $mode = Get-DiscPlan $f.FullName $out } catch { Write-Warning "$($f.FullName): $($_.Exception.Message)"; continue }
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'disc'; From = $f.FullName; To = $to; Out = $out; Mode = $mode; Size = $f.Length * 3 })
        }
        elseif ($Device -eq 'Pocket') {
            # name decided when unzipping; estimate size as twice the zip
            $to = Join-Path $outDir ([IO.Path]::ChangeExtension($rel, $null).TrimEnd('.'))
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'unzip'; From = $f.FullName; To = $to; Size = $f.Length * 2 })
        }
        else {
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'copy'; From = $f.FullName; To = (Join-Path $outDir $rel); Size = $f.Length })
        }
        # Onion shows Roms\<system>\Imgs\<game>.png; RetroArch thumbnails\<playlist>\Named_Boxarts\<label>.png
        if ($Device -in 'Onion', 'RetroArch' -and -not $NoArt) {
            $pic = Join-Path (Join-Path $srcDir 'Cover Art') ([IO.Path]::ChangeExtension($rel, '.png'))
            if (Test-Path -LiteralPath $pic) {
                $to = if ($Device -eq 'Onion') { Join-Path (Join-Path $outDir 'Imgs') ([IO.Path]::GetFileName($pic)) }
                      else { Join-Path $Destination ("thumbnails\$($sys.Playlist)\Named_Boxarts\" + (Get-ArtLabel $f.BaseName) + '.png') }
                $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'art'; From = $pic; To = $to; Size = (Get-Item -LiteralPath $pic).Length })
            }
        }
    }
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
                if (Test-Path -LiteralPath $dir) {
                    Get-ChildItem -LiteralPath $dir -File | Where-Object { $_.Name -match $RomExt } | ForEach-Object { [void]$set.Add($_.BaseName) }
                }
                $Listed[$dir] = $set
            }
            return $Listed[$dir].Contains((Split-Path $j.To -Leaf))
        }
        'disc'  { return (Test-Path -LiteralPath $j.To) }
        default { return ((Test-Path -LiteralPath $j.To) -and (Get-Item -LiteralPath $j.To).Length -eq (Get-Item -LiteralPath $j.From).Length) }
    }
}
$todo = @($jobs | Where-Object { -not (Test-Done $_) })
$need = ($todo | Measure-Object Size -Sum).Sum; if (-not $need) { $need = 0 }
$free = Get-FreeBytes $Destination

Write-Host "`n$Device layout on $Destination (from $Source)" -ForegroundColor Cyan
foreach ($g in ($jobs | Group-Object System)) {
    $new = @($todo | Where-Object { $_.System -eq $g.Name })
    $games = @($g.Group | Where-Object { $_.Kind -ne 'art' }).Count
    $art = @($g.Group | Where-Object { $_.Kind -eq 'art' }).Count
    Write-Host ("  {0,-5} {1,5} games{2}  -> {3}   to copy: {4}" -f $g.Name, $games, $(if ($art) { ", $art pictures" } else { '' }), (Join-Path $Destination (Get-Target @($Layout | Where-Object { $_.Name -eq $g.Name })[0])), $new.Count)
}
Write-Host ("  needs about {0:N1} GB; {1:N1} GB free" -f ($need / 1GB), ($free / 1GB))
if (@($jobs | Where-Object { $_.Kind -eq 'disc' -and $_.Mode -eq 'folder' }).Count -and -not $chdman) {
    Write-Host '  Disc games: chdman.exe not found, so they are unpacked as a folder per game. For .chd, put chdman.exe in tools\roms\bin.' -ForegroundColor Yellow
}
$RaRoot = if ($RetroArchPath) { $RetroArchPath } else { $Destination }
if ($Device -eq 'RetroArch') { Write-Host "  playlists: $(Join-Path $Destination 'playlists'), games listed as $(Get-RaPath $RaRoot 'roms\...')" }
if ($Plan) { Write-Host '  -Plan: nothing copied.'; return }
if ($need -gt $free) { throw ("Not enough space on {0}: needs about {1:N1} GB, {2:N1} GB free. Use -Only to copy fewer systems." -f $Destination, ($need / 1GB), ($free / 1GB)) }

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
            'unzip' {
                if ($j.From -notmatch '\.zip$') {
                    Copy-Item -LiteralPath $j.From -Destination ($j.To + [IO.Path]::GetExtension($j.From).ToLower()) -Force
                } else {
                    $z = [IO.Compression.ZipFile]::OpenRead($j.From)
                    try {
                        $e = Get-RomEntry $z
                        if (-not $e) { throw 'no ROM inside' }
                        $bytes = Read-Entry $e
                        $ext = [IO.Path]::GetExtension($e.Name).ToLower()
                        if ($j.System -eq 'MD') { $bytes = ConvertTo-PlainMd $bytes $ext; $ext = '.bin' }
                        if ($j.System -in 'PCE', 'SGX') {
                            # no copier header; SuperGrafx games must be .sgx for the core to run them as such
                            if ($bytes.Length % 8192 -eq 512) { $h = New-Object byte[] ($bytes.Length - 512); [Array]::Copy($bytes, 512, $h, 0, $h.Length); $bytes = $h }
                            $ext = if ($j.System -eq 'SGX') { '.sgx' } else { '.pce' }
                        }
                        # written under a temporary name first, so an interrupted run leaves no half file
                        $part = $j.To + $ext + '.part'
                        [IO.File]::WriteAllBytes($part, $bytes)
                        Move-Item -LiteralPath $part -Destination ($j.To + $ext) -Force
                    } finally { $z.Dispose() }
                }
            }
            'disc' { Expand-Disc $j }
        }
        $done++
    } catch {
        $failed++; Write-Warning "$($j.From): $($_.Exception.Message)"
    }
}
Write-Host "  copied $done, failed $failed, already there $($jobs.Count - $todo.Count)" -ForegroundColor Green
if ($Device -eq 'RetroArch') {
    # one playlist per system: every game that is now on the destination
    foreach ($sys in $Layout) {
        $items = @($jobs | Where-Object { $_.System -eq $sys.Name -and $_.Kind -ne 'art' -and (Test-Path -LiteralPath $_.To) } | ForEach-Object {
            [pscustomobject]@{ Path = (Get-RaPath $RaRoot $_.To.Substring($Destination.TrimEnd('\').Length + 1)); Label = [IO.Path]::GetFileNameWithoutExtension($_.From) } } |
            Sort-Object { $_.Label.ToUpperInvariant() })
        if ($items.Count) {
            Write-Playlist (Join-Path $Destination "playlists\$($sys.Playlist).lpl") $sys.Playlist $items (Get-RaPath $RaRoot "roms\$($sys.Playlist)")
            Write-Host "  playlist: $($sys.Playlist).lpl ($($items.Count) games)"
        }
    }
}
if ($failed) { exit 1 }
