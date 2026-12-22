<#
.SYNOPSIS
    EXPERIMENTAL: builds a separate collection of only the best-rated games of
    each system, from your sets. Needs internet.

.DESCRIPTION
    *** Experimental. Needs internet. Use it only on a folder you don't mind
    *** having cleared completely and built again: never your main
    *** collection, and not a micro SD card or a collection you have put work
    *** into.

    How it works:
      1. Ratings are downloaded (needs internet) and kept for -MaxAgeDays:
         - LaunchBox Games Database community ratings: always, no key needed;
         - IGDB (critic and user ratings): when IGDB_CLIENT_ID and
           IGDB_CLIENT_SECRET are set;
         - RAWG (user ratings): when RAWG_API_KEY is set.
         The keys are optional: without them, LaunchBox alone is used.
         -KeysHelp says how to get them (free).
      2. Each system's games are ranked. Ratings are weighted by how many
         people voted, so a game rated 5 stars by ten people doesn't beat a
         classic rated 4.7 by a thousand; where several sources rate a game,
         they are pooled.
      3. The collection is built the usual way (Clean-Roms, Clean-Discs,
         Clean-Arcade: one version per game by your region order, plain names,
         zipped), keeping only the -Top N best-rated games of each system that
         are in your sets, then cover art is fetched. Each system folder gets
         "_top games.csv": the ranking down to the last game kept, with each
         game's ratings and whether it is in the collection, not in your sets,
         or left out by a rule.

    The rules: by default the rule switches you give apply (e.g. -DropAll
    leaves out sports games even when they are top-rated). -IgnoreRules leaves
    out the category, multi-pack and exception rules: the ratings alone decide.
    Hacks are left out unless -IncludeHacks (a hack only counts when it is
    rated under its own name); unlicensed games with -DropUnlicensed.

    IGDB and RAWG rate a game, not one system's version of it, so their
    ratings only count on the system a game first came out on (ports don't
    borrow the original's rating). Packs and compilations, and the console
    games of multi-game arcade boards (PlayChoice-10 and the like), are not
    ranked.

    The folder (-Target) must be new, empty, or one Get-TopGames made before:
    a rebuild deletes everything it wrote there last time first. It is refused
    when it is (or is inside, or holds) your main collection, or a whole drive.

.PARAMETER Target
    The folder for the top games: new, empty, or made by Get-TopGames before
    (it is cleared on every build). Never your main collection. Default: the
    window's choice (ROM_TOP_TARGET).

.PARAMETER Top
    How many games of each system. Default 50 (the window offers 25 to 500).

.PARAMETER Only
    Systems to do (default all).

.PARAMETER Plan
    Show the rankings and what would be kept; write nothing in the folder.

.PARAMETER IgnoreRules
    The ratings alone decide: no category, multi-pack or exception rules.

.PARAMETER IncludeHacks
    Hacks can make the list (only when rated under their own name).

.PARAMETER DropUnlicensed
    Leave out unlicensed games (bootlegs, unofficial carts, arcade bootlegs): they are neither ranked nor kept.

.PARAMETER NoArt
    No cover art.

.PARAMETER KeysHelp
    How to get the optional IGDB and RAWG keys (free), and where to put them.

.PARAMETER Workspace
    Temporary folder for unpacking archives, this run.

.EXAMPLE
    .\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll -Plan
    The rankings, and what would be kept.

.EXAMPLE
    .\Get-TopGames.ps1 -Target "C:\Top games" -Top 100 -IgnoreRules
    The 100 best-rated games of each system you have, whatever their kind.

.NOTES
    Each build step runs as its own powershell.exe, as in Update-Collection.ps1.
#>
param(
    [string]$Target, [int]$Top = 50, [string[]]$Only = @(), [switch]$Plan,
    [switch]$IgnoreRules, [switch]$IncludeHacks, [switch]$NoArt, [switch]$KeysHelp, [string]$Workspace,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'

$KeysHelpText = @'
Rating keys for top-games (optional, free)
=========================================
Without keys, top-games uses the LaunchBox Games Database's community ratings (no key needed). Two more sources
make the ranking better; each needs a free key. Nothing stops without them.

IGDB (critic and user ratings; run by Twitch):
  1. Sign in at https://dev.twitch.tv/login (a free Twitch account; Twitch asks you to turn on two-factor
     authentication first: https://www.twitch.tv/settings/security).
  2. Open https://dev.twitch.tv/console/apps and press "Register Your Application":
       Name: anything (e.g. "my rom tools"), OAuth Redirect URLs: http://localhost,
       Category: Application Integration, Client Type: Confidential.
  3. Open the app ("Manage"): copy the Client ID, press "New Secret" and copy the Client Secret.
  More: https://api-docs.igdb.com/#account-creation

RAWG (user ratings):
  1. Make a free account at https://rawg.io/signup.
  2. Get your key at https://rawg.io/apidocs ("Get API Key"; it asks what it's for: e.g. "personal ROM
     collection tool").

Where to put them (they are personal: never put them in the tools folder or share them):
  - In the window: Top games tab, "Rating keys...": paste them and press Save.
  - Or as user environment variables (Windows: in a terminal, then open a new one):
        setx IGDB_CLIENT_ID "your client id"
        setx IGDB_CLIENT_SECRET "your client secret"
        setx RAWG_API_KEY "your key"
    Linux / macOS: export the same names in your shell profile (~/.bashrc, ~/.zshrc).
'@
if ($KeysHelp) { Write-Host $KeysHelpText; return }
if ($Top -lt 1) { throw '-Top: give a number of games, 1 or more.' }

if ($Workspace) { $env:ROM_WORKSPACE = [IO.Path]::GetFullPath($Workspace) }
. "$PSScriptRoot\RomDats.ps1"
$Marker = '_top games collection.txt'
$PriorVotes = 25
# IGDB and RAWG rate a game, not one system's version of it: a game's rating counts on a system only when it came out
# there first (or within $FirstGrace seconds of its first release). The Japanese twins of a system count as the same system.
$FirstGrace = 183 * 86400
$IgdbTwins = @{ NES = @(99, 51); SNES = @(58); N64 = @(416) }   # Famicom, Famicom Disk System, Super Famicom, 64DD
$IgdbNotGames = @(1, 2, 3, 5, 6, 7, 13, 14)   # game types: DLC, expansion, bundle, mod, episode, season, pack, update
# IGDB files these as bundles, but they are one game: they are rated (and count as out first) like any other
$NotPacks = @('Kirby Super Star', 'Super Mario Advance 4: Super Mario Bros. 3')
$Utf8 = New-Object Text.UTF8Encoding $false
$Inv = [Globalization.CultureInfo]::InvariantCulture
$Cart = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; GG = 'Game Gear'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket' }
$Disc = [ordered]@{ PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD' }
$all = @($Cart.Keys) + @($Disc.Keys) + @('ARCADE')
function Get-FolderName ([string]$Sys) { if ($Cart.Contains($Sys)) { $Cart[$Sys] } elseif ($Disc.Contains($Sys)) { $Disc[$Sys] } else { 'Arcade' } }

$Sources = $TopSources

$Only = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
foreach ($o in $Only) { if ($all -notcontains $o) { throw "-Only: unknown system '$o'. Use: $($all -join ', ')" } }
$selected = if ($Only) { @($all | Where-Object { $Only -contains $_ }) } else { $all }

function Get-Saved ([string]$Name) { $v = [Environment]::GetEnvironmentVariable($Name); if (-not $v) { $v = [Environment]::GetEnvironmentVariable($Name, 'User') }; "$v".Trim() }
$Keys = @{ IgdbId = Get-Saved 'IGDB_CLIENT_ID'; IgdbSecret = Get-Saved 'IGDB_CLIENT_SECRET'; Rawg = Get-Saved 'RAWG_API_KEY' }
function Get-KeysBlurb {
    $out = @('Ratings: LaunchBox Games Database (community ratings, no key needed)')
    $out += $(if ($Keys.IgdbId -and $Keys.IgdbSecret) { '         IGDB: used' } else { '         IGDB: not used (no key: set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET)' })
    $out += $(if ($Keys.Rawg) { '         RAWG: used' } else { '         RAWG: not used (no key: set RAWG_API_KEY)' })
    if (-not ($Keys.IgdbId -and $Keys.IgdbSecret -and $Keys.Rawg)) {
        $out += '         Optional and free; more sources rank better. How: Get-TopGames.ps1 -KeysHelp, or "Rating keys..." in the window.'
    }
    if ($script:LimitNotes) {
        foreach ($s in $script:LimitNotes.Keys) {
            if ($script:LimitNotes[$s].Count) { $out += "         $s ran out of requests during this run, so these systems used what was there: $($script:LimitNotes[$s] -join '; '). Run Get-TopGames again later to fill them in." }
        }
    }
    $out -join "`n"
}

# ------------------------------------------------------------------ the folder
function Test-Under ([string]$Path, [string]$Root) {
    if (-not $Path -or -not $Root) { return $false }
    $p = [IO.Path]::GetFullPath($Path).TrimEnd('\', '/'); $r = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
    return ($p -ieq $r -or $p.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase))
}
if (-not $Target) { $Target = $env:ROM_TOP_TARGET }
if (-not $Target) { $Target = [Environment]::GetEnvironmentVariable('ROM_TOP_TARGET', 'User') }
if (-not $Target) { $Target = Get-GuiSaved 'TopTarget' }
if (-not $Target) {
    Write-Host ('Say where the top games go: -Target <folder> (a new or empty folder, or one Get-TopGames made before). ' +
                'Not your main collection: Get-TopGames clears the folder on every build.') -ForegroundColor Red
    exit 1
}
if (Test-DriveRoot $Target) {
    $t = $Target; if ($t -match '^[A-Za-z]:$') { $t += '\' }
    Write-Host "Get-TopGames can't use a whole drive ($t): give a new folder on it, such as $(Join-Path ($t.TrimEnd('\', '/') + '\') 'Top games')." -ForegroundColor Red
    exit 1
}
$T = [IO.Path]::GetFullPath($Target).TrimEnd('\', '/')
if ($CuratedRoot -and ((Test-Under $T $CuratedRoot) -or (Test-Under $CuratedRoot $T))) {
    Write-Host ("$T is (or is inside, or holds) your main collection ($([IO.Path]::GetFullPath($CuratedRoot).TrimEnd('\'))). " +
                'Get-TopGames clears its folder on every build: give it a folder of its own.') -ForegroundColor Red
    exit 1
}
if ((Test-Path -LiteralPath $T -PathType Container) -and @(Get-ChildItem -LiteralPath $T -Force | Select-Object -First 1).Count -and
    -not (Test-Path -LiteralPath (Join-Path $T $Marker))) {
    Write-Host "$T is not empty and was not made by Get-TopGames. Give it a new or empty folder: it is cleared on every build." -ForegroundColor Red
    exit 1
}

Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$order = Resolve-RegionOrder $PSBoundParameters
Write-Host "*** Get-TopGames is EXPERIMENTAL and needs internet. Use it only on a folder you don't mind having cleared and built again." -ForegroundColor Yellow
Write-Host ("Top games: $T on $(Get-DriveText $T); the best $Top of each system" + $(if ($IgnoreRules) { '; ratings only (-IgnoreRules)' } else { '; your rules apply' }) +
            $(if ($IncludeHacks) { '; hacks can make the list' } else { '' })) -ForegroundColor Cyan
Write-Host (Get-KeysBlurb)

# ------------------------------------------------------------------ ratings
# A ratings file: "G<tab>platform<tab>name<tab>rating 0-5<tab>votes<tab>release type<tab>other names (separated by U+001F)"
# and "M<tab>arcade set<tab>name" lines; IGDB and RAWG files: "name<tab>rating<tab>votes<tab>other names".
$RatingsDir = Join-Path $DatDir 'ratings'
$null = [IO.Directory]::CreateDirectory($RatingsDir)
$Sep = [char]0x1f
# the shortest digits that read back as the same number, as Python writes it (Windows PowerShell's 'R' can give 17)
function ConvertTo-ShortNumber ([double]$N) {
    if ($N -eq [Math]::Floor($N) -and [Math]::Abs($N) -lt 1e15) { return ([long]$N).ToString($Inv) }
    foreach ($p in 15, 16) { $s = $N.ToString("G$p", $Inv); if ([double]::Parse($s, $Inv) -eq $N) { return $s } }
    $N.ToString('G17', $Inv)
}

function ConvertTo-Field ([string]$s) { ("$s" -replace "[`t`r`n$Sep]", ' ') }

if (-not ('TopGamesLaunchBox' -as [type])) {
    Add-Type -ReferencedAssemblies System.Xml, System.IO.Compression, System.IO.Compression.FileSystem -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Xml;
public static class TopGamesLaunchBox {
    static string Clean(string s) { return (s ?? "").Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ').Replace('\u001f', ' '); }
    static Dictionary<string, string> Fields(XmlReader r) {
        var f = new Dictionary<string, string>();
        using (var sub = r.ReadSubtree()) {
            sub.Read(); sub.Read();
            while (!sub.EOF) {
                if (sub.NodeType == XmlNodeType.Element && sub.Depth == 1) { string n = sub.Name; f[n] = sub.ReadElementContentAsString(); }
                else sub.Read();
            }
        }
        return f;
    }
    static string Get(Dictionary<string, string> f, string k) { string v; return f.TryGetValue(k, out v) ? v : ""; }
    // Reads the LaunchBox metadata zip and writes the ratings of the wanted platforms (and the MAME set names)
    public static int Write(string zipPath, string tsvPath, string[] platforms) {
        var want = new HashSet<string>(platforms);
        var games = new Dictionary<string, string[]>();
        var alts = new Dictionary<string, List<string>>();
        var mame = new Dictionary<string, string>();
        var settings = new XmlReaderSettings { DtdProcessing = DtdProcessing.Ignore, IgnoreWhitespace = true };
        using (var z = ZipFile.OpenRead(zipPath)) {
            using (var s = z.GetEntry("Metadata.xml").Open())
            using (var r = XmlReader.Create(s, settings)) {
                while (r.Read()) {
                    if (r.NodeType != XmlNodeType.Element || r.Depth != 1) continue;
                    if (r.Name == "Game") {
                        var f = Fields(r);
                        string p = Get(f, "Platform"), cr = Get(f, "CommunityRating");
                        double rating; int votes;
                        if (!want.Contains(p) || cr == "" || !double.TryParse(cr, NumberStyles.Float, CultureInfo.InvariantCulture, out rating)) continue;
                        string vc = Get(f, "CommunityRatingCount");
                        if (vc == "") votes = 0;
                        else if (!int.TryParse(vc, NumberStyles.Integer, CultureInfo.InvariantCulture, out votes)) continue;
                        games[Get(f, "DatabaseID")] = new[] { p, Get(f, "Name"), rating.ToString("R", CultureInfo.InvariantCulture), votes.ToString(CultureInfo.InvariantCulture), Get(f, "ReleaseType") };
                    } else if (r.Name == "GameAlternateName") {
                        var f = Fields(r);
                        string id = Get(f, "DatabaseID");
                        List<string> l;
                        if (!alts.TryGetValue(id, out l)) { l = new List<string>(); alts[id] = l; }
                        l.Add(Get(f, "AlternateName"));
                    }
                }
            }
            using (var s = z.GetEntry("Mame.xml").Open())
            using (var r = XmlReader.Create(s, settings)) {
                while (r.Read()) {
                    if (r.NodeType != XmlNodeType.Element || r.Depth != 1 || r.Name != "MameFile") continue;
                    var f = Fields(r);
                    mame[Get(f, "FileName").ToLowerInvariant()] = Get(f, "Name");
                }
            }
        }
        using (var w = new StreamWriter(tsvPath, false, new UTF8Encoding(false))) {
            w.NewLine = "\n";
            foreach (var kv in games) {
                var g = kv.Value;
                List<string> l;
                var others = new List<string>();
                if (alts.TryGetValue(kv.Key, out l)) foreach (var a in l) if (a != "") others.Add(Clean(a));
                w.WriteLine("G\t" + Clean(g[0]) + "\t" + Clean(g[1]) + "\t" + g[2] + "\t" + g[3] + "\t" + Clean(g[4]) + "\t" + string.Join("\u001f", others));
            }
            foreach (var kv in mame) w.WriteLine("M\t" + Clean(kv.Key) + "\t" + Clean(kv.Value));
        }
        return games.Count;
    }
}
'@
}

function Test-RatingStale ([string]$Path) { $RefreshDats -or -not (Test-Path -LiteralPath $Path) -or (Get-Item -LiteralPath $Path).LastWriteTime -lt (Get-Date).AddDays(-$MaxAgeDays) }

# @{ Platforms = @{ platform = list of @(name, rating, votes, others[], kind) }; Mame = ordered @{ set = name } }
# No LaunchBox ratings yet: copy the ones shipped with the tools (tools\roms\dat-seed), dated as when they were packed,
# so a download replaces them once they are out of date and the internet works
function Restore-SeedRatings ([string]$TPath) {
    $rel = 'ratings\launchbox-ratings-3.tsv'
    $src = Join-Path $SeedDir $rel
    if ((Test-Path -LiteralPath $TPath) -or -not (Test-Path -LiteralPath $src)) { return }
    Copy-Item -LiteralPath $src -Destination $TPath
    $when = (Get-SeedInfo)[$rel]
    if ($when) { (Get-Item -LiteralPath $TPath).LastWriteTimeUtc = $when }
    Write-Host "  using the LaunchBox ratings shipped with the tools (packed $((Get-Item -LiteralPath $TPath).LastWriteTime.ToString('yyyy-MM-dd'))); newer ones are downloaded when they are out of date and the internet works."
}

# @{ Platforms = @{ platform = list of @(name, rating, votes, others[], kind) }; Mame = ordered @{ set = name } }
# From the LaunchBox Games Database: a 110 MB download, read once per download into a small ratings file (the one
# shipped with the tools when there is none yet). Without internet, the ratings already there are used.
function Get-LaunchBox {
    $zpath = Join-Path $RatingsDir 'launchbox-metadata.zip'
    $tpath = Join-Path $RatingsDir 'launchbox-ratings-3.tsv'
    Restore-SeedRatings $tpath
    $mtime = { param($p) if (Test-Path -LiteralPath $p) { (Get-Item -LiteralPath $p).LastWriteTimeUtc } else { $null } }
    $zipNewer = (& $mtime $zpath) -and (& $mtime $tpath) -and (& $mtime $zpath) -gt (& $mtime $tpath).AddSeconds(1)
    $fresh = (Test-Path -LiteralPath $tpath) -and -not $zipNewer -and -not (Test-RatingStale $tpath)
    if (-not $fresh) {
        if (Test-RatingStale $zpath) {
            Write-Host '  downloading the LaunchBox Games Database (about 110 MB)...'
            try {
                $wc = New-Object Net.WebClient; $wc.Headers['User-Agent'] = 'rom-tools/1.0 (top-games)'
                $wc.DownloadFile('https://gamesdb.launchbox-app.com/Metadata.zip', "$zpath.part")
                Move-Item -LiteralPath "$zpath.part" -Destination $zpath -Force
            } catch {
                if (-not (Test-Path -LiteralPath $zpath) -and -not (Test-Path -LiteralPath $tpath)) { throw "Could not download the LaunchBox ratings ($($_.Exception.Message)). Get-TopGames needs internet the first time." }
                $have = if ((Test-Path -LiteralPath $zpath) -and (-not (Test-Path -LiteralPath $tpath) -or (& $mtime $zpath) -gt (& $mtime $tpath))) { $zpath } else { $tpath }
                Write-Warning "Could not refresh the LaunchBox ratings ($($_.Exception.Message)); using the ones from $((Get-Item -LiteralPath $have).LastWriteTime.ToString('yyyy-MM-dd'))."
            }
        }
        if ((Test-Path -LiteralPath $zpath) -and (-not (Test-Path -LiteralPath $tpath) -or (& $mtime $tpath) -lt (& $mtime $zpath).AddSeconds(-1))) {
            Write-Host '  reading the LaunchBox ratings (a minute or so, once per download)...'
            $want = [string[]]@($Sources.Values | ForEach-Object { $_[0] } | ForEach-Object { $_ })
            [void][TopGamesLaunchBox]::Write($zpath, $tpath, $want)
            (Get-Item -LiteralPath $tpath).LastWriteTimeUtc = (& $mtime $zpath)   # as old as the download it was read from
        }
    }
    $lb = @{ Platforms = @{}; Mame = [ordered]@{} }
    foreach ($line in [IO.File]::ReadAllLines($tpath, [Text.Encoding]::UTF8)) {
        $f = $line.Split("`t")
        if ($f[0] -eq 'G') {
            if (-not $lb.Platforms.ContainsKey($f[1])) { $lb.Platforms[$f[1]] = New-Object System.Collections.Generic.List[object] }
            $others = if ($f[6]) { $f[6].Split($Sep) } else { @() }
            $lb.Platforms[$f[1]].Add(@($f[2], [double]::Parse($f[3], $Inv), [int]$f[4], $others, $f[5]))
        } elseif ($f[0] -eq 'M') { $lb.Mame[$f[1]] = $f[2] }
    }
    return $lb
}

# An IGDB or RAWG ratings file: "name<tab>rating<tab>votes<tab>other names<tab>tag" lines. The tag says whether the
# rating counts on this system: IGDB "first" (came out here first), "later" (a port or later release), "pack" (a
# bundle, add-on and the like); RAWG "one" (on one family of systems only) or "many".
function Read-Entries ([string]$Path) {
    @(foreach ($line in [IO.File]::ReadAllLines($Path, [Text.Encoding]::UTF8)) {
        $f = $line.Split("`t")
        if ($f.Count -lt 3) { continue }
        ,@($f[0], [Math]::Round([double]::Parse($f[1], $Inv), 4), [int]$f[2], $(if ($f.Count -gt 3 -and $f[3]) { $f[3].Split($Sep) } else { @() }), $(if ($f.Count -gt 4) { $f[4] } else { '' }))
    })
}
function Write-Entries ([string]$Path, $Entries) {
    $lines = @(foreach ($e in $Entries) { "$(ConvertTo-Field $e[0])`t$(ConvertTo-ShortNumber $e[1])`t$($e[2])`t$((@($e[3] | ForEach-Object { ConvertTo-Field $_ })) -join $Sep)`t$($e[4])" })
    [IO.File]::WriteAllText($Path, $(if ($lines.Count) { ($lines -join "`n") + "`n" } else { '' }), $Utf8)
}

# IGDB and RAWG: the sources out of requests this run, and what each system got instead (for the summary)
$script:OutOfRequests = @{}
$script:Unreachable = @{}   # sources that could not be reached this run: not asked again
$script:LimitNotes = [ordered]@{ IGDB = New-Object System.Collections.Generic.List[string]; RAWG = New-Object System.Collections.Generic.List[string] }
# JSON from a rating source. HTTP 429 (too many requests) is retried a few times after a short wait; when it persists,
# or the source says its allowance is used up, the error message starts with OUT-OF-REQUESTS|
function Invoke-RatingRequest ([hashtable]$Request) {
    for ($attempt = 0; ; $attempt++) {
        # read as UTF-8 whatever the reply says (Windows PowerShell reads replies that name no character set as
        # Latin-1); a JSON array is passed on item by item
        try {
            $resp = Invoke-WebRequest @Request -UserAgent 'rom-tools/1.0 (top-games)' -UseBasicParsing
            $res = [Text.Encoding]::UTF8.GetString($resp.RawContentStream.ToArray()) | ConvertFrom-Json
            foreach ($x in @($res)) { $x }
            return
        }
        catch {
            $resp = $_.Exception.Response
            if (-not $resp) { throw }
            $code = [int]$resp.StatusCode
            $body = "$($_.ErrorDetails.Message)".Trim(); if ($body.Length -gt 300) { $body = $body.Substring(0, 300) }
            if ($code -eq 429) {
                $wait = 0.0; [void][double]::TryParse("$($resp.Headers['Retry-After'])", [Globalization.NumberStyles]::Float, $Inv, [ref]$wait)
                if ($attempt -lt 3 -and $wait -le 10) { Start-Sleep -Milliseconds ([int](1000 * [Math]::Max($wait, [Math]::Pow(2, $attempt)))); continue }
                throw "OUT-OF-REQUESTS|HTTP 429, too many requests$(if ($body) { ": $body" })"
            }
            if (($code -eq 401 -or $code -eq 403) -and $body -match 'limit|quota|exceed') { throw "OUT-OF-REQUESTS|HTTP ${code}: $body" }
            throw
        }
    }
}
# The ratings a system gets once a source is out of requests: what this run got before it stopped, else the last saved
# copy (even an old one), else none. Noted for the summary; a partial list is not saved.
function Get-OutOfRequestsRatings ([string]$Source, [string]$System, [string]$Path, $Partial, [string]$Why) {
    if ($Why) {
        $script:OutOfRequests[$Source] = $true
        Write-Warning "$Source has no requests left for now ($Why). Carrying on with the ratings already fetched; run Get-TopGames again later to fill in the rest."
    }
    $old = if (Test-Path -LiteralPath $Path) { @(Read-Entries $Path) } else { @() }
    if ($Partial -and $Partial.Count -and $Partial.Count -ge $old.Count) { $script:LimitNotes[$Source].Add("$System (only the first $($Partial.Count) ratings)"); return $Partial.ToArray() }
    if ($old.Count) { $script:LimitNotes[$Source].Add("$System (the saved copy from $((Get-Item -LiteralPath $Path).LastWriteTime.ToString('yyyy-MM-dd')))"); return $old }
    $script:LimitNotes[$Source].Add("$System (none)")
    return @()
}

$script:IgdbToken = $null
function Get-Igdb ([string]$System) {
    if (-not ($Keys.IgdbId -and $Keys.IgdbSecret) -or -not $Sources[$System][1].Count) { return @() }
    $path = Join-Path $RatingsDir "igdb-$System-2.tsv"
    if (-not (Test-RatingStale $path)) { return Read-Entries $path }
    if ($script:OutOfRequests['IGDB']) { return Get-OutOfRequestsRatings 'IGDB' $System $path $null '' }
    if ($script:Unreachable['IGDB']) { if (Test-Path -LiteralPath $path) { return Read-Entries $path } else { return @() } }
    $out = New-Object System.Collections.Generic.List[object]
    try {
        if (-not $script:IgdbToken) {
            $tok = Invoke-RatingRequest @{ Method = 'Post'; Uri = 'https://id.twitch.tv/oauth2/token'
                Body = @{ client_id = $Keys.IgdbId; client_secret = $Keys.IgdbSecret; grant_type = 'client_credentials' } }
            $script:IgdbToken = $tok.access_token
        }
        $group = @($Sources[$System][1]) + @($IgdbTwins[$System] | Where-Object { $null -ne $_ })
        $ids = ($group | ForEach-Object { "$_" }) -join ','
        for ($page = 0; $page -lt 6; $page++) {   # the 3000 most-rated games
            $body = "fields name,total_rating,total_rating_count,alternative_names.name,game_type,release_dates.platform,release_dates.date; where platforms = ($ids) & total_rating_count > 0; sort total_rating_count desc; limit 500; offset $($page * 500);"
            $rows = @(Invoke-RatingRequest @{ Method = 'Post'; Uri = 'https://api.igdb.com/v4/games'; Body = $body; ContentType = 'text/plain'
                Headers = @{ 'Client-ID' = $Keys.IgdbId; 'Authorization' = "Bearer $($script:IgdbToken)"; 'Accept' = 'application/json' } })
            foreach ($r in $rows) {
                if ($null -ne $r.total_rating) { $out.Add(@([string]$r.name, [Math]::Round([double]$r.total_rating / 20.0, 4), [int]$r.total_rating_count, @($r.alternative_names | ForEach-Object { [string]$_.name }), (Get-IgdbTag $r $group))) }
            }
            Start-Sleep -Milliseconds 300   # IGDB allows 4 requests a second
            if ($rows.Count -lt 500) { break }
        }
    } catch {
        $msg = "$($_.Exception.Message)"
        if ($msg.StartsWith('OUT-OF-REQUESTS|')) { return Get-OutOfRequestsRatings 'IGDB' $System $path $out $msg.Substring(16) }
        $old = Test-Path -LiteralPath $path
        $down = $_.Exception -is [Net.WebException] -and -not $_.Exception.Response
        if ($down) { $script:Unreachable['IGDB'] = $true }
        Write-Warning ("IGDB ratings for $System could not be read ($msg); carrying on " + $(if ($old) { "with the saved copy from $((Get-Item -LiteralPath $path).LastWriteTime.ToString('yyyy-MM-dd'))." } else { 'without them.' }) +
                       $(if ($down) { ' IGDB is not asked again in this run (saved copies are still used).' } else { ' Check the keys (Get-TopGames.ps1 -KeysHelp).' }))
        if ($old) { return Read-Entries $path } else { return @() }
    }
    Write-Entries $path $out
    return Read-Entries $path
}

# Whether an IGDB game's rating counts on the system with these platform ids: 'first' when it came out there first
# (or about then), 'later' for a port or later release, 'pack' for a bundle, add-on and the like
function Get-IgdbTag ($R, $Group) {
    $gt = $R.game_type; if ($gt -is [Management.Automation.PSCustomObject]) { $gt = $gt.id }
    if ($null -ne $gt -and $IgdbNotGames -contains [int]$gt) { return 'pack' }
    $dates = @(foreach ($d in @($R.release_dates)) { if ($d -and $d.date) { ,@([int]$d.platform, [long]$d.date) } })
    if (-not $dates.Count) { return 'first' }   # no dates: nothing says it came out elsewhere first
    $here = @(foreach ($d in $dates) { if ($Group -contains $d[0]) { $d[1] } })
    $min = [long]::MaxValue; foreach ($d in $dates) { if ($d[1] -lt $min) { $min = $d[1] } }
    if ($here.Count -and ($here | Measure-Object -Minimum).Minimum -le $min + $FirstGrace) { 'first' } else { 'later' }
}

$script:RawgPlatforms = $null
function Get-Rawg ([string]$System) {
    if (-not $Keys.Rawg -or -not $Sources[$System][2].Count) { return @() }
    $path = Join-Path $RatingsDir "rawg-$System-2.tsv"
    if (-not (Test-RatingStale $path)) { return Read-Entries $path }
    if ($script:OutOfRequests['RAWG']) { return Get-OutOfRequestsRatings 'RAWG' $System $path $null '' }
    if ($script:Unreachable['RAWG']) { if (Test-Path -LiteralPath $path) { return Read-Entries $path } else { return @() } }
    $key = [Uri]::EscapeDataString($Keys.Rawg)
    $out = New-Object System.Collections.Generic.List[object]
    try {
        if ($null -eq $script:RawgPlatforms) {
            $script:RawgPlatforms = @{}; $url = "https://api.rawg.io/api/platforms?key=$key&page_size=50"
            while ($url) {
                $d = Invoke-RatingRequest @{ Uri = $url }
                foreach ($p in $d.results) { $script:RawgPlatforms[([string]$p.name).ToLowerInvariant()] = $p.id }
                $url = $d.next
            }
        }
        $ids = @($Sources[$System][2] | Where-Object { $script:RawgPlatforms.ContainsKey($_.ToLowerInvariant()) } | ForEach-Object { "$($script:RawgPlatforms[$_.ToLowerInvariant()])" })
        if (-not $ids.Count) { return @() }
        for ($page = 1; $page -le 15; $page++) {   # the 600 most-added games
            $d = Invoke-RatingRequest @{ Uri = "https://api.rawg.io/api/games?key=$key&platforms=$($ids -join ',')&ordering=-added&page_size=40&page=$page" }
            foreach ($r in $d.results) {
                if ($r.ratings_count) {
                    $fams = @($r.parent_platforms | ForEach-Object { $_.platform.id } | Sort-Object -Unique)
                    $out.Add(@([string]$r.name, [double]$r.rating, [int]$r.ratings_count, @(), $(if ($fams.Count -le 1) { 'one' } else { 'many' })))
                }
            }
            if (-not $d.next) { break }
        }
    } catch {
        $msg = "$($_.Exception.Message)"
        if ($msg.StartsWith('OUT-OF-REQUESTS|')) { return Get-OutOfRequestsRatings 'RAWG' $System $path $out $msg.Substring(16) }
        $old = Test-Path -LiteralPath $path
        $down = $_.Exception -is [Net.WebException] -and -not $_.Exception.Response
        if ($down) { $script:Unreachable['RAWG'] = $true }
        Write-Warning ("RAWG ratings for $System could not be read ($msg); carrying on " + $(if ($old) { "with the saved copy from $((Get-Item -LiteralPath $path).LastWriteTime.ToString('yyyy-MM-dd'))." } else { 'without them.' }) +
                       $(if ($down) { ' RAWG is not asked again in this run (saved copies are still used).' } else { ' Check the key (Get-TopGames.ps1 -KeysHelp).' }))
        if ($old) { return Read-Entries $path } else { return @() }
    }
    Write-Entries $path $out
    return Read-Entries $path
}

# The ranking of a system, best first. Each source's entries are joined by title (other names too); a game's score is
# all its votes pooled with $PriorVotes votes of the system's average. Entries of one source are never joined to each
# other (two games can share another name); a name a game is known by first (its own before other names) stays with it.
function Get-Ranking ([string]$System, $Lb) {
    $games = New-Object System.Collections.Generic.List[object]
    # keys compare exactly, as in Python (a plain table would make 'gross' and the German spelling with a sharp s one key)
    $own = (New-Object Collections.Hashtable ([StringComparer]::Ordinal)); $other = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    $add = {
        param($source, $entries)
        $best = New-Object Collections.Specialized.OrderedDictionary ([StringComparer]::Ordinal)
        foreach ($e in $entries) {   # one entry per title and source: the most-voted
            $kk = ConvertTo-TopKey $e[0]
            if ($kk -and (-not $best.Contains($kk) -or $e[2] -gt $best[$kk][2])) { $best[$kk] = $e }
        }
        foreach ($kk in @($best.Keys)) {
            $e = $best[$kk]
            $okeys = @($e[3] | ForEach-Object { ConvertTo-TopKey $_ })
            $found = @($own[$kk], $other[$kk]) + @($okeys | ForEach-Object { if ($_) { $own[$_] } }) + @($okeys | ForEach-Object { if ($_) { $other[$_] } })
            $g = $null
            foreach ($x in $found) { if ($null -ne $x -and $null -eq $x[$source]) { $g = $x; break } }
            if ($null -eq $g) {
                $g = @{ Title = $e[0]; LaunchBox = $null; IGDB = $null; RAWG = $null; TKeys = New-Object System.Collections.Generic.HashSet[string]; TSets = New-Object System.Collections.Generic.HashSet[string] }
                $games.Add($g)
            }
            $g[$source] = @($e[1], $e[2])
            [void]$g.TKeys.Add($kk)
            if (-not $own.ContainsKey($kk)) { $own[$kk] = $g }
            foreach ($o in $okeys) { if ($o) { [void]$g.TKeys.Add($o); if (-not $other.ContainsKey($o)) { $other[$o] = $g } } }
        }
    }
    # Not ranked, from any source: packs and compilations (by their names, and the ones IGDB calls bundles, e.g.
    # 'Super Mario Bros. / Duck Hunt', unless a real game has that name too), and in arcades the console games of
    # multi-game boards (PlayChoice-10 and the like: sets pc_, nss_, mp_, mt_), rated as the console games.
    # LaunchBox rates hacks and add-ons too: hacks only with -IncludeHacks, unlicensed games not with
    # -DropUnlicensed, add-ons never.
    $notPackKeys = New-Object System.Collections.Generic.HashSet[string]   # (variable names ignore case: not $notPacks)
    foreach ($n in $NotPacks) { [void]$notPackKeys.Add((ConvertTo-TopKey $n)) }
    $ig = @(foreach ($e in @(Get-Igdb $System)) {
        if ($e[4] -eq 'pack' -and $notPackKeys.Contains((ConvertTo-TopKey $e[0]))) { ,@($e[0], $e[1], $e[2], $e[3], 'first') } else { ,$e } })
    $packs = New-Object System.Collections.Generic.HashSet[string]
    foreach ($e in $ig) { if ($e[4] -eq 'pack') { [void]$packs.Add((ConvertTo-TopKey $e[0])) } }
    foreach ($e in $ig) { if ($e[4] -ne 'pack') { [void]$packs.Remove((ConvertTo-TopKey $e[0])) } }
    if ($System -eq 'ARCADE') {
        $board = New-Object System.Collections.Generic.HashSet[string]; $plain = New-Object System.Collections.Generic.HashSet[string]
        foreach ($s in $Lb.Mame.Keys) { if ($s -cmatch '^(pc|nss|mp|mt)_') { [void]$board.Add((ConvertTo-TopKey $Lb.Mame[$s])) } else { [void]$plain.Add((ConvertTo-TopKey $Lb.Mame[$s])) } }
        $board.ExceptWith($plain); $packs.UnionWith($board)
    }
    $single = { param($e) -not (Test-Compilation $e[0]) -and -not $packs.Contains((ConvertTo-TopKey $e[0])) }
    $lbEntries = @(foreach ($p in $Sources[$System][0]) { if ($Lb.Platforms.ContainsKey($p)) { foreach ($e in $Lb.Platforms[$p]) {
        if ($e[4] -ne 'DLC' -and ($IncludeHacks -or $e[4] -ne 'ROM Hack') -and (-not $DropUnlicensed -or $e[4] -ne 'Unlicensed') -and (& $single $e)) { ,@($e[0], $e[1], $e[2], $e[3]) } } } })
    & $add 'LaunchBox' $lbEntries
    $ratedHere = New-Object System.Collections.Generic.HashSet[string]   # the games LaunchBox rates on this system
    foreach ($kk in $own.Keys) { [void]$ratedHere.Add($kk) }; foreach ($kk in $other.Keys) { [void]$ratedHere.Add($kk) }
    # IGDB and RAWG rate a game, not this system's version: only games that came out here first count. RAWG has no
    # dates per system and lists some games on systems they never came out on: it only adds to games LaunchBox or
    # IGDB rate here, follows IGDB where IGDB knows the game (not when IGDB also lists a later release of that name,
    # whose rating RAWG's is), else counts games on one family of systems only.
    $first = New-Object System.Collections.Generic.HashSet[string]; $later = New-Object System.Collections.Generic.HashSet[string]
    foreach ($e in $ig) { if ($e[4] -eq 'first') { [void]$first.Add((ConvertTo-TopKey $e[0])) } else { [void]$later.Add((ConvertTo-TopKey $e[0])) } }
    & $add 'IGDB' @(foreach ($e in $ig) { if ($e[4] -eq 'first' -and (& $single $e)) { ,@($e[0], $e[1], $e[2], $e[3]) } })
    & $add 'RAWG' @(foreach ($e in @(Get-Rawg $System)) {
        $kk = ConvertTo-TopKey $e[0]
        $counts = if ($first.Contains($kk)) { -not $later.Contains($kk) } else { -not $later.Contains($kk) -and $e[4] -eq 'one' -and $ratedHere.Contains($kk) }
        if ($counts -and (& $single $e)) { ,@($e[0], $e[1], $e[2], $e[3]) } })
    if ($System -eq 'ARCADE') {
        foreach ($s in $Lb.Mame.Keys) {
            $k = ConvertTo-TopKey $Lb.Mame[$s]
            $g = $own[$k]; if ($null -eq $g) { $g = $other[$k] }
            if ($null -ne $g) { [void]$g.TSets.Add($s) }
        }
    }
    # added up one by one, as the Python version does; IGDB and RAWG ratings are kept to 4 decimals so both agree
    $total = 0; $sum = 0.0
    foreach ($g in $games) { foreach ($s in 'LaunchBox', 'IGDB', 'RAWG') { if ($g[$s]) { $sum += $g[$s][0] * $g[$s][1]; $total += $g[$s][1] } } }
    $mean = if ($total) { $sum / $total } else { 3.0 }
    foreach ($g in $games) {
        $v = 0; $rv = 0.0
        foreach ($s in 'LaunchBox', 'IGDB', 'RAWG') { if ($g[$s]) { $rv += $g[$s][0] * $g[$s][1]; $v += $g[$s][1] } }
        $g.Votes = $v
        $g.Score = ($rv + $PriorVotes * $mean) / ($v + $PriorVotes)
        $g.Order = [BitConverter]::ToString([Text.Encoding]::BigEndianUnicode.GetBytes($g.Title.ToLowerInvariant()))
    }
    return @($games | Sort-Object @{ Expression = { $_.Score }; Descending = $true }, @{ Expression = { $_.Votes }; Descending = $true }, @{ Expression = { $_.Order } })
}

Write-Host "`n##### Ratings" -ForegroundColor Magenta
$lb = Get-LaunchBox
$ranksDir = Join-Path $WorkRoot 'top-games\ranks'
if (Test-Path -LiteralPath $ranksDir) { Remove-Item -LiteralPath $ranksDir -Recurse -Force }
$null = [IO.Directory]::CreateDirectory($ranksDir)
$rankings = @{}
foreach ($s in $selected) {
    $r = @(Get-Ranking $s $lb)
    $rankings[$s] = $r
    $lines = New-Object System.Collections.Generic.List[string]; $lines.Add("N`t$Top")
    $seenK = (New-Object Collections.Hashtable ([StringComparer]::Ordinal)); $seenS = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    for ($i = 0; $i -lt $r.Count; $i++) {
        foreach ($k in $r[$i].TKeys) { if (-not $seenK.ContainsKey($k)) { $seenK[$k] = $true; $lines.Add("K`t$k`t$($i + 1)") } }
        foreach ($k in $r[$i].TSets) { if (-not $seenS.ContainsKey($k)) { $seenS[$k] = $true; $lines.Add("S`t$k`t$($i + 1)") } }
    }
    [IO.File]::WriteAllText((Join-Path $ranksDir "$s.tsv"), ($lines -join "`n") + "`n", $Utf8)
    $note = if ($Top -gt $r.Count) { " (asked for ${Top}: every rated game you have is kept)" } else { '' }
    $best = (@($r | Select-Object -First 3 | ForEach-Object { $_.Title })) -join ', '
    Write-Host ("  ${s}: $($r.Count.ToString('N0', $Inv)) rated games known$note" + $(if ($best) { "; best: $best" } else { '' }))
    if (-not $r.Count) { Write-Warning "${s}: no ratings found, so no $s games will be kept." }
}

# ------------------------------------------------------------------ the build
# the build scripts keep only the ranked games (Select-TopGames), in this folder
$env:ROM_TOP_RANKS = $ranksDir
$env:ROM_TARGET = $T
$env:ROMTOOLS_TARGET_SHOWN = '1'
$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$common = New-Object System.Collections.Generic.List[string]
$commonArgs = @()
if (-not $IgnoreRules) { $commonArgs += @(Get-KeepArgs $PSBoundParameters) }
$commonArgs += @(Get-DatArgs) + @('-RegionOrder', ($order -join ','))
foreach ($a in $commonArgs) { $common.Add([string]$a) }
foreach ($s in 'DropTranslations', 'DropPrototypes', 'DropUnlicensed', 'DropHomebrew', 'NoZip') { if ($PSBoundParameters[$s]) { $common.Add("-$s") } }
if (-not $IncludeHacks) { $common.Add('-DropHacks') }
$failures = New-Object System.Collections.Generic.List[string]
$paramCache = @{}
function Get-ScriptParams ([string]$Script) {
    if (-not $paramCache.ContainsKey($Script)) {
        $ast = [Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $Script), [ref]$null, [ref]$null)
        $paramCache[$Script] = @($ast.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath })
    }
    return $paramCache[$Script]
}
# Runs one script with its own arguments plus the common options it accepts
function Invoke-Step ([string]$Title, [string]$Script, [string[]]$Arguments = @()) {
    Write-Host "`n##### $Title" -ForegroundColor Magenta
    $accepts = Get-ScriptParams $Script
    $list = New-Object System.Collections.Generic.List[string]
    foreach ($a in $Arguments) { $list.Add($a) }
    $extra = @($common)
    for ($i = 0; $i -lt $extra.Count; $i++) {
        $name = $extra[$i]
        $value = if ($i + 1 -lt $extra.Count -and -not $extra[$i + 1].StartsWith('-')) { $i++; $extra[$i] } else { $null }
        if ($accepts -notcontains $name.TrimStart('-')) { continue }
        if ($list -contains $name) { continue }
        $list.Add($name); if ($null -ne $value) { $list.Add($value) }
    }
    & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot $Script) @list
    if ($LASTEXITCODE) { $failures.Add("$Title (exit code $LASTEXITCODE)"); Write-Warning "$Title failed; carrying on with the next step" }
}

$cartSel = @($selected | Where-Object { $Cart.Contains($_) })
$discSel = @($selected | Where-Object { $Disc.Contains($_) })
if ($Plan) {
    $rep = Join-Path (Join-Path $ToolsRoot 'reports') 'top games plan'
    if ($cartSel.Count) { Invoke-Step "Plan: $($cartSel -join ', ')" 'Clean-Roms.ps1' @('-Mode', 'Plan', '-Only', ($cartSel -join ','), '-ReportDir', $rep) }
    if ($discSel.Count) { Invoke-Step "Plan: $($discSel -join ', ')" 'Clean-Discs.ps1' @('-Mode', 'Plan', '-Only', ($discSel -join ','), '-ReportDir', $rep) }
    if ($selected -contains 'ARCADE') { Invoke-Step 'Plan: ARCADE' 'Clean-Arcade.ps1' @('-Mode', 'Plan', '-ReportDir', $rep) }
    Write-Host "`nPlan only: nothing was written in $T. The plans are in $rep (`"kept`" rows are the top games you have)."
    Write-Host (Get-KeysBlurb)
    exit $(if ($failures.Count) { 1 } else { 0 })
}

Write-Host "`n##### Clearing the folder" -ForegroundColor Magenta
$markerPath = Join-Path $T $Marker
if (Test-Path -LiteralPath $markerPath) {
    $n = 0
    foreach ($line in [IO.File]::ReadAllLines($markerPath, [Text.Encoding]::UTF8)) {
        if (-not $line.StartsWith('  ')) { continue }
        $name = $line.Trim()
        if (-not $name -or $name -match '[\\/]' -or $name -eq '.' -or $name -eq '..') { continue }   # only names directly in the folder
        $p = Join-Path $T $name
        if (Test-Path -LiteralPath $p -PathType Container) { Remove-Item -LiteralPath $p -Recurse -Force; $n++ }
        elseif (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force; $n++ }
    }
    Remove-Item -LiteralPath $markerPath -Force
    Write-Host "  cleared the last top-games build ($n folders and files)"
}
$null = [IO.Directory]::CreateDirectory($T)
$written = @($selected | ForEach-Object { Get-FolderName $_ }) + @('_reports')
[IO.File]::WriteAllText($markerPath, ("Made by top-games (EXPERIMENTAL) of Kid-Boffo's ROM Utilities: the best-rated $Top games of each system. " +
    "Every top-games build deletes what is listed below first,`nso put nothing of your own in those folders.`n`nWritten here:`n" +
    (($written | ForEach-Object { "  $_`n" }) -join '')), $Utf8)
$rep = Join-Path $T '_reports'
if ($cartSel.Count) { Invoke-Step "Build: $($cartSel -join ', ')" 'Clean-Roms.ps1' @('-Mode', 'Copy', '-Only', ($cartSel -join ','), '-ReportDir', $rep) }
if ($discSel.Count) { Invoke-Step "Build: $($discSel -join ', ')" 'Clean-Discs.ps1' @('-Mode', 'Copy', '-Only', ($discSel -join ','), '-ReportDir', $rep) }
if ($selected -contains 'ARCADE') { Invoke-Step 'Build: ARCADE' 'Clean-Arcade.ps1' @('-Mode', 'Copy', '-ReportDir', $rep) }
if (-not $NoArt) {
    $art = @(foreach ($s in $selected) { if (Test-Path -LiteralPath (Join-Path $T (Get-FolderName $s)) -PathType Container) { if ($s -eq 'ARCADE') { 'FBNEO'; 'MAME' } else { $s } } })
    if ($art.Count) { Invoke-Step 'Cover art' 'Get-CoverArt.ps1' @('-Only', ($art -join ',')) }
}

# _top games.csv in a system folder: the ranking down to the last game kept, and what became of each
function Write-TopList ([string]$Sys, $Ranking) {
    $d = Join-Path $T (Get-FolderName $Sys)
    $rep = Join-Path $d '_cleanup report.csv'
    if (-not (Test-Path -LiteralPath $rep)) { return @(0, 0) }
    $picked = @{}
    $pp = Join-Path $ranksDir "$Sys.picked.tsv"
    if (Test-Path -LiteralPath $pp) { foreach ($line in [IO.File]::ReadAllLines($pp, [Text.Encoding]::UTF8)) { $f = $line.Split("`t"); if ($f[0]) { $picked[[int]$f[0]] = $f[1] } } }
    # what the report says about each title: the file kept, or the rule that left it out (a rule's reason before
    # "another copy" and the like, which only say a better copy of the same game was found)
    $status = @{}
    $minor = '^(?i)(identical copy|other version|another copy|another version|replaced by|not in the top|not a top game)'
    foreach ($r in @(Import-Csv -LiteralPath $rep -Encoding UTF8)) {
        $props = $r.PSObject.Properties
        $file = if ($props['Output'] -and $r.Output) { $r.Output } elseif ($props['Source']) { $r.Source } else { '' }
        $names = @(foreach ($c in 'NoIntro', 'Game', 'Title', 'Set') { if ($props[$c]) { $props[$c].Value } }) +
                 @([IO.Path]::GetFileNameWithoutExtension([IO.Path]::GetFileName("$file")) -replace '\s*[\(\[].*$', '')
        $kept = $r.Action -eq 'kept' -and $props['Output'] -and $r.Output
        $val = if ($kept) { @(0, "in the collection: $([IO.Path]::GetFileName($r.Output))") }
               else { @($(if ($r.Reason -match $minor) { 2 } else { 1 }), ('left out: ' + ($r.Reason -replace '^left out \((.*)\)$', '$1'))) }
        foreach ($n in $names) {
            $kk = if ($n) { ConvertTo-TopKey ($n -replace '\s*\(.*$', '') } else { '' }
            if ($kk -and (-not $status.ContainsKey($kk) -or $val[0] -lt $status[$kk][0] -or ($val[0] -eq $status[$kk][0] -and [string]::CompareOrdinal($val[1], $status[$kk][1]) -lt 0))) { $status[$kk] = $val }
        }
    }
    $rows = New-Object System.Collections.Generic.List[object]; $have = 0
    $lastPicked = if ($picked.Count) { ($picked.Keys | Measure-Object -Maximum).Maximum } else { 0 }
    for ($i = 1; $i -le $Ranking.Count; $i++) {
        $g = $Ranking[$i - 1]
        $found = @(foreach ($kk in $g.TKeys) { if ($status.ContainsKey($kk)) { ,$status[$kk] } })
        $found = @($found | Sort-Object @{ Expression = { $_[0] } }, @{ Expression = { [BitConverter]::ToString([Text.Encoding]::BigEndianUnicode.GetBytes($_[1])) } })
        if ($picked.ContainsKey($i)) { $st = if ($found.Count -and $found[0][0] -eq 0) { $found[0][1] } else { 'in the collection' }; $have++ }
        elseif ($found.Count -and $found[0][0] -eq 1) { $st = $found[0][1] }
        elseif ($found.Count) { $st = 'in your sets, not kept (another version, or below the cut)' }
        else { $st = 'not in your sets' }
        $fmt = { param($x) if ($x) { "$($x[0].ToString('0.00', $Inv)) ($($x[1]) votes)" } else { '' } }
        $rows.Add([pscustomobject][ordered]@{ Rank = $i; Game = $g.Title; Score = $g.Score.ToString('0.00', $Inv); LaunchBox = & $fmt $g.LaunchBox
                                             IGDB = & $fmt $g.IGDB; RAWG = & $fmt $g.RAWG; Status = $st })
        if ($have -ge $picked.Count -and $i -ge $lastPicked) { break }
    }
    $rows | Export-Csv -LiteralPath (Join-Path $d '_top games.csv') -NoTypeInformation -Encoding UTF8
    return @($have, @($rows | Where-Object { $_.Status -eq 'not in your sets' }).Count)
}

Write-Host "`n##### Top games" -ForegroundColor Magenta
foreach ($s in $selected) {
    $res = Write-TopList $s $rankings[$s]
    if (Test-Path -LiteralPath (Join-Path $T (Get-FolderName $s)) -PathType Container) {
        $extra = if ($res[1]) { "; $($res[1]) better-rated games are not in your sets" } else { '' }
        Write-Host "  ${s}: $($res[0]) of the top $Top kept$extra (see $(Get-FolderName $s)\_top games.csv)"
    }
}
Write-Host "`nTop games: $T"
Write-Host (Get-KeysBlurb)
if ($failures.Count) { Write-Warning "Some steps failed: $($failures -join '; ')"; exit 1 }
