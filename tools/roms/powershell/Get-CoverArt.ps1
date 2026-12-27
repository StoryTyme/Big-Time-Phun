#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Downloads box art for cleaned ROM folders from libretro-thumbnails.

.DESCRIPTION
    For each game a cleaned folder holds, finds the box art by its No-Intro
    name. When that has none, tries the game's other regional versions, then
    any game with the same title. Saves it as "Cover Art\<ROM name>.png" inside
    that system's folder, so the picture has the same name as the game.

    Writes "Cover Art\_cover art report.csv" listing what was found where, and
    what was not found. Pictures already there are kept, so running it again
    only fetches what is missing.

    Art: https://github.com/libretro-thumbnails (used by RetroArch).

.PARAMETER Only
    Systems to do, by name: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64,
    PCE (TurboGrafx-16 and SuperGrafx), WSC (WonderSwan Color), NDS, 3DS, PS1, PS2,
    PSP, SAT (Saturn), DC, LYNX (Atari Lynx), A2600 (Atari 2600), A5200 (Atari 5200), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), VECTREX (Vectrex), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket), PCECD (TurboGrafx-CD), SCD (Sega CD),
    FBNEO and MAME (the arcade's two emulator folders). Default: all. Systems not built yet are
    skipped with a note. Disc games get one picture per game, named after it
    without the disc number.

.PARAMETER Parallel
    How many pictures to download at once. Default: 8.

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
    .\Get-CoverArt.ps1 -Only SNES
#>
param(
    [string[]]$Only = @(), [int]$Parallel = 8,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-DatOptions $PSBoundParameters

$Systems = @(
    @{ Name = 'NES'; Folder = (Join-Path $CuratedRoot 'NES'); Repos = @('Nintendo_-_Nintendo_Entertainment_System')
       Dats = @('Nintendo Entertainment System (Headerless)') }
    @{ Name = 'SNES'; Folder = (Join-Path $CuratedRoot 'SNES'); Repos = @('Nintendo_-_Super_Nintendo_Entertainment_System')
       Dats = @('Super Nintendo Entertainment System (Parent') }
    @{ Name = 'GB'; Folder = (Join-Path $CuratedRoot 'Game Boy'); Repos = @('Nintendo_-_Game_Boy', 'Nintendo_-_Game_Boy_Color')
       Dats = @('Game Boy (Parent', 'Game Boy Color (Parent') }
    @{ Name = 'GBC'; Folder = (Join-Path $CuratedRoot 'Game Boy Color'); Repos = @('Nintendo_-_Game_Boy_Color', 'Nintendo_-_Game_Boy')
       Dats = @('Game Boy Color (Parent', 'Game Boy (Parent') }
    @{ Name = 'GBA'; Folder = (Join-Path $CuratedRoot 'Game Boy Advance'); Repos = @('Nintendo_-_Game_Boy_Advance')
       Dats = @('Game Boy Advance (Parent') }
    @{ Name = 'MD'; Folder = (Join-Path $CuratedRoot 'Mega Drive'); Repos = @('Sega_-_Mega_Drive_-_Genesis', 'Sega_-_32X')
       Dats = @('Mega Drive - Genesis (Parent', '32X (Parent') }
    @{ Name = 'N64'; Folder = (Join-Path $CuratedRoot 'Nintendo 64'); Repos = @('Nintendo_-_Nintendo_64')
       Dats = @('Nintendo 64 (BigEndian) (Parent') }
    @{ Name = 'PCE'; Folder = (Join-Path $CuratedRoot 'TurboGrafx-16'); Repos = @('NEC_-_PC_Engine_-_TurboGrafx_16', 'NEC_-_PC_Engine_SuperGrafx')
       Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent') }
    @{ Name = 'WSC'; Folder = (Join-Path $CuratedRoot 'WonderSwan Color'); Repos = @('Bandai_-_WonderSwan_Color', 'Bandai_-_WonderSwan')
       Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent') }
    @{ Name = 'NDS'; Folder = (Join-Path $CuratedRoot 'Nintendo DS'); Repos = @('Nintendo_-_Nintendo_DS'); Dats = @('Nintendo DS (Decrypted) (Parent') }
    @{ Name = '3DS'; Folder = (Join-Path $CuratedRoot 'Nintendo 3DS'); Repos = @('Nintendo_-_Nintendo_3DS'); Dats = @('Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent') }
    @{ Name = 'LYNX'; Folder = (Join-Path $CuratedRoot 'Atari Lynx'); Repos = @('Atari_-_Lynx'); Dats = @('Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent') }
    @{ Name = 'A2600'; Folder = (Join-Path $CuratedRoot 'Atari 2600'); Repos = @('Atari_-_2600'); Dats = @('Atari - Atari 2600 (Parent') }
    @{ Name = 'A5200'; Folder = (Join-Path $CuratedRoot 'Atari 5200'); Repos = @('Atari_-_5200'); Dats = @('Atari - Atari 5200 (Parent') }
    @{ Name = 'GG'; Folder = (Join-Path $CuratedRoot 'Game Gear'); Repos = @('Sega_-_Game_Gear'); Dats = @('Sega - Game Gear (Parent') }
    @{ Name = 'SMS'; Folder = (Join-Path $CuratedRoot 'Master System'); Repos = @('Sega_-_Master_System_-_Mark_III'); Dats = @('Sega - Master System - Mark III (Parent') }
    @{ Name = 'SG1000'; Folder = (Join-Path $CuratedRoot 'SG-1000'); Repos = @('Sega_-_SG-1000'); Dats = @('Sega - SG-1000 - SC-3000 (Parent') }
    @{ Name = 'A7800'; Folder = (Join-Path $CuratedRoot 'Atari 7800'); Repos = @('Atari_-_7800'); Dats = @('Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent') }
    @{ Name = 'COLECO'; Folder = (Join-Path $CuratedRoot 'ColecoVision'); Repos = @('Coleco_-_ColecoVision'); Dats = @('Coleco - ColecoVision (Parent') }
    @{ Name = 'INTV'; Folder = (Join-Path $CuratedRoot 'Intellivision'); Repos = @('Mattel_-_Intellivision'); Dats = @('Mattel - Intellivision (Parent') }
    @{ Name = 'VECTREX'; Folder = (Join-Path $CuratedRoot 'Vectrex'); Repos = @('GCE_-_Vectrex'); Dats = @('GCE - Vectrex (Parent') }
    @{ Name = 'CHANF'; Folder = (Join-Path $CuratedRoot 'Channel F'); Repos = @('Fairchild_-_Channel_F'); Dats = @('Fairchild - Channel F (Parent') }
    @{ Name = 'POKEMINI'; Folder = (Join-Path $CuratedRoot 'Pokemon Mini'); Repos = @('Nintendo_-_Pokemon_Mini'); Dats = @('Nintendo - Pokemon Mini (Parent') }
    @{ Name = 'VB'; Folder = (Join-Path $CuratedRoot 'Virtual Boy'); Repos = @('Nintendo_-_Virtual_Boy'); Dats = @('Nintendo - Virtual Boy (Parent') }
    @{ Name = 'NGP'; Folder = (Join-Path $CuratedRoot 'Neo Geo Pocket'); Repos = @('SNK_-_Neo_Geo_Pocket_Color', 'SNK_-_Neo_Geo_Pocket'); Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent') }
    @{ Name = 'C64'; Folder = (Join-Path $CuratedRoot 'Commodore 64'); Repos = @('Commodore_-_64'); Dats = @('Commodore - Commodore 64 (Parent') }
    @{ Name = 'PS1'; Folder = (Join-Path $CuratedRoot 'PlayStation'); Repos = @('Sony_-_PlayStation'); Dats = @('PlayStation (Redump)'); Discs = $true }
    @{ Name = 'PS2'; Folder = (Join-Path $CuratedRoot 'PlayStation 2'); Repos = @('Sony_-_PlayStation_2'); Dats = @('PlayStation 2 (Redump)'); Discs = $true }
    @{ Name = 'PSP'; Folder = (Join-Path $CuratedRoot 'PlayStation Portable'); Repos = @('Sony_-_PlayStation_Portable'); Dats = @('PlayStation Portable (Redump)'); Discs = $true }
    @{ Name = 'SAT'; Folder = (Join-Path $CuratedRoot 'Saturn'); Repos = @('Sega_-_Saturn'); Dats = @('Saturn (Redump)'); Discs = $true }
    @{ Name = 'SCD'; Folder = (Join-Path $CuratedRoot 'Sega CD'); Repos = @('Sega_-_Mega-CD_-_Sega_CD'); Dats = @('Mega CD & Sega CD (Redump)'); Discs = $true }
    @{ Name = 'PCECD'; Folder = (Join-Path $CuratedRoot 'TurboGrafx-CD'); Repos = @('NEC_-_PC_Engine_CD_-_TurboGrafx-CD'); Dats = @('PC Engine CD & TurboGrafx CD (Redump)'); Discs = $true }
    @{ Name = 'DC'; Folder = (Join-Path $CuratedRoot 'Dreamcast'); Repos = @('Sega_-_Dreamcast'); Dats = @('Dreamcast (Redump)'); Discs = $true }
    # the arcade (Clean-Arcade.ps1): pictures named by each game's full title, in either emulator's collection
    @{ Name = 'FBNEO'; Folder = (Join-Path $CuratedRoot 'Arcade\FBNeo'); Repos = @('FBNeo_-_Arcade_Games', 'MAME'); Dats = @(); Arcade = 'FBNeo' }
    @{ Name = 'MAME'; Folder = (Join-Path $CuratedRoot 'Arcade\MAME 2003-Plus'); Repos = @('MAME', 'FBNeo_-_Arcade_Games'); Dats = @(); Arcade = 'MAME 2003-Plus' }
)
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }

[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

if (-not ('ArtFetcher' -as [type])) {
    Add-Type -ReferencedAssemblies System.Net.Http -TypeDefinition @'
using System;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
public static class ArtFetcher {
    // Downloads url[i] to path[i], several at a time. Returns "" or an error per item.
    public static string[] Fetch(string[] urls, string[] paths, int parallel) {
        var http = new HttpClient();
        http.DefaultRequestHeaders.UserAgent.ParseAdd("rom-cover-art/1.0");
        http.Timeout = TimeSpan.FromSeconds(60);
        var gate = new SemaphoreSlim(parallel);
        var results = new string[urls.Length];
        var tasks = Enumerable.Range(0, urls.Length).Select(async i => {
            await gate.WaitAsync();
            try {
                for (int attempt = 1; attempt <= 3; attempt++) {
                    string error = null;
                    try {
                        var url = urls[i];
                        var bytes = await http.GetByteArrayAsync(url);
                        // The art repos use git symlinks; raw.githubusercontent serves those
                        // as a short text file holding the target's name. Follow it.
                        for (int hop = 0; hop < 4 && !IsImage(bytes); hop++) {
                            if (bytes.Length > 512) break;
                            var target = Encoding.UTF8.GetString(bytes).Trim();
                            url = new Uri(new Uri(url), string.Join("/", target.Split('/').Select(Uri.EscapeDataString)).Replace("%2E%2E", "..")).AbsoluteUri;
                            bytes = await http.GetByteArrayAsync(url);
                        }
                        if (!IsImage(bytes)) throw new Exception("not an image: " + url);
                        Directory.CreateDirectory(Path.GetDirectoryName(paths[i]));
                        File.WriteAllBytes(paths[i] + ".part", bytes);
                        if (File.Exists(paths[i])) File.Delete(paths[i]);
                        File.Move(paths[i] + ".part", paths[i]);
                        results[i] = "";
                        break;
                    } catch (Exception e) { error = e.GetBaseException().Message; }
                    results[i] = error;
                    if (attempt < 3) await Task.Delay(2000 * attempt);
                }
            } finally { gate.Release(); }
        }).ToArray();
        Task.WaitAll(tasks);
        return results;
    }

    public static bool IsImage(byte[] b) {
        if (b.Length < 4) return false;
        if (b[0] == 0x89 && b[1] == 0x50 && b[2] == 0x4E && b[3] == 0x47) return true;   // PNG
        if (b[0] == 0xFF && b[1] == 0xD8) return true;                                     // JPEG
        return false;
    }

    public static bool IsImageFile(string path) {
        var head = new byte[4];
        using (var f = File.OpenRead(path)) { if (f.Read(head, 0, 4) < 4) return false; }
        return IsImage(head);
    }
}
'@
}

# File names in libretro-thumbnails replace these characters with _
function ConvertTo-ArtName ([string]$Name) { return ($Name -replace '[&*/:`<>?\\|"]', '_') }

function Get-RegionOrder ([string]$Name) {
    if ($Name -match '\((USA|World)[,)]|, USA[,)]') { return 0 }
    if ($Name -match '\(Europe[,)]|, Europe[,)]') { return 1 }
    if ($Name -match '\(Japan[,)]') { return 2 }
    return 3
}

# What libretro-thumbnails has for a system: names by exact name and by title
function Get-ArtIndex ([string[]]$Repos) {
    $exact = @{}; $byKey = @{}
    foreach ($repo in $Repos) {
        # GitHub's passing server errors, and a dropped or reset connection (no answer at all): wait and ask again
        for ($try = 1; ; $try++) {
            try { $tree = Invoke-RestMethod "https://api.github.com/repos/libretro-thumbnails/$repo/git/trees/master?recursive=1" -Headers @{ 'User-Agent' = 'rom-cover-art' }; break }
            catch {
                $code = try { [int]$_.Exception.Response.StatusCode } catch { 0 }
                if (($code -gt 0 -and $code -lt 500) -or $try -ge 3) { throw }
                Start-Sleep -Seconds (3 * $try)
            }
        }
        foreach ($item in $tree.tree) {
            if ($item.path -notmatch '^Named_Boxarts/(.+)\.png$') { continue }
            $name = $Matches[1]
            $ref = @{ Repo = $repo; Name = $name }
            if (-not $exact.ContainsKey($name)) { $exact[$name] = $ref }
            $key = ConvertTo-Key ($name -replace '\s*\(.*$', '')
            if (-not $byKey.ContainsKey($key)) { $byKey[$key] = New-Object System.Collections.Generic.List[object] }
            $byKey[$key].Add($ref)
        }
    }
    return @{ Exact = $exact; ByKey = $byKey }
}

function Find-Art ($Index, [string[]]$Names, [string[]]$Titles) {
    foreach ($n in $Names) {
        $a = ConvertTo-ArtName $n
        if ($Index.Exact.ContainsKey($a)) { return @{ Ref = $Index.Exact[$a]; How = $(if ($n -eq $Names[0]) { 'exact' } else { 'other version' }) } }
    }
    foreach ($t in $Titles) {
        $key = ConvertTo-Key $t
        if (-not $key -or -not $Index.ByKey.ContainsKey($key)) { continue }
        $best = @($Index.ByKey[$key] | Sort-Object { Get-RegionOrder $_.Name }, { $_.Name.Length })[0]
        return @{ Ref = $best; How = 'same title' }
    }
    return $null
}

$failed = New-Object System.Collections.Generic.List[string]
foreach ($sys in $Systems) {
    Write-Host "`n=== $($sys.Name)" -ForegroundColor Cyan
    if (-not (Test-Path -LiteralPath $sys.Folder)) {
        $how = if ($sys.Arcade) { 'Clean-Arcade.ps1 -Mode Copy' } else { "Clean-Roms.ps1 -Mode Copy -Only $($sys.Name)" }
        Write-Host "  Not built yet: run $how first" -ForegroundColor Gray; continue
    }
    # one system's trouble (GitHub unreachable for a moment) never stops the others
    try { $index = Get-ArtIndex $sys.Repos }
    catch {
        Write-Warning "  $($sys.Name): no cover art this time ($($_.Exception.Message))"
        $failed.Add($sys.Name); continue
    }
    Write-Host "  $($index.Exact.Count) pictures available"

    # Every name of each game, so a retitled version (Rockman / Mega Man) still finds art
    $family = @{}; $parentOf = @{}
    if ($sys.Dats.Count) { Update-Dats }
    foreach ($d in $sys.Dats) {
        foreach ($g in (Read-DatGames $d)) {
            $parentOf[$g.Name] = $g.Parent
            if (-not $family.ContainsKey($g.Parent)) { $family[$g.Parent] = New-Object System.Collections.Generic.List[string] }
            $family[$g.Parent].Add($g.Name)
        }
    }

    # The games: from the cleanup report, or the files themselves
    $reportPath = Join-Path $sys.Folder '_cleanup report.csv'
    if ($sys.Arcade) {
        # the arcade report (in the Arcade folder) lists both emulators' games, with their full titles
        $reportPath = Join-Path (Split-Path $sys.Folder -Parent) '_cleanup report.csv'
        $games = if (Test-Path -LiteralPath $reportPath) {
            @(Import-Csv -LiteralPath $reportPath | Where-Object { $_.Action -eq 'kept' -and $_.Emulator -eq $sys.Arcade -and $_.Genre -notin 'BIOS', 'Samples' } |
              ForEach-Object { @{ Rom = $_.Output; NoIntro = $_.Title } })
        } else { @() }
    }
    elseif (Test-Path -LiteralPath $reportPath) {
        $games = @(Import-Csv -LiteralPath $reportPath | Where-Object { $_.Action -like 'kept*' } |
          ForEach-Object { @{ Rom = $_.Output; NoIntro = $_.NoIntro } })
    } else {
        $games = @(Get-ChildItem -LiteralPath $sys.Folder -File | Where-Object { $_.Extension -ne '.csv' } |
          ForEach-Object { @{ Rom = $_.FullName; NoIntro = '' } })
    }
    # ROM hacks Add-RomHacks.ps1 patched in: their base game's art
    $hackList = Join-Path $sys.Folder '_hacks.csv'
    if (-not $sys.Arcade -and (Test-Path -LiteralPath $hackList)) {
        $games += @(Import-Csv -LiteralPath $hackList | Where-Object { $_.File } | ForEach-Object { @{ Rom = (Join-Path $sys.Folder $_.File); NoIntro = $_.Base } })
    }

    $artDir = Join-Path $sys.Folder 'Cover Art'
    $rows = New-Object System.Collections.Generic.List[object]
    $urls = New-Object System.Collections.Generic.List[string]
    $paths = New-Object System.Collections.Generic.List[string]
    $pending = New-Object System.Collections.Generic.List[object]
    $seenGame = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    foreach ($g in $games) {
        # Path inside the system folder. The report may hold paths from before the
        # folder was moved or renamed, so fall back to "[Hacks\]name".
        $root = $sys.Folder.TrimEnd('\') + '\'
        if ($g.Rom.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { $rel = $g.Rom.Substring($root.Length) }
        else {
            $rel = Split-Path $g.Rom -Leaf
            $sub = Split-Path (Split-Path $g.Rom -Parent) -Leaf
            if (Test-Path -LiteralPath (Join-Path (Join-Path $root $sub) $rel)) { $rel = Join-Path $sub $rel }
        }
        # disc games: one picture per game, named after it without the disc number
        if ($sys.Discs) {
            $rel = ([IO.Path]::GetFileNameWithoutExtension($g.Rom) -replace '\s*\(Disc \d+\)', '') + '.png'
            if (-not $seenGame.Add($rel)) { continue }
        }
        $dest = Join-Path $artDir ([IO.Path]::ChangeExtension($rel, '.png'))
        $names = @()
        if ($g.NoIntro) {
            $names += $g.NoIntro
            $parent = $parentOf[$g.NoIntro]
            if ($parent -and $family.ContainsKey($parent)) {
                $names += @($family[$parent] | Where-Object { $_ -ne $g.NoIntro } | Sort-Object { Get-RegionOrder $_ }, { $_ -match '\((Proto|Beta|Demo|Sample)' }, { $_.Length })
            }
        }
        $plain = ([IO.Path]::GetFileNameWithoutExtension($g.Rom) -replace '\s*\(.*$', '').Trim()
        $titles = @($plain)
        if ($g.NoIntro) { $titles = @(($g.NoIntro -replace '\s*\(.*$', '').Trim()) + $titles }
        $found = Find-Art $index $names $titles
        $row = [pscustomobject]@{ Game = $rel; Art = ''; How = ''; Picture = '' }
        if (-not $found) { $row.How = 'not found'; $rows.Add($row); continue }
        $row.Art = "$($found.Ref.Repo)/$($found.Ref.Name)"; $row.How = $found.How; $row.Picture = $dest
        $rows.Add($row)
        if ((Test-Path -LiteralPath $dest) -and [ArtFetcher]::IsImageFile($dest)) { continue }
        $urls.Add("https://raw.githubusercontent.com/libretro-thumbnails/$($found.Ref.Repo)/master/Named_Boxarts/$([Uri]::EscapeDataString($found.Ref.Name)).png")
        $paths.Add($dest); $pending.Add($row)
    }

    Write-Host "  $(@($rows | Where-Object { $_.Picture }).Count) of $($rows.Count) games have art; downloading $($urls.Count)"
    if ($urls.Count) {
        $results = [ArtFetcher]::Fetch($urls.ToArray(), $paths.ToArray(), $Parallel)
        for ($i = 0; $i -lt $results.Length; $i++) {
            if ($results[$i]) { $pending[$i].How = "download failed: $($results[$i])"; $pending[$i].Picture = '' }
        }
    }
    $null = [IO.Directory]::CreateDirectory($artDir)
    $rows | Sort-Object How, Game | Export-Csv -LiteralPath (Join-Path $artDir '_cover art report.csv') -NoTypeInformation -Encoding UTF8
    $rows | Group-Object { $_.How -replace ':.*$', '' } | ForEach-Object { Write-Host ("  {0,-16} {1}" -f $_.Name, $_.Count) }
}
if ($failed.Count) {
    Write-Warning "No cover art for $($failed -join ', '): run Get-CoverArt.ps1 again later (pictures you already have are kept)."
    exit 1
}
