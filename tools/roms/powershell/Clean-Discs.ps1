#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Makes clean copies of your disc game sets (PlayStation, PlayStation 2,
    PSP, Saturn, Dreamcast, TurboGrafx-CD): one version of each game, plain names, one .zip per game, in
    <target>\<system>. Your originals are only read, never changed.

.DESCRIPTION
    The disc counterpart of Clean-Roms.ps1, with the same rules and switches.
    Update-Collection.ps1 runs it for you; run it on its own for one system or
    to check a plan first.

    WHERE IT READS
      PS1   <sets>\Playstation      -> <target>\PlayStation
      PS2   <sets>\PS2 ROMs         -> <target>\PlayStation 2
      PSP   (none yet)              -> <target>\PlayStation Portable
      SAT   (none yet)              -> <target>\Saturn
      DC    <sets>\Dreamcast ROMs   -> <target>\Dreamcast
      PCECD (none yet)              -> <target>\TurboGrafx-CD
    plus <acquired folder>\<system folder> for each, and any -Source you give.
    (<sets> is your game sets folder, <target> the collection folder you chose)
    Change the folders in the $Systems table near the top of this script.

    WHAT COUNTS AS A GAME
    A zip/7z/rar, a .cue or .gdi with its track files, an .iso, a .chd, a
    Dreamcast .cdi (DiscJuggler), or an older image (.nrg, .mds + .mdf,
    .ccd + .img), loose or in folders. Each is
    identified by the checksums of its tracks against the Redump database
    (downloaded for you and refreshed after -MaxAgeDays), or by its file name
    for .chd files and older images, which carry no track checksums. Names
    from older sets are matched loosely ("OutRun" finds "Sega Ages - OutRun"),
    and tags like (US), (EUR), (JAP) give the region; a game whose region
    Redump doesn't list keeps its own name.
    Skipped as not games: folders holding a program (.exe/.dll), such as an
    emulator with its BIOS, saves and states; .bin/.img/.iso files up to 2 MB;
    archives with no disc image inside; BIOS packs; boot and swap discs for
    real consoles.

    WHICH VERSION IS KEPT
    For each game: released before preproduction, then your region order
    (-Region / -RegionOrder), then the latest revision. Every disc of the
    chosen release is kept. Demos, coverdiscs, applications, videos, bonus
    discs and add-ons are left out; so are any categories you drop.
    A .cdi is never taken for the official release: an official disc of the
    same game wins. An English fan translation is kept when the game has no
    official English version (-DropTranslations leaves them out).

    NAMES AND OUTPUT
    Plain names, with "The" moved to the end ("Getaway, The") and the region
    added when it is not your first choice. Each game becomes one .zip holding
    all its files: the .cue or .gdi with its tracks (renamed after the game,
    the .cue/.gdi rewritten to match), or the .iso. A multi-disc game has every
    disc in its one zip, plus an .m3u playlist. .nrg/.mds/.ccd images are
    turned into a .cue with one .bin per track (an archive holding several,
    e.g. DISK1.nrg ... DISK4.nrg, becomes one game with "(Disc N)" discs). A
    .cdi is checked and stays as it is: Dreamcast emulators read it. Each
    zip is tested before it is kept. Zips are preferred; a game you only have as .chd stays .chd (one file
    per disc, an .m3u beside them), and when you have both the zip-able copy is
    used.

    Writes "_cleanup report.csv" in each system folder (what happened to every
    source file), which Find-MissingGames.ps1 and Get-CoverArt.ps1 read.

.PARAMETER Mode
    Plan  (default) Dry run: decide everything and write
          romtools\reports\<system>.csv. Copies nothing.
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
    variable ROM_ACQUIRED). Default: Acquired ROMs in your game sets folder (ROM_SETS; none until you choose one). Several folders: give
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

.PARAMETER DropTranslations
    Leave out English fan translations; keep the original game instead.

.PARAMETER DropPrototypes
    Leave out preproduction discs (betas, prototypes) even when no released
    version exists. By default they are kept only when nothing else exists.

.PARAMETER DropUnlicensed
    Leave out unlicensed discs, marked (Unl).

.PARAMETER DropHomebrew
    Leave out discs whose name says homebrew: (Homebrew), (Indie),
    (Aftermarket) or (PD).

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

.PARAMETER OnlyRegions
    Leave out games released in none of the regions of your order (without it, a
    game that exists only elsewhere is kept). Your exceptions stay, and so do
    translations into English, hacks and games of no known region.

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

.PARAMETER ReportDir
    Where to write the plan reports. Default: romtools\reports.

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS2 -DropAll
    Dry run for PlayStation 2: read romtools\reports\PS2.csv to see what
    would be kept, renamed or left out, and why.

.EXAMPLE
    .\Clean-Discs.ps1 -Only DC -DropAll -Mode Copy
    Build <target>\Dreamcast.

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS1 -DropAll -Mode Add
    Add new discs you put in <sets>\Playstation to the existing PlayStation folder.

.EXAMPLE
    .\Clean-Discs.ps1 -Only PS2 -Source "E:\Old PS2 backups" -DropAll
    Plan including an extra folder, this run only.

.NOTES
    Needs 7-Zip (C:\Program Files\7-Zip). Run in Windows PowerShell
    (powershell.exe). Temporary files go to discs in the workspace (ROM_WORKSPACE) and
    are removed afterwards.
#>
param(
    [ValidateSet('Plan', 'Copy', 'Add')][string]$Mode = 'Plan',
    [string[]]$Only = @(), [string[]]$Source = @(), [string[]]$AcquiredPath, [switch]$QuickAdd, [switch]$DeleteLeftOut,
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$NoZip,   # accepted for the other scripts; nothing to do for discs
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile, [string]$ReportDir,
    # for Add-Arrivals.ps1: nothing of a region that isn't in the region order; a game deleted by hand counts as missing
    [switch]$OnlyRegions, [Parameter(DontShow)][switch]$OnlyMissing
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-AcquiredOption $PSBoundParameters
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"
$Staging = Join-Path $WorkRoot 'discs'
if ($QuickAdd) { $Staging = Join-Path $WorkRoot "discs-quick-add-$PID" }
if ($DeleteLeftOut -and $QuickAdd) { throw '-DeleteLeftOut reads the full sets, so it cannot go with -QuickAdd' }
$ReportDir = if ($ReportDir) { [IO.Path]::GetFullPath($ReportDir) } else { $ReportsHome }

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
    foreach ($s in $Systems) { $n = Split-Path $s.Out -Leaf; $s.Sources = @(Get-AcquiredFolder $n) + @(Get-LooseAcquired $n) + @($Source) }
} elseif (Test-AddingAcquired) {
    foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-LooseAcquired (Split-Path $s.Out -Leaf)) }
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
if (-not ('DiscImage' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
public class DiscTrack { public int Number; public bool Audio; public int Size; public long Pregap; public long Start; public long Sectors; public string File; }
// .nrg (Nero), .mds + .mdf (Alcohol 120%) and .ccd + .img (CloneCD) to a .cue with one .bin per track: the same as disc_images.py
public static class DiscImage {
    public static string Log;
    const int Chunk = 1 << 22;
    static ulong Be64(byte[] b, int o) { ulong v = 0; for (int i = 0; i < 8; i++) v = (v << 8) | b[o + i]; return v; }
    static uint Be32(byte[] b, int o) { return ((uint)b[o] << 24) | ((uint)b[o + 1] << 16) | ((uint)b[o + 2] << 8) | b[o + 3]; }
    static int ReadFull(Stream s, byte[] buf, int count) { int got = 0, n; while (got < count && (n = s.Read(buf, got, count - got)) > 0) got += n; return got; }
    static string Msf(long s) { return string.Format("{0:D2}:{1:D2}:{2:D2}", s / 4500, s / 75 % 60, s % 75); }

    public static string[] Companions(string path) {
        string ext = Path.GetExtension(path).ToLowerInvariant(), b = path.Substring(0, path.Length - Path.GetExtension(path).Length);
        string[] want = ext == ".mds" ? new[] { ".mdf" } : ext == ".ccd" ? new[] { ".img", ".sub" } : new string[0];
        var outp = new List<string>();
        foreach (var e in want) { if (File.Exists(b + e)) outp.Add(b + e); else if (File.Exists(b + e.ToUpperInvariant())) outp.Add(b + e.ToUpperInvariant()); }
        return outp.ToArray();
    }

    // .cdi (DiscJuggler) of a Dreamcast game: checked, never converted (the same as disc_images.py)
    public class CdiTrack { public int Session; public int Size; public long Pregap; public long Sectors; public long Start; }
    static readonly byte[] CdiMark = { 0, 0, 1, 0, 0, 0, 255, 255, 255, 255, 0, 0, 1, 0, 0, 0, 255, 255, 255, 255 };
    static uint Le32(byte[] b, int o) { if (o < 0 || o + 4 > b.Length) throw new IndexOutOfRangeException(); return BitConverter.ToUInt32(b, o); }
    static int Le16(byte[] b, int o) { if (o < 0 || o + 2 > b.Length) throw new IndexOutOfRangeException(); return BitConverter.ToUInt16(b, o); }

    public static List<CdiTrack> CdiTracks(string path) {
        var tracks = new List<CdiTrack>();
        using (var f = File.OpenRead(path)) {
            long size = f.Length;
            if (size < 16) throw new IOException("the track list is missing");
            var tail = new byte[8]; f.Seek(-8, SeekOrigin.End); ReadFull(f, tail, 8);
            uint version = Le32(tail, 0); long where = Le32(tail, 4);
            if (version != 0x80000004 && version != 0x80000005 && version != 0x80000006) throw new IOException("the track list at its end is missing");
            long at = version == 0x80000006 ? size - where : where;   // (3.5 counts from the end)
            if (at <= 0 || at >= size - 8) throw new IOException("the track list is not where it should be");
            f.Seek(at, SeekOrigin.Begin);
            var d = new byte[(int)Math.Min(1 << 20, size - at)]; ReadFull(f, d, d.Length);
            long start = 0; int p = 2;
            try {
                int sessions = Le16(d, 0);
                for (int session = 1; session <= sessions; session++) {
                    int count = Le16(d, p); p += 2;
                    for (int n = 0; n < count; n++) {
                        p += Le32(d, p) != 0 ? 12 : 4;
                        for (int i = 0; i < 20; i++) if (d[p + i] != CdiMark[i]) throw new IOException("the track list is damaged");
                        p += 24; p += 1 + d[p] + 19;
                        p += Le32(d, p) == 0x80000000 ? 12 : 4; p += 2;
                        long pregap = Le32(d, p), length = Le32(d, p + 4);
                        p += 8 + 6 + 4 + 12 + 4;   // (6 unknown, the mode, 12 unknown, the disc address)
                        long total = Le32(d, p); p += 4 + 16;
                        uint kind = Le32(d, p); p += 4 + 29;
                        if (version != 0x80000004) { p += 5; p += 4 + (Le32(d, p) == 0xFFFFFFFF ? 78 : 0); }
                        if (kind > 4) throw new IOException("the track list is damaged");
                        int bytes = new[] { 2048, 2336, 2352, 2368, 2448 }[kind];
                        long sectors = Math.Max(total, pregap + length);
                        tracks.Add(new CdiTrack { Session = session, Size = bytes, Pregap = pregap, Sectors = sectors, Start = start });
                        start += sectors * bytes;
                    }
                    p += version == 0x80000004 ? 12 : 13;
                }
            } catch (IndexOutOfRangeException) { throw new IOException("the track list is damaged"); }
            if (tracks.Count == 0) throw new IOException("no tracks in it");
            if (start > at) throw new IOException("it is cut short (tracks are missing)");
        }
        return tracks;
    }

    // Why a .cdi can't be used as a Dreamcast game, or "" when it is a whole Dreamcast disc
    public static string CdiProblem(string path) {
        List<CdiTrack> tracks;
        try { tracks = CdiTracks(path); } catch (IOException e) { return "not a whole .cdi: " + e.Message; }
        using (var f = File.OpenRead(path)) {
            for (int i = tracks.Count - 1; i >= 0; i--) {   // (the game is in the last session)
                f.Seek(tracks[i].Start + tracks[i].Pregap * tracks[i].Size, SeekOrigin.Begin);
                var b = new byte[64]; int n = ReadFull(f, b, 64);
                if (Encoding.ASCII.GetString(b, 0, n).Contains("SEGA SEGAKATANA")) return "";
            }
        }
        return "not a Dreamcast disc";
    }

    public static List<DiscTrack> Nrg(string path) {
        var chunks = new Dictionary<string, List<byte[]>>();
        bool v2; long off;
        using (var f = File.OpenRead(path)) {
            long size = f.Length; var tail = new byte[12];
            f.Seek(-12, SeekOrigin.End); ReadFull(f, tail, 12);
            if (Encoding.ASCII.GetString(tail, 0, 4) == "NER5") { v2 = true; off = (long)Be64(tail, 4); }
            else if (Encoding.ASCII.GetString(tail, 4, 4) == "NERO") { v2 = false; off = Be32(tail, 8); }
            else throw new IOException("not a Nero image (no NERO/NER5 footer)");
            if (off <= 0 || off >= size) throw new IOException("damaged Nero image (bad footer)");
            f.Seek(off, SeekOrigin.Begin);
            var head = new byte[8];
            while (f.Position < size) {
                if (ReadFull(f, head, 8) < 8) break;
                string id = Encoding.ASCII.GetString(head, 0, 4); int ln = (int)Be32(head, 4);
                var data = new byte[ln]; ReadFull(f, data, ln);
                if (!chunks.ContainsKey(id)) chunks[id] = new List<byte[]>();
                chunks[id].Add(data);
                if (id == "END!") break;
            }
        }
        if (chunks.ContainsKey("SINF") && chunks["SINF"].Count > 1) throw new IOException("a multi-session Nero image (not a game disc)");
        var tracks = new List<DiscTrack>();
        int q = v2 ? 8 : 4;
        string daoId = v2 ? "DAOX" : "DAOI";
        if (chunks.ContainsKey(daoId)) {
            byte[] d = chunks[daoId][0];
            int entry = 12 + 2 + 1 + 3 + 3 * q;
            var ctl = new Dictionary<int, int>();
            byte[] cue = chunks.ContainsKey("CUEX") ? chunks["CUEX"][0] : chunks.ContainsKey("CUES") ? chunks["CUES"][0] : new byte[0];
            for (int i = 0; i + 7 < cue.Length; i += 8) {
                int tno = v2 ? cue[i + 1] : (cue[i + 1] >> 4) * 10 + (cue[i + 1] & 15);
                if (tno > 0 && tno < 100) ctl[tno] = cue[i];
            }
            int first = d[20];
            for (int i = 0; i < (d.Length - 22) / entry; i++) {
                int r = 22 + entry * i;
                int ss = (d[r + 12] << 8) | d[r + 13], mode = d[r + 14];
                long i0 = v2 ? (long)Be64(d, r + 18) : Be32(d, r + 18), i1 = v2 ? (long)Be64(d, r + 26) : Be32(d, r + 22), end = v2 ? (long)Be64(d, r + 34) : Be32(d, r + 26);
                int num = first + i;
                bool audio;
                if (Array.IndexOf(new[] { 0x00, 0x02, 0x03, 0x05, 0x06, 0x07, 0x0F, 0x10, 0x11 }, mode) >= 0) audio = mode == 0x07 || mode == 0x10;
                else audio = ctl.ContainsKey(num) && (ctl[num] & 0x40) == 0;
                tracks.Add(new DiscTrack { Number = num, Audio = audio, Size = ss, Pregap = (i1 - i0) / ss, Start = i0, Sectors = (end - i0) / ss, File = path });
            }
        } else {
            string etnId = v2 ? "ETN2" : "ETNF";
            if (!chunks.ContainsKey(etnId)) throw new IOException("a Nero image without a track list this tool reads");
            byte[] d = chunks[etnId][0];
            int entry = 2 * q + 12;
            for (int i = 0; i < d.Length / entry; i++) {
                int r = entry * i;
                long start = v2 ? (long)Be64(d, r) : Be32(d, r), ln = v2 ? (long)Be64(d, r + 8) : Be32(d, r + 4);
                int mode = (int)Be32(d, r + 2 * q);
                int ss = mode == 0 ? 2048 : mode == 3 ? 2336 : (mode == 6 || mode == 7) ? 2352 : (mode == 16 || mode == 17) ? 2448 : 0;
                if (ss == 0) throw new IOException("a Nero track mode this tool does not know (" + mode + ")");
                tracks.Add(new DiscTrack { Number = i + 1, Audio = mode == 7 || mode == 16, Size = ss, Pregap = 0, Start = start, Sectors = ln / ss, File = path });
            }
        }
        foreach (var t in tracks) if (t.Size != 2048 && t.Size != 2336 && t.Size != 2352 && t.Size != 2448) throw new IOException("track " + t.Number + ": " + t.Size + "-byte sectors are not supported");
        if (tracks.Count > 0 && tracks[0].Pregap > 0) { var t = tracks[0]; t.Start += t.Pregap * t.Size; t.Sectors -= t.Pregap; t.Pregap = 0; }
        return tracks;
    }

    public static List<DiscTrack> Mds(string path) {
        byte[] d = File.ReadAllBytes(path);
        if (d.Length < 16 || Encoding.ASCII.GetString(d, 0, 16) != "MEDIA DESCRIPTOR") throw new IOException("not an Alcohol 120% descriptor (.mds)");
        int sessions = BitConverter.ToUInt16(d, 0x14); int off = (int)BitConverter.ToUInt32(d, 0x50);
        if (sessions != 1) throw new IOException("a multi-session Alcohol image (not a game disc)");
        string[] mdf = Companions(path);
        if (mdf.Length == 0) throw new IOException(Path.GetFileName(path) + ": its .mdf is missing");
        int blocks = d[off + 10]; int toff = (int)BitConverter.ToUInt32(d, off + 20);
        var tracks = new List<DiscTrack>();
        for (int i = 0; i < blocks; i++) {
            int b = toff + 80 * i;
            int mode = d[b], point = d[b + 4];
            if (point == 0 || point >= 0xA0) continue;
            int extra = (int)BitConverter.ToUInt32(d, b + 12); int ss = BitConverter.ToUInt16(d, b + 16);
            long startOff = (long)BitConverter.ToUInt64(d, b + 40);
            long pregap = extra != 0 ? BitConverter.ToUInt32(d, extra) : 0;
            tracks.Add(new DiscTrack { Number = point, Audio = (mode & 0x0F) == 9, Size = ss, Pregap = pregap, Start = startOff, Sectors = 0, File = mdf[0] });
        }
        tracks.Sort((x, y) => x.Number.CompareTo(y.Number));
        for (int n = 0; n < tracks.Count; n++) {
            var t = tracks[n];
            if (n > 0 && t.Pregap > 0) t.Start -= t.Pregap * t.Size;
            else if (n == 0) t.Pregap = 0;
        }
        long total = new FileInfo(mdf[0]).Length;
        for (int n = 0; n < tracks.Count; n++) {
            long nxt = n + 1 < tracks.Count ? tracks[n + 1].Start : total;
            tracks[n].Sectors = (nxt - tracks[n].Start) / tracks[n].Size;
        }
        return tracks;
    }

    public static List<DiscTrack> Ccd(string path) {
        string text = File.ReadAllText(path, Encoding.GetEncoding(28591));
        string img = null;
        foreach (var c in Companions(path)) if (c.ToLowerInvariant().EndsWith(".img")) { img = c; break; }
        if (img == null) throw new IOException(Path.GetFileName(path) + ": its .img is missing");
        var found = new List<long[]>();
        var opts = RegexOptions.Multiline | RegexOptions.Singleline | RegexOptions.IgnoreCase;
        foreach (Match m in Regex.Matches(text, @"^\[TRACK\s+(\d+)\]\s*$(.*?)(?=^\[|\z)", opts)) {
            string body = m.Groups[2].Value;
            var mm = Regex.Match(body, @"^MODE\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase);
            int mode = mm.Success ? int.Parse(mm.Groups[1].Value) : 0;
            var i0 = Regex.Match(body, @"^INDEX\s+0\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase);
            long i1 = long.Parse(Regex.Match(body, @"^INDEX\s+1\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase).Groups[1].Value);
            found.Add(new[] { long.Parse(m.Groups[1].Value), mode == 0 ? 1 : 0, i0.Success ? long.Parse(i0.Groups[1].Value) : i1, i1 });
        }
        if (found.Count == 0) throw new IOException("no tracks in the .ccd");
        long sectors = new FileInfo(img).Length / 2352;
        var tracks = new List<DiscTrack>();
        for (int n = 0; n < found.Count; n++) {
            long begin = n == 0 ? found[n][3] : found[n][2];
            long end = n + 1 < found.Count ? found[n + 1][2] : sectors;
            tracks.Add(new DiscTrack { Number = (int)found[n][0], Audio = found[n][1] == 1, Size = 2352, Pregap = found[n][3] - begin, Start = begin * 2352, Sectors = end - begin, File = img });
        }
        return tracks;
    }

    public static List<DiscTrack> Tracks(string path) {
        switch (Path.GetExtension(path).ToLowerInvariant()) {
            case ".nrg": return Nrg(path);
            case ".mds": return Mds(path);
            case ".ccd": return Ccd(path);
        }
        throw new IOException("not a disc image this tool converts");
    }

    static long Rough(byte[] b, int len) {
        long sum = 1; int prev = 0; bool have = false;
        for (int i = 0; i + 1 < len; i += 4) {
            int v = (short)(b[i] | (b[i + 1] << 8));
            if (have) sum += Math.Abs(v - prev);
            prev = v; have = true;
        }
        return sum;
    }

    static bool Swapped(DiscTrack t) {
        byte[] b;
        using (var f = File.OpenRead(t.File)) {
            f.Seek(t.Start + (long)t.Size * Math.Min(t.Sectors / 2, 3000), SeekOrigin.Begin);
            var raw = new byte[t.Size * 100]; int got = ReadFull(f, raw, raw.Length);
            if (t.Size == 2448) {
                var ms = new MemoryStream();
                for (int i = 0; i < got; i += 2448) ms.Write(raw, i, Math.Min(2352, got - i));
                b = ms.ToArray();
            } else { b = new byte[got]; Array.Copy(raw, b, got); }
        }
        int len = b.Length / 4 * 4;
        if (len < 4000) return false;
        var sw = new byte[len];
        for (int i = 0; i + 1 < len; i += 2) { sw[i] = b[i + 1]; sw[i + 1] = b[i]; }
        return Rough(sw, len) * 2 < Rough(b, len);
    }

    public static string Convert(string path, string dest, string bas) {
        Log = null;
        var tracks = Tracks(path);
        if (tracks.Count == 0) throw new IOException("no tracks found");
        bool? swap = null;
        var lines = new List<string>();
        foreach (var t in tracks) {
            string name = tracks.Count == 1 ? bas + ".bin" : string.Format("{0} (Track {1:D2}).bin", bas, t.Number);
            var head = new byte[16]; int hn;
            using (var f = File.OpenRead(t.File)) { f.Seek(t.Start + t.Pregap * t.Size, SeekOrigin.Begin); hn = ReadFull(f, head, 16); }
            string mode; int keep;
            if (t.Audio) { mode = "AUDIO"; keep = 2352; }
            else {
                keep = (t.Size == 2352 || t.Size == 2448) ? 2352 : t.Size;
                mode = keep == 2048 ? "MODE1/2048" : keep == 2336 ? "MODE2/2336" : (hn > 15 && head[15] == 2 ? "MODE2/2352" : "MODE1/2352");
            }
            if (t.Audio && swap == null) { swap = Swapped(t); if (swap == true) Log = Path.GetFileName(path) + ": CD audio is byte-swapped; putting it right"; }
            string outp = Path.Combine(dest, name);
            using (var src = File.OpenRead(t.File))
            using (var dst = new FileStream(outp + ".part", FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20)) {
                src.Seek(t.Start, SeekOrigin.Begin);
                long left = t.Sectors * t.Size;
                int per = Math.Max(1, Chunk / t.Size);
                var buf = new byte[per * t.Size];
                var outBuf = new byte[per * t.Size];
                while (left > 0) {
                    int want = (int)Math.Min(left, (long)per * t.Size);
                    int got = ReadFull(src, buf, want);
                    if (got == 0) throw new IOException(Path.GetFileName(t.File) + " ends early (track " + t.Number + ")");
                    left -= got;
                    byte[] w = buf; int wn = got;
                    if (t.Size != keep) {
                        wn = 0;
                        for (int i = 0; i < got; i += t.Size) { int c = Math.Min(keep, got - i); Array.Copy(buf, i, outBuf, wn, c); wn += c; }
                        w = outBuf;
                    }
                    if (t.Audio && swap == true) { for (int i = 0; i + 1 < wn; i += 2) { byte x = w[i]; w[i] = w[i + 1]; w[i + 1] = x; } }
                    dst.Write(w, 0, wn);
                }
            }
            if (File.Exists(outp)) File.Delete(outp);
            File.Move(outp + ".part", outp);
            lines.Add("FILE \"" + name + "\" BINARY");
            lines.Add(string.Format("  TRACK {0:D2} {1}", t.Number, mode));
            if (t.Pregap > 0) lines.Add("    INDEX 00 00:00:00");
            lines.Add("    INDEX 01 " + Msf(t.Pregap));
        }
        string cueName = bas + ".cue";
        File.WriteAllText(Path.Combine(dest, cueName), string.Join("\r\n", lines) + "\r\n", new UTF8Encoding(false));
        return cueName;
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
                if ([IO.File]::Exists($p)) { Remove-CollectionFile $p }
            }
        }
        Write-Host "  $(if ($Mode -eq 'Add') { 'Deleted' } else { 'Would delete' }) $rel ($($g.Now.Reason))"
    }
    Write-Host "  -DeleteLeftOut: $($lo.Gone.Count) disc(s) $(if ($Mode -eq 'Add') { 'deleted' } else { "would be deleted$(Get-RewindNote @($lo.Gone | ForEach-Object { Join-Path $Out (Get-RelOut $_.Old.Output $Out) }))" })"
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

# A disc image is far bigger than this; .bin/.img/.iso files up to it are BIOS dumps, saves and the like
$MinDisc = 2MB
# Archive members that make it a disc game (anything else, e.g. a video or a text guide, is not one)
$DiscMember = '\.(cue|gdi|iso|bin|img|chd|cso|nrg|mds|mdf|ccd|cdi)$'
$DiscData = '\.(iso|bin|img|chd|cso|nrg|mdf|cdi|raw)$'   # those holding the disc's data
$DiscImageExt = '\.(nrg|mds|ccd)$'

# What an archive's files (Name, Size, Crc) say about it: Why it is not a disc game (or ''), and whether its only discs are .cdi images
function Get-ArchiveDiscs ($Members) {
    $res = { param($why, $cdi) [pscustomobject]@{ Why = $why; Cdi = [bool]$cdi } }
    if (-not @($Members | Where-Object { $_.Name -match $DiscMember }).Count) {
        if (@($Members | Where-Object { $_.Name -match '\.(zip|7z|rar)$' }).Count) { return & $res 'no disc image inside, only other archives: unpack it first' $false }
        return & $res 'no disc image inside (not a game)' $false
    }
    $dirOf = { param($n) $i = $n.LastIndexOfAny([char[]]'\/'); if ($i -lt 0) { '' } else { $n.Substring(0, $i + 1).Replace('/', '\').ToLowerInvariant() } }
    $programs = @($Members | Where-Object { $_.Name -match '\.(exe|dll)$' } | ForEach-Object { & $dirOf $_.Name } | Select-Object -Unique)
    $data = @($Members | Where-Object { $_.Name -match $DiscData -and $_.Size -gt $MinDisc })
    if (-not $data.Count) { return & $res 'no disc image inside, only small files (a BIOS, saves or a tool)' $false }
    $data = @($data | Where-Object { $d = & $dirOf $_.Name; -not @($programs | Where-Object { $d.StartsWith($_, [StringComparison]::Ordinal) }).Count })
    if (-not $data.Count) { return & $res 'not a game (an emulator or another program)' $false }
    if (-not @($data | Where-Object { $_.Name -notmatch '\.cdi$' }).Count -and -not @($Members | Where-Object { $_.Name -match '\.(cue|gdi|mds|ccd)$' }).Count) {
        if (@($data | ForEach-Object { ($_.Name -replace '^.*[\\/]', '' -replace '\d+', '#').ToLowerInvariant() } | Select-Object -Unique).Count -gt 1) {
            return & $res 'several different .cdi images inside: unpack it first' $false
        }
        return & $res '' $true
    }
    return & $res '' $false
}

# The game units in a set of source files: archives, .cue/.gdi sets, .chd/.cso (kept as they are), .iso, .cdi,
# and .nrg / .mds / .ccd images (converted to .cue/.bin when the game is built).
# Folders holding a program (.exe/.dll) are an emulator bundled with the set (its BIOS, saves and states): skipped.
function Get-Units ([string[]]$Roots, [switch]$Quiet) {
    $files = @(foreach ($r in $Roots) { if (Test-Path -LiteralPath $r -PathType Container) { Get-ChildItem -LiteralPath $r -Recurse -File } elseif (Test-Path -LiteralPath $r) { Get-Item -LiteralPath $r } })
    $emus = @{}
    foreach ($f in $files) { if ($f.Extension -match '^\.(exe|dll)$') { $emus[$f.DirectoryName.ToLowerInvariant()] = $f.DirectoryName } }
    if ($emus.Count) {
        if (-not $Quiet) { foreach ($k in ([string[]]@($emus.Keys) | Sort-Object -CaseSensitive)) { Write-Host "  Skipped $($emus[$k]): an emulator (its BIOS, saves and states are not games)" } }
        $files = @($files | Where-Object { $p = $_.FullName.ToLowerInvariant(); -not @($emus.Keys | Where-Object { $p.StartsWith($_ + '\') }).Count })
    }
    $have = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    foreach ($f in $files) { [void]$have.Add($f.FullName) }
    $used = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    foreach ($f in @($files | Where-Object { $_.Extension -match '^\.(cue|gdi)$' })) {
        $tracks = @(Get-DescriptorFiles $f.FullName)
        $missing = @($tracks | Where-Object { -not (Test-Path -LiteralPath $_) })
        if ($missing.Count) {
            # (a CloneCD image beside it, as often shipped with a .cue naming another file, is used instead)
            if (-not $have.Contains([IO.Path]::ChangeExtension($f.FullName, '.ccd')) -and -not $Quiet) { Write-Warning "  $($f.Name): missing $(Split-Path $missing[0] -Leaf); skipped" }
            continue
        }
        [void]$used.Add($f.FullName); foreach ($t in $tracks) { [void]$used.Add($t) }
        [pscustomobject]@{ Kind = 'set'; Path = $f.FullName; Files = @($f.FullName) + $tracks }
    }
    foreach ($f in @($files | Where-Object { $_.Name -match $DiscImageExt })) {
        $comp = @([DiscImage]::Companions($f.FullName))
        [void]$used.Add($f.FullName)
        if (@($comp | Where-Object { $used.Contains($_) }).Count) { continue }   # the same disc, already read through its .cue
        foreach ($x in $comp) { [void]$used.Add($x) }
        [pscustomobject]@{ Kind = 'image'; Path = $f.FullName; Files = @($f.FullName) + $comp }
    }
    foreach ($f in $files) {
        if ($used.Contains($f.FullName)) { continue }
        switch -Regex ($f.Extension.ToLower()) {
            '^\.(zip|7z|rar)$' { if ($f.Name -match '\.part0*(\d+)\.rar$' -and [int]$Matches[1] -ne 1) { break }; [pscustomobject]@{ Kind = 'archive'; Path = $f.FullName; Files = @($f.FullName) } }
            '^\.cdi$'          { [pscustomobject]@{ Kind = 'cdi'; Path = $f.FullName; Files = @($f.FullName) } }
            '^\.(chd|cso)$'    { [pscustomobject]@{ Kind = 'chd'; Path = $f.FullName; Files = @($f.FullName) } }
            '^\.(iso|bin|img)$' {
                if ($f.Length -le $MinDisc) { if (-not $Quiet) { Write-Host "  Skipped $($f.FullName): too small for a disc (a BIOS or save file)" }; break }
                [pscustomobject]@{ Kind = 'single'; Path = $f.FullName; Files = @($f.FullName) }
            }
        }
    }
}

# ------------------------------------------------------------------ looser name matching
# Old sets name games their own way: "Batman Forever" for Redump's "Batman Forever - The Arcade Game", "OutRun" for
# "Sega Ages - OutRun", "House of the Dead" for "House of the Dead, The", "Discworld 2" for "Discworld II - ...".
$RomanNumerals = @{ i = '1'; ii = '2'; iii = '3'; iv = '4'; v = '5'; vi = '6'; vii = '7'; viii = '8'; ix = '9'; x = '10' }

# A title's words in lower case: '&' as 'and', no leading or trailing 'the', Roman numerals as digits (not the first word)
function Get-TitleWords ([string]$Title) {
    $t = $Title.Replace('&', ' and ').Replace("'", '').ToLowerInvariant()
    $w = New-Object System.Collections.Generic.List[string]
    foreach ($m in [regex]::Matches($t, '[a-z0-9]+')) { $w.Add($m.Value) }
    if ($w.Count -and $w[0] -ceq 'the') { $w.RemoveAt(0) }
    if ($w.Count -and $w[$w.Count - 1] -ceq 'the') { $w.RemoveAt($w.Count - 1) }
    for ($n = 1; $n -lt $w.Count; $n++) { if ($RomanNumerals.ContainsKey($w[$n])) { $w[$n] = $RomanNumerals[$w[$n]] } }
    return ,$w.ToArray()
}

# Built once per database: each title's words, and the words of each part between ' - '
function Get-LooseRows ($Db) {
    if (-not $Db.ContainsKey('Loose')) {
        $byTitle = New-Object 'System.Collections.Generic.Dictionary[string,object]' ([StringComparer]::Ordinal)
        $order = New-Object System.Collections.Generic.List[string]
        foreach ($e in $Db.All) {
            if (-not $byTitle.ContainsKey($e.Title)) { $byTitle[$e.Title] = New-Object System.Collections.Generic.List[object]; $order.Add($e.Title) }
            $byTitle[$e.Title].Add($e)
        }
        $rows = New-Object System.Collections.Generic.List[object]
        foreach ($t in $order) {
            $w = Get-TitleWords $t
            $parts = @(foreach ($p in [regex]::Split($t, '\s+-\s+')) { (Get-TitleWords $p) -join ' ' })
            $rows.Add([pscustomobject]@{ Words = $w; Text = ($w -join ' '); Parts = $parts; Joined = @(@($w -join '') + @($parts | ForEach-Object { $_.Replace(' ', '') })); Entries = $byTitle[$t].ToArray() })
        }
        $Db['Loose'] = $rows.ToArray()
    }
    return $Db['Loose']
}

# Redump entries for a set's own title when the exact title isn't there: a title differing only in 'The' and numerals,
# then one with the name as a part between ' - ', then the same with spaces ignored, then a single title starting with
# it (also a plural), then a single title holding all its words in order. Nothing when it stays unclear.
function Get-LooseMatch ($Db, [string]$Name, [switch]$Whole) {   # (-Whole: only a whole title, or a whole part of one)
    $want = Get-TitleWords $Name
    if (-not $want.Count) { return $null }
    $rows = Get-LooseRows $Db
    $text = $want -join ' '; $joined = $want -join ''
    foreach ($test in @({ param($r) $r.Text -ceq $text }, { param($r) $r.Parts -ccontains $text }, { param($r) $r.Joined -ccontains $joined })) {
        $hit = @(foreach ($r in $rows) { if (& $test $r) { $r.Entries } })
        if ($hit.Count) { return ,$hit }
    }
    if ($Whole -or $joined.Length -lt 6) { return $null }
    $plural = (@($want | Select-Object -First ($want.Count - 1)) + @($want[$want.Count - 1] + 's')) -join ' '
    $titles = @($rows | Where-Object { ($_.Text + ' ').StartsWith($text + ' ', [StringComparison]::Ordinal) -or ($_.Text + ' ').StartsWith($plural + ' ', [StringComparison]::Ordinal) })
    if ($titles.Count -eq 1) { return ,$titles[0].Entries }
    $titles = @(foreach ($r in $rows) {
        if (-not $r.Words.Count -or $r.Words[0] -cne $want[0]) { continue }
        $i = 0
        foreach ($w in $r.Words) { if ($i -lt $want.Count -and $w -ceq $want[$i]) { $i++ } }
        if ($i -eq $want.Count) { $r }
    })
    if ($titles.Count -eq 1) { return ,$titles[0].Entries }
    return $null
}

# Discs that aren't games: boot and swap discs for playing copies on a real console
$BootDisc = '(\bboot\b|system dis[ck]|swap ?(dis[ck]|trick)|\bswap\b)'

# The region a set's own name gives in tags that aren't Redump style - (US), (EUR), (JAP)... - as 'usa', 'europe', 'japan', or ''
function Get-RegionHint ([string]$Name) {
    if ($Name -match '\((?:US|USA|U|NTSC-U)\)') { return 'usa' }
    if ($Name -match '\((?:EUR?|E|PAL)\)') { return 'europe' }
    if ($Name -match '\((?:JAP|JPN|JP|J|NTSC-J)\)') { return 'japan' }
    return ''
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
    $translated = (Get-NameFacts $Unit).Translated   # (its audio tracks can still be the official disc's)
    switch ($Unit.Kind) {
        'archive' { $sums = @($(if ($Unit.List) { $Unit.List } else { Get-ArchiveList $Unit.Path }) | ForEach-Object { "$($_.Crc):$($_.Size)" }) }
        'chd'     { }
        'image'   { }   # (an .nrg/.mds/.ccd is checked by name: its tracks are only known once converted)
        default   { $sums = @($Unit.Files | ForEach-Object { "{0}:{1}" -f [DiscCrc]::OfFile($_), (Get-Item -LiteralPath $_).Length }) }
    }
    $score = @{}
    if ($translated) { $sums = @() }
    foreach ($s in $sums) { if ($Db.ByCrc.ContainsKey($s)) { foreach ($e in $Db.ByCrc[$s]) { $score[$e.Name] = 1 + [int]$score[$e.Name] } } }
    if ($score.Count) {
        $best = @($score.Keys | Sort-Object { - $score[$_] }, { $_ })[0]
        return @(@($Db.All | Where-Object { $_.Name -eq $best })[0], 'checksum')
    }
    if ($Unit.Cdi -or $translated) { return @($null, 'unknown') }   # (Redump has no .cdi: one is a remade disc, a translation, a prototype or homebrew)
    # by name: same title, then the same region and disc
    $base = [IO.Path]::GetFileNameWithoutExtension($Unit.Path)
    $title = $base -replace '\s*\(.*$', ''
    $cands = $Db.ByKey[(ConvertTo-Key $title)]
    if (-not $cands) { $cands = Get-LooseMatch $Db $title }
    if ($cands) {
        $disc = if ($base -match '\(Disc (\d+)\)') { [int]$Matches[1] } else { 0 }
        $hint = Get-RegionHint $base
        $fits = { param($e) $base.ToLowerInvariant().Contains(($e.Regions -join ', ').ToLowerInvariant()) -or ($hint -and @($e.Regions) -contains $hint) }
        if ($hint -and -not @($cands | Where-Object { & $fits $_ }).Count) { return @($null, 'unknown') }   # (the set says another region than Redump has)
        $pick = @($cands | Sort-Object { $_.Disc -ne $disc -and -not ($disc -eq 0 -and $_.Disc -eq 1) }, { -not (& $fits $_) }, { $_.Category -eq 'Preproduction' }, { $_.Name })[0]
        return @($pick, 'name')
    }
    return @($null, 'unknown')
}

# A pack of BIOS files ("Dreamcast BIOS", "psx_bios_all")
$BiosPack = '(?<![a-z])bios(?![a-z])'
# What a set's own name says about a disc Redump doesn't list: (T), [T+Eng], (English v1.0), (Jul 13, 2001 Prototype)...
$TranslationName = '[(\[](?:T|T[+-]?En[^)\]]*|English\s*(?:v\.?\s*\d|patch|trans|dub|sub)[^)\]]*|[^)\]]*\btranslat[^)\]]*)[)\]]'
$OtherTranslation = '[(\[]T[+-](?!En)([a-z]{2,})[^)\]]*[)\]]'
$ProtoName = '\([^)]*\b(?:proto(?:type)?|beta|alpha|preview)\b[^)]*\)'
$HomebrewName = '\((?:homebrew|indie|aftermarket|pd|public domain)\)'
$DiscTag = '\s*[(\[](?:disc|disk|cd)\s*(\d+)[^)\]]*[)\]]'
$EnglishName = '\([^)]*\b(?:USA|World|Europe|UK|United Kingdom|Australia|Canada|En)\b[^)]*\)'

# What the unit's file name says: Translated, OtherLanguage, Proto, Homebrew, Disc, Release (the name without its disc
# number) and Tags (how many tags it carries)
function Get-NameFacts ($Unit) {
    $n = [IO.Path]::GetFileNameWithoutExtension($Unit.Path)
    $other = if ($n -match $OtherTranslation) { $Matches[1] } else { '' }
    $disc = if ($n -match $DiscTag) { [int]$Matches[1] } else { 0 }
    return [pscustomobject]@{ Translated = [bool]($other -or $n -match $TranslationName); OtherLanguage = $other; Proto = $n -match $ProtoName
        Homebrew = $n -match $HomebrewName; Disc = $disc; Tags = [regex]::Matches($n, '[(\[]').Count
        Release = ($n -replace $DiscTag, '' -replace '\s*\[[A-Z]{4}-\d+\]', '').ToLowerInvariant() }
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
    $loose = if ($QuickAdd -or (Test-AddingAcquired)) { @(Get-LooseAcquired (Split-Path $System.Out -Leaf)) } else { @() }
    foreach ($u in $units) {
        $i++; if ($i % 25 -eq 0) { Write-Host "  Identifying $i of $($units.Count)..." }
        $why = ''; $list = $null; $cdi = $u.Kind -eq 'cdi'
        if ($u.Kind -eq 'archive') {
            $list = @(Get-ArchiveList $u.Path)
            if ($LASTEXITCODE -eq 0) { $said = Get-ArchiveDiscs $list; $why = $said.Why; $cdi = $said.Cdi }
        }
        $u | Add-Member NoteProperty List $list
        $u | Add-Member NoteProperty Cdi $cdi
        if ($cdi -and $System.Name -ne 'DC') { $why = 'a .cdi image: read for Dreamcast only' }
        elseif ($u.Kind -eq 'cdi') { $why = [DiscImage]::CdiProblem($u.Path) }
        if ($why) {
            $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = $why; Source = $u.Path; Output = ''; NoIntro = ''; Region = ''; Entry = '' })
            continue
        }
        try { $e, $how = Find-Entry $db $u } catch { Write-Warning "  $($u.Path): $($_.Exception.Message)"; continue }
        if ($how -ne 'checksum' -and $loose -contains $u.Path) {   # (a like name alone could be another version)
            Write-Host "  $(Split-Path $u.Path -Leaf): not in the game database; to add it anyway, put it in a folder named $(Split-Path $System.Out -Leaf)"
            $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = "not in Redump, and not in the system's folder"; Source = $u.Path; Output = ''; NoIntro = ''; Region = ''; Entry = '' })
            continue
        }
        $facts = Get-NameFacts $u
        $cands.Add([pscustomobject]@{ Unit = $u; Entry = $e; How = $how; Facts = $facts; Disc = $(if ($e) { $e.Disc } else { $facts.Disc }) })
    }

    # Unknown discs (not in Redump): kept under a cleaned file name
    $groups = @{}
    foreach ($c in $cands) {
        $title = if ($c.Entry) { $c.Entry.Title } else { [IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '' }
        $k = ConvertTo-Key $title
        if ($c.Facts.Translated -and -not $c.Entry -and -not $db.ByKey[$k]) {   # ("Segagaga (T)" with "SGGG - Segagaga")
            $near = Get-LooseMatch $db $title -Whole
            if ($near) { $k = ConvertTo-Key @($near)[0].Title }
        }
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
            $spare = Test-KeepTitle $title
            if ($e -and $OnlyRegions -and -not $spare) { $why = Get-RegionLeftOut @($e.Regions); if ($why) { & $drop $c $why; continue } }
            if (-not $e -and $c.Unit.Path -match $BootDisc) { & $drop $c 'not a game (a boot or swap disc for a real console)'; continue }
            if (-not $e -and [IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -match $BiosPack) { & $drop $c 'not a game (BIOS files)'; continue }
            if (-not $e -and $c.Facts.OtherLanguage) { & $drop $c "translation to $($c.Facts.OtherLanguage), not English"; continue }
            if (-not $e -and $c.Facts.Translated -and $DropTranslations) { & $drop $c 'translation (-DropTranslations)'; continue }
            if (-not $e -and $c.Facts.Homebrew -and $DropHomebrew -and -not $spare) { & $drop $c 'homebrew (-DropHomebrew)'; continue }
            if (-not $e -and $c.Facts.Proto -and $DropPrototypes -and -not $spare) { & $drop $c 'prototype (-DropPrototypes)'; continue }
            if ($e -and $e.Category -notin 'Games', 'Educational', 'Preproduction') { & $drop $c "not a game ($($e.Category))"; continue }
            if ($e -and $DropUnlicensed -and -not $spare -and $e.Name -match '\(Unl\)') { & $drop $c 'unlicensed (-DropUnlicensed)'; continue }
            if ($e -and $e.Category -eq 'Preproduction' -and $DropPrototypes -and -not $spare) { & $drop $c 'prototype (-DropPrototypes)'; continue }
            if ($e -and $e.Category -eq 'Educational' -and $DropCategories -contains 'Educational' -and -not ($title -match $NotBoardWords)) { & $drop $c 'educational (Redump category)'; continue }
            $why = Get-BoardReason $noGenres @() $title
            if ($why) { & $drop $c "left out ($why)"; continue }
            $ok += $c
        }
        if (-not $ok.Count) { continue }
        # an English translation, when the game has no official English version; then released before preproduction,
        # region, revision, checksum-identified, a full disc before a .cdi, the fewest tags, name
        $english = @($ok | Where-Object { $_.Entry -and $_.Entry.Name -cmatch $EnglishName }).Count -gt 0
        $whole = @($ok | Where-Object { -not $_.Entry -and $_.Disc -in 0, 1 } | ForEach-Object { $_.Facts.Release })   # (not a disc 2 on its own)
        $isProto = { param($c) if ($c.Entry) { $c.Entry.Category -eq 'Preproduction' } else { $c.Facts.Proto } }
        $rank = { param($c) if ($c.Entry) { Get-RegionIndex @($c.Entry.Regions) } else { 99 } }
        $best = @($ok | Sort-Object { -not ($_.Facts.Translated -and -not $_.Entry -and -not $english -and $whole -contains $_.Facts.Release) }, { [bool](& $isProto $_) }, { & $rank $_ },
            { if ($_.Entry) { - $_.Entry.Revision } else { 0 } }, { $_.How -ne 'checksum' }, { [bool]$_.Unit.Cdi }, { if ($_.Unit.Cdi) { $_.Facts.Tags } else { 0 } }, { $_.Unit.Path })[0]
        $releaseOf = { param($c) if ($c.Entry) { $c.Entry.Release } else { $c.Facts.Release } }
        $seenDisc = @{}
        foreach ($c in @($ok | Sort-Object { $_.How -ne 'checksum' }, { $_.Unit.Kind -eq 'chd' }, { $_.Unit.Path })) {
            $same = [bool]$c.Entry -eq [bool]$best.Entry -and (& $releaseOf $c) -eq (& $releaseOf $best)
            if (-not $same) { & $drop $c "other version of $(if ($best.Entry) { $best.Entry.Name } else { Split-Path $best.Unit.Path -Leaf })"; continue }
            $d = $c.Disc
            if ($seenDisc.ContainsKey($d)) { & $drop $c "another copy of $(Split-Path $seenDisc[$d] -Leaf)"; continue }
            $seenDisc[$d] = $c.Unit.Path
            $kept.Add($c)
        }
    }

    # A top-games run (experimental): only the best-rated games are kept (all discs of a game together)
    if ($null -ne (Get-TopRanks $System.Name)) {
        $titleOf = { param($c) if ($c.Entry) { $c.Entry.Title } else { [IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '' } }
        $byGame = [ordered]@{}
        foreach ($c in $kept) {
            $k = ConvertTo-Key (& $titleOf $c)
            if (-not $byGame.Contains($k)) { $byGame[$k] = New-Object System.Collections.Generic.List[object] }
            $byGame[$k].Add($c)
        }
        $picked = Select-TopGames $System.Name @($byGame.Values | ForEach-Object { ,($_.ToArray()) }) { param($g) $t = & $titleOf $g[0]; if (-not (Test-Compilation $t)) { $t } } { param($g, $why) foreach ($c in $g) { & $drop $c $why } }
        $kept = New-Object System.Collections.Generic.List[object]
        foreach ($g in $picked) { foreach ($c in $g) { $kept.Add($c) } }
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
            $tag = if ($c.Facts.Translated) { ' (Translated)' } elseif ($c.Facts.Proto -and $c.Unit.Cdi) { ' (Prototype)' } else { '' }
            $c | Add-Member NoteProperty Game (Get-SafeName ((Format-Title ([IO.Path]::GetFileNameWithoutExtension($c.Unit.Path) -replace '\s*[\(\[].*$', '')) + $tag))
            $c | Add-Member NoteProperty Base ($c.Game + $(if ($c.Disc) { " (Disc $($c.Disc))" } else { '' }))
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
    Write-Host ("  Kept {0} games ({1} discs), dropped {2}; identified by checksum {3}, by name {4}, unknown {5}" -f $games.Count, $kept.Count,
        @($report | Where-Object Action -eq 'dropped').Count, @($cands | Where-Object How -eq 'checksum').Count, @($cands | Where-Object How -eq 'name').Count, @($cands | Where-Object How -eq 'unknown').Count)

    $null = [IO.Directory]::CreateDirectory($ReportDir)
    $rows = @($report | Sort-Object Action, Output, Source)
    $rows | Export-Csv -LiteralPath (Join-Path $ReportDir "$($System.Name).csv") -NoTypeInformation -Encoding UTF8
    $folderReport = Join-Path $out '_cleanup report.csv'
    if ($DeleteLeftOut -and $Mode -in 'Plan', 'Add' -and (Test-Path -LiteralPath $folderReport)) { Remove-LeftOutDiscs $out $report $folderReport }
    if ($Mode -eq 'Plan') { Write-Host "  Plan: $(Join-Path $ReportDir "$($System.Name).csv")"; return }

    if ($Mode -eq 'Copy' -and -not $kept.Count) { Write-Host "  Nothing to copy: no games found in its sources, so $out was not created" -ForegroundColor Yellow; return }
    $null = [IO.Directory]::CreateDirectory($out)
    $todo = @($games | Where-Object { @($_.Group | Where-Object { -not (Test-Path -LiteralPath $_.Output) }).Count })
    if ($Mode -eq 'Add' -and (Test-Path -LiteralPath $folderReport)) {
        # a game the collection already has in another version (region, revision) is not added again
        $haveFiles = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
        $haveKeys = New-Object System.Collections.Generic.HashSet[string]
        foreach ($r in (Import-Csv -LiteralPath $folderReport | Where-Object { $_.Action -like 'kept*' -and $_.Output })) {
            if ($OnlyMissing -and -not (Test-Path -LiteralPath (Join-Path $out (Get-RelOut $r.Output $out)))) { continue }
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
    if ($Mode -eq 'Add') { Write-Host "  Adding $($todo.Count) not in the folder yet" }
    $n = 0
    foreach ($g in $todo) {
        $n++; Write-Host "  [$n/$($todo.Count)] $($g.Name)"
        $discs = @($g.Group | Sort-Object Disc)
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
        $inner = @(Get-Units @($x) -Quiet | Where-Object { $_.Kind -ne 'archive' })
        $best = @($inner | Where-Object { $_.Kind -in 'set', 'image' })
        if (-not $best.Count) { $best = @($inner | Where-Object { $_.Kind -ne 'cdi' }) }
        if ($best.Count) { $inner = $best }
        if (-not $inner.Count) { throw "no disc image inside $(Split-Path $unit.Path -Leaf)" }
        # (an archive can hold several discs, e.g. DISK1.nrg ... DISK4.nrg: in number order)
        $inner = @($inner | Sort-Object { [regex]::Replace($_.Path.ToLowerInvariant(), '\d+', { $args[0].Value.PadLeft(12, '0') }) })
        if ($inner.Count -gt 1) {
            $d = 0
            foreach ($one in $inner) { $d++; Add-OneDisc $one ("{0} (Disc {1})" -f $c.Game, $d) $Dir }
            return
        }
        $unit = $inner[0]
    }
    Add-OneDisc $unit $c.Base $Dir
}

# One disc's files into Dir as Base.<ext> (a .cue/.gdi set's tracks renamed, an .nrg/.mds/.ccd converted). Returns the file to load.
function Add-OneDisc ($unit, [string]$Base, [string]$Dir) {
    if ($unit.Kind -eq 'image') {
        $cue = [DiscImage]::Convert($unit.Path, $Dir, $Base)
        if ([DiscImage]::Log) { Write-Host "  $([DiscImage]::Log)" }
        return $cue
    }
    $first = $unit.Files[0]
    if ($unit.Kind -eq 'cdi') { $why = [DiscImage]::CdiProblem($first); if ($why) { throw "$(Split-Path $first -Leaf): $why" } }
    if ($unit.Kind -ne 'set') {
        $name = $Base + [IO.Path]::GetExtension($first).ToLower()
        Copy-Item -LiteralPath $first -Destination (Join-Path $Dir $name)
        return $name
    }
    $tracks = @($unit.Files | Select-Object -Skip 1)
    $map = @{}; $t = 0
    foreach ($f in $tracks) {
        $t++
        $newName = if ($tracks.Count -eq 1) { $Base + [IO.Path]::GetExtension($f) } else { '{0} (Track {1:D2}){2}' -f $Base, $t, [IO.Path]::GetExtension($f) }
        $map[(Split-Path $f -Leaf)] = $newName
        Copy-Item -LiteralPath $f -Destination (Join-Path $Dir $newName)
    }
    $text = [IO.File]::ReadAllText($first)
    foreach ($old in $map.Keys) {
        $new = $map[$old]
        if ($first -match '\.gdi$') { $text = [regex]::Replace($text, '(?m)(^\s*\d+\s+\d+\s+\d+\s+\d+\s+)(?:"' + [regex]::Escape($old) + '"|' + [regex]::Escape($old) + ')(?=\s)', ('${1}"' + $new.Replace('$', '$$') + '"')) }
        else { $text = [regex]::Replace($text, '(?m)(^\s*FILE\s+)(?:"' + [regex]::Escape($old) + '"|' + [regex]::Escape($old) + ')(?=\s)', ('${1}"' + $new.Replace('$', '$$') + '"')) }
    }
    $name = $Base + [IO.Path]::GetExtension($first).ToLower()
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
foreach ($s in $Systems) { Invoke-System $s }
if ($Mode -ne 'Plan' -and (Test-Path -LiteralPath $Staging)) { Remove-Item -LiteralPath $Staging -Recurse -Force }
