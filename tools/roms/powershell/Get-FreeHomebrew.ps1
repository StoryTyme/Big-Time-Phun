#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Downloads missing homebrew that its authors share for free, from Homebrew Hub.

.DESCRIPTION
    Homebrew Hub (https://hh.gbdev.io) is a curated archive of Game Boy, Game Boy
    Color, Game Boy Advance and NES homebrew whose authors allow it to be shared.
    The "Homebrew" rows of each "_missing games.csv" (made by
    Find-MissingGames.ps1) are matched against it by title, and for each match:

    - the original file is saved to Homebrew Downloads\<system> in your game sets folder (ROM_SETS; none until you choose one), which
      Clean-Roms.ps1 also reads as a source;
    - a copy goes into the curated folder under a plain name, zipped;
    - a row is added to that folder's "_cleanup report.csv".

    Tools, demos and music are skipped. With the -Drop switches, board, card,
    casino, puzzle, quiz, racing, educational or sports games are skipped too,
    judged by the Hub's tags and the title. Run Get-CoverArt.ps1 and Find-MissingGames.ps1
    afterwards.

.PARAMETER Only
    Systems to do, by name: GB, GBC, GBA, NES. Default: all four.

.PARAMETER Plan
    Only list what would be downloaded.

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
    .\Get-FreeHomebrew.ps1 -Plan
    See what would be downloaded.
#>
param(
    [string[]]$Only = @(), [switch]$Plan,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$DropAll,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$Downloads = $HomebrewRoot
if (-not $SetsRoot -or -not (Test-Path -LiteralPath $SetsRoot)) {
    Write-Host ("Free homebrew is saved in Homebrew Downloads in your game sets folder, and " +
        $(if ($SetsRoot) { "$SetsRoot is not there (is the drive attached?)" } else { 'none is chosen' }) + ': choose one in the window (or set ROM_SETS). Skipped.')
    return
}
$HubApi = 'https://hh3.gbdev.io/api/search'
$HubFiles = 'https://hh3.gbdev.io/static'
$HubIndex = Join-Path $DatDir 'homebrewhub.json'

$Systems = @(
    @{ Name = 'GB'; Folder = (Join-Path $CuratedRoot 'Game Boy'); Platforms = @('GB', 'GBC'); Dats = @('Game Boy (Parent', 'Game Boy Color (Parent') }
    @{ Name = 'GBC'; Folder = (Join-Path $CuratedRoot 'Game Boy Color'); Platforms = @('GBC', 'GB'); Dats = @('Game Boy Color (Parent', 'Game Boy (Parent') }
    @{ Name = 'GBA'; Folder = (Join-Path $CuratedRoot 'Game Boy Advance'); Platforms = @('GBA'); Dats = @('Game Boy Advance (Parent') }
    @{ Name = 'NES'; Folder = (Join-Path $CuratedRoot 'NES'); Platforms = @('NES'); Dats = @('Nintendo Entertainment System (Headerless)') }
)
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }
$RomExt = '\.(gb|gbc|gba|nes|zip)$'
function Get-SafeHubName ([string]$Name) { return ($Name -replace '[<>:"/\\|?*]', '-').Trim().TrimEnd('.') }

if (-not ('HubCrc' -as [type])) {
    Add-Type -TypeDefinition @'
public static class HubCrc {
    static readonly uint[] T = Make();
    static uint[] Make() { var t = new uint[256]; for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; t[i] = c; } return t; }
    public static string Of(byte[] b, int start) { uint c = 0xFFFFFFFFu; for (int i = start; i < b.Length; i++) c = T[(c ^ b[i]) & 0xFF] ^ (c >> 8); return (c ^ 0xFFFFFFFFu).ToString("x8"); }
}
'@
}

# The hub's index, refreshed weekly
if (Test-Stale $HubIndex $HubMaxAgeDays) {
    Write-Host 'Downloading the Homebrew Hub index...' -ForegroundColor Gray
    $all = New-Object System.Collections.Generic.List[object]
    try {
        for ($p = 1; ; $p++) {
            $r = Invoke-RestMethod "$HubApi`?page=$p" -TimeoutSec 60
            foreach ($e in $r.entries) { $all.Add($e) }
            if ($p -ge $r.page_total) { break }
        }
        $null = [IO.Directory]::CreateDirectory($DatDir)
        $all | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $HubIndex -Encoding UTF8
    } catch {
        # homebrew comes from the internet anyway: without it, this step has nothing to do
        if (-not (Test-Path -LiteralPath $HubIndex)) { Write-Warning "Could not reach Homebrew Hub ($($_.Exception.Message)); no homebrew this time."; exit 0 }
        Write-Warning "Could not refresh the Homebrew Hub index ($($_.Exception.Message)); using the one from $((Get-Item -LiteralPath $HubIndex).LastWriteTime.ToString('yyyy-MM-dd'))."
    }
}
$hub = @(Get-Content -Raw -LiteralPath $HubIndex | ConvertFrom-Json | ForEach-Object { $_ })   # PS 5.1 returns the array as one object
$noGenres = @{ ByName = @{}; ByKey = @{} }
$byKey = @{}
foreach ($e in $hub) {
    if ($e.typetag -ne 'game') { continue }
    if ((Get-TagReason @($e.tags) $e.title) -or (Get-BoardReason $noGenres @() $e.title)) { continue }
    $file = @($e.files | Where-Object { $_.filename -match $RomExt } | Sort-Object { -not $_.default })[0]
    if (-not $file) { continue }
    $k = ConvertTo-Key $e.title
    if (-not $byKey.ContainsKey($k)) { $byKey[$k] = New-Object System.Collections.Generic.List[object] }
    $byKey[$k].Add([pscustomobject]@{ Entry = $e; File = $file })
}

$http = New-Object System.Net.WebClient
$http.Headers.Add('User-Agent', 'rom-homebrew-fetch/1.0')
foreach ($sys in $Systems) {
    Write-Host "`n=== $($sys.Name)" -ForegroundColor Cyan
    $missingPath = Join-Path $sys.Folder '_missing games.csv'
    $reportPath = Join-Path $sys.Folder '_cleanup report.csv'
    if (-not (Test-Path -LiteralPath $missingPath)) { Write-Warning "Run Find-MissingGames.ps1 first"; continue }

    # No-Intro names by CRC, to name what was downloaded
    $crcs = @{}
    foreach ($d in $sys.Dats) { foreach ($g in (Read-DatGames $d)) { foreach ($rom in $g.Roms) { if ($rom.crc) { $crcs[$rom.crc.ToLower()] = $g.Name } } } }

    $report = New-Object System.Collections.Generic.List[object]
    foreach ($r in (Import-Csv -LiteralPath $reportPath)) { $report.Add($r) }
    $taken = New-Object System.Collections.Generic.HashSet[string]
    foreach ($r in $report) { if ($r.Output) { [void]$taken.Add($r.Output.ToLower()) } }

    $got = 0; $wanted = 0
    foreach ($g in (Import-Csv -LiteralPath $missingPath | Where-Object { $_.Type -eq 'Homebrew' })) {
        $cands = $null
        foreach ($k in @((ConvertTo-Key $g.Game), (ConvertTo-Key ($g.Game -replace ' - .*$', '')))) {
            if ($byKey.ContainsKey($k)) { $cands = @($byKey[$k] | Where-Object { $sys.Platforms -contains $_.Entry.platform }); if ($cands) { break } }
        }
        if (-not $cands) { continue }
        $c = $cands[0]; $wanted++
        $url = "$HubFiles/$($c.Entry.basepath)/entries/$($c.Entry.slug)/$([Uri]::EscapeDataString($c.File.filename))"
        $ext = [IO.Path]::GetExtension($c.File.filename).ToLower()
        $out = Join-Path $sys.Folder ((Get-SafeHubName $g.Game) + '.zip')   # stored zipped, like the rest
        if ($taken.Contains($out.ToLower())) { continue }
        Write-Host "  $($g.Game)  <- $($c.Entry.title) ($($c.Entry.developer.name))"
        if ($Plan) { continue }

        # saved under the game's title, so Clean-Roms.ps1 names it the same way on a re-run
        $src = Join-Path (Join-Path $Downloads $sys.Name) ((Get-SafeHubName $g.Game) + $ext)
        $null = [IO.Directory]::CreateDirectory((Split-Path $src -Parent))
        try { $http.DownloadFile($url, $src) } catch { Write-Warning "  download failed: $url ($($_.Exception.Message))"; continue }
        if ($ext -eq '.zip') { Copy-Item -LiteralPath $src -Destination $out }
        else {
            Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
            $za = [IO.Compression.ZipFile]::Open($out, [IO.Compression.ZipArchiveMode]::Create)
            try { [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($za, $src, ((Get-SafeHubName $g.Game) + $ext)) } finally { $za.Dispose() }
        }
        [void]$taken.Add($out.ToLower())

        $bytes = [IO.File]::ReadAllBytes($src)
        $skip = if ($ext -eq '.nes' -and $bytes.Length -gt 16 -and $bytes[0] -eq 0x4E -and $bytes[1] -eq 0x45 -and $bytes[2] -eq 0x53) { 16 } else { 0 }
        $crc = [HubCrc]::Of($bytes, $skip)
        $report.Add([pscustomobject]@{ Join = ''; Action = 'kept'; Reason = "free homebrew from Homebrew Hub ($($c.Entry.slug))"
            Source = $src; Output = $out; NoIntro = $(if ($crcs.ContainsKey($crc)) { $crcs[$crc] } else { '' }); Region = $g.Region })
        $got++
    }
    if (-not $Plan -and $got) { $report | Sort-Object Action, Output, Source | Export-Csv -LiteralPath $reportPath -NoTypeInformation -Encoding UTF8 }
    Write-Host "  on Homebrew Hub: $wanted; downloaded $got"
}
