<#
.SYNOPSIS
    Builds the arcade games (MAME and FinalBurn Neo sets) into <target>\Arcade.

.DESCRIPTION
    Arcade ROMs only run on the emulator version they were made for, so games are rebuilt by checksum
    from whatever MAME sets you have (any version), for two emulators handhelds and RetroArch use:

      FinalBurn Neo     <target>\Arcade\FBNeo
      MAME 2003-Plus    <target>\Arcade\MAME 2003-Plus (sound samples in its samples folder)

    Each game goes to one of them, never both: FinalBurn Neo when it runs the game and every file it
    needs was found, else MAME 2003-Plus (vector games, and FBNeo games marked imperfect or without
    sound, prefer MAME 2003-Plus). One version of each game: the official one in your best region.
    BIOS sets (neogeo.zip, pgm.zip...) are built next to the games that need them. Zips keep MAME's
    short names (sf2.zip): the emulators and front ends need them.

    Left out: games neither emulator runs well, games missing files, BIOS-only and non-game machines
    (utilities, electromechanical, print club), games needing a CHD disk image, and what your rules
    leave out (bootlegs with -DropUnlicensed, -DropHacks, -DropPrototypes, and the categories:
    casino and mahjong are Board, light gun, whac-a-mole and dance or drum cabinets are Hardware).

    Sources: lines starting ARCADE in your sources file (folders of zips, or .rar/.7z archives of
    them, unpacked to the workspace once), and the Arcade folder in your acquired folders.
    The Python version is "romtools clean-arcade"; both give the same result.

.PARAMETER Mode
    Plan  (default) writes tools\roms\reports\ARCADE.csv only: what would be built and why
    Copy  builds <target>\Arcade from that plan (the folder must not exist yet)
    Add   writes the games not in <target>\Arcade yet (new sets you added); nothing is removed
          unless -DeleteLeftOut is given

.PARAMETER Source
    Another folder or archive of MAME sets to read, this run only.

.PARAMETER DeleteLeftOut
    With -Mode Add: also delete games in the folder that the rules now leave out, or that moved
    to the other emulator. A game whose files are now missing is left alone. With -Mode Plan:
    lists what would be deleted. Off unless given.

.PARAMETER DropUnlicensed
    Leave out bootlegs (always skipped when the real game is there). -DropHacks, -DropPrototypes
    and -DropHomebrew leave out those versions; the -Drop<category> switches and -DropAll work as
    in Clean-Roms.ps1.

.PARAMETER ReportDir
    Where to write the plan reports. Default: tools\roms\reports.

.EXAMPLE
    .\Clean-Arcade.ps1 -DropAll
    .\Clean-Arcade.ps1 -Mode Copy -DropAll
#>
param(
    [ValidateSet('Plan', 'Copy', 'Add')][string]$Mode = 'Plan',
    [string[]]$Source = @(), [string[]]$AcquiredPath, [switch]$DeleteLeftOut,
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile, [string]$ReportDir
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-AcquiredOption $PSBoundParameters
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters

$Folder = 'Arcade'
$Emulators = [ordered]@{ FBNeo = 'FBNeo'; MAME = 'MAME 2003-Plus' }
$MameRepo = 'libretro/mame2003-plus-libretro'
$MamePath = 'metadata/mame2003-plus.xml'
$CatverUrl = "https://raw.githubusercontent.com/$MameRepo/master/metadata/catver.ini"
$FbneoUrl = 'https://raw.githubusercontent.com/libretro/FBNeo/master/dats/FinalBurn%20Neo%20(ClrMame%20Pro%20XML,%20Arcade%20only).dat'
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"
$ReportDir = if ($ReportDir) { [IO.Path]::GetFullPath($ReportDir) } else { Join-Path $ToolsRoot 'reports' }

# catver.ini genres -> the rule categories (by the genre names $Categories knows)
$GenreMap = @(
    , @('^(Casino|Tabletop|Slot Machine|Medal Game)\b|^Sports / Cards', 'Board')
    , @('^Puzzle\b', 'Puzzle')
    , @('^Quiz\b', 'Quiz')
    , @('^Driving\b', 'Racing')
    , @('^Sports\b', 'Sports')
    , @('^Shooter / Gun\b', 'Lightgun Shooter')
    , @('^(Whac-A-Mole|Music Game / (Dance|Instruments))\b', 'Special Controls')
)
# never games: left out whatever the rules
$NotGames = '(?i)^(System|Utilities|Electromechanical)\b|^Misc\. / (Print Club|Shoot Photos)'
$RegionWords = @{ us = 'USA'; usa = 'USA'; america = 'USA'; world = 'World'; japan = 'Japan'; jpn = 'Japan'
    euro = 'Europe'; europe = 'Europe'; uk = 'Europe'; germany = 'Europe'; france = 'Europe'; italy = 'Europe'
    spain = 'Europe'; asia = 'Asia'; korea = 'Korea'; taiwan = 'Taiwan'; hispanic = 'Other'; brazil = 'Other'
    china = 'China'; 'hong kong' = 'Asia' }
# Program packages that come with some MAME packs (emulator builds, installers): never unpacked or read.
# Anti-virus software may flag old builds; the tools never run anything from your sets either way.
$Programs = @('*Ejecutables*', '*Executables*', '*Emulator*', '*Binaries*', '*.exe*', '*_bin_*', '*bin_vc*', '*setup*', '*install*', '*.7z.zip')

if (-not ('ArcadeTool' -as [type])) {
    Add-Type -ReferencedAssemblies System.Xml, System.Xml.Linq, System.IO.Compression, System.IO.Compression.FileSystem -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Xml;
using System.Xml.Linq;
public class ArcRom { public string Name; public long Size; public string Crc; public string BiosOpt; }
public class ArcGame {
    public string Emu, Name, Desc, Year, Maker, CloneOf, RomOf, SampleOf, Status, Comment;
    public bool Bios, Vector, Disk;
    public int Order;
    public List<ArcRom> Roms = new List<ArcRom>();
}
public static class ArcadeTool {
    // Games of a MAME-style XML list, in file order
    public static Dictionary<string, ArcGame> ReadGames(string path, string emu) {
        var games = new Dictionary<string, ArcGame>();
        var set = new XmlReaderSettings { DtdProcessing = DtdProcessing.Ignore, XmlResolver = null };
        int n = 0;
        using (var r = XmlReader.Create(path, set)) {
            r.MoveToContent();
            while (!r.EOF) {
                if (r.NodeType == XmlNodeType.Element && r.Name == "game") {
                    var el = (XElement)XNode.ReadFrom(r);
                    var g = new ArcGame { Emu = emu, Order = n++ };
                    g.Name = (string)el.Attribute("name");
                    g.CloneOf = (string)el.Attribute("cloneof") ?? ""; g.RomOf = (string)el.Attribute("romof") ?? "";
                    g.SampleOf = (string)el.Attribute("sampleof") ?? "";
                    g.Bios = (string)el.Attribute("isbios") == "yes" || (string)el.Attribute("runnable") == "no";
                    g.Desc = ((string)el.Element("description") ?? g.Name).Trim();
                    g.Year = ((string)el.Element("year") ?? "").Trim();
                    g.Maker = ((string)el.Element("manufacturer") ?? "").Trim();
                    g.Comment = ((string)el.Element("comment") ?? "").Trim();
                    var d = el.Element("driver");
                    g.Status = d != null ? ((string)d.Attribute("status") ?? "good") : "good";
                    if (g.Status == "") g.Status = "good";
                    var v = el.Element("video");
                    g.Vector = v != null && ((string)v.Attribute("type") ?? (string)v.Attribute("screen")) == "vector";
                    g.Disk = el.Element("disk") != null;
                    foreach (var rom in el.Elements("rom")) {
                        string crc = (string)rom.Attribute("crc");
                        if ((string)rom.Attribute("status") == "nodump" || string.IsNullOrEmpty(crc)) continue;
                        long size = 0; long.TryParse((string)rom.Attribute("size") ?? "0", out size);
                        g.Roms.Add(new ArcRom { Name = (string)rom.Attribute("name"), Size = size, Crc = crc.ToLowerInvariant(), BiosOpt = (string)rom.Attribute("bios") ?? "" });
                    }
                    games[g.Name] = g;
                } else r.Read();
            }
        }
        return games;
    }
    // Every file found in the sources, by crc:size -> container | member ("" for a loose file)
    public static Dictionary<string, string[]> Index = new Dictionary<string, string[]>();
    public static Dictionary<string, string> Samples = new Dictionary<string, string>();
    public static int Files;
    public static void Add(string crc, long size, string container, string member) {
        string k = crc + ":" + size;
        if (!Index.ContainsKey(k)) Index[k] = new string[] { container, member };
        Files++;
    }
    public static string[] Find(string crc, long size) {
        string[] w; return Index.TryGetValue(crc + ":" + size, out w) ? w : null;
    }
    // A zip's entries from its central directory: name, size, crc (no unpacking)
    public static List<string[]> ZipEntries(string path) {
        var list = new List<string[]>();
        using (var f = File.OpenRead(path)) {
            long size = f.Length;
            int tail = (int)Math.Min(size, 65557);
            byte[] t = new byte[tail];
            f.Seek(size - tail, SeekOrigin.Begin); ReadAll(f, t);
            int e = -1;
            for (int i = tail - 22; i >= 0; i--) if (t[i] == 0x50 && t[i + 1] == 0x4B && t[i + 2] == 5 && t[i + 3] == 6) { e = i; break; }
            if (e < 0) return list;
            long cd = BitConverter.ToUInt32(t, e + 12), p0 = BitConverter.ToUInt32(t, e + 16);
            if (p0 > size) return list;
            long len = cd > 0 ? Math.Min(cd, size - p0) : size - p0;
            byte[] b = new byte[len];
            f.Seek(p0, SeekOrigin.Begin); ReadAll(f, b);
            int count = BitConverter.ToUInt16(t, e + 10);
            Encoding cp = Encoding.GetEncoding(437);
            int p = 0;
            for (int n = 0; n < count && p + 46 <= b.Length; n++) {
                if (BitConverter.ToUInt32(b, p) != 0x02014B50) break;
                uint crc = BitConverter.ToUInt32(b, p + 16), sz = BitConverter.ToUInt32(b, p + 24);
                int nl = BitConverter.ToUInt16(b, p + 28), xl = BitConverter.ToUInt16(b, p + 30), cl = BitConverter.ToUInt16(b, p + 32);
                int flags = BitConverter.ToUInt16(b, p + 8);
                string name = ((flags & 0x800) != 0 ? Encoding.UTF8 : cp).GetString(b, p + 46, Math.Min(nl, b.Length - p - 46));
                list.Add(new string[] { name, sz.ToString(), crc.ToString("x8") });
                p += 46 + nl + xl + cl;
            }
        }
        return list;
    }
    static void ReadAll(Stream s, byte[] b) { int got = 0, n; while (got < b.Length && (n = s.Read(b, got, b.Length - got)) > 0) got += n; }
    static uint[] table;
    public static string Crc(byte[] d) {
        if (table == null) {
            table = new uint[256];
            for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; table[i] = c; }
        }
        uint r = 0xFFFFFFFF;
        foreach (byte x in d) r = table[(r ^ x) & 0xFF] ^ (r >> 8);
        return (r ^ 0xFFFFFFFF).ToString("x8");
    }
    // Every file under a folder: files first, then each subfolder, both by name in upper case (as the Python version walks)
    public static List<string> Walk(string root) {
        var outp = new List<string>();
        WalkInto(root, outp);
        return outp;
    }
    static void WalkInto(string d, List<string> outp) {
        var files = Directory.GetFiles(d).OrderBy(x => Path.GetFileName(x).ToUpperInvariant(), StringComparer.Ordinal);
        outp.AddRange(files);
        foreach (var s in Directory.GetDirectories(d).OrderBy(x => Path.GetFileName(x).ToUpperInvariant(), StringComparer.Ordinal)) WalkInto(s, outp);
    }
    // Every file under an unpacked folder, in the order the file system gives them
    public static List<string> WalkPlain(string root) {
        var outp = new List<string>();
        WalkPlainInto(root, outp);
        return outp;
    }
    static void WalkPlainInto(string d, List<string> outp) {
        outp.AddRange(Directory.GetFiles(d));
        foreach (var s in Directory.GetDirectories(d)) WalkPlainInto(s, outp);
    }
    static byte[] ReadMember(string[] where, string seven) {
        if (where[1] == "") return File.ReadAllBytes(where[0]);
        if (where[0].EndsWith(".zip", StringComparison.OrdinalIgnoreCase)) {
            using (var z = ZipFile.OpenRead(where[0])) {
                var e = z.Entries.FirstOrDefault(x => x.FullName == where[1]);
                if (e == null) throw new IOException(where[1] + " is not in " + where[0]);
                using (var s = e.Open()) using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
            }
        }
        var psi = new ProcessStartInfo(seven, "e -so \"" + where[0] + "\" \"" + where[1] + "\"") { UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true, CreateNoWindow = true };
        using (var p = Process.Start(psi)) using (var m = new MemoryStream()) {
            var err = p.StandardError.ReadToEndAsync();
            p.StandardOutput.BaseStream.CopyTo(m);
            p.WaitForExit();
            if (p.ExitCode != 0) throw new IOException("7-Zip could not read " + where[1] + " from " + where[0]);
            return m.ToArray();
        }
    }
    // Writes one set's zip. A source zip holding exactly those files is copied as it is: "copied", else "rebuilt"
    public static string BuildZip(string outPath, string[] names, long[] sizes, string[] crcs, string seven) {
        var places = new string[names.Length][];
        var srcs = new HashSet<string>();
        bool all = true;
        for (int i = 0; i < names.Length; i++) {
            places[i] = Find(crcs[i], sizes[i]);
            if (places[i] == null) all = false; else srcs.Add(places[i][0]);
        }
        if (srcs.Count == 1 && all) {
            string src = srcs.First();
            if (src.EndsWith(".zip", StringComparison.OrdinalIgnoreCase)) {
                var have = new HashSet<string>(ZipEntries(src).Where(x => !x[0].EndsWith("/")).Select(x => x[0].ToLowerInvariant() + "|" + x[2]));
                var want = new HashSet<string>(Enumerable.Range(0, names.Length).Select(i => names[i].ToLowerInvariant() + "|" + crcs[i]));
                if (have.SetEquals(want)) { File.Copy(src, outPath); File.SetLastWriteTimeUtc(outPath, File.GetLastWriteTimeUtc(src)); return "copied"; }
            }
        }
        string part = outPath + ".part";
        if (File.Exists(part)) File.Delete(part);
        using (var z = ZipFile.Open(part, ZipArchiveMode.Create)) {
            var seen = new HashSet<string>();
            for (int i = 0; i < names.Length; i++) {
                if (places[i] == null || !seen.Add(names[i].ToLowerInvariant())) continue;   // a BIOS can list a file twice
                byte[] data = ReadMember(places[i], seven);
                var e = z.CreateEntry(names[i], CompressionLevel.Optimal);
                using (var s = e.Open()) s.Write(data, 0, data.Length);
            }
        }
        if (File.Exists(outPath)) File.Delete(outPath);
        File.Move(part, outPath);
        return "rebuilt";
    }
}
'@
}

# ------------------------------------------------------------------ databases
# Downloads a database when missing or older than -MaxAgeDays. $false when it could not be had.
function Get-Database ([string]$Url, [string]$To, [string]$Label) {
    if (-not (Test-Stale $To $script:MaxAgeDays)) { return $true }
    Write-Host "  downloading $Label" -ForegroundColor Gray
    try {
        Invoke-WebRequest -UseBasicParsing $Url -OutFile "$To.part"
        Move-Item -LiteralPath "$To.part" -Destination $To -Force
        $script:Refreshed[$To] = $true
        return $true
    } catch {
        if (Test-Path -LiteralPath "$To.part") { Remove-Item -LiteralPath "$To.part" }
        $kept = if (Test-Path -LiteralPath $To) { ' (using the copy from before)' } else { '' }
        Write-Warning "  could not download ${Label}: $($_.Exception.Message)$kept"
        return (Test-Path -LiteralPath $To)
    }
}

function Test-CompleteXml ([string]$Path) {
    $f = [IO.File]::OpenRead($Path)
    try {
        $n = [int][Math]::Min(64, $f.Length)
        $null = $f.Seek(-$n, 'End'); $b = New-Object byte[] $n; $null = $f.Read($b, 0, $n)
        return [Text.Encoding]::ASCII.GetString($b).Contains('</mame>')
    } finally { $f.Dispose() }
}

# MAME 2003-Plus's own game list. Some uploads of it are cut short: then the newest complete one in its history.
function Get-MameXml ([string]$Dir) {
    $to = Join-Path $Dir 'mame2003-plus.xml'
    if ((Test-Path -LiteralPath $to) -and (Test-CompleteXml $to) -and -not (Test-Stale $to $script:MaxAgeDays)) { return $to }
    Write-Host '  downloading the MAME 2003-Plus game list' -ForegroundColor Gray
    try {
        $refs = @('master')
        try {
            $commits = Invoke-RestMethod -UseBasicParsing "https://api.github.com/repos/$MameRepo/commits?path=$MamePath&per_page=15" -Headers @{ 'User-Agent' = 'rom-tools/1.0' }
            $refs += @($commits | ForEach-Object { $_.sha } | Select-Object -Skip 1)
        } catch { }
        foreach ($ref in $refs) {
            Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$MameRepo/$ref/$MamePath" -OutFile "$to.part"
            if (Test-CompleteXml "$to.part") {
                Move-Item -LiteralPath "$to.part" -Destination $to -Force
                $script:Refreshed[$to] = $true
                if ($ref -ne 'master') { Write-Host "    (the newest upload is cut short; using the complete one from commit $($ref.Substring(0, 10)))" -ForegroundColor Gray }
                return $to
            }
        }
        Remove-Item -LiteralPath "$to.part"
        throw 'every recent copy is cut short'
    } catch {
        if ((Test-Path -LiteralPath $to) -and (Test-CompleteXml $to)) {
            Write-Warning "  could not download the MAME 2003-Plus game list ($($_.Exception.Message)); using the copy from before"
            return $to
        }
        throw "No MAME 2003-Plus game list: $($_.Exception.Message)"
    }
}

function Read-Catver ([string]$Path) {
    $out = @{}
    if ($Path -and (Test-Path -LiteralPath $Path)) {
        foreach ($line in [IO.File]::ReadAllLines($Path, [Text.Encoding]::GetEncoding(28591))) {
            if ($line.Contains('=') -and -not $line.StartsWith('[') -and -not $line.StartsWith(';')) {
                $k, $v = $line.Split('=', 2)
                $out[$k.Trim().ToLower()] = $v.Replace('* Mature *', '').Trim()
            }
        }
    }
    return $out
}

# ------------------------------------------------------------------ what we have
function Get-SevenList ([string]$Path) {   # a List of @(name, size, crc); returned whole (,$out)
    $out = New-Object System.Collections.Generic.List[object]
    $cur = @{}
    foreach ($line in @(& $SevenZip l -slt -ba $Path 2>$null) + '') {
        if (-not $line.Trim()) {
            if ($cur.Path -and $cur.CRC -and $cur.Folder -ne '+') { $out.Add(@($cur.Path, [long]$(if ($cur.Size) { $cur.Size } else { 0 }), $cur.CRC.ToLower())) }
            $cur = @{}
        } elseif ($line.Contains(' = ')) { $k, $v = $line -split ' = ', 2; $cur[$k] = $v }
    }
    return , $out
}

# A .rar/.7z of zips, unpacked to the workspace once (zips and 7z files only); kept for the next run
function Expand-ArcadeArchive ([string]$Src) {
    $name = [IO.Path]::GetFileNameWithoutExtension($Src) -replace '(?i)\.part\d+$', ''
    $md5 = [Security.Cryptography.MD5]::Create()
    $id = -join ($md5.ComputeHash([Text.Encoding]::UTF8.GetBytes($Src.ToLower()))[0..2] | ForEach-Object { $_.ToString('x2') })
    $dest = Join-Path $WorkRoot "arcade\$name-$id"   # told apart by path: two sets may share a name
    $marker = Join-Path $dest '.done'
    $fi = Get-Item -LiteralPath $Src
    $stamp = "$($fi.Length) $([long][Math]::Floor(([DateTimeOffset]$fi.LastWriteTimeUtc).ToUnixTimeMilliseconds() / 1000))"
    if ((Test-Path -LiteralPath $marker) -and [IO.File]::ReadAllText($marker).Trim() -eq $stamp) { return $dest }
    Write-Host "  unpacking $Src (this can take a while)" -ForegroundColor Gray
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force -ErrorAction SilentlyContinue }
    & $SevenZip x $Src "-o$dest" -y -bso0 -bsp0 -r '-i!*.zip' '-i!*.7z' @($Programs | ForEach-Object { "-xr!$_" })
    if ($LASTEXITCODE -gt 1) { throw "7-Zip could not unpack $Src" }
    [IO.File]::WriteAllText($marker, $stamp)
    return $dest
}

function Add-Container ([string]$Path) {
    $entries = New-Object System.Collections.Generic.List[object]
    try {
        if ($Path -match '(?i)\.zip$') { foreach ($e in [ArcadeTool]::ZipEntries($Path)) { $entries.Add(@($e[0], [long]$e[1], $e[2])) } }
        elseif (Test-Path $SevenZip) { foreach ($e in (Get-SevenList $Path)) { $entries.Add($e) } }
    } catch { Write-Warning "  ${Path}: $($_.Exception.Message)"; return 0 }
    $wavs = 0
    foreach ($e in $entries) {
        if ($e[0].EndsWith('/')) { continue }
        if ($e[0] -match '(?i)\.wav$') { $wavs++ }
        [ArcadeTool]::Add($e[2], $e[1], $Path, $e[0])
    }
    if ($wavs -and $Path -match '(?i)\.zip$') {
        $k = [IO.Path]::GetFileNameWithoutExtension($Path).ToLower()
        if (-not [ArcadeTool]::Samples.ContainsKey($k)) { [ArcadeTool]::Samples[$k] = $Path }
    }
    return 1
}

# Indexes the sources: zip contents by their own listing, 7z by 7-Zip's, loose files by reading those of a size we need
function Read-Sources ([string[]]$Roots, $NeededSizes) {
    $todo = New-Object System.Collections.Generic.List[string]
    foreach ($root in $Roots) {
        if (Test-Path -LiteralPath $root -PathType Leaf) { $todo.Add($root) } else { $todo.AddRange([ArcadeTool]::Walk($root)) }
    }
    $zips = 0
    foreach ($path in $todo) {
        $low = $path.ToLower()
        if ($low.EndsWith('.rar') -or $low.EndsWith('.iso')) {   # (.iso: a ROM pack burned to disc)
            if ($low -match '\.part0*(\d+)\.rar$' -and $Matches[1] -ne '1') { continue }
            if (-not (Test-Path $SevenZip)) { Write-Warning "  ${path}: 7-Zip is needed to read it; skipped"; continue }
            $sub = Expand-ArcadeArchive $path
            foreach ($f in [ArcadeTool]::WalkPlain($sub)) { if ($f -match '(?i)\.(zip|7z)$') { $zips += Add-Container $f } }
        } elseif ($low.EndsWith('.zip') -or $low.EndsWith('.7z')) {
            $zips += Add-Container $path
        } else {
            $size = (New-Object IO.FileInfo $path).Length
            if ($NeededSizes.Contains($size)) { [ArcadeTool]::Add([ArcadeTool]::Crc([IO.File]::ReadAllBytes($path)), $size, $path, '') }
        }
    }
    Write-Host "  $zips zips read, $([ArcadeTool]::Files) files indexed"
}

# ------------------------------------------------------------------ choosing
# The BIOS set a game runs on (neogeo, pgm...), or $null
function Get-BiosOf ($Games, $G) {
    $seen = @{}; $cur = $G
    while ($cur -and -not $seen.ContainsKey($cur.Name)) {
        $seen[$cur.Name] = $true
        $nxt = if ($cur.RomOf -and $Games.ContainsKey($cur.RomOf)) { $Games[$cur.RomOf] } else { $null }
        if ($nxt -and $nxt.Bios) { return $nxt }
        $cur = $nxt
    }
    return $null
}

# The files a game's zip must hold (non-merged: its parent's too), and the BIOS set it needs
function Get-Needs ($Games, $G) {
    $bios = Get-BiosOf $Games $G
    $biosFiles = @{}
    if ($bios) { foreach ($r in $bios.Roms) { $biosFiles["$($r.Crc):$($r.Size)"] = $true } }
    $own = New-Object System.Collections.Generic.List[object]; $seen = @{}
    foreach ($r in $G.Roms) {
        if ($r.BiosOpt -or $biosFiles.ContainsKey("$($r.Crc):$($r.Size)") -or $seen.ContainsKey($r.Name.ToLower())) { continue }
        $seen[$r.Name.ToLower()] = $true
        $own.Add($r)
    }
    return @{ Own = $own.ToArray(); Bios = $bios }   # (not @($own): PowerShell 5.1 fails on lists of these types)
}

function Get-ArcadeRegion ([string]$Desc) {
    $groups = @([regex]::Matches($Desc, '\(([^)]*)\)') | ForEach-Object { $_.Groups[1].Value })
    [array]::Reverse($groups)
    foreach ($grp in $groups) {
        foreach ($word in ($grp.ToLower() -split '[ ,/]+')) { if ($word -and $RegionWords.ContainsKey($word)) { return $RegionWords[$word] } }
        if ($grp.ToLower().Contains('hong kong')) { return 'Asia' }
    }
    return ''
}

function Get-RegionRank ([string]$Reg) {
    $order = @($script:RegionOrder)
    if ($Reg -and $order -contains $Reg) { return [array]::IndexOf($order, $Reg) }
    if ($Reg -eq 'World') {
        $english = @('USA', 'Europe' | Where-Object { $order -contains $_ } | ForEach-Object { [array]::IndexOf($order, $_) })
        if ($english.Count) { return ($english | Measure-Object -Minimum).Minimum }
        return $order.Count
    }
    return $order.Count + $(if ($Reg) { 1 } else { 2 })
}

# unofficial versions: bootleg, hack, prototype, homebrew ('' for the real thing)
function Get-Kind ($G) {
    $text = "$($G.Desc) $($G.Comment)".ToLower()
    foreach ($k in 'homebrew', 'bootleg', 'hack', 'prototype') { if ($text.Contains($k)) { return $k } }
    return ''
}

# A game's name without its version notes: 'Street Fighter II - The World Warrior'
function Get-ArcadeTitle ([string]$Desc) { $t = ($Desc -replace '\s*\([^)]*\)', '').Trim(); if ($t) { $t } else { $Desc } }

function Compare-Key ($A, $B) {
    for ($i = 0; $i -lt $A.Count; $i++) { if ($A[$i] -lt $B[$i]) { return -1 }; if ($A[$i] -gt $B[$i]) { return 1 } }
    return 0
}

function Select-Game ($Members, $Dbs, $Catver, $Genres) {
    $main = @($Members | Sort-Object @{ e = { [bool]$_.CloneOf } }, @{ e = { $_.Order } }, @{ e = { $_.Emu } })[0]
    $title = Get-ArcadeTitle $main.Desc
    $cat = "$($Catver[$main.Name.ToLower()])"
    $row = [ordered]@{ Game = $title; Set = ''; Emulator = ''; Action = 'left out'; Reason = ''; Title = ''; Genre = $cat
                       Year = $main.Year; Maker = $main.Maker; Output = ''; Sources = ''; _game = $null; _own = $null }
    $script:Rows.Add($row)
    if ($cat -match $NotGames) { $row.Reason = "not a game ($cat)"; return }
    if (@($Members | Where-Object { $_.Disk }).Count -eq $Members.Count) { $row.Reason = 'needs a CHD disk image'; return }
    $why = Get-BoardReason $Genres @($Members | ForEach-Object { $_.Name }) $title
    if ($why) { $row.Reason = $why; return }
    $best = $null; $reasons = New-Object System.Collections.Generic.List[string]; $near = New-Object System.Collections.Generic.List[object]
    foreach ($g in $Members) {
        $kind = Get-Kind $g
        if (($kind -eq 'homebrew' -and $DropHomebrew) -or ($kind -eq 'hack' -and $DropHacks) -or ($kind -eq 'prototype' -and $DropPrototypes) -or ($kind -eq 'bootleg' -and $DropUnlicensed)) {
            $reasons.Add("$($g.Name): $kind"); continue
        }
        if ($g.Status -ne 'good') { $reasons.Add("$($g.Name) ($($Emulators[$g.Emu])): $($g.Status)"); continue }
        if ($g.Disk) { $reasons.Add("$($g.Name): needs a CHD disk image"); continue }
        $need = Get-Needs $Dbs[$g.Emu] $g
        $missing = @($need.Own | Where-Object { -not [ArcadeTool]::Find($_.Crc, $_.Size) })
        if ($missing.Count) {
            $names = (@($missing | Select-Object -First 3 | ForEach-Object { $_.Name }) -join ', ') + $(if ($missing.Count -gt 3) { ', ...' } else { '' })
            $near.Add(@($missing.Count, $g.Order, "$($g.Name) ($($Emulators[$g.Emu])) is missing $($missing.Count) of $($need.Own.Count) files: $names"))
            continue
        }
        if (-not $need.Own.Count) { continue }
        $note = $g.Comment.ToLower()
        $emuRank = if ($g.Emu -eq 'FBNeo') { 0 } else { 1 }
        if ($g.Emu -eq 'FBNeo' -and ($g.Vector -or $note.Contains('no sound') -or $note.Contains('imperfect'))) { $emuRank = 2 }
        $key = @($(if ($kind) { 1 } else { 0 }), (Get-RegionRank (Get-ArcadeRegion $g.Desc)), $emuRank, $(if ($g.CloneOf) { 1 } else { 0 }), $g.Order)
        if (-not $best -or (Compare-Key $key $best.Key) -lt 0) { $best = @{ Key = $key; G = $g; Own = $need.Own; Bios = $need.Bios } }
    }
    if (-not $best) {
        if ($near.Count) {
            # the closest version, and what it lacks (a CPS2 game short only of its .key file says so)
            $first = @($near | Sort-Object @{ e = { $_[0] } }, @{ e = { $_[1] } }, @{ e = { $_[2] } })[0]
            $row.Reason = 'files missing: ' + $first[2]
        } elseif ($reasons.Count) {
            $row.Reason = (@($reasons | Select-Object -First 3) -join '; ') + $(if ($reasons.Count -gt 3) { '...' } else { '' })
        } else { $row.Reason = 'no version found' }
        return
    }
    $g = $best.G
    $row.Set = $g.Name; $row.Emulator = $Emulators[$g.Emu]; $row.Action = 'kept'; $row.Game = Get-ArcadeTitle $g.Desc; $row.Title = $g.Desc
    $row.Reason = $g.Desc + $(if ($g.Comment) { " [$($g.Comment)]" } else { '' })
    $row.Output = [IO.Path]::Combine($CuratedRoot, $Folder, $Emulators[$g.Emu], "$($g.Name).zip")
    $srcs = [string[]]@($best.Own | ForEach-Object { [ArcadeTool]::Find($_.Crc, $_.Size)[0] } | Select-Object -Unique)
    [Array]::Sort($srcs, [StringComparer]::Ordinal)
    $row.Sources = $srcs -join '; '
    $row._game = $g; $row._own = $best.Own; $row._bios = $best.Bios
    if ($best.Bios) { $script:BiosNeeded[$g.Emu][$best.Bios.Name] = $best.Bios }
    if ($g.Emu -eq 'MAME' -and $g.SampleOf) { $script:SamplesNeeded[$g.SampleOf.ToLower()] = $true }
}

# Games in the Arcade folder this run no longer keeps there: @(file, why). A game counts when this run left it out by
# the rules, or keeps it as another set or with the other emulator; a game whose files are now missing is left alone.
function Get-LeftOutNow ([string]$Target, $Rows) {
    $now = @{}
    foreach ($r in $Rows) { if ($r.Genre -notin 'BIOS', 'Samples') { $k = "$($r.Game)|$($r.Year)|$($r.Maker)"; if (-not $now.ContainsKey($k)) { $now[$k] = $r } } }
    $gone = New-Object System.Collections.Generic.List[object]
    foreach ($old in (Import-Csv -LiteralPath (Join-Path $Target '_cleanup report.csv'))) {
        if ($old.Action -ne 'kept' -or $old.Genre -in 'BIOS', 'Samples' -or -not $old.Output) { continue }
        $parts = $old.Output -split '[\\/]'
        $path = Join-Path $Target (Join-Path $parts[-2] $parts[-1])
        if (-not [IO.File]::Exists($path)) { continue }
        $r = $now["$($old.Game)|$($old.Year)|$($old.Maker)"]
        if (-not $r) { continue }
        if ($r.Action -eq 'kept') {
            $p2 = $r.Output -split '[\\/]'
            if ((Join-Path $Target (Join-Path $p2[-2] $p2[-1])) -ne $path) { $gone.Add(@($path, "now $($r.Set) for $($r.Emulator)")) }
        } elseif ($r.Action -eq 'left out' -and $r.Reason -and -not $r.Reason.StartsWith('files missing')) { $gone.Add(@($path, $r.Reason)) }
    }
    return @($gone)
}

# ------------------------------------------------------------------ the run
$start = Get-Date
Write-Host '=== ARCADE'
$dir = Join-Path $DatDir 'arcade'
$null = [IO.Directory]::CreateDirectory($dir)
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$mamePath = Get-MameXml $dir
$fbPath = Join-Path $dir 'fbneo-arcade.dat'
if (-not (Get-Database $FbneoUrl $fbPath 'the FinalBurn Neo game list')) { throw 'No FinalBurn Neo game list' }
$catPath = Join-Path $dir 'catver.ini'
$null = Get-Database $CatverUrl $catPath 'the arcade genres (catver.ini)'
$mame = [ArcadeTool]::ReadGames($mamePath, 'MAME')
$fbneo = [ArcadeTool]::ReadGames($fbPath, 'FBNeo')
$catver = Read-Catver $catPath
Write-Host "  MAME 2003-Plus lists $($mame.Count) sets, FinalBurn Neo $($fbneo.Count)"

foreach ($s in $Source) { if (-not (Test-Path -LiteralPath $s)) { throw "-Source not found: $s" } }
$roots = @(Get-ExtraSources 'ARCADE') + @(Get-AcquiredFolder $Folder | Where-Object { Test-Path -LiteralPath $_ -PathType Container }) + @($Source)
if (-not $roots.Count) { throw 'No arcade sources: add a line such as "ARCADE E:\MAME" to your sources file, or use -Source.' }
$sizes = New-Object 'System.Collections.Generic.HashSet[long]'
foreach ($db in $mame, $fbneo) { foreach ($g in $db.Values) { foreach ($r in $g.Roms) { [void]$sizes.Add($r.Size) } } }
Read-Sources $roots $sizes

# one group per game: a parent and its clones, joined across both lists by shared set names
$dbs = [ordered]@{ FBNeo = $fbneo; MAME = $mame }
$parent = @{}
function Find-Root ([string]$X) {
    if (-not $parent.ContainsKey($X)) { $parent[$X] = $X }
    while ($parent[$X] -ne $X) { $parent[$X] = $parent[$parent[$X]]; $X = $parent[$X] }
    return $X
}
foreach ($emu in $dbs.Keys) {
    $games = $dbs[$emu]
    foreach ($g in $games.Values) {
        if ($g.Bios) { continue }
        $root = if ($g.CloneOf -and $games.ContainsKey($g.CloneOf)) { $g.CloneOf } else { $g.Name }
        $parent[(Find-Root "${emu}:$($g.Name)")] = Find-Root "set:$root"
        $parent[(Find-Root "set:$($g.Name)")] = Find-Root "set:$root"
    }
}
$groups = [ordered]@{}
foreach ($emu in $dbs.Keys) {
    foreach ($g in $dbs[$emu].Values) {
        if ($g.Bios) { continue }
        $k = Find-Root "${emu}:$($g.Name)"
        if (-not $groups.Contains($k)) { $groups[$k] = New-Object System.Collections.Generic.List[object] }
        $groups[$k].Add($g)
    }
}
$genres = @{ ByName = @{}; ByKey = @{} }
foreach ($name in $catver.Keys) {
    foreach ($m in $GenreMap) { if ($catver[$name] -match "(?i)$($m[0])") { $genres.ByName[$name] = $m[1]; break } }
}
$Rows = New-Object System.Collections.Generic.List[object]
$BiosNeeded = @{ FBNeo = @{}; MAME = @{} }
$SamplesNeeded = @{}
# in the order of each group's first set name (a set is in one group only, so the names differ)
$sorted = New-Object 'System.Collections.Generic.SortedDictionary[string,object]' ([StringComparer]::Ordinal)
foreach ($grp in $groups.Values) {
    [string]$min = $null
    foreach ($g in $grp) { if (-not $min -or [string]::CompareOrdinal([string]$g.Name, $min) -lt 0) { $min = [string]$g.Name } }
    $sorted[$min] = $grp
}
foreach ($grp in $sorted.Values) { Select-Game $grp.ToArray() $dbs $catver $genres }
# A top-games run (experimental): only the best-rated games are kept; BIOS sets and samples only for those
if ($null -ne (Get-TopRanks 'ARCADE')) {
    $topKept = Select-TopGames 'ARCADE' @($Rows | Where-Object { $_.Action -eq 'kept' -and $null -ne $_._game }) {
        param($r)
        if ($r._bios -and $MultiMachines -contains $r._bios.Name) { return }   # a console game on an arcade board (PlayChoice-10 and the like)
        "set:$($r._game.Name)"; $(if ($r._game.CloneOf) { "set:$($r._game.CloneOf)" } else { '' }); $r.Game
    } { param($r, $why) $r.Action = 'left out'; $r.Reason = $why; $r.Output = ''; $r.Sources = ''; $r.Emulator = ''; $r.Set = ''; $r._game = $null }
    $BiosNeeded = @{ FBNeo = @{}; MAME = @{} }
    $SamplesNeeded = @{}
    foreach ($r in $topKept) {
        $g = $r._game
        if ($r._bios) { $BiosNeeded[$g.Emu][$r._bios.Name] = $r._bios }
        if ($g.Emu -eq 'MAME' -and $g.SampleOf) { $SamplesNeeded[$g.SampleOf.ToLower()] = $true }
    }
}

$kept = @($Rows | Where-Object { $_.Action -eq 'kept' })
foreach ($emu in 'FBNeo', 'MAME') {
    $names = [string[]]@($BiosNeeded[$emu].Keys)
    [Array]::Sort($names, [StringComparer]::Ordinal)
    foreach ($name in $names) {
        $bios = $BiosNeeded[$emu][$name]
        # a BIOS set may list two versions of a file under one name: the first counts
        $own = New-Object System.Collections.Generic.List[object]; $seen = @{}
        foreach ($r in $bios.Roms) { if (-not $seen.ContainsKey($r.Name.ToLower())) { $seen[$r.Name.ToLower()] = $true; $own.Add($r) } }
        $found = @($own | Where-Object { [ArcadeTool]::Find($_.Crc, $_.Size) })
        $Rows.Add([ordered]@{ Game = $bios.Desc; Set = $name; Emulator = $Emulators[$emu]; Action = $(if ($found.Count) { 'kept' } else { 'missing' })
            Reason = "BIOS: $($found.Count) of $($own.Count) files found"; Title = ''; Genre = 'BIOS'; Year = ''; Maker = ''
            Output = [IO.Path]::Combine($CuratedRoot, $Folder, $Emulators[$emu], "$name.zip"); Sources = ''; _game = $bios; _own = $found })
    }
}
$snames = [string[]]@($SamplesNeeded.Keys)
[Array]::Sort($snames, [StringComparer]::Ordinal)
foreach ($s in $snames) {
    $src = if ([ArcadeTool]::Samples.ContainsKey($s)) { [ArcadeTool]::Samples[$s] } else { '' }
    $Rows.Add([ordered]@{ Game = "sound samples: $s"; Set = $s; Emulator = $Emulators['MAME']; Action = $(if ($src) { 'kept' } else { 'missing' })
        Reason = 'samples' + $(if ($src) { '' } else { ' not found: the game plays without some sounds' }); Title = ''; Genre = 'Samples'; Year = ''; Maker = ''
        Output = $(if ($src) { [IO.Path]::Combine($CuratedRoot, $Folder, $Emulators['MAME'], 'samples', "$s.zip") } else { '' }); Sources = $src; _game = $null; _own = $null })
}
$Columns = 'Game', 'Set', 'Emulator', 'Action', 'Reason', 'Title', 'Genre', 'Year', 'Maker', 'Output', 'Sources'
$null = [IO.Directory]::CreateDirectory($ReportDir)
$report = Join-Path $ReportDir 'ARCADE.csv'
$Rows | ForEach-Object { [pscustomobject]$_ } | Select-Object $Columns | Export-Csv -LiteralPath $report -NoTypeInformation -Encoding UTF8
$left = @($Rows | Where-Object { $_.Action -eq 'left out' }).Count
$fb = @($kept | Where-Object { $_.Emulator -eq 'FBNeo' }).Count
Write-Host "  kept $($kept.Count) games ($fb FBNeo, $($kept.Count - $fb) MAME 2003-Plus), left out $left; report: $report"

$target = Join-Path $CuratedRoot $Folder
if ($DeleteLeftOut -and $Mode -in 'Plan', 'Add' -and (Test-Path -LiteralPath (Join-Path $target '_cleanup report.csv'))) {
    $gone = Get-LeftOutNow $target $Rows
    foreach ($g in $gone) {
        if ($Mode -eq 'Add') {
            Remove-Item -LiteralPath $g[0] -Force
            $pic = Join-Path (Split-Path $g[0] -Parent) ('Cover Art\' + [IO.Path]::GetFileNameWithoutExtension($g[0]) + '.png')
            if ([IO.File]::Exists($pic)) { Remove-Item -LiteralPath $pic -Force }
        }
        Write-Host "  $(if ($Mode -eq 'Add') { 'deleted' } else { 'would delete' }) $($g[0].Substring($target.Length + 1)) ($($g[1]))"
    }
    Write-Host "  -DeleteLeftOut: $($gone.Count) game(s) $(if ($Mode -eq 'Add') { 'deleted' } else { 'would be deleted' })"
}
if ($Mode -in 'Copy', 'Add') {
    if ($Mode -eq 'Copy' -and (Test-Path -LiteralPath $target)) { throw "$target already exists: use -Mode Add for new games, or wipe it first (Remove-Collection.ps1 -Only ARCADE)." }
    $done = @{ copied = 0; rebuilt = 0 }
    $todo = @($Rows | Where-Object { $null -ne $_._game -and $_.Action -eq 'kept' -and -not [IO.File]::Exists($_.Output) })
    $i = 0
    foreach ($r in $todo) {
        $i++
        if ($i % 200 -eq 0) { Write-Host "  $i of $($todo.Count)..." }
        $null = [IO.Directory]::CreateDirectory((Split-Path $r.Output -Parent))
        $own = @($r._own)
        try {
            $how = [ArcadeTool]::BuildZip($r.Output, [string[]]@($own | ForEach-Object { $_.Name }), [long[]]@($own | ForEach-Object { $_.Size }),
                                          [string[]]@($own | ForEach-Object { $_.Crc }), $SevenZip)
            $done[$how]++
        } catch { $e = $_.Exception; if ($e.InnerException) { $e = $e.InnerException }; Write-Warning "  $($r.Set): $($e.Message)" }
    }
    foreach ($r in $Rows) {
        if ($r.Genre -eq 'Samples' -and $r.Action -eq 'kept' -and -not [IO.File]::Exists($r.Output)) {
            $null = [IO.Directory]::CreateDirectory((Split-Path $r.Output -Parent))
            Copy-Item -LiteralPath $r.Sources -Destination $r.Output
        }
    }
    $Rows | ForEach-Object { [pscustomobject]$_ } | Select-Object $Columns | Export-Csv -LiteralPath (Join-Path $target '_cleanup report.csv') -NoTypeInformation -Encoding UTF8
    Write-Host "  wrote $($done.copied + $done.rebuilt) zips ($($done.copied) copied as they were, $($done.rebuilt) rebuilt) to $target" -ForegroundColor Green
}
Write-Host "  took $([int]((Get-Date) - $start).TotalSeconds) s"
