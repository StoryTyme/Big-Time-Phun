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
         - RAWG (user ratings): when RAWG_API_KEY is set;
         - arcade games: Progetto-SNAPS' bestgames.ini (AntoPISA's scores of
           about 3,500 arcade games, no key needed);
         - vouchers, for games rated by too few people: one many people
           play, speedrun or read about is ranked anyway (when rated above
           the quality cut). RetroAchievements (how many play it there; when
           RA_API_KEY is set), IGDB (its share of IGDB's "played" marks; with
           the IGDB keys), speedrun.com (how many speedrun it; no key) and
           Wikipedia (how many read its article a day; no key). Only those
           games are looked up.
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
    ratings only count on the system a game first came out on, and only when
    it came out nowhere else at about the same time (ports and versions made
    alongside don't borrow the original's rating). RAWG's only count for games
    on one family of systems.

    Not ranked (so never kept):
      - packs and compilations (their games are ranked on their own), and the
        console games of multi-game arcade boards (PlayChoice-10 and the like);
      - -LeaveOut kinds of games, by LaunchBox's genres: educational and casino
        games by default (quiz and board games too, when asked);
      - with -DropHomebrew / -DropUnlicensed, homebrew / unlicensed games (arcade games: by catver.ini's genres too);
      - games rated by too few people: the bar is set per system (about 20
        votes on big systems, 3 on small ones like the WonderSwan; 30 on the
        C64, whose ratings were stuffed, or 20 for games IGDB also knows), or
        -MinVotes.
    The bottom third of each system's ranked games is left out (the quality
    cut), so a system can get fewer than -Top; -Fill fills up to -Top anyway
    (still only ranked games). Each system's "_top games.csv" and the build reports
    say why a game was left out.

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

.PARAMETER DropHomebrew
    Leave out homebrew (games made by fans or small makers, often long after the system): they are neither ranked nor kept.

.PARAMETER LeaveOut
    Kinds of games never ranked, by LaunchBox's genres: education (learning, typing, drawing), casino (pachinko,
    slots, poker, blackjack), quiz (quiz and trivia), board (chess, mahjong, shogi, Monopoly); or none.
    Default: education,casino. Packs and compilations are never ranked.

.PARAMETER MinVotes
    Games rated by fewer people are not ranked. Default: set per system (the votes of its 300th most-voted game,
    3 to 20; C64 30, or 20 for games IGDB knows). 0: no minimum.

.PARAMETER Fill
    Fill up to -Top with games in the system's bottom third too (by default the bottom third of each system is
    left out, so a system can get fewer).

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
    [string]$Target, [string]$Top = '50', [string[]]$Only = @(), [switch]$Plan,
    [switch]$IgnoreRules, [switch]$IncludeHacks, [switch]$NoArt, [switch]$KeysHelp, [string]$Workspace,
    [string[]]$LeaveOut, [int]$MinVotes = -1, [switch]$Fill,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll, [switch]$OnlyRegions,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile,
    [string]$RanksTo   # Export-Roms.ps1 -Top: only writes the rankings, into this folder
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

RetroAchievements (how many people play a game; vouches for games rated by too few people):
  1. Make a free account at https://retroachievements.org ("Sign up"; confirm your email).
  2. Open your settings, https://retroachievements.org/settings (or the control panel,
     https://retroachievements.org/controlpanel.php): copy the "Web API Key".

No key is needed for speedrun.com and Wikipedia (they vouch for games rated by too few people, as does IGDB
with its key): they are always used.

Where to put them (they are personal: never put them in the tools folder or share them):
  - In the window: Top games tab, "Rating keys...": paste them and press Save.
  - Or as user environment variables (Windows: in a terminal, then open a new one):
        setx IGDB_CLIENT_ID "your client id"
        setx IGDB_CLIENT_SECRET "your client secret"
        setx RAWG_API_KEY "your key"
        setx RA_API_KEY "your web API key"
    Linux / macOS: export the same names in your shell profile (~/.bashrc, ~/.zshrc).
'@
if ($KeysHelp) { Write-Host $KeysHelpText; return }
if ($Top -match '(^|[=:,\s])0+(?=[,\s]|$)') { throw '-Top: give a number of games, 1 or more. To leave a system out, use -Only with the systems you want.' }
$leave = if ($PSBoundParameters.ContainsKey('LeaveOut')) { @($LeaveOut -split ',' | ForEach-Object { $_.Trim().ToLowerInvariant() } | Where-Object { $_ -and $_ -ne 'none' }) } else { @('education', 'casino') }
foreach ($x in $leave) { if (@('education', 'casino', 'quiz', 'board') -notcontains $x) { throw "-LeaveOut: unknown kind '$x'. Use: education, casino, quiz, board, or none" } }
if ($IgnoreRules) { $leave = @() }
if ($PSBoundParameters.ContainsKey('MinVotes') -and $MinVotes -lt 0) { throw '-MinVotes: give 0 or more.' }

if ($Workspace) { $env:ROM_WORKSPACE = [IO.Path]::GetFullPath($Workspace) }
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\ExportRules.ps1"
$Tops = ConvertTo-Top $Top; if (-not $Tops.Base) { $Tops = New-Top 50 $Tops.By }
$Marker = '_top games collection.txt'
$PriorVotes = 25
# IGDB and RAWG rate a game, not one system's version of it: a game's rating counts on a system only when it came out
# there first (or within $FirstGrace seconds of its first release). The Japanese twins of a system count as the same system.
$FirstGrace = 183 * 86400
$IgdbTwins = @{ NES = @(99, 51); SNES = @(58); N64 = @(416) }   # Famicom, Famicom Disk System, Super Famicom, 64DD
$IgdbNotGames = @(1, 2, 3, 5, 6, 7, 13, 14)   # game types: DLC, expansion, bundle, mod, episode, season, pack, update
# Kinds of games -LeaveOut can leave out (education and casino by default), by LaunchBox's genres
$Kinds = [ordered]@{ education = 'educational'; casino = 'casino'; quiz = 'quiz or trivia'; board = 'board' }
$DefaultLeaveOut = @('education', 'casino')
$GenreKinds = @{ 'Education' = 'education'; 'Casino' = 'casino'; 'Quiz' = 'quiz'; 'Board Game' = 'board' }
# Games rated by too few people aren't ranked: a system's bar is the votes of its 300th most-voted game, at least
# $MinVotesLow and at most $MinVotesHigh (big systems need about 20 votes, small ones like the WonderSwan 3).
# The C64's LaunchBox ratings were stuffed (dozens of obscure games, most starting with a digit, rated near 5 by
# 20-29 people), so it needs 30; a game IGDB also lists on the C64 needs only $MinVotesIgdb's 20 (IGDB knows the
# real classics with that few votes, Wizard of Wor or Defender of the Crown, and none of the stuffed ones). Without
# an IGDB key every C64 game needs 30.
$MinVotesRank = 300; $MinVotesLow = 3; $MinVotesHigh = 20
$MinVotesSystem = @{ C64 = 30 }
$MinVotesIgdb = @{ C64 = 20 }
# Homebrew that stays even with -DropHomebrew (the user's choice: well-loved games made long after their system)
$TopHomebrewKept = @('Assembloids')
# Arcade games: catver.ini's genres (the one Clean-Arcade uses) say what kind a set is, too
$CatverUrl = 'https://raw.githubusercontent.com/libretro/mame2003-plus-libretro/master/metadata/catver.ini'
$CatverKinds = @(@('^(Casino|Slot Machine|Gambling|Medal Game)\b', 'casino'), @('^Quiz\b', 'quiz'), @('^(Tabletop|Board Game)\b', 'board'))
$CatverPack = '^MultiGame / Compilation\b'
# Progetto-SNAPS' bestgames.ini: AntoPISA's scores of arcade games (0 to 100, in bands of 10), refreshed with each
# MAME release. One person's opinion, so it weighs as $SnapsVotes votes in the score: a nudge. It doesn't count
# towards the votes a game needs to be ranked ($MinVotesRank): those are people's votes.
# No license is given for it, so it is downloaded to dat\ratings, never shipped.
$SnapsUrl = 'https://raw.githubusercontent.com/AntoPISA/MAME_SupportFiles/main/bestgames.ini/bestgames.ini'
$SnapsVotes = 10
$SourceNames = @('LaunchBox', 'IGDB', 'RAWG', 'SNAPS')
# RetroAchievements: how many people play a game there (with its achievements). A game rated by too few people, but
# rated above the system's quality cut, is ranked anyway when at least $RaMinPlayers play it there.
# RetroAchievements' own system numbers; the run checks them against its list of systems (the word given here must
# be in the name) and leaves out any that doesn't match.
$RaMinPlayers = 1000
$RaConsoles = @{ NES = @(7, 'NES'); SNES = @(3, 'SNES'); GB = @(4, 'Game Boy'); GBC = @(6, 'Game Boy Color'); GBA = @(5, 'Game Boy Advance')
    MD = @(1, 'Genesis'); N64 = @(2, 'Nintendo 64'); PCE = @(8, 'PC Engine'); WSC = @(53, 'WonderSwan'); NDS = @(18, 'DS'); '3DS' = @(62, '3DS'); LYNX = @(13, 'Lynx')
    A2600 = @(25, '2600'); A5200 = @(50, '5200'); GG = @(15, 'Game Gear'); SMS = @(11, 'Master System'); SG1000 = @(33, 'SG-1000'); A7800 = @(51, '7800'); COLECO = @(44, 'ColecoVision'); INTV = @(45, 'Intellivision'); VECTREX = @(46, 'Vectrex'); CHANF = @(57, 'Channel F'); POKEMINI = @(24, 'Pokemon Mini'); VB = @(28, 'Virtual Boy'); NGP = @(14, 'Neo Geo Pocket'); PS1 = @(12, 'PlayStation')
    PS2 = @(21, 'PlayStation 2'); PSP = @(41, 'PlayStation Portable'); SAT = @(39, 'Saturn'); DC = @(40, 'Dreamcast'); PCECD = @(76, 'PC Engine CD'); SCD = @(9, 'Sega CD')
    ARCADE = @(27, 'Arcade') }
$RaApi = 'https://retroachievements.org/API/'
$Utf8 = New-Object Text.UTF8Encoding $false
$Inv = [Globalization.CultureInfo]::InvariantCulture
$Cart = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; A5200 = 'Atari 5200'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; VECTREX = 'Vectrex'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket' }
$Disc = [ordered]@{ PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; SCD = 'Sega CD' }
$all = @($Cart.Keys) + @($Disc.Keys) + @('ARCADE')
function Get-FolderName ([string]$Sys) { if ($Cart.Contains($Sys)) { $Cart[$Sys] } elseif ($Disc.Contains($Sys)) { $Disc[$Sys] } else { 'Arcade' } }

$Sources = $TopSources

$Only = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
foreach ($o in $Only) { if ($all -notcontains $o) { throw "-Only: unknown system '$o'. Use: $($all -join ', ')" } }
$selected = if ($Only) { @($all | Where-Object { $Only -contains $_ }) } else { $all }

function Get-Saved ([string]$Name) { $v = [Environment]::GetEnvironmentVariable($Name); if (-not $v) { $v = Get-Remembered $Name }; "$v".Trim() }
$Keys = @{ IgdbId = Get-Saved 'IGDB_CLIENT_ID'; IgdbSecret = Get-Saved 'IGDB_CLIENT_SECRET'; Rawg = Get-Saved 'RAWG_API_KEY'; Ra = Get-Saved 'RA_API_KEY' }
function Get-KeysBlurb {
    $out = @('Ratings: LaunchBox Games Database (community ratings, no key needed)')
    $out += $(if ($Keys.IgdbId -and $Keys.IgdbSecret) { '         IGDB: used' } else { '         IGDB: not used (no key: set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET)' })
    $out += $(if ($Keys.Rawg) { '         RAWG: used' } else { '         RAWG: not used (no key: set RAWG_API_KEY)' })
    $out += "         Arcade: Progetto-SNAPS' bestgames.ini too (no key needed)"
    $out += $(if ($Keys.Ra) { '         RetroAchievements: used (vouches for games rated by too few people)' } else { '         RetroAchievements: not used (no key: set RA_API_KEY)' })
    $out += '         speedrun.com and Wikipedia: used (vouch for games rated by too few people; no key needed)'
    if (-not ($Keys.IgdbId -and $Keys.IgdbSecret -and $Keys.Rawg -and $Keys.Ra)) {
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
if (-not $RanksTo) {
if (-not $Target) { $Target = $env:ROM_TOP_TARGET }
if (-not $Target) { $Target = Get-Remembered 'ROM_TOP_TARGET' }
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
if ((Test-Path -LiteralPath $T -PathType Container) -and @(Get-ChildItem -LiteralPath $T -Force | Where-Object { $_.Name -ne $InUseName } | Select-Object -First 1).Count -and
    -not (Test-Path -LiteralPath (Join-Path $T $Marker))) {
    Write-Host "$T is not empty and was not made by Get-TopGames. Give it a new or empty folder: it is cleared on every build." -ForegroundColor Red
    exit 1
}
}

Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$order = Resolve-RegionOrder $PSBoundParameters
foreach ($k in @($Tops.By.Keys)) { if ($selected -notcontains $k) { $Tops.By.Remove($k) } }
if (-not $RanksTo) {
Write-Host "*** Get-TopGames is EXPERIMENTAL and needs internet. Use it only on a folder you don't mind having cleared and built again." -ForegroundColor Yellow
Write-Host ("Top games: $T on $(Get-DriveText $T); $(Get-TopWords $Tops)" + $(if ($IgnoreRules) { '; ratings only (-IgnoreRules)' } else { '; your rules apply' }) +
            $(if ($IncludeHacks) { '; hacks can make the list' } else { '' })) -ForegroundColor Cyan
$left = @($Kinds.Keys | Where-Object { $leave -contains $_ } | ForEach-Object { $Kinds[$_] }) + @(if ($DropHomebrew) { 'homebrew' }) + @(if ($DropUnlicensed) { 'unlicensed' })
Write-Host ('Not ranked: packs and compilations' + (($left | ForEach-Object { ", $_ games" }) -join '') +
            $(if ($MinVotes -lt 0) { ', games rated by too few people (the bar is set per system)' } elseif ($MinVotes) { ", games rated by fewer than $MinVotes people" } else { '' }) +
            $(if ($Fill) { '.' } else { ". Each system's bottom-rated third is left out too (-Fill: fill up to the top N anyway)." }))
Write-Host (Get-KeysBlurb)
}

# ------------------------------------------------------------------ ratings
# A ratings file: "G<tab>platform<tab>name<tab>rating 0-5<tab>votes<tab>release type<tab>other names<tab>genres" (lists
# separated by U+001F) and "M<tab>arcade set<tab>name" lines; IGDB and RAWG files: "name<tab>rating<tab>votes<tab>other names<tab>tag".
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

if (-not ('TopGamesLaunchBox2' -as [type])) {
    Add-Type -ReferencedAssemblies System.Xml, System.IO.Compression, System.IO.Compression.FileSystem -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Xml;
public static class TopGamesLaunchBox2 {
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
                        var genres = new List<string>();
                        foreach (var x in Get(f, "Genres").Split(';')) { string y = x.Trim(); if (y != "") genres.Add(Clean(y)); }
                        games[Get(f, "DatabaseID")] = new[] { p, Get(f, "Name"), rating.ToString("R", CultureInfo.InvariantCulture), votes.ToString(CultureInfo.InvariantCulture), Get(f, "ReleaseType"), string.Join("\u001f", genres) };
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
                w.WriteLine("G\t" + Clean(g[0]) + "\t" + Clean(g[1]) + "\t" + g[2] + "\t" + g[3] + "\t" + Clean(g[4]) + "\t" + string.Join("\u001f", others) + "\t" + g[5]);
            }
            foreach (var kv in mame) w.WriteLine("M\t" + Clean(kv.Key) + "\t" + Clean(kv.Value));
        }
        return games.Count;
    }
}
'@
}

# Deletes the older versions of a ratings file (e.g. igdb-NES-2.tsv once igdb-NES-3.tsv is written)
function Remove-OldRatings ([string]$Name) {
    if ($Name -notmatch '^(.*-)(\d+)(\.tsv)$') { return }
    $stem = $Matches[1]; $ver = [int]$Matches[2]
    foreach ($f in @(Get-ChildItem -LiteralPath $RatingsDir -File -ErrorAction SilentlyContinue)) {
        if ($f.Name -match ('^' + [regex]::Escape($stem) + '(\d+)\.tsv$') -and [int]$Matches[1] -lt $ver) { try { Remove-Item -LiteralPath $f.FullName -Force } catch { } }
    }
}

function Test-RatingStale ([string]$Path) { $RefreshDats -or -not (Test-Path -LiteralPath $Path) -or (Get-Item -LiteralPath $Path).LastWriteTime -lt (Get-Date).AddDays(-$MaxAgeDays) }

# No LaunchBox ratings yet: copy the ones shipped with the tools (tools\roms\dat-seed), dated as when they were packed,
# so a download replaces them once they are out of date and the internet works
function Restore-SeedRatings ([string]$TPath) {
    $rel = 'ratings\launchbox-ratings-5.tsv'
    $src = Join-Path $SeedDir $rel
    if ((Test-Path -LiteralPath $TPath) -or -not (Test-Path -LiteralPath $src)) { return }
    Copy-Item -LiteralPath $src -Destination $TPath
    $when = (Get-SeedInfo)[$rel]
    if ($when) { (Get-Item -LiteralPath $TPath).LastWriteTimeUtc = $when }
    Write-Host "  Using the LaunchBox ratings shipped with the tools (packed $((Get-Item -LiteralPath $TPath).LastWriteTime.ToString('yyyy-MM-dd'))); newer ones are downloaded when they are out of date and the internet works."
}

# @{ Platforms = @{ platform = list of @(name, rating, votes, others[], kind, genres[]) }; Mame = ordered @{ set = name } }
# From the LaunchBox Games Database: a 110 MB download, read once per download into a small ratings file (the one
# shipped with the tools when there is none yet). Without internet, the ratings already there are used.
function Get-LaunchBox {
    $zpath = Join-Path $RatingsDir 'launchbox-metadata.zip'
    $tpath = Join-Path $RatingsDir 'launchbox-ratings-5.tsv'
    # one made before the Vectrex was added (up to 1.22.0) has no ratings for it, and is made again
    if ((Test-Path -LiteralPath $tpath) -and -not @(Select-String -LiteralPath $tpath -Pattern "^G`tGCE Vectrex`t" -List).Count) { Remove-Item -LiteralPath $tpath }
    Restore-SeedRatings $tpath
    $mtime = { param($p) if (Test-Path -LiteralPath $p) { (Get-Item -LiteralPath $p).LastWriteTimeUtc } else { $null } }
    $zipNewer = (& $mtime $zpath) -and (& $mtime $tpath) -and (& $mtime $zpath) -gt (& $mtime $tpath).AddSeconds(1)
    $fresh = (Test-Path -LiteralPath $tpath) -and -not $zipNewer -and -not (Test-RatingStale $tpath)
    if (-not $fresh) {
        if (Test-RatingStale $zpath) {
            Write-Host '  Downloading the LaunchBox Games Database (about 110 MB)...'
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
            Write-Host '  Reading the LaunchBox ratings (a minute or so, once per download)...'
            $want = [string[]]@($Sources.Values | ForEach-Object { $_[0] } | ForEach-Object { $_ })
            [void][TopGamesLaunchBox2]::Write($zpath, $tpath, $want)
            (Get-Item -LiteralPath $tpath).LastWriteTimeUtc = (& $mtime $zpath)   # as old as the download it was read from
            Remove-OldRatings (Split-Path $tpath -Leaf)
        }
    }
    $lb = @{ Platforms = @{}; Mame = [ordered]@{} }
    foreach ($line in [IO.File]::ReadAllLines($tpath, [Text.Encoding]::UTF8)) {
        $f = $line.Split("`t")
        if ($f[0] -eq 'G') {
            if (-not $lb.Platforms.ContainsKey($f[1])) { $lb.Platforms[$f[1]] = New-Object System.Collections.Generic.List[object] }
            $others = if ($f[6]) { $f[6].Split($Sep) } else { @() }
            $genres = if ($f.Count -gt 7 -and $f[7]) { $f[7].Split($Sep) } else { @() }
            $lb.Platforms[$f[1]].Add(@($f[2], [double]::Parse($f[3], $Inv), [int]$f[4], $others, $f[5], $genres))
        } elseif ($f[0] -eq 'M') { $lb.Mame[$f[1]] = $f[2] }
    }
    return $lb
}

# An IGDB or RAWG ratings file: "name<tab>rating<tab>votes<tab>other names<tab>tag" lines. The tag says whether the
# rating counts on this system: IGDB "first" (came out here first, and only here then), "shared" (came out on other
# systems at about the same time), "later" (a port or later release), "pack" (a bundle, add-on and the like); RAWG
# "one" (on one family of systems only) or "many".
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
$script:LimitNotes = [ordered]@{ IGDB = New-Object System.Collections.Generic.List[string]; RAWG = New-Object System.Collections.Generic.List[string]; RetroAchievements = New-Object System.Collections.Generic.List[string]; 'speedrun.com' = New-Object System.Collections.Generic.List[string]; Wikipedia = New-Object System.Collections.Generic.List[string] }
# JSON from a rating source. HTTP 429 (too many requests) is retried a few times after a short wait (-Patient: more
# times, waiting longer, as Wikipedia asks); when it persists,
# or the source says its allowance is used up, the error message starts with OUT-OF-REQUESTS|
function Invoke-RatingRequest ([hashtable]$Request, [switch]$Patient) {
    $tries = if ($Patient) { 6 } else { 4 }; $longest = if ($Patient) { 60 } else { 10 }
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
                if ($attempt -lt $tries - 1 -and $wait -le $longest) { Start-Sleep -Milliseconds ([int](1000 * [Math]::Max($wait, $(if ($Patient) { 5 } else { 1 }) * [Math]::Pow(2, $attempt)))); continue }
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
    $path = Join-Path $RatingsDir "igdb-$System-3.tsv"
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
    Remove-OldRatings (Split-Path $path -Leaf)
    return Read-Entries $path
}

# Whether an IGDB game's rating counts on the system with these platform ids: 'first' when it came out there first
# (or about then) and nowhere else then, 'shared' when it came out on other systems at about the same time too (the
# rating is of all of them: a handheld version of a console game is often another game), 'later' for a port or later
# release, 'pack' for a bundle, add-on and the like
function Get-IgdbTag ($R, $Group) {
    $gt = $R.game_type; if ($gt -is [Management.Automation.PSCustomObject]) { $gt = $gt.id }
    if ($null -ne $gt -and $IgdbNotGames -contains [int]$gt) { return 'pack' }
    $dates = @(foreach ($d in @($R.release_dates)) { if ($d -and $d.date) { ,@([int]$d.platform, [long]$d.date) } })
    if (-not $dates.Count) { return 'first' }   # no dates: nothing says it came out elsewhere first
    $min = [long]::MaxValue; $hereMin = [long]::MaxValue
    foreach ($d in $dates) { if ($d[1] -lt $min) { $min = $d[1] }; if ($Group -contains $d[0] -and $d[1] -lt $hereMin) { $hereMin = $d[1] } }
    if ($hereMin -eq [long]::MaxValue -or $hereMin -gt $min + $FirstGrace) { return 'later' }
    foreach ($d in $dates) { if ($Group -notcontains $d[0] -and $d[1] -le $hereMin + $FirstGrace) { return 'shared' } }
    'first'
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

# @{ arcade set = rating 0-5 } from Progetto-SNAPS' bestgames.ini (cached in dat\ratings), or @{} when it can't be had.
# A band "[80 to 90 (Very Good)]" rates its sets 4.25 (85 of 100).
function Get-Snaps {
    $path = Join-Path $RatingsDir 'bestgames.ini'
    if ((Test-RatingStale $path) -and -not $script:Unreachable['SNAPS']) {
        try {
            $null = [IO.Directory]::CreateDirectory($RatingsDir)
            $r = Invoke-WebRequest -UseBasicParsing -Uri $SnapsUrl -UserAgent 'rom-tools/1.0 (top-games)' -TimeoutSec 60
            $text = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
            if (-not $text.Contains('[90 to 100')) { throw 'not a bestgames.ini' }
            [IO.File]::WriteAllText("$path.part", $text, (New-Object Text.UTF8Encoding($false)))
            Move-Item -LiteralPath "$path.part" -Destination $path -Force
        } catch {
            $script:Unreachable['SNAPS'] = $true
            Write-Warning ("Progetto-SNAPS' bestgames.ini could not be downloaded ($($_.Exception.Message)); carrying on " +
                           $(if (Test-Path -LiteralPath $path) { "with the saved copy from $((Get-Item -LiteralPath $path).LastWriteTime.ToString('yyyy-MM-dd'))." } else { 'without it.' }))
        }
    }
    $out = @{}; $band = $null
    if (Test-Path -LiteralPath $path) {
        foreach ($line in [IO.File]::ReadAllLines($path, [Text.Encoding]::UTF8)) {
            $line = $line.Trim()
            if ($line -match '^\[(\d+) to (\d+)\b') { $band = ([int]$Matches[1] + 5) / 20 }
            elseif ($line.StartsWith('[')) { $band = $null }
            elseif ($null -ne $band -and $line -and -not $line.StartsWith(';')) { $k = $line.ToLowerInvariant(); if (-not $out.ContainsKey($k)) { $out[$k] = [double]$band } }
        }
    }
    return $out
}

# @{ title key = how many people play the game on RetroAchievements } for the title keys in $Wanted, or @{} without a
# key or on failure. The system's game list (games with achievements) is kept in ra-<system>-1.tsv and each game's
# players in ra-players-1.tsv, both for -MaxAgeDays: only games not asked about lately are asked.
$script:RaConsoleNames = $null
function Get-RaPlayers ([string]$System, [string[]]$Wanted) {
    $res = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    if (-not $Keys.Ra -or -not $RaConsoles.ContainsKey($System) -or -not $Wanted.Count -or $script:Unreachable['RetroAchievements']) { return $res }
    $key = [Uri]::EscapeDataString($Keys.Ra)
    $null = [IO.Directory]::CreateDirectory($RatingsDir)
    $lpath = Join-Path $RatingsDir "ra-$System-1.tsv"; $ppath = Join-Path $RatingsDir 'ra-players-1.tsv'
    $utf8 = New-Object Text.UTF8Encoding($false)
    try {
        if ((Test-RatingStale $lpath) -and -not $script:OutOfRequests['RetroAchievements']) {
            if ($null -eq $script:RaConsoleNames) {
                $script:RaConsoleNames = @{}
                foreach ($c in @(Invoke-RatingRequest @{ Uri = "${RaApi}API_GetConsoleIDs.php?y=$key" })) { $script:RaConsoleNames[[int]$c.ID] = "$($c.Name)" }
            }
            $cid = [int]$RaConsoles[$System][0]; $word = $RaConsoles[$System][1]
            $name = "$($script:RaConsoleNames[$cid])"
            if ($name.IndexOf($word, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
                Write-Warning "RetroAchievements: its system $cid is `"$(if ($name) { $name } else { 'not listed' })`", not ${System}'s; $System is done without it."
                return $res
            }
            $sb = New-Object Text.StringBuilder
            foreach ($r in @(Invoke-RatingRequest @{ Uri = "${RaApi}API_GetGameList.php?y=$key&i=$cid&f=1" })) {
                $title = "$($r.Title)"
                if ($title -and -not $title.StartsWith('~')) { [void]$sb.Append((ConvertTo-Field $title) + "`t" + [int]$r.ID + "`n") }   # "~Hack~ ...": not the game itself
            }
            [IO.File]::WriteAllText($lpath, $sb.ToString(), $utf8)
        }
    } catch {
        $m = $_.Exception.Message
        if ($m -like 'OUT-OF-REQUESTS|*') { $script:OutOfRequests['RetroAchievements'] = $true; Write-Warning "RetroAchievements has no requests left for now ($($m.Substring(16))). Carrying on with what is saved." }
        else {
            if ($_.Exception -is [Net.WebException] -and -not $_.Exception.Response) { $script:Unreachable['RetroAchievements'] = $true }
            Write-Warning ("RetroAchievements could not be read for $System ($m); carrying on " + $(if (Test-Path -LiteralPath $lpath) { 'with the saved copy.' } else { 'without it. Check the key (Get-TopGames.ps1 -KeysHelp).' }))
        }
    }
    if (-not (Test-Path -LiteralPath $lpath)) { return $res }
    $ids = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    foreach ($line in [IO.File]::ReadAllLines($lpath, [Text.Encoding]::UTF8)) {
        $p = $line.Split("`t")
        if ($p.Count -eq 2 -and $p[1] -match '^\d+$') { $kk = ConvertTo-TopKey $p[0]; if (-not $ids.ContainsKey($kk)) { $ids[$kk] = [int]$p[1] } }
    }
    $known = @{}   # game id -> @(players, when asked)
    if (Test-Path -LiteralPath $ppath) {
        foreach ($line in [IO.File]::ReadAllLines($ppath, [Text.Encoding]::UTF8)) {
            $p = $line.Split("`t")
            if ($p.Count -eq 3 -and $p[0] -match '^\d+$' -and $p[1] -match '^\d+$' -and $p[2] -match '^\d+$') { $known[[int]$p[0]] = @([long]$p[1], [long]$p[2]) }
        }
    }
    $now = [long][Math]::Floor(([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds)
    $askSet = New-Object System.Collections.Generic.SortedSet[int]
    foreach ($kk in $Wanted) { if ($ids.ContainsKey($kk)) { $id = $ids[$kk]; if (-not $known.ContainsKey($id) -or $now - $known[$id][1] -gt $MaxAgeDays * 86400) { [void]$askSet.Add($id) } } }
    $ask = @($askSet); $asked = 0
    try {
        foreach ($gid in $ask) {
            if ($script:OutOfRequests['RetroAchievements'] -or $script:Unreachable['RetroAchievements']) { break }
            $r = @(Invoke-RatingRequest @{ Uri = "${RaApi}API_GetGameExtended.php?y=$key&i=$gid" })[0]
            $known[$gid] = @([long]("0$($r.NumDistinctPlayers)"), $now)
            $asked++
            Start-Sleep -Milliseconds 250   # be gentle: their limit allows bursts, not floods
        }
    } catch {
        $m = $_.Exception.Message
        if ($m -like 'OUT-OF-REQUESTS|*') {
            $script:OutOfRequests['RetroAchievements'] = $true
            $script:LimitNotes['RetroAchievements'].Add("$System ($asked of $($ask.Count) games asked)")
            Write-Warning "RetroAchievements has no requests left for now ($($m.Substring(16))). Carrying on with what is saved."
        } else {
            if ($_.Exception -is [Net.WebException] -and -not $_.Exception.Response) { $script:Unreachable['RetroAchievements'] = $true }
            Write-Warning "RetroAchievements players could not be read for $System ($m); carrying on with what is saved."
        }
    }
    if ($asked) {
        $sb = New-Object Text.StringBuilder
        foreach ($gid in @($known.Keys | Sort-Object)) { [void]$sb.Append("$gid`t$($known[$gid][0])`t$($known[$gid][1])`n") }
        [IO.File]::WriteAllText("$ppath.part", $sb.ToString(), $utf8)
        Move-Item -LiteralPath "$ppath.part" -Destination $ppath -Force
    }
    foreach ($kk in $Wanted) { if ($ids.ContainsKey($kk) -and $known.ContainsKey($ids[$kk])) { $res[$kk] = $known[$ids[$kk]][0] } }
    return $res
}

# ------------------------------------------------------------------ vouchers: popular games rated by too few people
# Besides RetroAchievements, three sources say how popular a game is. Each is asked only about the games rated by too
# few people but rated above the system's quality cut; a game at or over a source's bar is ranked anyway.
#   IGDB: the share of IGDB's "played" marks the game has (needs the IGDB keys), in parts per billion;
#   speedrun.com: how many people have a verified speedrun of it (no key; its data is CC BY-NC);
#   Wikipedia: how many people a day read its English Wikipedia article, over 60 days (no key; found through Wikidata).
$VouchMin = [ordered]@{ 'RetroAchievements' = $RaMinPlayers; 'IGDB' = 10000; 'speedrun.com' = 10; 'Wikipedia' = 20 }
$VouchUnits = @{ 'RetroAchievements' = 'players'; 'IGDB' = 'per million "played" marks'; 'speedrun.com' = 'speedrunners'; 'Wikipedia' = 'readers a day' }
$SrcApi = 'https://www.speedrun.com/api/v1/'
$SrcPlatforms = @{ NES = @('jm95z9ol', 'gde3owek', 'mr6k409z'); SNES = @('83exk6l5', '31677k6q'); GB = @('n5683oev'); GBC = @('gde3g9k1')
    GBA = @('3167d6q2'); MD = @('mr6k0ezw', 'kz9wrn6p'); N64 = @('w89rwelk', '83ex5v6l'); PCE = @('5negxk6y')
    WSC = @('n568kz6v', 'vm9v8n63'); NDS = @('7g6m8erk'); '3DS' = @('gz9qx60q', 'kz9wqn9p'); LYNX = @('o0641163')
    A2600 = @('o0644863'); A5200 = @('lq60ol64'); GG = @('w89r3w9l'); SMS = @('83exwk6l'); SG1000 = @('83expv9l'); A7800 = @('gde33gek'); COLECO = @('wxeo8d6r'); INTV = @('o0643893'); VECTREX = @('7g6m1m6r'); CHANF = @('gde31w9k'); POKEMINI = @('vm9vr1e3'); C64 = @('gz9qox60'); VB = @('7g6mk8er'); NGP = @('7m6ydw6p')
    PS1 = @('wxeod9rn'); PS2 = @('n5e17e27'); PSP = @('5negk9y7'); SAT = @('lq60l642'); DC = @('v06d394z')
    PCECD = @('p36nlxe8'); SCD = @('31670d9q'); ARCADE = @('vm9vn63k') }
$WikidataSparql = 'https://query.wikidata.org/sparql'
$WikiApi = 'https://en.wikipedia.org/w/api.php'
$WikidataPlatforms = @{ NES = @('Q172742'); SNES = @('Q183259'); GB = @('Q186437'); GBC = @('Q203992'); GBA = @('Q188642')
    MD = @('Q10676', 'Q1063978'); N64 = @('Q184839'); PCE = @('Q1057377', 'Q202375'); WSC = @('Q1065792', 'Q1048035')
    NDS = @('Q170323'); '3DS' = @('Q203597'); LYNX = @('Q753657'); A2600 = @('Q206261'); A5200 = @('Q743222'); GG = @('Q751719'); SMS = @('Q209868'); SG1000 = @('Q1136956')
    A7800 = @('Q753600'); COLECO = @('Q1046862'); INTV = @('Q1061441'); VECTREX = @('Q767631'); CHANF = @('Q1053294'); POKEMINI = @('Q1759168')
    C64 = @('Q99775'); VB = @('Q164651'); NGP = @('Q1977455'); PS1 = @('Q10677'); PS2 = @('Q10680')
    PSP = @('Q170325'); SAT = @('Q200912'); DC = @('Q184198'); PCECD = @('Q10854461'); SCD = @('Q1047516'); ARCADE = @('Q192851') }

function Get-IgdbHeaders {
    if (-not $script:IgdbToken) {
        $tok = Invoke-RatingRequest @{ Method = 'Post'; Uri = 'https://id.twitch.tv/oauth2/token'
            Body = @{ client_id = $Keys.IgdbId; client_secret = $Keys.IgdbSecret; grant_type = 'client_credentials' } }
        $script:IgdbToken = $tok.access_token
    }
    @{ 'Client-ID' = $Keys.IgdbId; 'Authorization' = "Bearer $($script:IgdbToken)"; 'Accept' = 'application/json' }
}
# Each source's game list: "name, id" pairs (written out one pair at a time)
$VouchList = @{
    'IGDB' = { param($System)
        $ids = (@($Sources[$System][1]) + @($IgdbTwins[$System] | Where-Object { $null -ne $_ }) | ForEach-Object { "$_" }) -join ','
        for ($page = 0; $page -lt 40; $page++) {
            $rows = @(Invoke-RatingRequest @{ Method = 'Post'; Uri = 'https://api.igdb.com/v4/games'; ContentType = 'text/plain'; Headers = (Get-IgdbHeaders)
                Body = "fields id,name,alternative_names.name; where platforms = ($ids); sort id asc; limit 500; offset $($page * 500);" })
            foreach ($r in $rows) {
                foreach ($n in @([string]$r.name) + @($r.alternative_names | ForEach-Object { [string]$_.name })) { if ($n) { ,@($n, "$($r.id)") } }
            }
            Start-Sleep -Milliseconds 300   # IGDB allows 4 requests a second
            if ($rows.Count -lt 500) { break }
        }
    }
    'speedrun.com' = { param($System)
        foreach ($plat in $SrcPlatforms[$System]) {
            for ($page = 0; $page -lt 20; $page++) {
                $rows = @(@(Invoke-RatingRequest @{ Uri = "${SrcApi}games?platform=$plat&_bulk=yes&max=1000&offset=$($page * 1000)" })[0].data)
                foreach ($r in $rows) { foreach ($n in @([string]$r.names.international, [string]$r.names.twitch)) { if ($n) { ,@($n, "$($r.id)") } } }
                Start-Sleep -Milliseconds 700   # speedrun.com allows 100 requests a minute
                if ($rows.Count -lt 1000) { break }
            }
        }
    }
    'Wikipedia' = { param($System)
        $vals = ($WikidataPlatforms[$System] | ForEach-Object { "wd:$_" }) -join ' '
        $q = "SELECT ?title ?label ?alias WHERE { VALUES ?p { $vals } ?g wdt:P400 ?p ; wdt:P31 wd:Q7889 . " +
             '?a schema:about ?g ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title . ' +
             'OPTIONAL { ?g rdfs:label ?label FILTER(lang(?label) = "en") } OPTIONAL { ?g skos:altLabel ?alias FILTER(lang(?alias) = "en") } }'
        $res = @(Invoke-RatingRequest @{ Uri = "${WikidataSparql}?query=$([Uri]::EscapeDataString($q))&format=json"; TimeoutSec = 180 })[0]
        foreach ($r in @($res.results.bindings)) {
            $t = [string]$r.title.value
            foreach ($n in @($t, ($t -replace ' \([^()]*\)$', ''), [string]$r.label.value, [string]$r.alias.value)) { if ($n) { ,@($n, $t) } }
        }
    }
}
# Each source's numbers for a list of ids: @{ id = number } tables (written out one batch at a time)
$VouchCounts = @{
    'IGDB' = { param([string[]]$Ids)   # the share of IGDB's "played" marks, in parts per billion, 400 games a request
        for ($i = 0; $i -lt $Ids.Count; $i += 400) {
            $part = @($Ids[$i..([Math]::Min($i + 400, $Ids.Count) - 1)])
            $rows = @(Invoke-RatingRequest @{ Method = 'Post'; Uri = 'https://api.igdb.com/v4/popularity_primitives'; ContentType = 'text/plain'; Headers = (Get-IgdbHeaders)
                Body = "fields game_id,value; where popularity_type = 4 & game_id = ($($part -join ',')); limit 500;" })
            $got = @{}; foreach ($r in $rows) { $got["$($r.game_id)"] = [long][Math]::Round([double]$r.value * 1e9) }
            $out = @{}; foreach ($g in $part) { $out[$g] = $(if ($got.ContainsKey($g)) { $got[$g] } else { [long]0 }) }
            $out
            Start-Sleep -Milliseconds 300
        }
    }
    'speedrun.com' = { param([string[]]$Ids)   # how many people have a verified run (of the latest 200: plenty for the bar)
        foreach ($g in $Ids) {
            $rows = @(@(Invoke-RatingRequest @{ Uri = "${SrcApi}runs?game=$g&status=verified&max=200" })[0].data)
            $people = New-Object System.Collections.Generic.HashSet[string]
            foreach ($r in $rows) { foreach ($p in @($r.players)) { if ($p) { [void]$people.Add($(if ($p.id) { [string]$p.id } else { "guest:$($p.name)" })) } } }
            @{ $g = [long]$people.Count }
            Start-Sleep -Milliseconds 700
        }
    }
    'Wikipedia' = { param([string[]]$Ids)   # how many people a day read the article over the last 60 days, 50 a request
        for ($i = 0; $i -lt $Ids.Count; $i += 50) {
            $part = @($Ids[$i..([Math]::Min($i + 50, $Ids.Count) - 1)])
            $titles = [Uri]::EscapeDataString($part -join '|')
            $back = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))   # the title the answer uses -> the title asked for
            foreach ($t in $part) { $back[$t] = $t }
            $got = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
            $more = ''
            for ($round = 0; $round -lt 20; $round++) {   # Wikipedia answers some of the articles at a time and says where to go on ("continue")
                $r = @(Invoke-RatingRequest @{ Uri = "${WikiApi}?action=query&format=json&prop=pageviews&pvipdays=60&redirects=1&titles=$titles$more" } -Patient)[0]
                $d = $r.query
                foreach ($m in @($d.normalized) + @($d.redirects)) { if ($m -and $back.ContainsKey([string]$m.from)) { $back[[string]$m.to] = $back[[string]$m.from] } }
                if ($d.pages) {
                    foreach ($pp in @($d.pages.PSObject.Properties)) {
                        $p = $pp.Value
                        if (-not ($p.PSObject.Properties.Name -contains 'pageviews') -or -not $back.ContainsKey([string]$p.title)) { continue }
                        $sum = [long]0; $n = 0
                        if ($p.pageviews) { foreach ($x in $p.pageviews.PSObject.Properties) { if ($null -ne $x.Value) { $sum += [long]$x.Value; $n++ } } }
                        $got[$back[[string]$p.title]] = $(if ($n) { [long][Math]::Floor($sum / $n) } else { [long]0 })
                    }
                }
                Start-Sleep -Milliseconds 1000   # Wikipedia asks for one request at a time, unhurried
                $more = ''
                if ($r.continue) { foreach ($c in $r.continue.PSObject.Properties) { $more += "&$($c.Name)=$([Uri]::EscapeDataString([string]$c.Value))" } }
                if (-not $more) { break }
            }
            $out = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
            foreach ($t in $part) { $out[$t] = $(if ($got.ContainsKey($t)) { $got[$t] } else { [long]0 }) }
            $out
        }
    }
}
$VouchFiles = @{ 'IGDB' = @('igdb-games', 'igdb-played-1.tsv'); 'speedrun.com' = @('src', 'src-runners-1.tsv'); 'Wikipedia' = @('wiki', 'wiki-views-1.tsv') }

# @{ title key = the source's number for the game } for the title keys in $Wanted, or @{} when the source can't be used
# for the system. The system's game list is kept in <name>-<system>-1.tsv ("name<tab>id" lines, sorted) and each game's
# number in one file for all systems ("id<tab>number<tab>when asked"), both for -MaxAgeDays: only games not asked
# about lately are asked.
function Get-Vouch ([string]$Source, [string]$System, [string[]]$Wanted) {
    $res = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    if (-not $Wanted.Count -or $script:Unreachable[$Source] -or
        ($Source -eq 'IGDB' -and -not ($Keys.IgdbId -and $Keys.IgdbSecret -and $Sources[$System][1].Count)) -or
        ($Source -eq 'speedrun.com' -and -not $SrcPlatforms.ContainsKey($System)) -or ($Source -eq 'Wikipedia' -and -not $WikidataPlatforms.ContainsKey($System))) { return $res }
    $null = [IO.Directory]::CreateDirectory($RatingsDir)
    $lpath = Join-Path $RatingsDir "$($VouchFiles[$Source][0])-$System-1.tsv"; $cpath = Join-Path $RatingsDir $VouchFiles[$Source][1]
    $failed = {
        param($Err, [string]$What)
        $m = "$($Err.Exception.Message)"
        if ($m -like 'OUT-OF-REQUESTS|*') { $script:OutOfRequests[$Source] = $true; Write-Warning "$Source has no requests left for now ($($m.Substring(16))). Carrying on with what is saved."; return }
        if ($Err.Exception -is [Net.WebException] -and -not $Err.Exception.Response) { $script:Unreachable[$Source] = $true }
        Write-Warning ("${Source}: $What could not be read for $System ($m); carrying on " + $(if (Test-Path -LiteralPath $lpath) { 'with the saved copy.' } else { 'without it.' }))
    }
    try {
        if ((Test-RatingStale $lpath) -and -not $script:OutOfRequests[$Source]) {
            $set = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::Ordinal)
            & $VouchList[$Source] $System | ForEach-Object { [void]$set.Add((ConvertTo-Field $_[0]) + "`t" + (ConvertTo-Field $_[1])) }
            $lines = [string[]]@($set); [Array]::Sort($lines, [StringComparer]::Ordinal)
            [IO.File]::WriteAllText("$lpath.part", $(if ($lines.Count) { ($lines -join "`n") + "`n" } else { '' }), $Utf8)
            Move-Item -LiteralPath "$lpath.part" -Destination $lpath -Force
        }
    } catch { & $failed $_ 'the list of games' }
    if (-not (Test-Path -LiteralPath $lpath)) { return $res }
    $ids = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    foreach ($line in [IO.File]::ReadAllLines($lpath, [Text.Encoding]::UTF8)) {
        $p = $line.Split("`t")
        if ($p.Count -eq 2 -and $p[1]) { $kk = ConvertTo-TopKey $p[0]; if ($kk -and -not $ids.ContainsKey($kk)) { $ids[$kk] = $p[1] } }
    }
    $known = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))   # id -> @(number, when asked)
    if (Test-Path -LiteralPath $cpath) {
        foreach ($line in [IO.File]::ReadAllLines($cpath, [Text.Encoding]::UTF8)) {
            $p = $line.Split("`t")
            if ($p.Count -eq 3 -and $p[0] -and $p[1] -match '^\d+$' -and $p[2] -match '^\d+$') { $known[$p[0]] = @([long]$p[1], [long]$p[2]) }
        }
    }
    $now = [long][Math]::Floor(([DateTime]::UtcNow - [DateTime]'1970-01-01').TotalSeconds)
    $askSet = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::Ordinal)
    foreach ($kk in $Wanted) { if ($ids.ContainsKey($kk)) { $id = $ids[$kk]; if (-not $known.ContainsKey($id) -or $now - $known[$id][1] -gt $MaxAgeDays * 86400) { [void]$askSet.Add($id) } } }
    $ask = [string[]]@($askSet); [Array]::Sort($ask, [StringComparer]::Ordinal)
    $script:VouchAsked = 0
    if ($ask.Count -and -not $script:OutOfRequests[$Source]) {
        try {
            & $VouchCounts[$Source] $ask | ForEach-Object { foreach ($e in $_.GetEnumerator()) { $known[[string]$e.Key] = @([long]$e.Value, $now) }; $script:VouchAsked += $_.Count }
        } catch {
            if ("$($_.Exception.Message)" -like 'OUT-OF-REQUESTS|*') { $script:LimitNotes[$Source].Add("$System ($($script:VouchAsked) of $($ask.Count) games asked)") }
            & $failed $_ 'the numbers'
        }
    }
    if ($script:VouchAsked) {
        $keysSorted = [string[]]@($known.Keys); [Array]::Sort($keysSorted, [StringComparer]::Ordinal)
        $sb = New-Object Text.StringBuilder
        foreach ($i in $keysSorted) { [void]$sb.Append("$i`t$($known[$i][0])`t$($known[$i][1])`n") }
        [IO.File]::WriteAllText("$cpath.part", $sb.ToString(), $Utf8)
        Move-Item -LiteralPath "$cpath.part" -Destination $cpath -Force
    }
    foreach ($kk in $Wanted) { if ($ids.ContainsKey($kk) -and $known.ContainsKey($ids[$kk])) { $res[$kk] = $known[$ids[$kk]][0] } }
    return $res
}
# What vouched for a game rated by too few people, e.g. "RetroAchievements: 1,234 players; Wikipedia: 54 readers a day"
function Get-VouchedBy ($G) {
    if (-not $G.Vouch) { return '' }
    (@(foreach ($s in $G.Vouch.Keys) { $n = [long]$G.Vouch[$s]; if ($s -eq 'IGDB') { $n = [long][Math]::Floor($n / 1000) }; "${s}: $($n.ToString('N0', $Inv)) $($VouchUnits[$s])" })) -join '; '
}

# @{ arcade set = catver.ini genre }: the file Clean-Arcade uses (downloaded when missing or old)
function Get-Catver {
    $dir = Join-Path $DatDir 'arcade'; $null = [IO.Directory]::CreateDirectory($dir)
    $path = Join-Path $dir 'catver.ini'
    if (Test-RatingStale $path) {
        Write-Host '  Downloading the arcade genres (catver.ini)' -ForegroundColor Gray
        try { Invoke-WebRequest -UseBasicParsing $CatverUrl -OutFile "$path.part"; Move-Item -LiteralPath "$path.part" -Destination $path -Force }
        catch {
            if (Test-Path -LiteralPath "$path.part") { Remove-Item -LiteralPath "$path.part" }
            Write-Warning "  Could not download the arcade genres (catver.ini): $($_.Exception.Message)$(if (Test-Path -LiteralPath $path) { ' (using the copy from before)' })"
        }
    }
    $out = @{}
    if (Test-Path -LiteralPath $path) {
        foreach ($line in [IO.File]::ReadAllLines($path, [Text.Encoding]::GetEncoding(28591))) {
            if ($line.Contains('=') -and -not $line.StartsWith('[') -and -not $line.StartsWith(';')) {
                $k, $v = $line.Split('=', 2)
                $out[$k.Trim().ToLower()] = $v.Replace('* Mature *', '').Trim()
            }
        }
    }
    return $out
}

# The ranking of a system: @{ Games = best first; Out = @{ title key = why it is not ranked }; Last = the last rank rated
# above the quality cut ($null with -Fill); MinVotes = the votes a game needs; Cut = the lowest score kept (the
# system's bottom third is left out) }.
# Each source's entries are joined by title (other names too); a game's score is all its votes pooled with $PriorVotes
# votes of the system's average. Entries of one source are never joined to each other (two games can share another
# name); a name a game is known by first (its own before other names) stays with it.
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
                $g = @{ Title = $e[0]; LaunchBox = $null; IGDB = $null; RAWG = $null; SNAPS = $null; TKeys = New-Object System.Collections.Generic.HashSet[string]; TSets = New-Object System.Collections.Generic.HashSet[string] }
                $games.Add($g)
            }
            $g[$source] = @($e[1], $e[2])
            [void]$g.TKeys.Add($kk)
            if (-not $own.ContainsKey($kk)) { $own[$kk] = $g }
            foreach ($o in $okeys) { if ($o) { [void]$g.TKeys.Add($o); if (-not $other.ContainsKey($o)) { $other[$o] = $g } } }
        }
    }
    # Not ranked, from any source (a game left out by one source's data is left out whichever source rates it):
    #  - packs and compilations (by their names; the ones IGDB calls bundles or LaunchBox files as compilations,
    #    unless a real game has that name too; never $TopSingleGames), and in arcades the console games of
    #    multi-game boards (PlayChoice-10 and the like: sets pc_, nss_, mp_, mt_), rated as the console games;
    #  - the kinds of game in -LeaveOut (educational, casino...), by LaunchBox's genres (IGDB's and RAWG's are too
    #    loose: IGDB calls Banjo-Kazooie a quiz and Final Fantasy VIII a card game), and for arcade sets catver.ini's
    #    (its "MultiGame / Compilation" sets are packs);
    #  - homebrew and unlicensed games when asked, by LaunchBox's release type on this system (unless another
    #    game of that name was released the usual way); hacks unless asked for, add-ons never.
    $lbe = @(foreach ($p in $Sources[$System][0]) { if ($Lb.Platforms.ContainsKey($p)) { foreach ($e in $Lb.Platforms[$p]) { ,$e } } })
    $ig = @(foreach ($e in @(Get-Igdb $System)) {
        if ($e[4] -eq 'pack' -and (Test-TopSingle $e[0])) { ,@($e[0], $e[1], $e[2], $e[3], 'first') } else { ,$e } })
    $rw = @(Get-Rawg $System)
    $out = New-Object Collections.Specialized.OrderedDictionary ([StringComparer]::Ordinal)
    $setOut = { param($k, $why) if (-not $out.Contains($k)) { $out[$k] = $why } }
    $packs = New-Object System.Collections.Generic.HashSet[string]
    foreach ($e in $ig) { if ($e[4] -eq 'pack') { [void]$packs.Add((ConvertTo-TopKey $e[0])) } }
    foreach ($e in $ig) { if ($e[4] -ne 'pack') { [void]$packs.Remove((ConvertTo-TopKey $e[0])) } }
    foreach ($e in $lbe) { if ($e[5] -contains 'Compilation') { [void]$packs.Add((ConvertTo-TopKey $e[0])) } }
    $arcade = $System -eq 'ARCADE'
    $cv = if ($arcade) { Get-Catver } else { @{} }
    $mameSets = [string[]]@($Lb.Mame.Keys); [Array]::Sort($mameSets, [StringComparer]::Ordinal)
    if ($arcade) {
        $board = New-Object System.Collections.Generic.HashSet[string]; $plain = New-Object System.Collections.Generic.HashSet[string]
        foreach ($s in $Lb.Mame.Keys) { if ($s -cmatch '^(pc|nss|mp|mt)_' -or "$($cv[$s.ToLower()])" -cmatch $CatverPack) { [void]$board.Add((ConvertTo-TopKey $Lb.Mame[$s])) } else { [void]$plain.Add((ConvertTo-TopKey $Lb.Mame[$s])) } }
        $board.ExceptWith($plain); $packs.UnionWith($board)
    }
    foreach ($e in @($lbe) + @($ig) + @($rw)) {
        $kk = ConvertTo-TopKey $e[0]
        if ($kk -and (Test-TopSingle $e[0])) { [void]$packs.Remove($kk); continue }
        if ($kk -and (Test-Compilation $e[0])) { & $setOut $kk 'a pack or compilation' }
    }
    foreach ($e in $lbe) {
        $kk = ConvertTo-TopKey $e[0]
        foreach ($genre in $e[5]) {
            $kind = $GenreKinds[$genre]
            if ($kk -and $kind -and $leave -contains $kind -and -not (Test-TopSingle $e[0])) { & $setOut $kk "$($Kinds[$kind]) game (LaunchBox genre: $genre)" }
        }
    }
    if ($arcade) {
        foreach ($s in $mameSets) {
            $genre = "$($cv[$s.ToLower()])"; $kind = $null
            foreach ($ck in $CatverKinds) { if ($genre -cmatch $ck[0]) { $kind = $ck[1]; break } }
            $kk = ConvertTo-TopKey $Lb.Mame[$s]
            if ($kk -and $kind -and $leave -contains $kind -and -not (Test-TopSingle $Lb.Mame[$s])) { & $setOut $kk "$($Kinds[$kind]) game (catver.ini: $genre)" }
        }
    }
    $packList = [string[]]@($packs); [Array]::Sort($packList, [StringComparer]::Ordinal)
    foreach ($kk in $packList) { & $setOut $kk 'a pack or compilation' }
    $flagged = @(@(if ($DropHomebrew) { 'Homebrew' }) + @(if ($DropUnlicensed) { 'Unlicensed' }))
    $keptHomebrew = New-Object System.Collections.Generic.HashSet[string]; foreach ($n in $TopHomebrewKept) { [void]$keptHomebrew.Add((ConvertTo-TopKey $n)) }
    $isFlagged = { param($e) $flagged -contains $e[4] -and -not ($e[4] -eq 'Homebrew' -and $keptHomebrew.Contains((ConvertTo-TopKey $e[0]))) }
    $plainKeys = New-Object System.Collections.Generic.HashSet[string]
    foreach ($e in $lbe) { if ($flagged -notcontains $e[4]) { [void]$plainKeys.Add((ConvertTo-TopKey $e[0])) } }
    foreach ($e in $lbe) {
        $kk = ConvertTo-TopKey $e[0]
        if ((& $isFlagged $e) -and $kk -and -not $plainKeys.Contains($kk)) { & $setOut $kk $e[4].ToLowerInvariant() }
    }
    $ok = { param($e) -not $out.Contains((ConvertTo-TopKey $e[0])) -and -not (Test-Compilation $e[0]) }
    & $add 'LaunchBox' @(foreach ($e in $lbe) {
        if ($e[4] -ne 'DLC' -and ($IncludeHacks -or $e[4] -ne 'ROM Hack') -and -not (& $isFlagged $e) -and (& $ok $e)) { ,@($e[0], $e[1], $e[2], $e[3]) } })
    $ratedHere = New-Object System.Collections.Generic.HashSet[string]   # the games LaunchBox rates on this system
    foreach ($kk in $own.Keys) { [void]$ratedHere.Add($kk) }; foreach ($kk in $other.Keys) { [void]$ratedHere.Add($kk) }
    # IGDB and RAWG rate a game, not this system's version: only games that came out here first, and nowhere else then,
    # count. RAWG has one rating for all the systems a game is on, no dates per system, and lists some games on systems
    # they never came out on: it only counts for games on one family of systems (Nintendo, Sega, Sony...) that
    # LaunchBox or IGDB rate here, and not when IGDB lists a later or shared release of that name.
    $first = New-Object System.Collections.Generic.HashSet[string]; $later = New-Object System.Collections.Generic.HashSet[string]
    foreach ($e in $ig) { if ($e[4] -eq 'first') { [void]$first.Add((ConvertTo-TopKey $e[0])) } else { [void]$later.Add((ConvertTo-TopKey $e[0])) } }
    & $add 'IGDB' @(foreach ($e in $ig) { if ($e[4] -eq 'first' -and (& $ok $e)) { ,@($e[0], $e[1], $e[2], $e[3]) } })
    & $add 'RAWG' @(foreach ($e in $rw) {
        $kk = ConvertTo-TopKey $e[0]
        if ((& $ok $e) -and $e[4] -eq 'one' -and -not $later.Contains($kk) -and ($first.Contains($kk) -or $ratedHere.Contains($kk))) { ,@($e[0], $e[1], $e[2], $e[3]) } })
    # Progetto-SNAPS: by arcade set, named as LaunchBox names it (a set LaunchBox doesn't know is left out)
    if ($arcade) {
        $sn = Get-Snaps
        & $add 'SNAPS' @(foreach ($s in $mameSets) { if ($sn.ContainsKey($s.ToLower()) -and (& $ok @($Lb.Mame[$s]))) { ,@($Lb.Mame[$s], $sn[$s.ToLower()], $SnapsVotes, @()) } })
        foreach ($s in $Lb.Mame.Keys) {
            $k = ConvertTo-TopKey $Lb.Mame[$s]
            $g = $own[$k]; if ($null -eq $g) { $g = $other[$k] }
            if ($null -ne $g) { [void]$g.TSets.Add($s) }
        }
    }
    # added up one by one, as the Python version does; IGDB and RAWG ratings are kept to 4 decimals so both agree
    $total = 0; $sum = 0.0
    foreach ($g in $games) { foreach ($s in $SourceNames) { if ($g[$s]) { $sum += $g[$s][0] * $g[$s][1]; $total += $g[$s][1] } } }
    $mean = if ($total) { $sum / $total } else { 3.0 }
    foreach ($g in $games) {
        $v = 0; $rv = 0.0
        foreach ($s in $SourceNames) { if ($g[$s]) { $rv += $g[$s][0] * $g[$s][1]; $v += $g[$s][1] } }
        $g.Votes = $v
        $g.People = $v - $(if ($g.SNAPS) { $g.SNAPS[1] } else { 0 })   # the votes of people (not Progetto-SNAPS)
        $g.Score = ($rv + $PriorVotes * $mean) / ($v + $PriorVotes)
        $g.Order = [BitConverter]::ToString([Text.Encoding]::BigEndianUnicode.GetBytes($g.Title.ToLowerInvariant()))
    }
    $sorted = @($games | Sort-Object @{ Expression = { $_.Score }; Descending = $true }, @{ Expression = { $_.Votes }; Descending = $true }, @{ Expression = { $_.Order } })
    # too few votes: not ranked (the bar depends on the system, see $MinVotesRank)
    $mv = $MinVotes; $igdbBar = $null
    if ($mv -lt 0) {
        if ($MinVotesIgdb.ContainsKey($System)) { $igdbBar = $MinVotesIgdb[$System] }
        $votes = @($sorted | ForEach-Object { [int]$_.People } | Sort-Object -Descending)
        $nth = if ($votes.Count -ge $MinVotesRank) { $votes[$MinVotesRank - 1] } else { 0 }
        $mv = if ($MinVotesSystem.ContainsKey($System)) { $MinVotesSystem[$System] } else { [Math]::Max($MinVotesLow, [Math]::Min($MinVotesHigh, $nth)) }
    }
    # the vouchers (RetroAchievements, IGDB, speedrun.com, Wikipedia) vouch for a game rated by too few people when
    # many play it, speedrun it or read about it: it is ranked anyway when rated above the quality cut of the others
    # (no use asking about games that could never be kept)
    $igKeys = New-Object System.Collections.Generic.HashSet[string]
    if ($null -ne $igdbBar) {
        foreach ($e in $ig) { [void]$igKeys.Add((ConvertTo-TopKey $e[0])); foreach ($o in $e[3]) { [void]$igKeys.Add((ConvertTo-TopKey $o)) } }
        [void]$igKeys.Remove('')
    }
    foreach ($g in $sorted) {   # each game's bar: the system's, or $MinVotesIgdb's for games IGDB knows
        $g.Bar = $mv
        if ($null -ne $igdbBar) { foreach ($kk in $g.TKeys) { if ($igKeys.Contains($kk)) { $g.Bar = $igdbBar; break } } }
    }
    $scores = [double[]]@($sorted | Where-Object { $_.People -ge $_.Bar } | ForEach-Object { $_.Score }); [Array]::Sort($scores)
    $firstCut = if ($scores.Count) { $scores[[Math]::Floor($scores.Count / 3)] } else { 0.0 }
    $under = @($sorted | Where-Object { $_.People -lt $_.Bar -and $_.Score -ge $firstCut })
    $wantSet = New-Object System.Collections.Generic.HashSet[string]; foreach ($g in $under) { foreach ($kk in $g.TKeys) { [void]$wantSet.Add($kk) } }
    $want = [string[]]@($wantSet); [Array]::Sort($want, [StringComparer]::Ordinal)
    foreach ($source in $VouchMin.Keys) {
        $nums = if ($source -eq 'RetroAchievements') { Get-RaPlayers $System $want } else { Get-Vouch $source $System $want }
        foreach ($g in $under) {
            $n = 0; foreach ($kk in $g.TKeys) { if ($nums.ContainsKey($kk) -and $nums[$kk] -gt $n) { $n = $nums[$kk] } }
            if ($n -ge $VouchMin[$source]) { if (-not $g.Vouch) { $g.Vouch = [ordered]@{} }; $g.Vouch[$source] = $n }
        }
    }
    $ranked = @($sorted | Where-Object { $_.People -ge $_.Bar -or $_.Vouch })
    foreach ($g in $sorted) {
        if ($g.People -lt $g.Bar -and -not $g.Vouch) {
            $why = "too few votes ($($g.People); $System needs $($g.Bar)" + $(if ($null -ne $igdbBar -and $g.Bar -ne $igdbBar) { ", or $igdbBar for games IGDB knows)" } else { ')' })
            $ks = [string[]]@($g.TKeys); [Array]::Sort($ks, [StringComparer]::Ordinal)
            foreach ($kk in $ks) { & $setOut $kk $why }
        }
    }
    # the quality cut: the bottom third of the ranked games is left out (the score a third of the way up is the
    # lowest kept), so the shovelware goes and the okay-to-good games stay
    $scores = [double[]]@($ranked | ForEach-Object { $_.Score }); [Array]::Sort($scores)
    $cut = if ($scores.Count) { $scores[[Math]::Floor($scores.Count / 3)] } else { 0.0 }
    $last = if ($Fill) { $null } else { @($ranked | Where-Object { $_.Score -ge $cut }).Count }
    return @{ Games = $ranked; Out = $out; Last = $last; MinVotes = $mv; MinVotesIgdb = $igdbBar; Cut = $cut }
}

Write-Host "`n##### Ratings" -ForegroundColor Magenta
$lb = Get-LaunchBox
$ranksDir = if ($RanksTo) { $RanksTo } else { Join-Path $WorkRoot 'top-games\ranks' }
if (Test-Path -LiteralPath $ranksDir) { Remove-Item -LiteralPath $ranksDir -Recurse -Force }
$null = [IO.Directory]::CreateDirectory($ranksDir)
$rankings = @{}
$short = New-Object System.Collections.Generic.List[string]   # systems that can't give -Top games
foreach ($s in $selected) {
    $res = Get-Ranking $s $lb
    $r = @($res.Games)
    $rankings[$s] = $r; $top1 = Get-TopOf $Tops $s
    $lines = New-Object System.Collections.Generic.List[string]; $lines.Add("N`t$top1")
    if ($null -ne $res.Last) { $lines.Add("L`t$($res.Last)") }
    $seenK = (New-Object Collections.Hashtable ([StringComparer]::Ordinal)); $seenS = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
    for ($i = 0; $i -lt $r.Count; $i++) {
        $ks = [string[]]@($r[$i].TKeys); [Array]::Sort($ks, [StringComparer]::Ordinal)
        foreach ($k in $ks) { if (-not $seenK.ContainsKey($k)) { $seenK[$k] = $true; $lines.Add("K`t$k`t$($i + 1)") } }
        $ss = [string[]]@($r[$i].TSets); [Array]::Sort($ss, [StringComparer]::Ordinal)
        foreach ($k in $ss) { if (-not $seenS.ContainsKey($k)) { $seenS[$k] = $true; $lines.Add("S`t$k`t$($i + 1)") } }
    }
    $xs = [string[]]@($res.Out.Keys); [Array]::Sort($xs, [StringComparer]::Ordinal)
    foreach ($k in $xs) { if (-not $seenK.ContainsKey($k)) { $lines.Add("X`t$k`t$(ConvertTo-Field $res.Out[$k])") } }
    [IO.File]::WriteAllText((Join-Path $ranksDir "$s.tsv"), ($lines -join "`n") + "`n", $Utf8)
    $usable = if ($null -eq $res.Last) { $r.Count } else { $res.Last }
    $note = ''
    if ($top1 -gt $usable) {
        $short.Add("$s $($usable.ToString('N0', $Inv))$(if ($Tops.By.Count) { " of $($top1.ToString('N0', $Inv))" })")
        $note = if ($usable -lt $r.Count) { " (fewer than ${top1}: the rest are in the bottom third; -Fill adds them)" } else { " (fewer than ${top1}: only $($usable.ToString('N0', $Inv)) rated games with enough votes)" }
    }
    $best = (@($r | Select-Object -First 3 | ForEach-Object { $_.Title })) -join ', '
    $mvText = "at least $($res.MinVotes) votes" + $(if ($res.MinVotesIgdb -and $Keys.IgdbId -and $Keys.IgdbSecret) { ", $($res.MinVotesIgdb) for games IGDB knows" } else { '' })
    Write-Host ("  ${s}: $($r.Count.ToString('N0', $Inv)) rated games ranked ($mvText)" +
                $(if ($null -eq $res.Last) { '' } else { ", $($usable.ToString('N0', $Inv)) above the quality cut ($($res.Cut.ToString('0.00', $Inv)))" }) + $note +
                $(if ($best) { "; best: $best" } else { '' }))
    if (-not $r.Count -and -not $RanksTo) { Write-Warning "${s}: no ratings found, so no $s games will be kept." }
}
if ($RanksTo) { exit 0 }
if ($short.Count) {
    Write-Host ("  Fewer than $(if ($Tops.By.Count) { 'you asked for' } else { "$($Tops.Base) games" }) can be kept on: $($short -join ', '). The rest are rated too low or by too few people" +
                $(if ($Fill) { '.' } else { ' (-Fill adds the low-rated ones).' }))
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
    $rep = Join-Path $ReportsHome 'top games plan'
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
    Write-Host "  Cleared the last top-games build ($n folders and files)"
}
$null = [IO.Directory]::CreateDirectory($T)
$written = @($selected | ForEach-Object { Get-FolderName $_ }) + @('_reports')
[IO.File]::WriteAllText($markerPath, ("Made by top-games (EXPERIMENTAL) of Kid-Boffo's ROM Utilities: $(Get-TopWords $Tops). " +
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
        $row = [ordered]@{ Rank = $i; Game = $g.Title; Score = $g.Score.ToString('0.00', $Inv); LaunchBox = & $fmt $g.LaunchBox; IGDB = & $fmt $g.IGDB; RAWG = & $fmt $g.RAWG }
        if ($Sys -eq 'ARCADE') { $row['Progetto-SNAPS'] = if ($g.SNAPS) { $b = [Math]::Round($g.SNAPS[0] * 20); "$($b - 5)-$($b + 5) of 100" } else { '' } }
        $row['Vouched by'] = Get-VouchedBy $g
        $row['Status'] = $st
        $rows.Add([pscustomobject]$row)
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
        Write-Host "  ${s}: $($res[0]) of the top $(Get-TopOf $Tops $s) kept$extra (see $(Get-FolderName $s)\_top games.csv)"
    }
}
Write-Host "`nTop games: $T"
Write-Host (Get-KeysBlurb)
if ($failures.Count) { Write-Warning "Some steps failed: $($failures -join '; ')"; exit 1 }
