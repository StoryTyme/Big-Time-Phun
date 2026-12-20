#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Copies a curated ROM collection to a device's SD card (or any drive), in the
    folders that device expects.

.DESCRIPTION
    Reads a collection laid out like D:\Curated ROMs (one folder per system:
    NES, SNES, Game Boy, Game Boy Color, Game Boy Advance, Mega Drive (Genesis),
    Nintendo 64, TurboGrafx-16, PlayStation) and writes it to -Destination in
    the layout of -Device. Systems not built yet are skipped.

    Onion   (Onion OS on the Miyoo Mini / Mini Plus)
            Roms\FC, Roms\SFC, Roms\GB, Roms\GBC, Roms\GBA, Roms\MD,
            Roms\THIRTYTWOX (32X games, split out of the Mega Drive folder),
            Roms\PCE, Roms\SGFX (SuperGrafx games, split out of TurboGrafx-16)
            and Roms\PS. ROMs stay zipped: Onion's emulators read .zip. Cover
            art goes to Roms\<system>\Imgs\<game>.png, where Onion shows it.
            PlayStation games are converted to .chd when chdman.exe is found
            (on PATH or in tools\roms\bin); otherwise each game's .cue/.bin
            files are unpacked into Roms\PS\<game>\. Needs 7-Zip to unpack the
            PlayStation archives. Nintendo 64, PlayStation 2 and Dreamcast are
            skipped: Onion has no emulator for them.

    Pocket  (Analogue Pocket, openFPGA cores)
            Assets\nes\common, Assets\snes\common, Assets\gb\common,
            Assets\gbc\common, Assets\gba\common, Assets\genesis\common,
            Assets\pce\common (agg23's PC Engine core).
            ROMs are unzipped, because the cores load plain ROM files.
            Mega Drive .smd files are converted to plain .bin, PC Engine copier
            headers are removed, and SuperGrafx games get the .sgx extension
            the core needs. 32X, Nintendo 64 and PlayStation games are skipped
            (no core for them is assumed), and so is cover art (the Pocket does
            not use it). Install the cores themselves, and the GBA core's
            gba_bios.bin, separately.

    Nothing at the destination is ever deleted. Files already there are
    skipped, so running it again only copies what is new (see -Force). The
    destination's free space is checked before anything is copied.

.PARAMETER Destination
    The root of the device's SD card or drive, e.g. E:\ . Required.

.PARAMETER Device
    The layout to write: Onion or Pocket. Required.

.PARAMETER Source
    The collection to copy from. Default: D:\Curated ROMs.

.PARAMETER Only
    Systems to copy: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), 32X, WSC, NDS, PSP, N64, PCE, SGX (SuperGrafx),
    PS1, PS2, DC. Default: all. (Neither device runs PS2 or Dreamcast games;
    they are listed so -Only accepts them, and are skipped.)
    Example: -Only GBA,SNES

.PARAMETER NoHacks
    Leave out the "Hacks" folders.

.PARAMETER NoArt
    Do not copy cover art (Onion).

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
#>
param(
    [Parameter(Mandatory = $true)][string]$Destination,
    [Parameter(Mandatory = $true)][ValidateSet('Onion', 'Pocket')][string]$Device,
    [string]$Source = $(if ($env:ROM_TARGET) { $env:ROM_TARGET } else { 'D:\Curated ROMs' }),
    [string[]]$Only = @(),
    [switch]$NoHacks, [switch]$NoArt, [switch]$Force, [switch]$Plan
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"

# Where each system goes on each device. A folder of $null means the device gets none.
# Source: the system's folder in the collection. Filter: which of its files belong.
$Layout = @(
    @{ Name = 'NES';  Source = 'NES';              Onion = 'Roms\FC';         Pocket = 'Assets\nes\common' }
    @{ Name = 'SNES'; Source = 'SNES';             Onion = 'Roms\SFC';        Pocket = 'Assets\snes\common' }
    @{ Name = 'GB';   Source = 'Game Boy';         Onion = 'Roms\GB';         Pocket = 'Assets\gb\common' }
    @{ Name = 'GBC';  Source = 'Game Boy Color';   Onion = 'Roms\GBC';        Pocket = 'Assets\gbc\common' }
    @{ Name = 'GBA';  Source = 'Game Boy Advance'; Onion = 'Roms\GBA';        Pocket = 'Assets\gba\common' }
    @{ Name = 'MD';   Source = 'Mega Drive';       Onion = 'Roms\MD';         Pocket = 'Assets\genesis\common'; Filter = { $_.Name -notmatch '\(32X\)' } }
    @{ Name = '32X';  Source = 'Mega Drive';       Onion = 'Roms\THIRTYTWOX'; Pocket = $null;                  Filter = { $_.Name -match '\(32X\)' } }
    @{ Name = 'N64';  Source = 'Nintendo 64';      Onion = $null;             Pocket = $null }
    @{ Name = 'PCE';  Source = 'TurboGrafx-16';    Onion = 'Roms\PCE';        Pocket = 'Assets\pce\common'; Filter = { $_.Name -notmatch '\(SuperGrafx\)' } }
    @{ Name = 'SGX';  Source = 'TurboGrafx-16';    Onion = 'Roms\SGFX';       Pocket = 'Assets\pce\common'; Filter = { $_.Name -match '\(SuperGrafx\)' } }
    @{ Name = 'WSC';  Source = 'WonderSwan Color'; Onion = 'Roms\WS';         Pocket = 'Assets\wonderswan\common' }
    @{ Name = 'NDS';  Source = 'Nintendo DS';      Onion = 'Roms\NDS';        Pocket = $null }
    @{ Name = 'PS1';  Source = 'PlayStation';      Onion = 'Roms\PS';         Pocket = $null }
    @{ Name = 'PS2';  Source = 'PlayStation 2';    Onion = $null;             Pocket = $null }
    @{ Name = 'PSP';  Source = 'PlayStation Portable'; Onion = $null;         Pocket = $null }
    @{ Name = 'DC';   Source = 'Dreamcast';        Onion = $null;             Pocket = $null }
)
$RomExt = '\.(nes|fds|sfc|smc|gb|gbc|gba|bin|md|smd|gen|32x|z64|v64|n64|pce|sgx|ws|wsc|nds)$'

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

function Get-FreeBytes ([string]$Path) {
    return (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Path))).AvailableFreeSpace
}

# ------------------------------------------------------------------ what to copy
# One job per file: Kind = copy | unzip | ps1 | art; From; To; Size (estimate)
$jobs = New-Object System.Collections.Generic.List[object]
foreach ($sys in $Layout) {
    $target = $sys[$Device]
    $srcDir = Join-Path $Source $sys.Source
    if (-not $target) { Write-Host "  $($sys.Name): skipped, $Device has no folder for it" -ForegroundColor DarkGray; continue }
    if (-not (Test-Path -LiteralPath $srcDir)) { Write-Host "  $($sys.Name): no $srcDir" -ForegroundColor DarkGray; continue }
    $outDir = Join-Path $Destination $target

    $files = @(Get-ChildItem -LiteralPath $srcDir -Recurse -File | Where-Object {
        $_.FullName -notlike "$srcDir\Cover Art\*" -and $_.Name -notlike '_*' -and
        -not ($NoHacks -and $_.FullName -like "$srcDir\Hacks\*") })
    if ($sys.Filter) { $files = @($files | Where-Object -FilterScript $sys.Filter) }

    foreach ($f in $files) {
        $rel = $f.FullName.Substring($srcDir.Length + 1)
        if ($sys.Name -eq 'PS1') {
            if ($Device -ne 'Onion') { continue }
            $base = [IO.Path]::GetFileNameWithoutExtension($f.Name)
            $to = if ($chdman) { Join-Path $outDir "$base.chd" } else { Join-Path $outDir $base }
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'ps1'; From = $f.FullName; To = $to; Size = $f.Length * 3 })
        }
        elseif ($Device -eq 'Pocket') {
            # name decided when unzipping; estimate size as twice the zip
            $to = Join-Path $outDir ([IO.Path]::ChangeExtension($rel, $null).TrimEnd('.'))
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'unzip'; From = $f.FullName; To = $to; Size = $f.Length * 2 })
        }
        else {
            $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'copy'; From = $f.FullName; To = (Join-Path $outDir $rel); Size = $f.Length })
        }
        # Onion shows Roms\<system>\Imgs\<game>.png
        if ($Device -eq 'Onion' -and -not $NoArt) {
            $pic = Join-Path (Join-Path $srcDir 'Cover Art') ([IO.Path]::ChangeExtension($rel, '.png'))
            if (Test-Path -LiteralPath $pic) {
                $jobs.Add([pscustomobject]@{ System = $sys.Name; Kind = 'art'; From = $pic; To = (Join-Path (Join-Path $outDir 'Imgs') ([IO.Path]::GetFileName($pic))); Size = (Get-Item -LiteralPath $pic).Length })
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
        'ps1'   { return (Test-Path -LiteralPath $j.To) }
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
    Write-Host ("  {0,-5} {1,5} games{2}  -> {3}   to copy: {4}" -f $g.Name, $games, $(if ($art) { ", $art pictures" } else { '' }), (Join-Path $Destination @($Layout | Where-Object { $_.Name -eq $g.Name })[0][$Device]), $new.Count)
}
Write-Host ("  needs about {0:N1} GB; {1:N1} GB free" -f ($need / 1GB), ($free / 1GB))
if (@($jobs | Where-Object Kind -eq 'ps1').Count -and -not $chdman) {
    Write-Host '  PlayStation: chdman.exe not found, so games are unpacked as .cue/.bin folders. For .chd, put chdman.exe in tools\roms\bin.' -ForegroundColor Yellow
}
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
            'ps1' {
                if (-not (Test-Path $SevenZip)) { throw '7-Zip is needed to unpack the PlayStation archives' }
                $tmp = Join-Path $env:TEMP ('export-ps1-' + [guid]::NewGuid().ToString('n'))
                try {
                    & $SevenZip x $j.From "-o$tmp" -y -bso0 -bsp0
                    if ($LASTEXITCODE -ne 0) { throw '7-Zip could not unpack it' }
                    $cue = @(Get-ChildItem -LiteralPath $tmp -Recurse -Filter *.cue)[0]
                    if (-not $cue) { throw 'no .cue file inside' }
                    if ($chdman) {
                        & $chdman createcd -i $cue.FullName -o $j.To -f | Out-Null
                        if ($LASTEXITCODE -ne 0) { throw 'chdman could not convert it' }
                    } else {
                        $null = [IO.Directory]::CreateDirectory($j.To)
                        Get-ChildItem -LiteralPath $cue.DirectoryName -File | Where-Object { $_.Extension -in '.cue', '.bin' } |
                            ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $j.To -Force }
                    }
                } finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force } }
            }
        }
        $done++
    } catch {
        $failed++; Write-Warning "$($j.From): $($_.Exception.Message)"
    }
}
Write-Host "  copied $done, failed $failed, already there $($jobs.Count - $todo.Count)" -ForegroundColor Green
if ($failed) { exit 1 }
