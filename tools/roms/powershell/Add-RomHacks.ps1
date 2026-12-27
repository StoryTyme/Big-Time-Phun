#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Patches your own copies of games with ROM hacks and adds them to your
    collection, named after the hack.

.DESCRIPTION
    Point it at a patch (.ips, .bps, .ups, .xdelta, .aps, .ppf, .rup, .bdf), an archive
    holding patches (.zip, .7z, .rar) or a folder of them. For each patch it
    finds the game the hack was made for (its base) in your collection, your
    acquired-games folders or your game sets, patches a copy (your files are
    never changed), checks the result when the patch holds checksums, and puts
    it in that system's folder: "<hack title> (v<version>) (Hack)". Each system
    folder's "_hacks.csv" lists the hacks added to it.

    How the base is found: UPS and BPS patches hold the checksum of the game
    they were made for, so it is found by that. IPS patches hold none: the base
    then comes from a checksum or a No-Intro name in the hack's readme, else you
    choose it (-Base). SNES copier headers and NES iNES headers are added or
    taken off as the patch needs.

    Formats: IPS (with IPS32 and EBP), UPS, BPS, xdelta (with xdelta3's LZMA
    compression), APS (GBA and N64), PPF, RUP (NINJA 2) and bsdiff. xdelta
    patches compressed with DJW are listed, not applied.

    Disc games (PlayStation, PS2, PSP, Saturn, Dreamcast, TurboGrafx-CD) are
    patched from the zips the disc build keeps: the hack is a new zip beside
    its base, with the patched track and the rest of the disc's files renamed
    after the hack. Games kept as .chd or .cso can't be patched.

    An SNES hack with MSU-1 audio (.pcm tracks, and a .msu file, beside its
    patch) goes in its own folder, SNES\<hack>\, with the game unzipped and
    the audio files named like it. The same as 'romtools add-hacks' in the
    Python version.

.PARAMETER Path
    Patches, archives holding them, or folders of them.

.PARAMETER Plan
    Only show what would be done, and write the plan file (-PlanFile) the
    window reads.

.PARAMETER PlanFile
    Where -Plan writes its list (default romtools\reports\hacks-plan.csv).

.PARAMETER ApplyPlan
    Do what a plan file says: its ticked rows (Use = 1), with their titles and
    bases (the window writes one after you tick and edit).

.PARAMETER Base
    The game the hack is for: a file (zip or ROM; for a disc game its zip,
    optionally 'zip|entry'), or a game's name in your collection. For one patch.

.PARAMETER System
    The base's system, when -Base is a file outside your collection.

.PARAMETER Title
    The hack's title (default: from its notes, readme or file name). For one patch.

.PARAMETER HackVersion
    The hack's version (default: from its readme or file name). For one patch.

.PARAMETER NoZip
    Write the patched game as it is instead of zipping it.

.PARAMETER Replace
    Make a hack again when it is already in the collection.

.PARAMETER Target
    Where the collection is (default: as chosen in the window, or ROM_TARGET).

.EXAMPLE
    .\Add-RomHacks.ps1 "$env:USERPROFILE\Downloads\Super Mario World Hack.zip"

.EXAMPLE
    .\Add-RomHacks.ps1 .\mystery.ips -Base 'Super Mario World (USA)' -Title 'My Hack'
#>
param(
    [string[]]$Path = @(),
    [switch]$Plan, [string]$PlanFile, [string]$ApplyPlan,
    [string]$Base, [string]$System, [string]$Title, [string]$HackVersion,
    [switch]$NoZip, [switch]$Replace, [string[]]$AcquiredPath, [string]$Target,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'RomDats.ps1')
Set-DatOptions $PSBoundParameters
Set-AcquiredOption $PSBoundParameters
[void](Assert-Target $Target)   # (none given: the chosen collection folder)

$Supported = @('IPS', 'IPS32', 'UPS', 'BPS', 'xdelta', 'APS', 'APS-N64', 'PPF', 'RUP', 'bsdiff')
$Later = @{}
$PatchExtRx = '\.(ips|ips32|ebp|ups|bps|xdelta|vcdiff|xd|delta|ppf|aps|rup|bdf|bsdiff)$'
$ReadmeExtRx = '\.(txt|nfo|md|diz)$'
$ArchiveExtRx = '\.(zip|7z|rar)$'
$HacksFile = '_hacks.csv'
$HackColumns = @('File', 'Title', 'Version', 'Base', 'BaseCrc', 'Patch', 'Format', 'PatchCrc', 'Crc', 'Added')
$PlanColumns = @('Id', 'Use', 'Title', 'Version', 'System', 'Base', 'BaseName', 'Form', 'Format', 'Status', 'Output', 'Patch', 'PatchFile', 'Readme')
$MaxPatch = 128MB
$ZipExt = '\.(nes|fds|gb|gbc|gba|sfc|smc|md|smd|gen|bin|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|rom|min|chf|crt|vb|ngp|ngc|npc)$'
$TextExt = '^\.(txt|nfo|diz|sfv|png|jpg|htm|html|url|exe|dll|hlp|ini|cfg|conf|bml|ext|done)$'
$DefaultExt = @{ snes = '.sfc'; nes = '.nes'; md = '.bin'; n64 = '.z64'; pce = '.pce'; lynx = ''; a7800 = ''; plain = '' }
$IC = [Text.RegularExpressions.RegexOptions]::IgnoreCase
$Inv = [Globalization.CultureInfo]::InvariantCulture

# The cartridge systems, as Clean-Roms.ps1 builds them (same order: the first database that knows a game names it)
$HackSystems = @(
    @{ Name = 'GBA'; Kind = 'plain'; Dats = @('Game Boy Advance (Parent'); Folder = 'Game Boy Advance'; Sources = @(Join-SetsPath 'GAMEBOY ADVANCE COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GBA') }
    @{ Name = 'GBC'; Kind = 'plain'; Dats = @('Game Boy Color (Parent', 'Game Boy (Parent'); Folder = 'Game Boy Color'; Sources = @(Join-SetsPath 'GAMEBOY COLOR COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GBC') }
    @{ Name = 'GB'; Kind = 'plain'; Dats = @('Game Boy (Parent', 'Game Boy Color (Parent'); Folder = 'Game Boy'; Sources = @(Join-SetsPath 'GAMEBOY COMPLETE (U) [!] ROMSET', 'Homebrew Downloads\GB') }
    @{ Name = 'NES'; Kind = 'nes'; Dats = @('Nintendo Entertainment System (Headerless)'); Folder = 'NES'; Sources = @(Join-SetsPath 'NES COMPLETE (U) [!] ROMSET', 'NES ROMs', 'Homebrew Downloads\NES') }
    @{ Name = 'SNES'; Kind = 'snes'; Dats = @('Super Nintendo Entertainment System (Parent'); Folder = 'SNES'; Sources = @(Join-SetsPath 'snes9x_SNes_Complete.zip') }
    @{ Name = 'MD'; Kind = 'md'; Dats = @('Mega Drive - Genesis (Parent', '32X (Parent'); Folder = 'Mega Drive'; Sources = @(Join-SetsPath 'MEGADRIVE_ROMS_FULL_COLLECTION\MEGADRIVE_ROMS_FULL_COLLECTION.part01.rar', 'MEGADRIVE_ROMS_FULL_COLLECTION\md_20240311\MD.zip') }
    @{ Name = 'N64'; Kind = 'n64'; Dats = @('Nintendo 64 (BigEndian) (Parent'); Folder = 'Nintendo 64'; Sources = @(Join-SetsPath 'ALL N64 ROMS and EMUs\n64\ROMS.7z') }
    @{ Name = 'PCE'; Kind = 'pce'; Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'); Folder = 'TurboGrafx-16'; Sources = @(Join-SetsPath 'PCERen\USA.rar', 'PCERen\Japan.rar', 'PCERen\Hacks.rar', 'PCERen\NewestTranslations.rar', 'PCERen\OlderTranslations.rar', 'PCERen\PD.rar') }
    @{ Name = 'WSC'; Kind = 'plain'; Ext = '.wsc'; Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent'); Folder = 'WonderSwan Color'; Sources = @(Join-SetsPath 'Bandai - WonderSwan Color [95 ROMs]') }
    @{ Name = 'NDS'; Kind = 'plain'; Ext = '.nds'; Dats = @('Nintendo DS (Decrypted) (Parent'); Folder = 'Nintendo DS'; Sources = @() }
    @{ Name = 'LYNX'; Kind = 'lynx'; Dats = @('Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent'); Folder = 'Atari Lynx'; Sources = @() }
    @{ Name = 'A2600'; Kind = 'plain'; Ext = '.a26'; Dats = @('Atari - Atari 2600 (Parent'); Folder = 'Atari 2600'; Sources = @() }
    @{ Name = 'GG'; Kind = 'plain'; Ext = '.gg'; Dats = @('Sega - Game Gear (Parent'); Folder = 'Game Gear'; Sources = @(Join-SetsPath 'gg_20240312\GG.zip') }
    @{ Name = 'SMS'; Kind = 'plain'; Ext = '.sms'; Dats = @('Sega - Master System - Mark III (Parent'); Folder = 'Master System'; Sources = @() }
    @{ Name = 'SG1000'; Kind = 'plain'; Ext = '.sg'; Dats = @('Sega - SG-1000 - SC-3000 (Parent'); Folder = 'SG-1000'; Sources = @() }
    @{ Name = 'A7800'; Kind = 'a7800'; Dats = @('Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent'); Folder = 'Atari 7800'; Sources = @() }
    @{ Name = 'COLECO'; Kind = 'plain'; Ext = '.col'; Dats = @('Coleco - ColecoVision (Parent'); Folder = 'ColecoVision'; Sources = @() }
    @{ Name = 'A5200'; Kind = 'plain'; Ext = '.a52'; Dats = @('Atari - Atari 5200 (Parent'); Folder = 'Atari 5200'; Sources = @() }
    @{ Name = 'VECTREX'; Kind = 'plain'; Ext = '.vec'; Dats = @('GCE - Vectrex (Parent'); Folder = 'Vectrex'; Sources = @() }
    @{ Name = 'INTV'; Kind = 'plain'; Ext = '.int'; Dats = @('Mattel - Intellivision (Parent'); Folder = 'Intellivision'; Sources = @() }
    @{ Name = 'CHANF'; Kind = 'plain'; Ext = '.bin'; Dats = @('Fairchild - Channel F (Parent'); Folder = 'Channel F'; Sources = @() }
    @{ Name = 'POKEMINI'; Kind = 'plain'; Ext = '.min'; Dats = @('Nintendo - Pokemon Mini (Parent'); Folder = 'Pokemon Mini'; Sources = @() }
    @{ Name = 'C64'; Kind = 'plain'; Ext = '.crt'; Dats = @('Commodore - Commodore 64 (Parent'); Folder = 'Commodore 64'; Sources = @(Join-SetsPath 'commodore-64-romset-us') }
    @{ Name = 'VB'; Kind = 'plain'; Ext = '.vb'; Dats = @('Nintendo - Virtual Boy (Parent'); Folder = 'Virtual Boy'; Sources = @() }
    @{ Name = 'NGP'; Kind = 'plain'; Ext = '.ngc'; Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'); Folder = 'Neo Geo Pocket'; Sources = @() }
)
$SystemOf = @{}; foreach ($s in $HackSystems) { $SystemOf[$s.Name] = $s }
# The disc systems, as Clean-Discs.ps1 builds them: each game a zip of its tracks (.bin / .iso) in the system folder
$DiscSystems = @(
    @{ Name = 'PS1'; Dat = 'Sony - PlayStation (Redump)'; Folder = 'PlayStation' }
    @{ Name = 'PS2'; Dat = 'Sony - PlayStation 2 (Redump)'; Folder = 'PlayStation 2' }
    @{ Name = 'PSP'; Dat = 'Sony - PlayStation Portable (Redump)'; Folder = 'PlayStation Portable' }
    @{ Name = 'SAT'; Dat = 'Sega - Saturn (Redump)'; Folder = 'Saturn' }
    @{ Name = 'DC'; Dat = 'Sega - Dreamcast (Redump)'; Folder = 'Dreamcast' }
    @{ Name = 'SCD'; Dat = 'Sega - Mega CD & Sega CD (Redump)'; Folder = 'Sega CD' }
    @{ Name = 'PCECD'; Dat = 'NEC - PC Engine CD & TurboGrafx CD (Redump)'; Folder = 'TurboGrafx-CD' }
)
$DiscOf = @{}; foreach ($s in $DiscSystems) { $DiscOf[$s.Name] = $s }
$DiscExtRx = '\.(bin|iso|img)$'
$DiscMem = 1GB          # bigger disc files are patched only by the formats that can go file to file
$Streamed = @('PPF', 'IPS', 'IPS32', 'xdelta')
$MsuExtRx = '\.(msu|pcm)$'
if ($System -and -not ($SystemOf.ContainsKey($System.ToUpper()) -or $DiscOf.ContainsKey($System.ToUpper()))) { throw "-System: unknown system '$System'. Use: $((@($HackSystems | ForEach-Object Name | Sort-Object) + @($DiscSystems | ForEach-Object Name | Sort-Object)) -join ' ')" }
if ($System) { $System = $System.ToUpper() }

if (-not ('RomHack' -as [type])) {
    Add-Type -ReferencedAssemblies System.IO.Compression, System.IO.Compression.FileSystem, System.Xml -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Xml;
public class PatchError : Exception { public PatchError(string m) : base(m) { } }
public static class RomHack {
    static uint[] table;
    public static uint Crc(byte[] d) { return Crc(d, 0, d.Length); }
    public static uint Crc(byte[] d, int off, int len) {
        if (table == null) {
            table = new uint[256];
            for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; table[i] = c; }
        }
        uint r = 0xFFFFFFFF;
        for (int i = off; i < off + len; i++) r = table[(r ^ d[i]) & 0xFF] ^ (r >> 8);
        return r ^ 0xFFFFFFFF;
    }
    public static string Hex(byte[] h) { var sb = new StringBuilder(); foreach (byte b in h) sb.Append(b.ToString("x2")); return sb.ToString(); }
    public static string Md5(byte[] d) { using (var m = System.Security.Cryptography.MD5.Create()) return Hex(m.ComputeHash(d)); }
    public static string Sha1(byte[] d) { using (var m = System.Security.Cryptography.SHA1.Create()) return Hex(m.ComputeHash(d)); }
    static bool Starts(byte[] d, string magic) {
        if (d.Length < magic.Length) return false;
        for (int i = 0; i < magic.Length; i++) if (d[i] != (byte)magic[i]) return false;
        return true;
    }
    public static string PatchFormat(byte[] d) {
        if (Starts(d, "IPS32")) return "IPS32";
        if (Starts(d, "PATCH")) return "IPS";
        if (Starts(d, "UPS1")) return "UPS";
        if (Starts(d, "BPS1")) return "BPS";
        if (d.Length >= 3 && d[0] == 0xD6 && d[1] == 0xC3 && d[2] == 0xC4) return "xdelta";
        if (Starts(d, "PPF")) return "PPF";
        if (Starts(d, "APS10")) return "APS-N64";
        if (Starts(d, "APS1")) return "APS";
        if (Starts(d, "NINJA2")) return "RUP";
        if (Starts(d, "BSDIFF40")) return "bsdiff";
        return null;
    }
    static long Vlq(byte[] d, ref int p) {
        long value = 0, shift = 1;
        while (true) {
            if (p >= d.Length) throw new PatchError("the patch ends too early (damaged?)");
            byte x = d[p++];
            value += (x & 0x7F) * shift;
            if ((x & 0x80) != 0) return value;
            shift <<= 7;
            value += shift;
        }
    }
    static uint U32(byte[] d, int p) { return (uint)(d[p] | d[p + 1] << 8 | d[p + 2] << 16 | d[p + 3] << 24); }
    // IPS / IPS32: applies the records; notes = EBP's JSON after the end (or null)
    public static byte[] ApplyIps(byte[] src, byte[] d, out string notes, bool dryRun) {
        bool big = Starts(d, "IPS32");
        int p = 5, w = big ? 4 : 3;
        string endMark = big ? "EEOF" : "EOF";
        var o = new MemoryStream();
        if (!dryRun) o.Write(src, 0, src.Length);
        long outLen = dryRun ? 0 : src.Length;
        while (true) {
            if (p + endMark.Length <= d.Length) {
                bool end = true;
                for (int i = 0; i < endMark.Length; i++) if (d[p + i] != (byte)endMark[i]) { end = false; break; }
                if (end) { p += endMark.Length; break; }
            }
            if (p + w + 2 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
            long off = 0;
            for (int i = 0; i < w; i++) off = off << 8 | d[p + i];
            int n = d[p + w] << 8 | d[p + w + 1];
            p += w + 2;
            byte[] data;
            if (n > 0) {
                if (p + n > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                data = new byte[n]; Array.Copy(d, p, data, 0, n); p += n;
            } else {
                if (p + 3 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                int cnt = d[p] << 8 | d[p + 1]; byte b = d[p + 2]; p += 3;
                data = new byte[cnt]; for (int i = 0; i < cnt; i++) data[i] = b;
            }
            if (dryRun) continue;
            if (off + data.Length > o.Length) o.SetLength(off + data.Length);
            o.Position = off; o.Write(data, 0, data.Length);
        }
        notes = null;
        int rest = d.Length - p;
        long truncate = -1;
        if (rest == 3 && !big) truncate = d[p] << 16 | d[p + 1] << 8 | d[p + 2];
        else if (rest > 0) {
            string t = Encoding.UTF8.GetString(d, p, rest).TrimStart();
            if (t.StartsWith("{")) notes = t;
        }
        if (dryRun) return null;
        if (truncate >= 0 && truncate < o.Length) o.SetLength(truncate);
        return o.ToArray();
    }
    // UPS / BPS headers: sizes, checksums (BPS: notes and where its actions start)
    public static long[] UpsInfo(byte[] d) {
        if (d.Length < 18 || Crc(d, 0, d.Length - 4) != U32(d, d.Length - 4)) throw new PatchError("the patch is damaged (its own checksum is wrong)");
        int p = 4; long a = Vlq(d, ref p); long b = Vlq(d, ref p);
        return new long[] { a, b, U32(d, d.Length - 12), U32(d, d.Length - 8), p };
    }
    public static byte[] ApplyUps(byte[] src, byte[] d) {
        long[] info = UpsInfo(d);
        if (src.Length != info[0] || Crc(src) != (uint)info[2]) throw new PatchError("this is not the game the patch was made for (checksum)");
        byte[] o = new byte[info[1]];
        Array.Copy(src, o, Math.Min(src.Length, o.Length));
        int p = (int)info[4], end = d.Length - 12; long op = 0;
        while (p < end) {
            op += Vlq(d, ref p);
            while (p < end) {
                byte x = d[p++];
                if (x == 0) { op++; break; }
                if (op < o.Length) o[op] ^= x;
                op++;
            }
        }
        if (Crc(o) != (uint)info[3]) throw new PatchError("the patched game is not what the patch says it should be (checksum)");
        return o;
    }
    public static long[] BpsInfo(byte[] d, out string meta) {
        if (d.Length < 19 || Crc(d, 0, d.Length - 4) != U32(d, d.Length - 4)) throw new PatchError("the patch is damaged (its own checksum is wrong)");
        int p = 4; long a = Vlq(d, ref p); long b = Vlq(d, ref p); long m = Vlq(d, ref p);
        meta = Encoding.UTF8.GetString(d, p, (int)Math.Min(m, d.Length - p));
        return new long[] { a, b, U32(d, d.Length - 12), U32(d, d.Length - 8), p + m };
    }
    public static byte[] ApplyBps(byte[] src, byte[] d) {
        string meta;
        long[] info = BpsInfo(d, out meta);
        if (src.Length != info[0] || Crc(src) != (uint)info[2]) throw new PatchError("this is not the game the patch was made for (checksum)");
        byte[] o = new byte[info[1]];
        int p = (int)info[4], end = d.Length - 12;
        long op = 0, sRel = 0, tRel = 0;
        while (p < end) {
            long x = Vlq(d, ref p);
            int cmd = (int)(x & 3); long n = (x >> 2) + 1;
            if (op + n > o.Length) throw new PatchError("the patch writes past the end of the game (damaged?)");
            if (cmd == 0) { Array.Copy(src, op, o, op, Math.Max(0, Math.Min(n, src.Length - op))); }
            else if (cmd == 1) { Array.Copy(d, p, o, op, n); p += (int)n; }
            else {
                long v = Vlq(d, ref p);
                long delta = (v & 1) != 0 ? -(v >> 1) : v >> 1;
                if (cmd == 2) { sRel += delta; Array.Copy(src, sRel, o, op, n); sRel += n; }
                else { tRel += delta; for (long i = 0; i < n; i++) o[op + i] = o[tRel + i]; tRel += n; }
            }
            op += n;
        }
        if (Crc(o) != (uint)info[3]) throw new PatchError("the patched game is not what the patch says it should be (checksum)");
        return o;
    }
    // Entries of a zip from its central directory: name, size, crc. No unpacking.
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
                uint crc = BitConverter.ToUInt32(b, p + 16), usize = BitConverter.ToUInt32(b, p + 24);
                int nl = BitConverter.ToUInt16(b, p + 28), xl = BitConverter.ToUInt16(b, p + 30), cl = BitConverter.ToUInt16(b, p + 32);
                int flags = BitConverter.ToUInt16(b, p + 8);
                string name = ((flags & 0x800) != 0 ? Encoding.UTF8 : cp).GetString(b, p + 46, Math.Min(nl, b.Length - p - 46));
                list.Add(new string[] { name, usize.ToString(), crc.ToString("x8") });
                p += 46 + nl + xl + cl;
            }
        }
        return list;
    }
    static void ReadAll(Stream s, byte[] b) { int got = 0, n; while (got < b.Length && (n = s.Read(b, got, b.Length - got)) > 0) got += n; }
    public static byte[] ReadEntry(string zip, int index) {
        using (var a = ZipFile.OpenRead(zip)) using (var s = a.Entries[index].Open()) using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
    }
    // Unpacks a zip's patches and text files only (not the rest, which can be big: music packs...)
    public static int UnpackZip(string zip, string dest, string pattern, long maxSize) {
        int n = 0;
        var rx = new System.Text.RegularExpressions.Regex(pattern, System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        using (var a = ZipFile.OpenRead(zip)) {
            foreach (var en in a.Entries) {
                if (en.FullName.EndsWith("/") || !rx.IsMatch(en.FullName) || en.Length > maxSize) continue;
                var parts = new List<string>();
                foreach (string q in en.FullName.Split('/', '\\')) if (q != "" && q != "." && q != "..") parts.Add(q);
                if (parts.Count == 0) continue;
                string to = Path.Combine(dest, Path.Combine(parts.ToArray()));
                Directory.CreateDirectory(Path.GetDirectoryName(to));
                using (var s = en.Open()) using (var f = File.Create(to)) s.CopyTo(f);
                n++;
            }
        }
        return n;
    }
    public static void WriteZip(string path, string entryName, byte[] data) {
        using (var f = new FileStream(path, FileMode.CreateNew)) using (var a = new ZipArchive(f, ZipArchiveMode.Create)) {
            var e = a.CreateEntry(entryName, CompressionLevel.Optimal);
            using (var s = e.Open()) s.Write(data, 0, data.Length);
        }
    }
    public static byte[] ToZ64(byte[] d) {
        byte[] o = new byte[d.Length - d.Length % 4];
        bool v64 = d[0] == 0x37;
        for (int i = 0; i + 3 < o.Length; i += 4) {
            if (v64) { o[i] = d[i + 1]; o[i + 1] = d[i]; o[i + 2] = d[i + 3]; o[i + 3] = d[i + 2]; }
            else { o[i] = d[i + 3]; o[i + 1] = d[i + 2]; o[i + 2] = d[i + 1]; o[i + 3] = d[i]; }
        }
        return o;
    }
    public static byte[] FromSmd(byte[] d) {
        int blocks = (d.Length - 512) / 16384;
        byte[] o = new byte[blocks * 16384];
        for (int b = 0; b < blocks; b++) {
            int src = 512 + b * 16384, dst = b * 16384;
            for (int i = 0; i < 8192; i++) { o[dst + i * 2] = d[src + 8192 + i]; o[dst + i * 2 + 1] = d[src + i]; }
        }
        return o;
    }
    public static byte[] Slice(byte[] d, int off, int len) { byte[] o = new byte[len]; Array.Copy(d, off, o, 0, len); return o; }
    public static byte[] Join(byte[] a, byte[] b) { byte[] o = new byte[a.Length + b.Length]; Array.Copy(a, o, a.Length); Array.Copy(b, 0, o, a.Length, b.Length); return o; }
    public static bool Same(byte[] a, byte[] b) { if (a.Length != b.Length) return false; for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false; return true; }
    // A SNES ROM header with a valid checksum complement (LoROM, HiROM, ExHiROM; after a copier header, if any)
    public static bool SnesHeader(byte[] d) {
        int n = d.Length;
        int[] skips = n % 1024 == 512 ? new int[] { 0, 512 } : new int[] { 0 };
        foreach (int skip in skips)
            foreach (int b in new int[] { 0x7FC0, 0xFFC0, 0x40FFC0 }) {
                int o = skip + b;
                if (n >= o + 0x40 && (BitConverter.ToUInt16(d, o + 0x1C) ^ BitConverter.ToUInt16(d, o + 0x1E)) == 0xFFFF) return true;
            }
        return false;
    }
    // Every cartridge database's games: crc / md5 / sha1 / "name:<lower name>" -> system, name, crc, size (the first database wins)
    // (a game belongs to the system whose own, first, database lists it: a Game Boy game to GB, though the Game Boy Color reads that database too)
    public static void AddDat(Dictionary<string, string[]> by, string path, string system, bool primary) {
        var settings = new XmlReaderSettings(); settings.DtdProcessing = DtdProcessing.Ignore; settings.XmlResolver = null;
        using (var r = XmlReader.Create(path, settings)) {
            string game = null;
            while (r.Read()) {
                if (r.NodeType != XmlNodeType.Element) continue;
                if (r.Name == "game") { game = r.GetAttribute("name") ?? ""; }
                else if (r.Name == "rom" && game != null) {
                    string crc = (r.GetAttribute("crc") ?? "").ToLowerInvariant();
                    string size = r.GetAttribute("size") ?? "0";
                    var e = new string[] { system, game, crc, size, primary ? "1" : "0" };
                    var keys = new List<string>();
                    foreach (string k in new string[] { "crc", "md5", "sha1" }) keys.Add((r.GetAttribute(k) ?? "").ToLowerInvariant());
                    keys.Add("name:" + game.ToLowerInvariant());
                    foreach (string k in keys) {
                        if (k == "") continue;
                        string[] old;
                        if (!by.TryGetValue(k, out old) || (primary && old[4] == "0")) by[k] = e;
                    }
                }
            }
        }
    }
}
// ---- phase 2 formats: xdelta (VCDIFF with xdelta3's LZMA), APS (GBA, N64), PPF
public class PatchInfo {
    public long SrcSize = -1, DstSize, SrcMin;
    public string SrcName = "", Description = "";
    public int Secondary = -1, Version, BlockAt = 0x9320, ByteOrder;
    public bool Checked, N64, Undo;
    public byte[] CartId, HeadCrc, Block;
    public int Start;
    public List<long[]> Records;   // APS GBA: offset, source crc16, target crc16, data position
}
// An xz stream of LZMA2 chunks, decoded a piece at a time (xdelta3 compresses each window's parts into one such stream
// per kind of part, flushed at every window)
public class XzLzma2 {
    List<byte> dict = new List<byte>();
    int dictStart, lc, lp, pb;
    bool started, needProps = true;
    ushort[] probs;
    uint state, rep0, rep1, rep2, rep3;
    byte[] buf; int bp, bend; uint range, code;
    const int Lit = 1846;   // where the literal probabilities start
    public byte[] Decode(byte[] input, int off, int len, long want) {
        buf = input; bp = off; bend = off + len;
        int startOut = dict.Count;
        if (len >= 6 && input[off] == 0xFD && input[off + 1] == 0x37 && input[off + 2] == 0x7A && input[off + 3] == 0x58 && input[off + 4] == 0x5A && input[off + 5] == 0) {
            bp += 12;   // stream header
            int hs = (buf[bp] + 1) * 4; bp += hs;   // block header (the dictionary grows as needed: its size is not used)
            started = true; needProps = true; dictStart = dict.Count;
        }
        if (!started) throw new PatchError("the patch is damaged (a compressed part does not start as one)");
        while (bp < bend && dict.Count - startOut < want) {
            int c = buf[bp++];
            if (c == 0) { bp = bend; break; }   // end of the block: the rest is the stream's index
            if (c == 1 || c == 2) {
                int size = (buf[bp] << 8 | buf[bp + 1]) + 1; bp += 2;
                if (c == 1) dictStart = dict.Count;
                for (int i = 0; i < size; i++) dict.Add(buf[bp + i]);
                bp += size; continue;
            }
            if (c < 0x80) throw new PatchError("the patch is damaged (bad LZMA2 data)");
            long unpacked = ((long)(c & 0x1F) << 16) + (buf[bp] << 8) + buf[bp + 1] + 1;
            int packed = (buf[bp + 2] << 8 | buf[bp + 3]) + 1; bp += 4;
            int mode = (c >> 5) & 3;
            if (mode == 3) dictStart = dict.Count;
            if (mode >= 2) { int pr = buf[bp++]; lc = pr % 9; pr /= 9; lp = pr % 5; pb = pr / 5; needProps = false; probs = null; }
            if (needProps) throw new PatchError("the patch is damaged (LZMA2 without settings)");
            if (mode >= 1 || probs == null) ResetState();
            int chunkEnd = bp + packed;
            range = 0xFFFFFFFF; code = 0;
            for (int i = 0; i < 5; i++) code = (code << 8) | Next();
            DecodeLzma(unpacked);
            bp = chunkEnd;
        }
        int got = dict.Count - startOut;
        if (got != want) throw new PatchError("the patch is damaged (a compressed part is the wrong size)");
        return dict.GetRange(startOut, got).ToArray();
    }
    void ResetState() {
        probs = new ushort[Lit + (0x300 << (lc + lp))];
        for (int i = 0; i < probs.Length; i++) probs[i] = 1024;
        state = 0; rep0 = rep1 = rep2 = rep3 = 0;
    }
    uint Next() { return bp < bend ? buf[bp++] : 0u; }
    int Bit(int i) {
        uint bound = (range >> 11) * probs[i]; int b;
        if (code < bound) { range = bound; probs[i] += (ushort)((2048 - probs[i]) >> 5); b = 0; }
        else { range -= bound; code -= bound; probs[i] -= (ushort)(probs[i] >> 5); b = 1; }
        if (range < (1u << 24)) { range <<= 8; code = (code << 8) | Next(); }
        return b;
    }
    uint Direct(int n) {
        uint r = 0;
        for (int i = 0; i < n; i++) {
            range >>= 1; uint t = (code - range) >> 31; code -= range & (t - 1); r = (r << 1) | (1 - t);
            if (range < (1u << 24)) { range <<= 8; code = (code << 8) | Next(); }
        }
        return r;
    }
    int Tree(int at, int bits) { int m = 1; for (int i = 0; i < bits; i++) m = (m << 1) | Bit(at + m); return m - (1 << bits); }
    int Reverse(int at, int bits) { int m = 1, s = 0; for (int i = 0; i < bits; i++) { int b = Bit(at + m); m = (m << 1) | b; s |= b << i; } return s; }
    // probability layout (the LZMA SDK's): IsMatch 0 (192), IsRep 192 (12), IsRepG0 204, IsRepG1 216, IsRepG2 228, IsRep0Long 240 (192),
    // PosSlot 432 (4 x 64), SpecPos 688 (114), Align 802 (16), LenCoder 818 (514), RepLenCoder 1332 (514), literals 1846
    int Len(int at, int posState) {
        if (Bit(at) == 0) return Tree(at + 2 + (posState << 3), 3);
        if (Bit(at + 1) == 0) return 8 + Tree(at + 2 + 128 + (posState << 3), 3);
        return 16 + Tree(at + 2 + 256, 8);
    }
    void DecodeLzma(long n) {
        long end = dict.Count + n;
        int pbMask = (1 << pb) - 1, lpMask = (1 << lp) - 1;
        while (dict.Count < end) {
            int pos = dict.Count - dictStart;
            int posState = pos & pbMask;
            if (Bit((int)(state << 4) + posState) == 0) {
                int prev = pos > 0 ? dict[dict.Count - 1] : 0;
                int at = Lit + 0x300 * (((pos & lpMask) << lc) + (prev >> (8 - lc)));
                int sym = 1;
                if (state >= 7) {
                    int mb = dict[dict.Count - (int)rep0 - 1];
                    while (sym < 0x100) {
                        int mbit = (mb >> 7) & 1; mb <<= 1;
                        int b = Bit(at + ((1 + mbit) << 8) + sym);
                        sym = (sym << 1) | b;
                        if (mbit != b) break;
                    }
                }
                while (sym < 0x100) sym = (sym << 1) | Bit(at + sym);
                dict.Add((byte)sym);
                state = state < 4 ? 0 : state < 10 ? state - 3 : state - 6;
                continue;
            }
            int len;
            if (Bit(192 + (int)state) == 1) {
                if (Bit(204 + (int)state) == 0) {
                    if (Bit(240 + (int)(state << 4) + posState) == 0) {
                        state = state < 7 ? 9u : 11u;
                        dict.Add(dict[dict.Count - (int)rep0 - 1]);
                        continue;
                    }
                } else {
                    uint dist;
                    if (Bit(216 + (int)state) == 0) dist = rep1;
                    else { if (Bit(228 + (int)state) == 0) dist = rep2; else { dist = rep3; rep3 = rep2; } rep2 = rep1; }
                    rep1 = rep0; rep0 = dist;
                }
                len = Len(1332, posState);
                state = state < 7 ? 8u : 11u;
            } else {
                rep3 = rep2; rep2 = rep1; rep1 = rep0;
                len = Len(818, posState);
                state = state < 7 ? 7u : 10u;
                int slot = Tree(432 + (Math.Min(len, 3) << 6), 6);
                if (slot < 4) rep0 = (uint)slot;
                else {
                    int nd = (slot >> 1) - 1;
                    uint dist = (uint)((2 | (slot & 1)) << nd);
                    if (slot < 14) dist += (uint)Reverse(688 + (int)dist - slot - 1, nd);
                    else { dist += Direct(nd - 4) << 4; dist += (uint)Reverse(802, 4); }
                    rep0 = dist;
                }
                if (rep0 == 0xFFFFFFFF) return;   // end marker
            }
            len += 2;
            if (rep0 >= dict.Count - dictStart) throw new PatchError("the patch is damaged (bad LZMA distance)");
            int from = dict.Count - (int)rep0 - 1;
            for (int i = 0; i < len && dict.Count < end; i++) dict.Add(dict[from + i]);
        }
    }
}
public static class RomPatch2 {
    static uint U32(byte[] d, int p) { return (uint)(d[p] | d[p + 1] << 8 | d[p + 2] << 16 | d[p + 3] << 24); }
    public static uint Adler32(byte[] d, int off, int len) {
        uint a = 1, b = 0;
        for (int i = off; i < off + len; i++) { a = (a + d[i]) % 65521; b = (b + a) % 65521; }
        return (b << 16) | a;
    }
    public static int Crc16(byte[] d, int off, int len) {
        int c = 0xFFFF;
        for (int i = off; i < off + len && i < d.Length; i++) {
            c ^= d[i] << 8;
            for (int k = 0; k < 8; k++) c = (c & 0x8000) != 0 ? ((c << 1) ^ 0x1021) & 0xFFFF : (c << 1) & 0xFFFF;
        }
        return c;
    }
    // ---- VCDIFF
    static long VcInt(byte[] d, ref int p) {
        long v = 0;
        while (true) {
            if (p >= d.Length) throw new PatchError("the patch ends too early (damaged?)");
            byte x = d[p++];
            v = (v << 7) | (uint)(x & 0x7F);
            if ((x & 0x80) == 0) return v;
        }
    }
    static int[][] table;
    static int[][] Table() {   // 256 x (type1, size1, mode1, type2, size2, mode2); type 0 NOOP, 1 ADD, 2 RUN, 3 COPY
        if (table != null) return table;
        var t = new List<int[]>();
        t.Add(new int[] { 2, 0, 0, 0, 0, 0 });
        for (int s = 0; s < 18; s++) t.Add(new int[] { 1, s, 0, 0, 0, 0 });
        for (int m = 0; m < 9; m++) { t.Add(new int[] { 3, 0, m, 0, 0, 0 }); for (int s = 4; s < 19; s++) t.Add(new int[] { 3, s, m, 0, 0, 0 }); }
        for (int m = 0; m < 6; m++) for (int a = 1; a < 5; a++) for (int c = 4; c < 7; c++) t.Add(new int[] { 1, a, 0, 3, c, m });
        for (int m = 6; m < 9; m++) for (int a = 1; a < 5; a++) t.Add(new int[] { 1, a, 0, 3, 4, m });
        for (int m = 0; m < 9; m++) t.Add(new int[] { 3, 4, m, 1, 1, 0 });
        table = t.ToArray();
        return table;
    }
    class VcWin { public int Ind, Delta; public long SrcLen, SrcPos, TgtLen; public long Adler = -1; public int DataAt, DataLen, InstAt, InstLen, AddrAt, AddrLen; }
    static int VcHeader(byte[] d, out int sec, out byte[] app) {
        if (d.Length < 5 || d[0] != 0xD6 || d[1] != 0xC3 || d[2] != 0xC4) throw new PatchError("not an xdelta patch");
        int ind = d[4], p = 5; sec = -1; app = new byte[0];
        if ((ind & 1) != 0) sec = d[p++];
        if ((ind & 2) != 0) { long n = VcInt(d, ref p); if (n != 0) throw new PatchError("this xdelta patch has its own code table, which this tool does not read"); }
        if ((ind & 4) != 0) { int n = (int)VcInt(d, ref p); app = new byte[n]; Array.Copy(d, p, app, 0, n); p += n; }
        return p;
    }
    static List<VcWin> VcWindows(byte[] d, int p) {
        var o = new List<VcWin>();
        while (p < d.Length) {
            var w = new VcWin(); w.Ind = d[p++];
            if ((w.Ind & 3) != 0) { w.SrcLen = VcInt(d, ref p); w.SrcPos = VcInt(d, ref p); }
            long encLen = VcInt(d, ref p); long end = p + encLen;
            w.TgtLen = VcInt(d, ref p); w.Delta = d[p++];
            w.DataLen = (int)VcInt(d, ref p); w.InstLen = (int)VcInt(d, ref p); w.AddrLen = (int)VcInt(d, ref p);
            if ((w.Ind & 4) != 0) { w.Adler = (long)((uint)(d[p] << 24 | d[p + 1] << 16 | d[p + 2] << 8 | d[p + 3])); p += 4; }
            w.DataAt = p; w.InstAt = p + w.DataLen; w.AddrAt = w.InstAt + w.InstLen;
            if (w.AddrAt + w.AddrLen != end || end > d.Length) throw new PatchError("the patch is damaged (a window does not add up)");
            p = (int)end; o.Add(w);
        }
        return o;
    }
    public static PatchInfo VcdiffInfo(byte[] d) {
        int sec; byte[] app; int p = VcHeader(d, out sec, out app);
        var ws = VcWindows(d, p);
        var pi = new PatchInfo(); pi.Secondary = sec;
        var m = System.Text.RegularExpressions.Regex.Match(Encoding.UTF8.GetString(app), "^(.*)/(.?)/(.*)/(.?)$", System.Text.RegularExpressions.RegexOptions.Singleline);
        if (m.Success) { string n = m.Groups[3].Value.Split('#')[0].Replace('\\', '/'); pi.SrcName = n.Substring(n.LastIndexOf('/') + 1); }
        pi.Checked = ws.Count > 0;
        foreach (var w in ws) {
            if ((w.Ind & 1) != 0) pi.SrcMin = Math.Max(pi.SrcMin, w.SrcPos + w.SrcLen);
            pi.DstSize += w.TgtLen;
            if (w.Adler < 0) pi.Checked = false;
        }
        return pi;
    }
    public static byte[] ApplyVcdiff(byte[] src, byte[] d) {
        int sec; byte[] app; int p = VcHeader(d, out sec, out app);
        if (sec != -1 && sec != 2) throw new PatchError("this xdelta patch is compressed with " + (sec == 1 ? "DJW" : sec == 16 ? "FGK" : "method " + sec) + ", which this tool does not read yet (only LZMA, xdelta's usual one)");
        var dec = new XzLzma2[3];
        var tab = Table();
        var o = new List<byte>();
        foreach (var w in VcWindows(d, p)) {
            if ((w.Delta & ~7) != 0) throw new PatchError("the patch is damaged (unknown window flags)");
            byte[] seg;
            if ((w.Ind & 1) != 0) {
                if (w.SrcPos + w.SrcLen > src.Length) throw new PatchError("this is not the game the patch was made for (it is too small)");
                seg = new byte[w.SrcLen]; Array.Copy(src, w.SrcPos, seg, 0, w.SrcLen);
            } else if ((w.Ind & 2) != 0) seg = o.GetRange((int)w.SrcPos, (int)w.SrcLen).ToArray();
            else seg = new byte[0];
            byte[][] part = new byte[3][];
            int[] at = { w.DataAt, w.InstAt, w.AddrAt }, ln = { w.DataLen, w.InstLen, w.AddrLen };
            for (int k = 0; k < 3; k++) {
                if ((w.Delta & (1 << k)) == 0) { part[k] = new byte[ln[k]]; Array.Copy(d, at[k], part[k], 0, ln[k]); continue; }
                if (sec == -1) throw new PatchError("the patch is damaged (a compressed part, but no compression named)");
                int q = at[k]; long n = VcInt(d, ref q);
                if (dec[k] == null) dec[k] = new XzLzma2();
                part[k] = dec[k].Decode(d, q, at[k] + ln[k] - q, n);
            }
            byte[] data = part[0], inst = part[1], addr = part[2];
            long slen = seg.Length; int start = o.Count;
            int dp = 0, ip = 0, ap = 0, nxt = 0;
            long[] near = new long[4], same = new long[768];
            while (ip < inst.Length) {
                int[] e = tab[inst[ip++]];
                for (int h = 0; h < 2; h++) {
                    int typ = e[h * 3], size = e[h * 3 + 1], mode = e[h * 3 + 2];
                    if (typ == 0) continue;
                    if (size == 0) size = (int)VcInt(inst, ref ip);
                    if (typ == 1) { for (int i = 0; i < size; i++) o.Add(data[dp + i]); dp += size; }
                    else if (typ == 2) { byte b = data[dp++]; for (int i = 0; i < size; i++) o.Add(b); }
                    else {
                        long here = slen + o.Count - start, a;
                        if (mode == 0) a = VcInt(addr, ref ap);
                        else if (mode == 1) a = here - VcInt(addr, ref ap);
                        else if (mode < 6) a = near[mode - 2] + VcInt(addr, ref ap);
                        else a = same[(mode - 6) * 256 + addr[ap++]];
                        near[nxt] = a; nxt = (nxt + 1) % 4; same[a % 768] = a;
                        for (int i = 0; i < size; i++) { long x = a + i; o.Add(x < slen ? seg[x] : o[(int)(start + x - slen)]); }
                    }
                }
            }
            if (o.Count - start != w.TgtLen) throw new PatchError("the patch is damaged (a window is the wrong size)");
            if (w.Adler >= 0) {
                byte[] win = o.GetRange(start, o.Count - start).ToArray();
                if (Adler32(win, 0, win.Length) != (uint)w.Adler) throw new PatchError("this is not the game the patch was made for (checksum)");
            }
        }
        return o.ToArray();
    }
    // xdelta from file to file (a disc can be bigger than memory): the base read where each window says, the new file written
    // window by window, each window checked against its Adler-32 before it is written
    static byte[] ReadAt(FileStream f, long pos, int n) {
        f.Seek(pos, SeekOrigin.Begin);
        var b = new byte[n]; int got = 0, k;
        while (got < n && (k = f.Read(b, got, n - got)) > 0) got += k;
        if (got < n) throw new PatchError("the patch is damaged (it reads past the end)");
        return b;
    }
    public static long ApplyVcdiffFile(string srcPath, byte[] d, string outPath) {
        int sec; byte[] app; int p = VcHeader(d, out sec, out app);
        if (sec != -1 && sec != 2) throw new PatchError("this xdelta patch is compressed with " + (sec == 1 ? "DJW" : sec == 16 ? "FGK" : "method " + sec) + ", which this tool does not read yet (only LZMA, xdelta's usual one)");
        var dec = new XzLzma2[3];
        var tab = Table();
        long written = 0;
        using (var fs = new FileStream(srcPath, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
        using (var fo = new FileStream(outPath, FileMode.Create, FileAccess.ReadWrite, FileShare.None, 1 << 20)) {
            long srcLen = fs.Length;
            foreach (var w in VcWindows(d, p)) {
                if ((w.Delta & ~7) != 0) throw new PatchError("the patch is damaged (unknown window flags)");
                byte[] seg;
                if ((w.Ind & 1) != 0) {
                    if (w.SrcPos + w.SrcLen > srcLen) throw new PatchError("this is not the game the patch was made for (it is too small)");
                    seg = ReadAt(fs, w.SrcPos, (int)w.SrcLen);
                } else if ((w.Ind & 2) != 0) { seg = ReadAt(fo, w.SrcPos, (int)w.SrcLen); fo.Seek(0, SeekOrigin.End); }
                else seg = new byte[0];
                byte[][] part = new byte[3][];
                int[] at = { w.DataAt, w.InstAt, w.AddrAt }, ln = { w.DataLen, w.InstLen, w.AddrLen };
                for (int k = 0; k < 3; k++) {
                    if ((w.Delta & (1 << k)) == 0) { part[k] = new byte[ln[k]]; Array.Copy(d, at[k], part[k], 0, ln[k]); continue; }
                    if (sec == -1) throw new PatchError("the patch is damaged (a compressed part, but no compression named)");
                    int q = at[k]; long n = VcInt(d, ref q);
                    if (dec[k] == null) dec[k] = new XzLzma2();
                    part[k] = dec[k].Decode(d, q, at[k] + ln[k] - q, n);
                }
                byte[] data = part[0], inst = part[1], addr = part[2];
                long slen = seg.Length;
                var win = new byte[w.TgtLen]; int wn = 0;
                int dp = 0, ip = 0, ap = 0, nxt = 0;
                long[] near = new long[4], same = new long[768];
                try {
                    while (ip < inst.Length) {
                        int[] e = tab[inst[ip++]];
                        for (int h = 0; h < 2; h++) {
                            int typ = e[h * 3], size = e[h * 3 + 1], mode = e[h * 3 + 2];
                            if (typ == 0) continue;
                            if (size == 0) size = (int)VcInt(inst, ref ip);
                            if (typ == 1) { Array.Copy(data, dp, win, wn, size); wn += size; dp += size; }
                            else if (typ == 2) { byte b = data[dp++]; for (int i = 0; i < size; i++) win[wn++] = b; }
                            else {
                                long here = slen + wn, a;
                                if (mode == 0) a = VcInt(addr, ref ap);
                                else if (mode == 1) a = here - VcInt(addr, ref ap);
                                else if (mode < 6) a = near[mode - 2] + VcInt(addr, ref ap);
                                else a = same[(mode - 6) * 256 + addr[ap++]];
                                near[nxt] = a; nxt = (nxt + 1) % 4; same[a % 768] = a;
                                for (int i = 0; i < size; i++) { long x = a + i; win[wn++] = x < slen ? seg[x] : win[x - slen]; }
                            }
                        }
                    }
                } catch (IndexOutOfRangeException) { throw new PatchError("the patch is damaged (a window is the wrong size)"); }
                catch (ArgumentException) { throw new PatchError("the patch is damaged (a window is the wrong size)"); }
                if (wn != w.TgtLen) throw new PatchError("the patch is damaged (a window is the wrong size)");
                if (w.Adler >= 0 && Adler32(win, 0, wn) != (uint)w.Adler) throw new PatchError("this is not the game the patch was made for (checksum)");
                fo.Write(win, 0, wn); written += wn;
            }
        }
        return written;
    }
    // ---- APS
    const int Block = 0x10000;
    public static PatchInfo ApsGbaInfo(byte[] d) {
        if (d.Length < 12 + Block + 8 || (d.Length - 12) % (Block + 8) != 0) throw new PatchError("the patch is damaged (wrong size for an APS patch)");
        var pi = new PatchInfo(); pi.SrcSize = U32(d, 4); pi.DstSize = U32(d, 8); pi.Records = new List<long[]>();
        for (int p = 12; p < d.Length; p += Block + 8) pi.Records.Add(new long[] { U32(d, p), d[p + 4] | d[p + 5] << 8, d[p + 6] | d[p + 7] << 8, p + 8 });
        return pi;
    }
    public static bool ApsGbaTest(PatchInfo pi, byte[] data) {
        if (data.Length != pi.SrcSize) return false;
        int off = (int)pi.Records[0][0];
        return Crc16(data, off, Math.Max(0, Math.Min(Block, data.Length - off))) == pi.Records[0][1];
    }
    public static byte[] ApplyApsGba(byte[] src, byte[] d) {
        var pi = ApsGbaInfo(d);
        if (src.Length != pi.SrcSize) throw new PatchError("this is not the game the patch was made for (size)");
        int n = (int)pi.DstSize;
        byte[] o = new byte[n]; Array.Copy(src, o, Math.Min(n, src.Length));
        foreach (var r in pi.Records) {
            int off = (int)r[0], p = (int)r[3];
            int have = Math.Max(0, Math.Min(Block, src.Length - off));
            if (Crc16(src, off, have) != r[1]) throw new PatchError("this is not the game the patch was made for (checksum)");
            int put = Math.Max(0, Math.Min(Block, n - off));
            for (int i = 0; i < put; i++) o[off + i] = (byte)((i < have ? src[off + i] : 0) ^ d[p + i]);
            if (Crc16(o, off, put) != r[2]) throw new PatchError("the patched game is not what the patch says it should be (checksum)");
        }
        return o;
    }
    public static PatchInfo ApsN64Info(byte[] d) {
        if (d.Length < 61) throw new PatchError("the patch ends too early (damaged?)");
        var pi = new PatchInfo(); pi.N64 = d[5] == 1;
        int p = pi.N64 ? 78 : 61;
        pi.Description = Encoding.GetEncoding(28591).GetString(d, 7, 50).Split('\0')[0].Trim();
        pi.DstSize = U32(d, p - 4); pi.Start = p;
        if (pi.N64) { pi.ByteOrder = d[57]; pi.CartId = new byte[3]; Array.Copy(d, 58, pi.CartId, 0, 3); pi.HeadCrc = new byte[8]; Array.Copy(d, 61, pi.HeadCrc, 0, 8); }
        return pi;
    }
    static bool Eq(byte[] a, int off, byte[] b) { if (a.Length < off + b.Length) return false; for (int i = 0; i < b.Length; i++) if (a[off + i] != b[i]) return false; return true; }
    public static bool ApsN64Test(PatchInfo pi, byte[] data) { return pi.N64 && Eq(data, 0x3C, pi.CartId) && Eq(data, 0x10, pi.HeadCrc); }
    public static byte[] ApplyApsN64(byte[] src, byte[] d) {
        var pi = ApsN64Info(d);
        if (pi.N64 && !ApsN64Test(pi, src)) throw new PatchError("this is not the game the patch was made for (its header)");
        var o = new List<byte>(new byte[pi.DstSize]);
        for (int i = 0; i < Math.Min(src.Length, (int)pi.DstSize); i++) o[i] = src[i];
        int p = pi.Start;
        while (p < d.Length) {
            if (p + 5 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
            int off = (int)U32(d, p), ln = d[p + 4]; p += 5;
            byte[] chunk;
            if (ln == 0) { chunk = new byte[d[p + 1]]; for (int i = 0; i < chunk.Length; i++) chunk[i] = d[p]; p += 2; }
            else { chunk = new byte[ln]; Array.Copy(d, p, chunk, 0, ln); p += ln; }
            while (o.Count < off + chunk.Length) o.Add(0);
            for (int i = 0; i < chunk.Length; i++) o[off + i] = chunk[i];
        }
        return o.ToArray();
    }
    // ---- PPF
    public static PatchInfo PpfInfo(byte[] d) {
        if (d.Length < 56 || d[0] != 'P' || d[1] != 'P' || d[2] != 'F' || d[4] != '0' || d[3] < '1' || d[3] > '3') throw new PatchError("the patch is damaged (not a PPF header)");
        var pi = new PatchInfo(); pi.Version = d[3] - '0';
        pi.Description = Encoding.GetEncoding(28591).GetString(d, 6, 50).Trim();
        int p = 56;
        if (pi.Version == 2) { pi.SrcSize = U32(d, 56); pi.Block = new byte[1024]; Array.Copy(d, 60, pi.Block, 0, 1024); p = 1084; }
        else if (pi.Version == 3) {
            pi.BlockAt = d[56] == 1 ? 0x80A0 : 0x9320; pi.Undo = d[58] != 0; p = 60;
            if (d[57] != 0) { pi.Block = new byte[1024]; Array.Copy(d, 60, pi.Block, 0, 1024); p = 1084; }
        }
        pi.Start = p;
        return pi;
    }
    public static bool PpfTest(PatchInfo pi, byte[] data, bool head) {
        if (!head && pi.SrcSize >= 0 && data.Length != pi.SrcSize) return false;
        return pi.Block != null && Eq(data, pi.BlockAt, pi.Block);
    }
    public static byte[] ApplyPpf(byte[] src, byte[] d) {
        var pi = PpfInfo(d);
        if (pi.Block != null && !PpfTest(pi, src, false)) throw new PatchError("this is not the game the patch was made for (checksum)");
        var o = new List<byte>(src);
        int w = pi.Version == 3 ? 8 : 4, p = pi.Start;
        while (p < d.Length) {
            if (p + 4 <= d.Length && d[p] == '@' && d[p + 1] == 'B' && d[p + 2] == 'E' && d[p + 3] == 'G') break;   // FILE_ID.DIZ
            if (p + w + 1 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
            long off = U32(d, p); if (w == 8) off += (long)U32(d, p + 4) << 32;
            int n = d[p + w]; p += w + 1;
            while (o.Count < off + n) o.Add(0);
            for (int i = 0; i < n; i++) o[(int)off + i] = d[p + i];
            p += n + (pi.Undo ? n : 0);
        }
        return o.ToArray();
    }
    // the first n bytes of a zip's entry (enough for a patch's header check), without unpacking the rest
    public static byte[] ReadHead(string zip, int index, int n) {
        using (var a = ZipFile.OpenRead(zip)) using (var s = a.Entries[index].Open()) {
            var b = new byte[n]; int got = 0, k;
            while (got < n && (k = s.Read(b, got, n - got)) > 0) got += k;
            if (got < n) Array.Resize(ref b, got);
            return b;
        }
    }
    public static byte[] ReadFileHead(string path, int n) {
        using (var s = File.OpenRead(path)) { var b = new byte[Math.Min((long)n, s.Length)]; int got = 0, k; while (got < b.Length && (k = s.Read(b, got, b.Length - got)) > 0) got += k; return b; }
    }
    public static byte[] SwapV64(byte[] d) { int n = d.Length - d.Length % 2; byte[] o = new byte[n]; for (int i = 0; i < n; i += 2) { o[i] = d[i + 1]; o[i + 1] = d[i]; } return o; }
}
// ---- phase 3: RUP (NINJA 2), bsdiff (with a bzip2 decoder), disc games patched from file to file
public class RupFile { public string Name = "", SrcMd5 = "", DstMd5 = ""; public long SrcSize, DstSize; public char Mode = ' '; public int OverAt, OverLen; public List<long[]> Records = new List<long[]>(); }
public class RupPatch { public string Title = "", Version = "", Author = ""; public List<RupFile> Files = new List<RupFile>(); }
public static class BZip2 {
    class Bits {
        byte[] d; long pos, end;
        public Bits(byte[] d, int off, int len) { this.d = d; pos = (long)off * 8; end = (long)(off + len) * 8; }
        public int Bit() {
            if (pos >= end) throw new PatchError("the patch is damaged (its bzip2 data ends too early)");
            int b = (d[pos >> 3] >> (7 - (int)(pos & 7))) & 1; pos++; return b;
        }
        public int Get(int n) { int v = 0; for (int i = 0; i < n; i++) v = (v << 1) | Bit(); return v; }
        public void Align() { pos = (pos + 7) & ~7L; }
        public long Left { get { return end - pos; } }
    }
    static uint[] crcTable;
    static uint BlockCrc(byte[] b) {
        if (crcTable == null) {
            var t = new uint[256];
            for (uint i = 0; i < 256; i++) { uint c = i << 24; for (int k = 0; k < 8; k++) c = (c & 0x80000000) != 0 ? (c << 1) ^ 0x04C11DB7 : c << 1; t[i] = c; }
            crcTable = t;
        }
        uint r = 0xFFFFFFFF;
        foreach (byte x in b) r = (r << 8) ^ crcTable[((r >> 24) ^ x) & 0xFF];
        return ~r;
    }
    static PatchError Bad() { return new PatchError("the patch is damaged (its bzip2 data is not valid)"); }
    public static byte[] Decode(byte[] d, int off, int len) {
        var bits = new Bits(d, off, len);
        var output = new MemoryStream();
        bool first = true;
        while (true) {
            if (!first) { bits.Align(); if (bits.Left < 32) break; }
            if (bits.Get(8) != 'B' || bits.Get(8) != 'Z' || bits.Get(8) != 'h') { if (first) throw Bad(); break; }
            int level = bits.Get(8) - '0';
            if (level < 1 || level > 9) throw Bad();
            first = false;
            uint combined = 0;
            while (true) {
                long magic = (long)(((ulong)(uint)bits.Get(24) << 24) | (ulong)(uint)bits.Get(24));
                uint crc = ((uint)bits.Get(16) << 16) | (uint)bits.Get(16);
                if (magic == 0x177245385090L) { if (crc != combined) throw Bad(); break; }
                if (magic != 0x314159265359L) throw Bad();
                byte[] block = Block(bits, level * 100000);
                uint bc = BlockCrc(block);
                if (bc != crc) throw new PatchError("the patch is damaged (bzip2 checksum)");
                combined = ((combined << 1) | (combined >> 31)) ^ bc;
                output.Write(block, 0, block.Length);
            }
        }
        return output.ToArray();
    }
    static int Sym(Bits bits, int[] count, int[] sorted) {   // canonical Huffman, one bit at a time
        int code = 0, first = 0, index = 0;
        for (int len = 1; len <= 20; len++) {
            code |= bits.Bit();
            int cnt = count[len];
            if (code - first < cnt) return sorted[index + code - first];
            index += cnt; first += cnt; first <<= 1; code <<= 1;
        }
        throw Bad();
    }
    static byte[] Block(Bits bits, int maxBlock) {
        if (bits.Bit() != 0) throw new PatchError("the patch uses old randomised bzip2 blocks, which this tool does not read");
        int origPtr = bits.Get(24);
        int used16 = bits.Get(16), nInUse = 0;
        var seqToUnseq = new byte[256];
        for (int i = 0; i < 16; i++) if ((used16 & (0x8000 >> i)) != 0) { int m = bits.Get(16); for (int j = 0; j < 16; j++) if ((m & (0x8000 >> j)) != 0) seqToUnseq[nInUse++] = (byte)(i * 16 + j); }
        if (nInUse == 0) throw Bad();
        int alphaSize = nInUse + 2;
        int nGroups = bits.Get(3), nSelectors = bits.Get(15);
        if (nGroups < 2 || nGroups > 6 || nSelectors < 1) throw Bad();
        var pos = new byte[nGroups]; for (int i = 0; i < nGroups; i++) pos[i] = (byte)i;
        var selectors = new byte[nSelectors];
        for (int i = 0; i < nSelectors; i++) {
            int j = 0;
            while (bits.Bit() == 1) { j++; if (j >= nGroups) throw Bad(); }
            byte tmp = pos[j]; while (j > 0) { pos[j] = pos[j - 1]; j--; } pos[0] = tmp; selectors[i] = tmp;
        }
        var counts = new int[nGroups][]; var sorts = new int[nGroups][];
        for (int t = 0; t < nGroups; t++) {
            var lens = new int[alphaSize]; int curr = bits.Get(5);
            for (int i = 0; i < alphaSize; i++) {
                while (true) {
                    if (curr < 1 || curr > 20) throw Bad();
                    if (bits.Bit() == 0) break;
                    if (bits.Bit() == 0) curr++; else curr--;
                }
                lens[i] = curr;
            }
            counts[t] = new int[21]; foreach (int l in lens) counts[t][l]++;
            var sorted = new List<int>(); for (int l = 1; l <= 20; l++) for (int i = 0; i < alphaSize; i++) if (lens[i] == l) sorted.Add(i);
            sorts[t] = sorted.ToArray();
        }
        var tt = new int[maxBlock]; var unzftab = new int[256]; int nblock = 0;
        var mtf = new byte[256]; for (int i = 0; i < 256; i++) mtf[i] = (byte)i;
        int eob = nInUse + 1, groupNo = -1, groupPos = 0, es = 0, nrun = 1; bool inRun = false;
        int[] cnt = null, srt = null;
        while (true) {
            if (groupPos == 0) { groupNo++; if (groupNo >= nSelectors) throw Bad(); groupPos = 50; cnt = counts[selectors[groupNo]]; srt = sorts[selectors[groupNo]]; }
            groupPos--;
            int sym = Sym(bits, cnt, srt);
            if (sym <= 1) {   // RUNA, RUNB: a run of the byte at the front, its length in bijective base 2
                if (!inRun) { inRun = true; es = 0; nrun = 1; }
                es += (sym + 1) * nrun; nrun <<= 1;
                if (es > maxBlock) throw Bad();
                continue;
            }
            if (inRun) {
                inRun = false;
                byte uc = seqToUnseq[mtf[0]];
                if (nblock + es > maxBlock) throw Bad();
                unzftab[uc] += es; while (es-- > 0) tt[nblock++] = uc;
            }
            if (sym == eob) break;
            int idx = sym - 1; byte v = mtf[idx]; Array.Copy(mtf, 0, mtf, 1, idx); mtf[0] = v;
            byte bb = seqToUnseq[v];
            if (nblock >= maxBlock) throw Bad();
            unzftab[bb]++; tt[nblock++] = bb;
        }
        if (origPtr >= nblock) throw Bad();
        var cftab = new int[257]; for (int i = 0; i < 256; i++) cftab[i + 1] = cftab[i] + unzftab[i];
        var T = new int[nblock]; for (int i = 0; i < nblock; i++) T[cftab[tt[i]]++] = i;
        var o = new MemoryStream(nblock + 1024);
        int tPos = T[origPtr], last = -1, run = 0;
        for (int k = 0; k < nblock; k++) {
            int b = tt[tPos]; tPos = T[tPos];
            if (run == 4) { for (int r = 0; r < b; r++) o.WriteByte((byte)last); run = 0; last = -1; continue; }
            o.WriteByte((byte)b);
            if (b == last) run++; else { last = b; run = 1; }
        }
        return o.ToArray();
    }
}
public static class RomPatch3 {
    // ---- RUP
    static long RupNum(byte[] d, ref int p) {
        if (p >= d.Length) throw new PatchError("the patch ends too early (damaged?)");
        int n = d[p];
        if (p + 1 + n > d.Length) throw new PatchError("the patch ends too early (damaged?)");
        long v = 0; for (int i = 0; i < n && i < 8; i++) v |= (long)d[p + 1 + i] << (8 * i);
        p += 1 + n; return v;
    }
    static string RupText(byte[] d, int off, int len) {
        int n = 0; while (n < len && off + n < d.Length && d[off + n] != 0) n++;
        try { return new UTF8Encoding(false, true).GetString(d, off, n).Trim(); } catch (DecoderFallbackException) { }
        try { return Encoding.GetEncoding(1252, EncoderFallback.ExceptionFallback, DecoderFallback.ExceptionFallback).GetString(d, off, n).Trim(); } catch (DecoderFallbackException) { }
        return "";
    }
    public static RupPatch ReadRup(byte[] d) {
        if (d.Length < 0x801 || Encoding.ASCII.GetString(d, 0, 6) != "NINJA2") throw new PatchError("the patch is damaged (not a RUP header)");
        var r = new RupPatch(); r.Author = RupText(d, 0x07, 84); r.Version = RupText(d, 0x5B, 11); r.Title = RupText(d, 0x66, 256);
        int p = 0x800; RupFile cur = null;
        while (true) {
            if (p >= d.Length) throw new PatchError("the patch ends too early (damaged?)");
            int cmd = d[p++];
            if (cmd == 0) break;
            if (cmd == 1) {
                int n = (int)RupNum(d, ref p); var f = new RupFile(); f.Name = RupText(d, p, n); p += n;
                if (p + 1 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                p++;   // the ROM type (not needed: RUP patches whole files)
                f.SrcSize = RupNum(d, ref p); f.DstSize = RupNum(d, ref p);
                if (p + 32 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                f.SrcMd5 = RomHack.Hex(RomHack.Slice(d, p, 16)); f.DstMd5 = RomHack.Hex(RomHack.Slice(d, p + 16, 16)); p += 32;
                if (f.SrcSize != f.DstSize) {
                    f.Mode = p < d.Length ? (char)d[p] : ' '; p++;
                    if (f.Mode != 'A' && f.Mode != 'M') throw new PatchError("the patch is damaged (unknown RUP overflow mode)");
                    int on = (int)RupNum(d, ref p); f.OverAt = p; f.OverLen = Math.Max(0, Math.Min(on, d.Length - p)); p += on;
                }
                r.Files.Add(f); cur = f;
            } else if (cmd == 2) {
                if (cur == null) throw new PatchError("the patch is damaged (a RUP record before any file)");
                long off = RupNum(d, ref p); int n = (int)RupNum(d, ref p);
                if (p + n > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                cur.Records.Add(new long[] { off, p, n }); p += n;
            } else throw new PatchError("the patch is damaged (unknown RUP command)");
        }
        if (r.Files.Count == 0) throw new PatchError("the patch is damaged (it patches no file)");
        return r;
    }
    public static byte[] ApplyRup(byte[] src, byte[] d) {
        var r = ReadRup(d); string m = RomHack.Md5(src); RupFile f = null;
        foreach (var x in r.Files) if (x.SrcMd5 == m) { f = x; break; }
        if (f == null) {
            foreach (var x in r.Files) if (x.DstMd5 == m) throw new PatchError("this game already has the hack (its checksum is the patched one)");
            throw new PatchError("this is not the game the patch was made for (checksum)");
        }
        int n = (int)f.DstSize; var o = new byte[n]; Array.Copy(src, o, Math.Min(n, src.Length));
        foreach (var rec in f.Records) {
            long off = rec[0]; int p = (int)rec[1], ln = (int)Math.Max(0, Math.Min(rec[2], n - off));
            for (int i = 0; i < ln; i++) { long at = off + i; o[at] = (byte)((at < src.Length ? src[at] : 0) ^ d[p + i]); }
        }
        if (f.Mode == 'A') { long a = f.SrcSize; for (int i = 0; i < f.OverLen && a + i < n; i++) o[a + i] = (byte)(d[f.OverAt + i] ^ 0xFF); }
        if (RomHack.Md5(o) != f.DstMd5) throw new PatchError("the patched game is not what the patch says it should be (checksum)");
        return o;
    }
    // ---- bsdiff (BSDIFF40)
    static long Offtin(byte[] b, int p) { long v = 0; for (int i = 0; i < 8; i++) v |= (long)b[p + i] << (8 * i); long m = v & long.MaxValue; return (b[p + 7] & 0x80) != 0 ? -m : m; }
    public static long[] BsdiffInfo(byte[] d) {
        if (d.Length < 32 || Encoding.ASCII.GetString(d, 0, 8) != "BSDIFF40") throw new PatchError("the patch is damaged (not a bsdiff header)");
        long cl = Offtin(d, 8), dl = Offtin(d, 16), n = Offtin(d, 24);
        if (cl < 0 || dl < 0 || n < 0 || 32 + cl + dl > d.Length) throw new PatchError("the patch is damaged (its sizes do not add up)");
        return new long[] { cl, dl, n };
    }
    public static byte[] ApplyBsdiff(byte[] src, byte[] d) {
        var info = BsdiffInfo(d); int cl = (int)info[0], dl = (int)info[1]; long n = info[2];
        byte[] ctrl = BZip2.Decode(d, 32, cl), diff = BZip2.Decode(d, 32 + cl, dl), extra = BZip2.Decode(d, 32 + cl + dl, d.Length - 32 - cl - dl);
        var o = new byte[n]; long op = 0, oldp = 0; int cp = 0, dp = 0, ep = 0;
        while (op < n) {
            if (cp + 24 > ctrl.Length) throw new PatchError("the patch is damaged (it ends too early)");
            long x = Offtin(ctrl, cp), y = Offtin(ctrl, cp + 8), z = Offtin(ctrl, cp + 16); cp += 24;
            if (x < 0 || y < 0 || op + x > n || dp + x > diff.Length) throw new PatchError("the patch is damaged (a step does not add up)");
            for (long i = 0; i < x; i++) { long q = oldp + i; o[op + i] = (byte)(diff[dp + i] + (q >= 0 && q < src.Length ? src[q] : 0)); }
            dp += (int)x; op += x; oldp += x;
            if (op + y > n || ep + y > extra.Length) throw new PatchError("the patch is damaged (a step does not add up)");
            Array.Copy(extra, ep, o, op, y); ep += (int)y; op += y; oldp += z;
        }
        return o;
    }
    // ---- disc games
    public static void ExtractEntry(string zip, int index, string to) {
        using (var a = ZipFile.OpenRead(zip)) using (var s = a.Entries[index].Open()) using (var f = File.Create(to)) s.CopyTo(f, 1 << 20);
    }
    public static uint FileCrc(string path) {
            uint[] t = new uint[256];
        for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; t[i] = c; }
        uint r = 0xFFFFFFFF; var buf = new byte[1 << 20]; int n;
        using (var f = File.OpenRead(path)) while ((n = f.Read(buf, 0, buf.Length)) > 0) for (int i = 0; i < n; i++) r = t[(r ^ buf[i]) & 0xFF] ^ (r >> 8);
        return r ^ 0xFFFFFFFF;
    }
    static uint U32(byte[] d, int p) { return (uint)(d[p] | d[p + 1] << 8 | d[p + 2] << 16 | d[p + 3] << 24); }
    public static void PpfInPlace(string path, byte[] d, PatchInfo pi) {
        using (var f = new FileStream(path, FileMode.Open, FileAccess.ReadWrite)) {
            if (pi.Block != null) {
                f.Seek(pi.BlockAt, SeekOrigin.Begin); var b = new byte[1024]; int got = 0, k;
                while (got < 1024 && (k = f.Read(b, got, 1024 - got)) > 0) got += k;
                if (got < 1024 || !RomHack.Same(b, pi.Block)) throw new PatchError("this is not the game the patch was made for (checksum)");
            }
            int w = pi.Version == 3 ? 8 : 4, p = pi.Start;
            while (p < d.Length) {
                if (p + 4 <= d.Length && d[p] == '@' && d[p + 1] == 'B' && d[p + 2] == 'E' && d[p + 3] == 'G') break;
                if (p + w + 1 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                long off = U32(d, p); if (w == 8) off += (long)U32(d, p + 4) << 32;
                int n = d[p + w]; p += w + 1;
                f.Seek(off, SeekOrigin.Begin); f.Write(d, p, Math.Min(n, d.Length - p));
                p += n + (pi.Undo ? n : 0);
            }
        }
    }
    public static void IpsInPlace(string path, byte[] d) {
        bool big = d.Length >= 5 && Encoding.ASCII.GetString(d, 0, 5) == "IPS32";
        int p = 5, w = big ? 4 : 3; string endMark = big ? "EEOF" : "EOF";
        using (var f = new FileStream(path, FileMode.Open, FileAccess.ReadWrite)) {
            while (true) {
                if (p + endMark.Length <= d.Length && Encoding.ASCII.GetString(d, p, endMark.Length) == endMark) { p += endMark.Length; break; }
                if (p + w + 2 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                long off = 0; for (int i = 0; i < w; i++) off = (off << 8) | d[p + i];
                int n = d[p + w] << 8 | d[p + w + 1]; p += w + 2;
                f.Seek(off, SeekOrigin.Begin);
                if (n > 0) {
                    if (p + n > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                    f.Write(d, p, n); p += n;
                } else {
                    if (p + 3 > d.Length) throw new PatchError("the patch ends too early (damaged?)");
                    int cnt = d[p] << 8 | d[p + 1]; var run = new byte[cnt]; for (int i = 0; i < cnt; i++) run[i] = d[p + 2];
                    f.Write(run, 0, cnt); p += 3;
                }
            }
            if (!big && d.Length - p == 3) { long t = d[p] << 16 | d[p + 1] << 8 | d[p + 2]; if (t < f.Length) f.SetLength(t); }
        }
    }
    // A copy of a disc's zip: its patched tracks put in, its files (and the names in its .cue / .gdi / .m3u) renamed after the hack
    public static void RepackDisc(string baseZip, string outZip, string oldStem, string newStem, Dictionary<int, string> patched) {
        var latin = Encoding.GetEncoding(28591);
        var text = new System.Text.RegularExpressions.Regex(@"\.(cue|gdi|m3u)$", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        using (var zin = ZipFile.OpenRead(baseZip)) using (var fo = new FileStream(outZip, FileMode.CreateNew)) using (var zout = new ZipArchive(fo, ZipArchiveMode.Create)) {
            for (int i = 0; i < zin.Entries.Count; i++) {
                var e = zin.Entries[i]; string name = e.FullName;
                if (name.EndsWith("/")) continue;
                string nw = name.StartsWith(oldStem, StringComparison.OrdinalIgnoreCase) ? newStem + name.Substring(oldStem.Length) : name;
                var ne = zout.CreateEntry(nw, CompressionLevel.Optimal); ne.LastWriteTime = e.LastWriteTime;
                using (var o = ne.Open()) {
                    if (patched.ContainsKey(i)) { using (var f = File.OpenRead(patched[i])) f.CopyTo(o, 1 << 20); }
                    else if (text.IsMatch(name)) {
                        string t; using (var s = e.Open()) using (var ms = new MemoryStream()) { s.CopyTo(ms); t = latin.GetString(ms.ToArray()); }
                        var b = latin.GetBytes(t.Replace(oldStem, newStem)); o.Write(b, 0, b.Length);
                    } else { using (var s = e.Open()) s.CopyTo(o, 1 << 20); }
                }
            }
        }
    }
    // The Redump databases' tracks: by CRC32 / MD5 / SHA-1 and "name:<track file>" (system, game, track, crc, size), and each game's tracks
    public static void AddDiscDat(Dictionary<string, string[]> by, Dictionary<string, List<string[]>> games, string path, string system) {
        var settings = new XmlReaderSettings(); settings.DtdProcessing = DtdProcessing.Ignore; settings.XmlResolver = null;
        var disc = new System.Text.RegularExpressions.Regex(@"\.(bin|iso|img)$", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        using (var r = XmlReader.Create(path, settings)) {
            string game = null;
            while (r.Read()) {
                if (r.NodeType != XmlNodeType.Element) continue;
                if (r.Name == "game") { game = r.GetAttribute("name") ?? ""; }
                else if (r.Name == "rom" && game != null) {
                    string name = r.GetAttribute("name") ?? "";
                    if (!disc.IsMatch(name)) continue;
                    var e = new string[] { system, game, name, (r.GetAttribute("crc") ?? "").ToLowerInvariant(), r.GetAttribute("size") ?? "0" };
                    foreach (string k in new string[] { (r.GetAttribute("crc") ?? "").ToLowerInvariant(), (r.GetAttribute("md5") ?? "").ToLowerInvariant(), (r.GetAttribute("sha1") ?? "").ToLowerInvariant(), "name:" + name.ToLowerInvariant() })
                        if (k != "" && !by.ContainsKey(k)) by[k] = e;
                    string gk = "game:" + game.ToLowerInvariant(); List<string[]> l;
                    if (!games.TryGetValue(gk, out l)) { l = new List<string[]>(); games[gk] = l; }
                    l.Add(e);
                }
            }
        }
    }
}
'@
}

function Get-InnerMessage ($Err) { $e = $Err.Exception; while ($e.InnerException) { $e = $e.InnerException }; return $e.Message }
function Get-Stem ([string]$Name) { $leaf = ($Name -split '[\\/]')[-1]; $i = $leaf.LastIndexOf('.'); if ($i -lt 0 -or $i -eq $leaf.Length - 1) { $leaf } else { $leaf.Substring(0, $i) } }
function Get-Leaf ([string]$Name) { ($Name -split '[\\/]')[-1] }
function Get-Ext ([string]$Name) { $leaf = Get-Leaf $Name; $i = $leaf.LastIndexOf('.'); if ($i -lt 0 -or $i -eq $leaf.Length - 1) { '' } else { $leaf.Substring($i) } }
function Get-SafeName ([string]$Name) {
    $n = $Name -replace ':', ' -' -replace '/', '-' -replace '\\', '-' -replace '\s+', ' '
    $n = $n -replace '[?*"<>|]', '' -replace '\s+', ' '
    $n = $n.Trim().TrimEnd('.')
    if ($n -match '^(CON|PRN|AUX|NUL|COM\d|LPT\d)$') { $n = "_$n" }
    return $n
}
function Test-Under ([string]$Path, [string]$Root) {
    if (-not $Path -or -not $Root) { return $false }
    $p = [IO.Path]::GetFullPath($Path).ToLowerInvariant(); $r = [IO.Path]::GetFullPath($Root).ToLowerInvariant().TrimEnd('\', '/')
    return $p -eq $r -or $p.StartsWith($r + '\')
}
# Sorted as Python's sorted(key=str.lower) does: by the lower-case text, character code by character code
# (an array of indexes is sorted, as PowerShell would hand .NET a copy of an object array)
function Sort-ByKey ($Items, [scriptblock]$Key) {
    $a = @($Items); if ($a.Count -lt 2) { return $a }
    $keys = [string[]]@($a | ForEach-Object $Key)
    $idx = [int[]](0..($a.Count - 1))
    [Array]::Sort($keys, $idx, [StringComparer]::Ordinal)
    foreach ($i in $idx) { $a[$i] }
}
function Sort-Ordinal ($Items) { Sort-ByKey $Items { "$_".ToLowerInvariant() } }
function Format-Crc ([uint32]$Crc) { $Crc.ToString('x8') }

# ------------------------------------------------------------------ the base's data, as patches may expect it
function Get-Forms ([string]$Kind, [byte[]]$Data) {
    $n = $Data.Length
    $out = @(@{ Form = 'as-is'; Data = $Data })
    $magic = if ($n -ge 4) { [Text.Encoding]::ASCII.GetString($Data, 0, 4) } else { '' }
    if ($Kind -eq 'nes' -and $magic -eq "NES$([char]0x1A)" -and $n -gt 16) { $out += @{ Form = 'no-header'; Data = [RomHack]::Slice($Data, 16, $n - 16) } }
    elseif ($Kind -eq 'lynx' -and $magic -eq 'LYNX' -and $n -gt 64) { $out += @{ Form = 'no-header'; Data = [RomHack]::Slice($Data, 64, $n - 64) } }
    elseif ($Kind -eq 'a7800' -and $n -gt 128 -and [Text.Encoding]::ASCII.GetString($Data, 1, 9) -eq 'ATARI7800') { $out += @{ Form = 'no-header'; Data = [RomHack]::Slice($Data, 128, $n - 128) } }
    elseif ($Kind -in 'snes', 'pce' -and $n % $(if ($Kind -eq 'snes') { 1024 } else { 8192 }) -eq 512) { $out += @{ Form = 'no-header'; Data = [RomHack]::Slice($Data, 512, $n - 512) } }
    elseif ($Kind -eq 'snes' -and $n % 1024 -eq 0) { $out += @{ Form = 'header'; Data = [RomHack]::Join((New-Object byte[] 512), $Data) } }
    elseif ($Kind -eq 'n64' -and $n -ge 4096 -and $Data[0] -in 0x37, 0x40) { $out += @{ Form = 'z64'; Data = [RomHack]::ToZ64($Data) } }
    elseif ($Kind -eq 'md' -and $n % 16384 -eq 512 -and $n -gt 512 -and $Data[8] -eq 0xAA -and $Data[9] -eq 0xBB) { $out += @{ Form = 'bin'; Data = [RomHack]::FromSmd($Data) } }
    return , $out
}
# An N64 game in each byte order an APS patch may expect: as it is, .z64 (big-endian) and .v64 (byte-swapped)
function Get-N64Forms ([byte[]]$Data) {
    $out = @(@{ Form = 'as-is'; Data = $Data })
    if ($Data.Length -and $Data[0] -in 0x37, 0x40) { $out += @{ Form = 'z64'; Data = [RomHack]::ToZ64($Data) } }
    elseif ($Data.Length -and $Data[0] -eq 0x80) { $out += @{ Form = 'v64'; Data = [RomPatch2]::SwapV64($Data) } }
    return , $out
}
function Get-Form ($Forms, [string]$Name) { foreach ($f in $Forms) { if ($f.Form -eq $Name) { return $f } }; return $null }
# The patched data as the collection keeps it, and its extension
function Complete-Patched ([string]$Kind, [string]$Form, [byte[]]$BaseData, [byte[]]$Out, [string]$Ext) {
    $magic = if ($Out.Length -ge 4) { [Text.Encoding]::ASCII.GetString($Out, 0, 4) } else { '' }
    if ($Form -eq 'no-header' -and $Kind -eq 'nes' -and $magic -ne "NES$([char]0x1A)") { $Out = [RomHack]::Join([RomHack]::Slice($BaseData, 0, 16), $Out) }
    elseif ($Form -eq 'no-header' -and $Kind -eq 'lynx' -and $magic -ne 'LYNX') { $Out = [RomHack]::Join([RomHack]::Slice($BaseData, 0, 64), $Out) }
    elseif ($Form -eq 'no-header' -and $Kind -eq 'a7800' -and -not ($Out.Length -gt 10 -and [Text.Encoding]::ASCII.GetString($Out, 1, 9) -eq 'ATARI7800')) { $Out = [RomHack]::Join([RomHack]::Slice($BaseData, 0, 128), $Out) }
    elseif ($Form -eq 'header' -and $Out.Length % 1024 -eq 512) { $Out = [RomHack]::Slice($Out, 512, $Out.Length - 512) }
    if ($Form -eq 'v64') { $Out = [RomHack]::ToZ64($Out) }   # patched in the byte order the patch wanted; kept as .z64
    if ($Form -in 'z64', 'v64') { $Ext = '.z64' } elseif ($Form -eq 'bin') { $Ext = '.bin' }
    return @{ Data = $Out; Ext = $Ext }
}
function Get-HeaderHint ([string]$Text) {
    $t = "$Text".ToLowerInvariant()
    $un = [regex]::IsMatch($t, '\b(un-?headered|headerless|no[- ]header|without (a |the )?header|non-?headered)\b')
    $hd = [regex]::IsMatch($t, '\b(?<!un)(?<!un-)headered\b|\bwith (a |the )?(512[- ]byte |smc |copier )?header\b')
    if ($un -and -not $hd) { return 'unheadered' }
    if ($hd -and -not $un) { return 'headered' }
    return ''
}
function Get-IpsForm ([string]$Kind, $Forms, [string]$Hint) {
    $names = @($Forms | ForEach-Object { $_.Form })
    if ($Kind -eq 'snes') {
        if ($Hint -eq 'headered' -and $names -contains 'header') { return 'header' }
        if ($Hint -eq 'unheadered' -and $names -contains 'no-header') { return 'no-header' }
        if ($names -contains 'no-header' -and $Hint -ne 'headered') { return 'no-header' }
        return 'as-is'
    }
    if ($Kind -eq 'nes' -and $Hint -eq 'unheadered' -and $names -contains 'no-header') { return 'no-header' }
    if ($Kind -in 'n64', 'md' -and $names.Count -gt 1) { return $names[1] }
    return 'as-is'
}
function Invoke-Patch ([string]$Fmt, [byte[]]$Src, [byte[]]$Patch) {
    $notes = $null
    switch ($Fmt) {
        { $_ -in 'IPS', 'IPS32' } { return , [RomHack]::ApplyIps($Src, $Patch, [ref]$notes, $false) }
        'UPS' { return , [RomHack]::ApplyUps($Src, $Patch) }
        'BPS' { return , [RomHack]::ApplyBps($Src, $Patch) }
        'xdelta' { return , [RomPatch2]::ApplyVcdiff($Src, $Patch) }
        'APS' { return , [RomPatch2]::ApplyApsGba($Src, $Patch) }
        'APS-N64' { return , [RomPatch2]::ApplyApsN64($Src, $Patch) }
        'PPF' { return , [RomPatch2]::ApplyPpf($Src, $Patch) }
        'RUP' { return , [RomPatch3]::ApplyRup($Src, $Patch) }
        'bsdiff' { return , [RomPatch3]::ApplyBsdiff($Src, $Patch) }
    }
    throw (New-Object PatchError "$Fmt patches are not supported yet")
}

# ------------------------------------------------------------------ reading what you point it at
function Read-Text ([string]$Path) {
    $fs = [IO.File]::OpenRead($Path)
    try { $b = New-Object byte[] ([Math]::Min($fs.Length, 256KB)); [void]$fs.Read($b, 0, $b.Length) } finally { $fs.Close() }
    try { $t = (New-Object Text.UTF8Encoding($false, $true)).GetString($b); if ($t.Length -and $t[0] -eq [char]0xFEFF) { $t = $t.Substring(1) }; return $t } catch { }
    try { return [Text.Encoding]::GetEncoding(1252, [Text.EncoderFallback]::ExceptionFallback, [Text.DecoderFallback]::ExceptionFallback).GetString($b) } catch { }
    return [Text.Encoding]::GetEncoding(28591).GetString($b)
}
function Expand-PatchArchive ([string]$Archive, [string]$Dest) {
    [void](New-Item -ItemType Directory -Force -Path $Dest)
    if ($Archive -match '\.zip$') {
        try { [void][RomHack]::UnpackZip($Archive, $Dest, "($PatchExtRx|$ReadmeExtRx|(^|/)readme[^/]*$)", $MaxPatch); [void][RomHack]::UnpackZip($Archive, $Dest, $MsuExtRx, [long]::MaxValue); return $true }
        catch { Write-Warning "${Archive}: could not read it ($(Get-InnerMessage $_))"; return $false }
    }
    $tool = Get-Command 7z.exe -ErrorAction SilentlyContinue
    $exe = if ($tool) { $tool.Source } elseif (Test-Path "$env:ProgramFiles\7-Zip\7z.exe") { "$env:ProgramFiles\7-Zip\7z.exe" } else { $null }
    if (-not $exe) { Write-Warning "${Archive}: 7-Zip is needed to read .7z and .rar archives (https://www.7-zip.org)"; return $false }
    $pats = @('ips', 'ips32', 'ebp', 'ups', 'bps', 'xdelta', 'vcdiff', 'xd', 'delta', 'ppf', 'aps', 'rup', 'bdf', 'bsdiff', 'txt', 'nfo', 'md', 'diz', 'msu', 'pcm' | ForEach-Object { "-ir!*.$_" }) + @('-ir!readme*')
    & $exe x -y -bso0 -bsp0 "-o$Dest" $Archive @pats 2>$null | Out-Null
    if ($LASTEXITCODE -notin 0, 1) { Write-Warning "${Archive}: could not unpack it (7-Zip exit code $LASTEXITCODE)"; return $false }
    return $true
}
function Get-Patches ([string[]]$Inputs, [string]$UnpackDir) {
    $script:found = New-Object System.Collections.Generic.List[object]; $script:unpackN = 0
    function Walk ([string]$Root, [string]$ShowRoot, [string]$Container, [int]$Depth, [string]$Dir) {
        $files = Sort-Ordinal @(Get-ChildItem -LiteralPath $Dir -File -Force -ErrorAction SilentlyContinue | ForEach-Object Name)
        foreach ($f in $files) {
            $p = Join-Path $Dir $f
            $rel = $p.Substring($Root.TrimEnd('\').Length + 1)
            if ($f -match $PatchExtRx) {
                $show = if ($ShowRoot.EndsWith('|')) { $ShowRoot + ($rel -replace '\\', '/') } else { Join-Path $ShowRoot $rel }
                $script:found.Add(@{ File = $p; Show = $show; Dir = $Dir; Root = $Root; Container = $Container; Single = $false })
            } elseif ($f -match $ArchiveExtRx -and $Depth -eq 0) {
                $script:unpackN++
                $dest = Join-Path $UnpackDir "$script:unpackN"
                if (Expand-PatchArchive $p $dest) { Walk $dest ((Join-Path $ShowRoot $rel) + '|') (Get-Stem $f) ($Depth + 1) $dest }
            }
        }
        foreach ($d in (Sort-Ordinal @(Get-ChildItem -LiteralPath $Dir -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object Name))) {
            Walk $Root $ShowRoot $Container $Depth (Join-Path $Dir $d)
        }
    }
    foreach ($item in $Inputs) {
        $p = [IO.Path]::GetFullPath($item)
        if (Test-Path -LiteralPath $p -PathType Container) { $p = $p.TrimEnd('\'); Walk $p $p (Get-Leaf $p) 0 $p }
        elseif ((Test-Path -LiteralPath $p -PathType Leaf) -and $p -match $ArchiveExtRx) {
            $script:unpackN++
            $dest = Join-Path $UnpackDir "$script:unpackN"
            if (Expand-PatchArchive $p $dest) { Walk $dest ($p + '|') (Get-Stem $p) 1 $dest }
        } elseif (Test-Path -LiteralPath $p -PathType Leaf) {
            $script:found.Add(@{ File = $p; Show = $p; Dir = (Split-Path $p); Root = (Split-Path $p); Container = ''; Single = $true })
        } else { Write-Warning "Not found: $item" }
    }
    return , $script:found
}
# The text of the readme files that go with a patch (in its folder, else the nearest folder above with some)
function Get-Readmes ($Item) {
    $d = $Item.Dir
    while ($true) {
        $names = Sort-Ordinal @(Get-ChildItem -LiteralPath $d -Force -ErrorAction SilentlyContinue | ForEach-Object Name)
        $texts = @($names | Where-Object { (Test-Path -LiteralPath (Join-Path $d $_) -PathType Leaf) -and ($_ -match $ReadmeExtRx -or $_ -match '^read\s?me') })
        # a readme named like the patch; else a "readme"; else, when the folder holds only this patch, any text file
        $st = (Get-Stem (Get-Leaf $Item.File)).ToLowerInvariant()
        $own = @($texts | Where-Object { (Get-Stem $_).ToLowerInvariant() -eq $st })
        $generic = @($texts | Where-Object { $_ -match '^(read\s?me|info|instructions|notes)' })
        $alone = $d -eq $Item.Dir -and @($names | Where-Object { $_ -match $PatchExtRx }).Count -le 1 -and -not $Item.Single
        $texts = if ($own.Count) { $own } elseif ($generic.Count) { $generic } elseif ($alone) { $texts } else { @() }
        if ($texts.Count -or $Item.Single -or $d.ToLowerInvariant() -eq "$($Item.Root)".ToLowerInvariant() -or $d.Length -le "$($Item.Root)".Length) {
            return (@($texts | Select-Object -First 4 | ForEach-Object { Read-Text (Join-Path $d $_) }) -join "`n`n")
        }
        $d = Split-Path $d
    }
}

# ------------------------------------------------------------------ the hack's title and version
$GenericRx = '^(patch|hack|rom|game|main|readme|ips|bps|ups|fix|update|install|apply|file|data|\w{1,3})$'
$VersionRx = New-Object regex ('(?:^|[\s_\-(\[])(?:v|ver\.?|version\s?)(\d+(?:[._]\d+)*[a-z]?)\b|(?:^|[\s_\-(\[])(\d+\.\d+(?:\.\d+)*[a-z]?)(?=$|[\s_\-)\]])', $IC)
$NoiseRx = New-Object regex ('\b(un-?headered|headered|headerless|no[- ]header|non-?headered|smc|sfc|ips|bps|ups|patch(ed)?|usa|japan|europe|world|eur|jpn|' +
                             '(?:rev|revision)\s*\w+|rom|final|full|for|hack|romhack)\b', $IC)
# A file or folder name as a hack title: no versions, header notes, regions or patch words
function ConvertTo-HackTitle ([string]$S) {
    $s = [regex]::Replace("$S", '[_]+', ' ')
    $s = [regex]::Replace($s, '(?<=[a-z])\.(?=[A-Z])', ' ')
    $s = [regex]::Replace($s, '[\(\[]([^\)\]]*)[\)\]]', [Text.RegularExpressions.MatchEvaluator]{
        param($m)
        $g = $m.Groups[1].Value
        if ($VersionRx.IsMatch(' ' + $g) -or -not $NoiseRx.Replace($g, '').Trim(' ,.-+&'.ToCharArray())) { '' } else { $m.Value }
    })
    $s = $VersionRx.Replace($s, ' ')
    $s = [regex]::Replace($s, '\b(un-?headered|headered|headerless|non-?headered|patch(ed)?|ips|bps|ups)\b', ' ', $IC)
    return ([regex]::Replace($s, '\s+', ' ')).Trim(' -.,+&'.ToCharArray())
}
function Find-HackVersion ([string[]]$Texts) {
    foreach ($t in $Texts) {
        $m = $VersionRx.Match(' ' + ("$t" -replace '_', ' ') + ' ')
        if ($m.Success) { $v = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }; return $v -replace '_', '.' }
    }
    return ''
}
function Read-ReadmeFields ([string]$Text) {
    $title = ''; $version = ''
    foreach ($line in @("$Text" -split "`r`n|`n|`r" | Select-Object -First 80)) {
        $m = [regex]::Match($line, '^\s*(hack\s+(?:title|name)|title|version|ver)\s*[:=]\s*(.+?)\s*$', $IC)
        if (-not $m.Success) { continue }
        $key = $m.Groups[1].Value.ToLowerInvariant(); $val = $m.Groups[2].Value
        if ($key -in 'version', 'ver') { if (-not $version) { $version = Find-HackVersion @('v' + $val.TrimStart('v', 'V')) } }
        elseif (-not $title -and $val.Length -le 80) { $title = $val }
    }
    return @($title, $version)
}
# (title, version) for a patch: from its notes, its readme, its own name, else its archive or folder
function Get-HackTitle ($Item, [string]$Text, $Notes, [string]$Meta) {
    $stem = Get-Stem (Get-Leaf $Item.File)
    $rt, $rv = Read-ReadmeFields $Text
    $t = ''
    if ($Notes -and "$($Notes.title)".Trim()) { $t = "$($Notes.title)".Trim() }
    if (-not $t -and $rt) { $t = $rt }
    if (-not $t) { $m = [regex]::Match("$Meta", '<title>\s*([^<]+?)\s*</title>', $IC); if ($m.Success) { $t = $m.Groups[1].Value } }
    if (-not $t) { $c = ConvertTo-HackTitle $stem; if ($c -and $c -notmatch $GenericRx) { $t = $c } }
    if (-not $t -and $Item.Container) { $t = ConvertTo-HackTitle $Item.Container }
    $t1 = ConvertTo-HackTitle $t
    $t = if ($t1) { $t1 } elseif (ConvertTo-HackTitle $stem) { ConvertTo-HackTitle $stem } else { $stem }
    $v = if ($rv) { $rv } else { Find-HackVersion @($stem, $Item.Container) }
    return @($t, $v)
}

# ------------------------------------------------------------------ finding the base: your collection, then acquired folders, then sets
$script:BuiltSystems = @($HackSystems | Where-Object { Test-Path -LiteralPath (Join-Path (Join-Path $CuratedRoot $_.Folder) '_cleanup report.csv') })
$script:Coll = $null; $script:Acq = $null; $script:SetsCache = @{}; $script:DatIdx = $null
function Get-BaseEntries ([string]$Sys, [string]$Path, [string]$Where, [string]$NoIntro = '') {
    try {
        if ($Path -match '\.zip$') {
            $es = [RomHack]::ZipEntries($Path); $best = -1
            for ($i = 0; $i -lt $es.Count; $i++) {
                if ($es[$i][0].EndsWith('/') -or (Get-Ext $es[$i][0]).ToLower() -match $TextExt) { continue }
                if ($best -lt 0 -or [long]$es[$i][1] -gt [long]$es[$best][1]) { $best = $i }
            }
            if ($best -lt 0 -or $es[$best][0] -match $ArchiveExtRx) { return @() }
            return @(@{ System = $Sys; Path = $Path; Entry = $best; Inner = (Get-Leaf $es[$best][0]); Size = [long]$es[$best][1]; Crc = $es[$best][2]; NoIntro = $NoIntro; Where = $Where })
        }
        return @(@{ System = $Sys; Path = $Path; Entry = $null; Inner = (Get-Leaf $Path); Size = (Get-Item -LiteralPath $Path).Length; Crc = ''; NoIntro = $NoIntro; Where = $Where })
    } catch { return @() }
}
function Get-CollectionBases {
    if ($null -eq $script:Coll) {
        $list = New-Object System.Collections.Generic.List[object]
        foreach ($s in $script:BuiltSystems) {
            $folder = Join-Path $CuratedRoot $s.Folder
            $noi = @{}
            foreach ($r in (Import-Csv -LiteralPath (Join-Path $folder '_cleanup report.csv'))) { if ($r.Action -like 'kept*') { $noi[(Get-Leaf $r.Output).ToLowerInvariant()] = $r.NoIntro } }
            $ours = Get-HackFiles $folder
            foreach ($n in (Sort-Ordinal @(Get-ChildItem -LiteralPath $folder -File -Force | ForEach-Object Name))) {
                if ($n.StartsWith('_') -or $ours.Contains($n.ToLowerInvariant()) -or -not ($n -match '\.zip$' -or $n -match $ZipExt)) { continue }
                foreach ($c in (Get-BaseEntries $s.Name (Join-Path $folder $n) 'your collection' ([string]$noi[$n.ToLowerInvariant()]))) { $list.Add($c) }
            }
        }
        $script:Coll = $list
    }
    return , $script:Coll
}
function Get-WalkFiles ([string]$Dir) {
    # files in a folder and below, in the order Python's os.walk gives them (each folder's files, then its sub-folders)
    foreach ($f in (Sort-Ordinal @(Get-ChildItem -LiteralPath $Dir -File -Force -ErrorAction SilentlyContinue | ForEach-Object Name))) { Join-Path $Dir $f }
    foreach ($d in (Sort-Ordinal @(Get-ChildItem -LiteralPath $Dir -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object Name))) { Get-WalkFiles (Join-Path $Dir $d) }
}
function Get-AcquiredBases {
    if ($null -eq $script:Acq) {
        $list = New-Object System.Collections.Generic.List[object]
        foreach ($s in $script:BuiltSystems) {
            foreach ($d in @(Get-AcquiredFolder $s.Folder)) {
                if (-not (Test-Path -LiteralPath $d -PathType Container)) { continue }
                foreach ($f in @(Get-WalkFiles $d)) { if ($f -match '\.zip$' -or $f -match $ZipExt) { foreach ($c in (Get-BaseEntries $s.Name $f 'your acquired games')) { $list.Add($c) } } }
            }
        }
        $script:Acq = $list
    }
    return , $script:Acq
}
# Zips and ROM files in a system's sets folders (not .7z / .rar: those are unpacked only by a build)
function Get-SetBases ([string]$Sys) {
    if (-not $script:SetsCache.ContainsKey($Sys)) {
        $list = New-Object System.Collections.Generic.List[object]
        foreach ($src in @($SystemOf[$Sys].Sources) + @(Get-ExtraSources $Sys)) {
            if (-not $src) { continue }
            if (Test-Path -LiteralPath $src -PathType Container) {
                foreach ($f in @(Get-WalkFiles $src)) { if ($f -match '\.zip$' -or $f -match $ZipExt) { foreach ($c in (Get-BaseEntries $Sys $f 'your game sets')) { $list.Add($c) } } }
            } elseif ((Test-Path -LiteralPath $src -PathType Leaf) -and $src -match $ZipExt) {
                foreach ($c in (Get-BaseEntries $Sys $src 'your game sets')) { $list.Add($c) }
            }
        }
        $script:SetsCache[$Sys] = $list
    }
    return , $script:SetsCache[$Sys]
}
function Get-DatIndex {
    if ($null -eq $script:DatIdx) {
        Update-Dats
        $by = New-Object 'System.Collections.Generic.Dictionary[string,string[]]'
        foreach ($s in $HackSystems) {
            for ($i = 0; $i -lt $s.Dats.Count; $i++) {
                $pat = $s.Dats[$i]
                $file = Get-ChildItem $DatDir -Filter "pc - *$pat*" -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -First 1
                if (-not $file) { continue }
                try { [RomHack]::AddDat($by, $file.FullName, $s.Name, ($i -eq 0)) } catch { Write-Warning "Could not read database $($file.FullName): $(Get-InnerMessage $_)" }
            }
        }
        $script:DatIdx = $by
    }
    return , $script:DatIdx
}
function Get-Dat ([string]$Key) {
    $idx = Get-DatIndex; $e = $null
    if ($idx.TryGetValue($Key, [ref]$e)) { return @{ System = $e[0]; Name = $e[1]; Crc = $e[2]; Size = [long]$e[3] } }
    return $null
}
function Read-Base ($C) { if ($null -ne $C.Entry) { return , [RomHack]::ReadEntry($C.Path, $C.Entry) } else { return , [IO.File]::ReadAllBytes($C.Path) } }
function Get-SizesNear ([long]$Size) { @($Size, ($Size + 16), ($Size + 64), ($Size + 512), ($Size - 512)) }
# The first candidate one of whose forms has a wanted checksum: @{C; Form; Data} or $null
function Find-BaseMatch ($Cands, $Want, $Size = $null) {
    if (-not ($Want.Crc.Count -or $Want.Md5.Count -or $Want.Sha1.Count)) { return $null }
    $sizes = if ($null -ne $Size) { Get-SizesNear $Size } else { $null }
    foreach ($c in $Cands) {
        if ($null -ne $sizes -and $sizes -notcontains $c.Size) { continue }
        if ($c.Crc -and $Want.Crc.Count -and $Want.Crc.Contains([Convert]::ToUInt32($c.Crc, 16))) { return @{ C = $c; Form = 'as-is'; Data = (Read-Base $c) } }
        try { $data = Read-Base $c } catch { continue }
        foreach ($f in (Get-Forms $SystemOf[$c.System].Kind $data)) {
            if ($Want.Crc.Count -and $Want.Crc.Contains([RomHack]::Crc($f.Data))) { return @{ C = $c; Form = $f.Form; Data = $data } }
            if ($Want.Md5.Count -and $Want.Md5.Contains([RomHack]::Md5($f.Data))) { return @{ C = $c; Form = $f.Form; Data = $data } }
            if ($Want.Sha1.Count -and $Want.Sha1.Contains([RomHack]::Sha1($f.Data))) { return @{ C = $c; Form = $f.Form; Data = $data } }
        }
    }
    return $null
}
function New-Want ($Crcs = @(), $Md5s = @(), $Sha1s = @()) {
    $w = @{ Crc = New-Object 'System.Collections.Generic.HashSet[uint32]'; Md5 = New-Object 'System.Collections.Generic.HashSet[string]'; Sha1 = New-Object 'System.Collections.Generic.HashSet[string]' }
    foreach ($x in $Crcs) { [void]$w.Crc.Add([uint32]$x) }; foreach ($x in $Md5s) { [void]$w.Md5.Add($x) }; foreach ($x in $Sha1s) { [void]$w.Sha1.Add($x) }
    return $w
}
function Find-BaseByName ([string]$Sys, [string]$NoIntro) {
    foreach ($c in (Get-CollectionBases)) { if ($c.System -eq $Sys -and $c.NoIntro.ToLowerInvariant() -eq $NoIntro.ToLowerInvariant()) { return $c } }
    return $null
}
function Join-Cands { $l = New-Object System.Collections.Generic.List[object]; foreach ($a in $args) { foreach ($c in $a) { $l.Add($c) } }; return , $l }
# A base with this CRC32 and size (as patches hold them): @{C; Form; Data; Dat}
function Find-BaseByCrc ([uint32]$Crc, [long]$Size) {
    $want = New-Want @($Crc)
    $hit = Find-BaseMatch (Get-CollectionBases) $want $Size
    if (-not $hit) { $hit = Find-BaseMatch (Get-AcquiredBases) $want $Size }
    $dat = Get-Dat (Format-Crc $Crc)
    if (-not $hit) {
        # sets only for the systems whose databases hold a game of this size
        $systems = if ($dat) { @($dat.System) } else {
            $near = Get-SizesNear $Size; $set = @{}
            foreach ($kv in (Get-DatIndex).GetEnumerator()) { if (-not $kv.Key.StartsWith('name:') -and $near -contains [long]$kv.Value[3]) { $set[$kv.Value[0]] = $true } }
            Sort-Ordinal @($set.Keys)
        }
        foreach ($sys in $systems) { if (-not $sys) { continue }; $hit = Find-BaseMatch (Get-SetBases $sys) $want $Size; if ($hit) { break } }
    }
    if ($hit) { $hit.Dat = $dat; return $hit }
    return @{ C = $null; Form = $null; Data = $null; Dat = $dat }
}
# Game names like "Super Mario World (USA)" in a readme, each with its shorter forms ("Patch DIG (World)" -> "DIG (World)")
function Get-ReadmeNames ([string]$Text) {
    $out = New-Object System.Collections.Generic.List[object]
    $rx = '([^\n\r:"\t]{3,120}?\((?:USA|Japan|Europe|World|Germany|France|Spain|Italy|Korea|Brazil|Asia|Australia)[^)\n]*\)(?:\s*\([^)\n]*\))*)'
    foreach ($m in [regex]::Matches("$Text", $rx, $IC)) {
        $name = [regex]::Replace($m.Groups[1].Value.Trim(), '\.(sfc|smc|nes|gba|gbc|gb|z64|n64|v64|md|bin|gen|pce|ws|wsc|nds|gg|sms|sg|a78|col|int|min|vb|ngc|ngp|a26|lnx|lyx|crt|cue|iso|img|chd|gdi)$', '', $IC)
        $name = ([regex]::Replace($name, '^(rom|game|base|original|database match|file)\s*[:=\-]?\s*', '', $IC)).Trim(' -'.ToCharArray())
        $words = $name.Split(' ')
        $out.Add([string[]]@(for ($wi = 0; $wi -lt $words.Count; $wi++) { $words[$wi..($words.Count - 1)] -join ' ' }))
    }
    return , $out
}
function Get-TextHashes ([string]$Text) {
    @{ Crcs = @([regex]::Matches("$Text", 'crc[\s-]?(?:32)?[^0-9a-f\n]{0,12}([0-9a-f]{8})\b', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique)
       Md5s = @([regex]::Matches("$Text", '(?<![0-9a-f])([0-9a-f]{32})(?![0-9a-f])', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique)
       Sha1s = @([regex]::Matches("$Text", '(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique) }
}
# A base for a RUP patch, by the MD5 and size of a file it patches: @{C; Form; Data; Dat}
function Find-BaseByMd5 ($Files) {
    $dat = $null
    foreach ($f in $Files) {
        $want = New-Want @() @($f.SrcMd5)
        $hit = Find-BaseMatch (Get-CollectionBases) $want $f.SrcSize
        if (-not $hit) { $hit = Find-BaseMatch (Get-AcquiredBases) $want $f.SrcSize }
        if (-not $dat) { $dat = Get-Dat $f.SrcMd5 }
        if (-not $hit) {
            $e = Get-Dat $f.SrcMd5
            $systems = if ($e) { @($e.System) } else {
                $near = Get-SizesNear $f.SrcSize; $set = @{}
                foreach ($kv in (Get-DatIndex).GetEnumerator()) { if (-not $kv.Key.StartsWith('name:') -and $near -contains [long]$kv.Value[3]) { $set[$kv.Value[0]] = $true } }
                Sort-Ordinal @($set.Keys)
            }
            foreach ($sys in $systems) { if (-not $sys) { continue }; $hit = Find-BaseMatch (Get-SetBases $sys) $want $f.SrcSize; if ($hit) { break } }
        }
        if ($hit) { $hit.Dat = Get-Dat $f.SrcMd5; return $hit }
    }
    return @{ C = $null; Form = $null; Data = $null; Dat = $dat }
}
# A base from a readme's checksums or No-Intro names: @{C; Form; Data; Dat; How}
function Find-BaseByReadme ([string]$Text) {
    $crcs = @([regex]::Matches("$Text", 'crc[\s-]?(?:32)?[^0-9a-f\n]{0,12}([0-9a-f]{8})\b', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique)
    $md5s = @([regex]::Matches("$Text", '(?<![0-9a-f])([0-9a-f]{32})(?![0-9a-f])', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique)
    $sha1s = @([regex]::Matches("$Text", '(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])', $IC) | ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } | Select-Object -Unique)
    $how = 'the checksum in its readme'
    if ($crcs.Count -or $md5s.Count -or $sha1s.Count) {
        $want = New-Want @($crcs | ForEach-Object { [Convert]::ToUInt32($_, 16) }) $md5s $sha1s
        foreach ($c in (Join-Cands (Get-CollectionBases) (Get-AcquiredBases))) {
            if ($c.Crc -and $crcs -contains $c.Crc) { return @{ C = $c; Form = 'as-is'; Data = (Read-Base $c); Dat = (Get-Dat $c.Crc); How = $how } }
        }
        foreach ($h in @(Sort-Ordinal $crcs) + @(Sort-Ordinal $md5s) + @(Sort-Ordinal $sha1s)) {
            if (-not $h) { continue }
            $e = Get-Dat $h
            if ($e) {
                $c = Find-BaseByName $e.System $e.Name
                if ($c) { return @{ C = $c; Form = ''; Data = (Read-Base $c); Dat = $e; How = $how } }
                $hit = Find-BaseMatch (Join-Cands (Get-AcquiredBases) (Get-SetBases $e.System)) $want $e.Size
                if ($hit) { $hit.Dat = $e; $hit.How = $how; return $hit }
                return @{ C = $null; Form = ''; Data = $null; Dat = $e; How = $how }
            }
        }
    }
    # names like "Super Mario World (USA)" in the readme
    $how = 'the game named in its readme'
    foreach ($tries in (Get-ReadmeNames $Text)) {
        $e = $null
        foreach ($n in $tries) { $e = Get-Dat ('name:' + $n.ToLowerInvariant()); if ($e) { break } }
        if ($e) {
            $c = Find-BaseByName $e.System $e.Name
            if ($c) { return @{ C = $c; Form = ''; Data = (Read-Base $c); Dat = $e; How = $how } }
            $want = if ($e.Crc) { New-Want @([Convert]::ToUInt32($e.Crc, 16)) } else { New-Want }
            $hit = Find-BaseMatch (Join-Cands (Get-AcquiredBases) (Get-SetBases $e.System)) $want $e.Size
            if ($hit) { return @{ C = $hit.C; Form = ''; Data = $hit.Data; Dat = $e; How = $how } }
            return @{ C = $null; Form = ''; Data = $null; Dat = $e; How = $how }
        }
    }
    return @{ C = $null; Form = ''; Data = $null; Dat = $null; How = '' }
}
# The first bytes of a candidate (enough for a patch's header check), without unpacking the rest
function Read-BaseHead ($C, [int]$N) { if ($null -ne $C.Entry) { return , [RomPatch2]::ReadHead($C.Path, $C.Entry, $N) } else { return , [RomPatch2]::ReadFileHead($C.Path, $N) } }
# The first base (collection, acquired folders, then sets) one of whose forms passes a patch's own check: @{C; Form; Data} or $null
function Find-BaseByTest ([string[]]$Systems, $Sizes, [scriptblock]$Test, [int]$Head = 0, [bool]$Sets = $true) {
    $pools = New-Object System.Collections.Generic.List[object]
    $pools.Add((Get-CollectionBases)); $pools.Add((Get-AcquiredBases))
    if ($Sets) { foreach ($sys in $Systems) { $pools.Add((Get-SetBases $sys)) } }
    foreach ($pool in $pools) {
        foreach ($c in $pool) {
            if (($Systems.Count -and $Systems -notcontains $c.System) -or ($Sizes -and $Sizes -notcontains $c.Size)) { continue }
            try { $data = if ($Head) { Read-BaseHead $c $Head } else { Read-Base $c } } catch { continue }
            $kind = $SystemOf[$c.System].Kind
            $fs = if ($kind -eq 'n64') { Get-N64Forms $data } elseif (-not $Head) { Get-Forms $kind $data } else { , @(@{ Form = 'as-is'; Data = $data }) }
            foreach ($f in $fs) { if (& $Test $f.Data) { return @{ C = $c; Form = $f.Form; Data = $(if ($Head) { Read-Base $c } else { $data }) } } }
        }
    }
    return $null
}
# A base by the file name a patch was made from (xdelta keeps it): @{C; Form; Data; Dat; How}
function Find-BaseByFileName ([string]$FName) {
    $how = 'the file name in the patch'
    if (-not $FName) { return @{ C = $null; Form = ''; Data = $null; Dat = $null; How = $how } }
    $st = Get-Stem $FName
    foreach ($c in (Join-Cands (Get-CollectionBases) (Get-AcquiredBases))) {
        if ($c.Inner.ToLowerInvariant() -eq $FName.ToLowerInvariant() -or ($c.NoIntro -and $c.NoIntro.ToLowerInvariant() -eq $st.ToLowerInvariant())) {
            return @{ C = $c; Form = ''; Data = (Read-Base $c); Dat = $(if ($c.Crc) { Get-Dat $c.Crc.ToLowerInvariant() } else { $null }); How = $how }
        }
    }
    $e = Get-Dat ('name:' + $st.ToLowerInvariant())
    if ($e) {
        $c = Find-BaseByName $e.System $e.Name
        if ($c) { return @{ C = $c; Form = ''; Data = (Read-Base $c); Dat = $e; How = $how } }
        $want = if ($e.Crc) { New-Want @([Convert]::ToUInt32($e.Crc, 16)) } else { New-Want }
        $hit = Find-BaseMatch (Join-Cands (Get-AcquiredBases) (Get-SetBases $e.System)) $want $e.Size
        if ($hit) { return @{ C = $hit.C; Form = ''; Data = $hit.Data; Dat = $e; How = $how } }
    }
    return @{ C = $null; Form = ''; Data = $null; Dat = $e; How = $how }
}
# A base for the formats that hold no CRC32 of it (xdelta, APS, PPF): the readme first, then the file name in the patch (xdelta),
# then the patch's own check over your games. @{C; Form; Data; Dat; How; Status (when none)}
function Find-HackBase ([string]$Fmt, $Info, [string]$Text) {
    $r = Find-BaseByReadme $Text
    if ($r.C) { $r.Status = ''; return $r }
    $named = $r.Dat; $how = $r.How
    if ($Fmt -eq 'xdelta' -and $Info.SrcName) {
        $r = Find-BaseByFileName $Info.SrcName
        if ($r.C) { $r.Status = ''; return $r }
        if (-not $named) { $named = $r.Dat }
        $how = $r.How
    }
    $hit = $null; $p = $Info.P
    if ($Fmt -eq 'APS') { $hit = Find-BaseByTest @('GBA') @([long]$Info.SrcSize) $Info.Test }
    elseif ($Fmt -eq 'APS-N64' -and $Info.Test) { $hit = Find-BaseByTest @('N64') $null $Info.Test 0x40 }
    elseif ($Fmt -eq 'PPF' -and $Info.Test) {
        $size = $Info.SrcSize
        $systems = @()
        if ($null -ne $size) {
            $set = @{}
            foreach ($kv in (Get-DatIndex).GetEnumerator()) { if (-not $kv.Key.StartsWith('name:') -and [long]$kv.Value[3] -eq $size) { $set[$kv.Value[0]] = $true } }
            $systems = @(Sort-Ordinal @($set.Keys))
        }
        $headTest = { param($x) [RomPatch2]::PpfTest($p, $x, $true) }.GetNewClosure()
        $hit = Find-BaseByTest $systems $(if ($null -ne $size) { @([long]$size) } else { $null }) $headTest ($p.BlockAt + 1024) ($null -ne $size)
    }
    if ($hit) { return @{ C = $hit.C; Form = $hit.Form; Data = $hit.Data; Dat = $null; How = 'the check in the patch'; Status = '' } }
    if ($named) { return @{ C = $null; Dat = $named; How = $how; Status = "needs $($named.Name) (named by $how; not in your collection, acquired folders or sets)" } }
    $st = switch ($Fmt) {
        'xdelta' { if ($Info.SrcName) { "needs $($Info.SrcName) (the file it was made from; no game of that name in your collection, acquired folders, sets or databases: choose its base)" }
                   else { 'choose its base: this xdelta patch names no game this tool knows' } }
        'APS' { "needs the game it was made for: a $(([long]$Info.SrcSize).ToString('N0', $Inv))-byte Game Boy Advance game, which none of your folders has (choose its base)" }
        'APS-N64' { if ($p.N64) { "needs the Nintendo 64 game it was made for (cartridge $([Text.Encoding]::GetEncoding(28591).GetString($p.CartId))), which none of your folders has (choose its base)" }
                    else { 'choose its base: this APS patch names no game' } }
        'bsdiff' { 'choose its base: a bsdiff patch holds no checksums and its readme names no game this tool knows' }
        default { 'choose its base: this PPF patch names no game this tool can find in your games' }
    }
    return @{ C = $null; Dat = $null; How = ''; Status = $st }
}
# ---- disc games: each a zip in the system folder holding its tracks (.bin / .iso), as the disc build keeps them
$script:BuiltDiscs = @($DiscSystems | Where-Object { Test-Path -LiteralPath (Join-Path (Join-Path $CuratedRoot $_.Folder) '_cleanup report.csv') })
$script:Discs = $null; $script:DiscIdx = $null; $script:DiscGames = $null
# Every .bin / .iso / .img track in your disc collection's zips (by the zips' own lists: nothing is unpacked)
function Get-DiscBases {
    if ($null -eq $script:Discs) {
        $list = New-Object System.Collections.Generic.List[object]
        foreach ($s in $script:BuiltDiscs) {
            $folder = Join-Path $CuratedRoot $s.Folder
            $ours = Get-HackFiles $folder
            foreach ($n in (Sort-Ordinal @(Get-ChildItem -LiteralPath $folder -File -Force | ForEach-Object Name))) {
                if ($n.StartsWith('_') -or $ours.Contains($n.ToLowerInvariant()) -or $n -notmatch '\.zip$') { continue }
                $p = Join-Path $folder $n
                try { $es = [RomHack]::ZipEntries($p) } catch { continue }
                for ($i = 0; $i -lt $es.Count; $i++) {
                    if ($es[$i][0] -match $DiscExtRx) {
                        $list.Add(@{ System = $s.Name; Path = $p; Entry = $i; Inner = (Get-Leaf $es[$i][0]); Size = [long]$es[$i][1]; Crc = "$($es[$i][2])".ToLowerInvariant()
                                     NoIntro = (Get-Stem $n); Where = 'your collection'; Disc = $true })
                    }
                }
            }
        }
        $script:Discs = $list
    }
    return , $script:Discs
}
# The Redump databases' tracks: by CRC32 / MD5 / SHA-1 and 'name:<track file>', and each game's tracks
function Get-DiscIndex {
    if ($null -eq $script:DiscIdx) {
        $by = New-Object 'System.Collections.Generic.Dictionary[string,string[]]'
        $games = New-Object 'System.Collections.Generic.Dictionary[string,System.Collections.Generic.List[string[]]]'
        foreach ($s in $script:BuiltDiscs) {
            $file = Get-ChildItem $DatDir -Filter "pc - *$($s.Dat)*" -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -First 1
            if (-not $file) { continue }
            try { [RomPatch3]::AddDiscDat($by, $games, $file.FullName, $s.Name) } catch { Write-Warning "Could not read database $($file.FullName): $(Get-InnerMessage $_)" }
        }
        $script:DiscIdx = $by; $script:DiscGames = $games
    }
    return , $script:DiscIdx
}
function ConvertTo-DiscDat ($E) { if ($E) { @{ System = $E[0]; Game = $E[1]; Name = $E[2]; Crc = $E[3]; Size = [long]$E[4] } } else { $null } }
function Get-DiscDat ([string]$Key) { $e = $null; if ($Key -and (Get-DiscIndex).TryGetValue($Key, [ref]$e)) { return ConvertTo-DiscDat $e }; return $null }
function Get-DiscGame ([string]$Name) {
    [void](Get-DiscIndex); $l = $null
    if ($script:DiscGames.TryGetValue('game:' + $Name.ToLowerInvariant(), [ref]$l)) { return , @(foreach ($e in $l) { ConvertTo-DiscDat $e }) }
    return $null
}
function Get-OwnDisc ($ByCrc, $E) { if ($E -and $E.Crc -and $ByCrc.ContainsKey($E.Crc)) { return $ByCrc[$E.Crc] }; return $null }
function Test-PpfHead ($C, $P) { [RomPatch2]::PpfTest($P, (Read-BaseHead $C ($P.BlockAt + 1024)), $true) }
# A disc track to patch: by the checksum in the patch, the readme's checksums or Redump names, the file name an xdelta patch
# keeps, or the PPF patch's own check. @{C; Dat; How; Status (when none)}
function Find-DiscBase ([string]$Fmt, $Info, [string]$Text) {
    $none = @{ C = $null; Dat = $null; How = ''; Status = '' }
    if (-not $script:BuiltDiscs.Count) { return $none }
    $byCrc = @{}
    foreach ($c in (Get-DiscBases)) { if ($c.Crc -and -not $byCrc.ContainsKey($c.Crc)) { $byCrc[$c.Crc] = $c } }
    $named = $null; $namedHow = ''
    $p = $Info.P
    $test = $Fmt -eq 'PPF' -and $null -ne $p -and $null -ne $p.Block
    if ($Fmt -in 'UPS', 'BPS') {
        $k = Format-Crc $Info.SrcCrc
        $c = $byCrc[$k]
        if ($c -and $c.Size -eq $Info.SrcSize) { return @{ C = $c; Dat = (Get-DiscDat $k); How = 'the checksum in the patch'; Status = '' } }
        $named = Get-DiscDat $k; $namedHow = 'the checksum in the patch'
    }
    if ($Fmt -eq 'RUP') {
        foreach ($f in $Info.Rup.Files) {
            $e = Get-DiscDat $f.SrcMd5; $c = Get-OwnDisc $byCrc $e
            if ($c) { return @{ C = $c; Dat = $e; How = 'the checksum in the patch'; Status = '' } }
            if (-not $named) { $named = $e }
            if (-not $namedHow -and $e) { $namedHow = 'the checksum in the patch' }
        }
    }
    $h = Get-TextHashes $Text
    foreach ($x in @(Sort-Ordinal $h.Crcs)) { if ($x -and $byCrc.ContainsKey($x)) { return @{ C = $byCrc[$x]; Dat = (Get-DiscDat $x); How = 'the checksum in its readme'; Status = '' } } }
    if ($h.Crcs.Count -or $h.Md5s.Count -or $h.Sha1s.Count) {
        foreach ($x in @(Sort-Ordinal $h.Md5s) + @(Sort-Ordinal $h.Sha1s) + @(Sort-Ordinal $h.Crcs)) {
            if (-not $x) { continue }
            $e = Get-DiscDat $x; $c = Get-OwnDisc $byCrc $e
            if ($c) { return @{ C = $c; Dat = $e; How = 'the checksum in its readme'; Status = '' } }
            if ($e -and -not $named) { $named = $e; $namedHow = 'the checksum in its readme' }
        }
    }
    foreach ($tries in (Get-ReadmeNames $Text)) {
        $tracks = $null
        foreach ($n in $tries) { $tracks = Get-DiscGame $n; if ($tracks) { break } }
        if (-not $tracks) { continue }
        $have = @(foreach ($t in $tracks) { $c = Get-OwnDisc $byCrc $t; if ($c -and (-not $test -or (Test-PpfHead $c $p))) { @{ T = $t; C = $c } } })
        if ($have.Count) {
            $best = $have[0]; foreach ($x in $have) { if ($x.T.Size -gt $best.T.Size) { $best = $x } }   # the data track, the one patches change
            return @{ C = $best.C; Dat = $best.T; How = 'the game named in its readme'; Status = '' }
        }
        if (-not $named) { $named = $tracks[0]; foreach ($t in $tracks) { if ($t.Size -gt $named.Size) { $named = $t } }; $namedHow = 'the game named in its readme' }
    }
    if ($Fmt -eq 'xdelta' -and $Info.SrcName) {
        $n = $Info.SrcName.ToLowerInvariant()
        $e = Get-DiscDat ('name:' + $n)
        $c = Get-OwnDisc $byCrc $e
        if (-not $c) { foreach ($x in (Get-DiscBases)) { if ($x.Inner.ToLowerInvariant() -eq $n) { $c = $x; break } } }
        if ($c) { return @{ C = $c; Dat = $(if ($e) { $e } else { Get-DiscDat $c.Crc }); How = 'the file name in the patch'; Status = '' } }
        if ($e -and -not $named) { $named = $e; $namedHow = 'the file name in the patch' }
    }
    if ($test) {
        $size = $Info.SrcSize
        foreach ($c in (Get-DiscBases)) {
            if ($size -and $c.Size -ne $size) { continue }
            try { if (Test-PpfHead $c $p) { return @{ C = $c; Dat = (Get-DiscDat $c.Crc); How = 'the check in the patch'; Status = '' } } } catch { continue }
        }
    }
    if ($named) { return @{ C = $null; Dat = $named; How = $namedHow; Status = "needs $($named.Game) (named by $namedHow; not in your disc collection as a .bin or .iso in a zip: games kept as .chd or .cso can't be patched)" } }
    return $none
}
# A plan row for a disc game's patch. The disc is patched when it is added (it can be gigabytes), so only what can be
# checked without unpacking it is checked here: the track's CRC32 (UPS, BPS) and PPF's block.
function New-DiscPlan ($Row, $Cand, $Dat, [string]$How, $Info) {
    $fmt = $Info.Format
    $Row.System = $Cand.System
    $Row.Base = "$($Cand.Path)|$($Cand.Entry)"
    $Row.BaseName = if ($Dat -and $Dat.Game) { $Dat.Game } else { $Cand.NoIntro }
    $wrong = "$($Row.BaseName) is not the game the patch was made for (checksum)"
    if ($fmt -in 'APS', 'APS-N64') { $Row.Status = 'not used: APS patches are for cartridge games'; return $Row }
    if ($Streamed -notcontains $fmt -and $Cand.Size -gt $DiscMem) { $Row.Status = "not used: $($Cand.Inner) is too big to patch with a $fmt patch ($(([double]$Cand.Size / 1MB).ToString('N0', $Inv)) MB)"; return $Row }
    if ($fmt -in 'UPS', 'BPS' -and ($Cand.Crc -ne (Format-Crc $Info.SrcCrc) -or $Cand.Size -ne $Info.SrcSize)) { $Row.Status = "not used: $wrong"; return $Row }
    if ($fmt -eq 'PPF' -and $null -ne $Info.P.Block) {
        if (($Info.SrcSize -and $Cand.Size -ne $Info.SrcSize) -or -not (Test-PpfHead $Cand $Info.P)) { $Row.Status = "not used: $wrong"; return $Row }
    }
    if ($fmt -eq 'xdelta' -and $Info.SrcMin -gt $Cand.Size) { $Row.Status = "not used: $($Row.BaseName) is not the game the patch was made for (it is too small)"; return $Row }
    $checked = $fmt -in 'UPS', 'BPS', 'RUP' -or ($fmt -eq 'xdelta' -and $Info.Checked) -or ($fmt -eq 'PPF' -and $null -ne $Info.P.Block)
    $Row.Output = (Get-OutName $Row.Title $Row.Version) + '.zip'
    $Row.Form = ''
    $Row._Disc = @{ Cand = $Cand; Info = $Info }
    $Row._PatchCrc = [RomHack]::Crc($Info.Data); $Row._BaseCrc = if ($Cand.Crc) { [Convert]::ToUInt32($Cand.Crc, 16) } else { [uint32]0 }
    $nocheck = if ($fmt -in 'IPS', 'IPS32') { 'IPS patches hold no checksums' } else { "this $fmt patch holds no checksums" }
    $Row.Status = "ready (disc game: $($Cand.Inner) is patched when it is added" + $(if ($checked) { '' } else { "; base from $How; $nocheck, so check the game plays" }) + ')'
    $Row.Use = '1'
    return $Row
}
# An MSU-1 hack's audio beside its patch (in its folder or the folders in it): @{Msu (the .msu file or $null); Tracks (@{N; F})},
# or $null. Tracks named like the .msu file (or the patch) come first.
function Get-MsuFiles ($Item) {
    $d = if ($Item.Dir) { $Item.Dir } else { Split-Path $Item.File }
    $found = New-Object System.Collections.Generic.List[string]
    try {
        foreach ($n in (Sort-Ordinal @(Get-ChildItem -LiteralPath $d -Force -ErrorAction Stop | ForEach-Object Name))) {
            $p = Join-Path $d $n
            if (Test-Path -LiteralPath $p -PathType Container) {
                foreach ($f in (Sort-Ordinal @(Get-ChildItem -LiteralPath $p -Force -ErrorAction SilentlyContinue | ForEach-Object Name))) { if ($f -match $MsuExtRx) { $found.Add((Join-Path $p $f)) } }
            } elseif ($n -match $MsuExtRx) { $found.Add($p) }
        }
    } catch { return $null }
    $msus = @($found | Where-Object { $_ -match '\.msu$' })
    $pcms = @(foreach ($f in $found) { $m = [regex]::Match((Get-Leaf $f), '-(\d+)\.pcm$', $IC); if ($m.Success) { @{ N = [int]$m.Groups[1].Value; F = $f; Pre = (Get-Leaf $f).Substring(0, $m.Index).ToLowerInvariant() } } })
    if (-not $pcms.Count) { return $null }   # (a .msu alone is data for a video hack: still needs its tracks)
    $stem = (Get-Stem (Get-Leaf $Item.File)).ToLowerInvariant()
    $msu = if ($msus.Count) { @(Sort-ByKey $msus { "$([int]((Get-Stem (Get-Leaf $_)).ToLowerInvariant() -ne $stem))|$($_.ToLowerInvariant())" })[0] } else { $null }
    $prefix = if ($msu) { (Get-Stem (Get-Leaf $msu)).ToLowerInvariant() } else { $stem }
    $tracks = @{}
    foreach ($x in @(Sort-ByKey $pcms { "$([int]($_.Pre -ne $prefix))|$($_.F.ToLowerInvariant())" })) { if (-not $tracks.ContainsKey($x.N)) { $tracks[$x.N] = $x.F } }
    return @{ Msu = $msu; Tracks = @(foreach ($k in ($tracks.Keys | Sort-Object)) { @{ N = $k; F = $tracks[$k] } }) }
}
# The No-Intro entry a game's data is, trying it without a copier / iNES / Lynx header and in .z64 order too
function Get-IdentifiedEntry ([byte[]]$Data) {
    $tries = @(, $Data)
    $magic = if ($Data.Length -ge 4) { [Text.Encoding]::ASCII.GetString($Data, 0, 4) } else { '' }
    if ($magic -eq "NES$([char]0x1A)") { $tries += , [RomHack]::Slice($Data, 16, $Data.Length - 16) }
    if ($magic -eq 'LYNX') { $tries += , [RomHack]::Slice($Data, 64, $Data.Length - 64) }
    if ($Data.Length % 1024 -eq 512) { $tries += , [RomHack]::Slice($Data, 512, $Data.Length - 512) }
    if ($Data.Length -ge 4096 -and $Data[0] -in 0x37, 0x40) { $tries += , [RomHack]::ToZ64($Data) }
    foreach ($t in $tries) { $e = Get-Dat (Format-Crc ([RomHack]::Crc($t))); if ($e) { return $e } }
    return $null
}
# A base you named: 'file', 'file.zip|entry', or a game name in your collection
function Resolve-ChosenBase ([string]$BaseText, [string]$Sys) {
    $p, $entry = $BaseText -split '\|', 2
    $dsys = if ($Sys -and $DiscOf.ContainsKey($Sys)) { $Sys } else { $null }
    if ($p -and (Test-Path -LiteralPath $p -PathType Leaf) -and -not $dsys) { foreach ($s in $DiscSystems) { if (-not $dsys -and (Test-Under $p (Join-Path $CuratedRoot $s.Folder))) { $dsys = $s.Name } } }
    if ($p -and (Test-Path -LiteralPath $p -PathType Leaf) -and $dsys) {
        if ($p -notmatch '\.zip$') { throw "$(Get-Leaf $p): a disc game is patched from its zip (.chd and .cso games can't be patched)" }
        $es = [RomHack]::ZipEntries($p); $best = -1
        for ($i = 0; $i -lt $es.Count; $i++) {
            if ($es[$i][0] -match $DiscExtRx -and (-not $entry -or $i -eq [int]$entry) -and ($best -lt 0 -or [long]$es[$i][1] -gt [long]$es[$best][1])) { $best = $i }
        }
        if ($best -lt 0) { throw "$(Get-Leaf $p) holds no .bin, .iso or .img track to patch" }
        return @{ System = $dsys; Path = $p; Entry = $best; Inner = (Get-Leaf $es[$best][0]); Size = [long]$es[$best][1]; Crc = "$($es[$best][2])".ToLowerInvariant()
                  NoIntro = (Get-Stem (Get-Leaf $p)); Where = 'the base you chose'; Disc = $true }
    }
    if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) {
        $sysname = $Sys
        foreach ($s in $HackSystems) { if (-not $sysname -and (Test-Under $p (Join-Path $CuratedRoot $s.Folder))) { $sysname = $s.Name } }
        $cs = @(Get-BaseEntries $(if ($sysname) { $sysname } else { 'NES' }) $p 'the base you chose')
        if (-not $cs.Count) { return $null }
        $c = $cs[0]
        if ($entry -and $p -match '\.zip$') { $es = [RomHack]::ZipEntries($p); $i = [int]$entry; $c.Entry = $i; $c.Inner = Get-Leaf $es[$i][0]; $c.Size = [long]$es[$i][1]; $c.Crc = $es[$i][2] }
        if (-not $sysname) {
            $e = Get-IdentifiedEntry (Read-Base $c)
            if (-not $e) { throw "which system is $(Get-Leaf $p) for? The databases do not know it (-System: one of $((Sort-Ordinal @($HackSystems | ForEach-Object Name)) -join ' '))" }
            $sysname = $e.System; $c.NoIntro = $e.Name
        }
        $c.System = $sysname
        foreach ($k in (Get-CollectionBases)) { if ($k.Path.ToLowerInvariant() -eq $p.ToLowerInvariant() -and $k.NoIntro) { $c.NoIntro = $k.NoIntro } }
        return $c
    }
    foreach ($c in (Get-CollectionBases)) {
        if (($c.NoIntro.ToLowerInvariant() -eq $BaseText.ToLowerInvariant() -or (Get-Stem (Get-Leaf $c.Path)).ToLowerInvariant() -eq $BaseText.ToLowerInvariant()) -and (-not $Sys -or $c.System -eq $Sys)) { return $c }
    }
    $best = $null
    foreach ($c in (Get-DiscBases)) { if ($c.NoIntro.ToLowerInvariant() -eq $BaseText.ToLowerInvariant() -and (-not $Sys -or $c.System -eq $Sys) -and (-not $best -or $c.Size -gt $best.Size)) { $best = $c } }
    return $best
}

# ------------------------------------------------------------------ the hacks record
function Read-Hacks ([string]$Folder) { $p = Join-Path $Folder $HacksFile; if (Test-Path -LiteralPath $p) { @(Import-Csv -LiteralPath $p) } else { @() } }
function Get-HackFiles ([string]$Folder) {
    $set = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($r in (Read-Hacks $Folder)) { if ($r.File) { [void]$set.Add($r.File.ToLowerInvariant()) } }
    return , $set
}
function Write-HackRecord ([string]$Folder, $Row) {
    $rows = @(Read-Hacks $Folder | Where-Object { "$($_.File)".ToLowerInvariant() -ne $Row.File.ToLowerInvariant() }) + @([pscustomobject]$Row)
    Sort-ByKey $rows { "$($_.File)".ToLowerInvariant() } | Select-Object $HackColumns | Export-Csv -LiteralPath (Join-Path $Folder $HacksFile) -NoTypeInformation -Encoding UTF8
}

# ------------------------------------------------------------------ one patch
function Read-PatchInfo ([string]$PatchPath) {
    if ((Get-Item -LiteralPath $PatchPath).Length -gt $MaxPatch) { throw (New-Object PatchError 'too big to be a patch') }
    $d = [IO.File]::ReadAllBytes($PatchPath)
    $fmt = [RomHack]::PatchFormat($d)
    if (-not $fmt) { throw (New-Object PatchError 'not a patch file this tool knows') }
    $info = @{ Format = $fmt; Data = $d; Meta = ''; Notes = $null }
    if ($fmt -in 'IPS', 'IPS32') {
        $notes = $null; [void][RomHack]::ApplyIps((New-Object byte[] 0), $d, [ref]$notes, $true)
        if ($notes) { try { $info.Notes = $notes | ConvertFrom-Json } catch { } }
    } elseif ($fmt -eq 'UPS') {
        $u = [RomHack]::UpsInfo($d); $info.SrcSize = $u[0]; $info.DstSize = $u[1]; $info.SrcCrc = [uint32]$u[2]; $info.DstCrc = [uint32]$u[3]
    } elseif ($fmt -eq 'BPS') {
        $meta = ''; $u = [RomHack]::BpsInfo($d, [ref]$meta); $info.SrcSize = $u[0]; $info.DstSize = $u[1]; $info.SrcCrc = [uint32]$u[2]; $info.DstCrc = [uint32]$u[3]; $info.Meta = $meta
    } elseif ($fmt -eq 'xdelta') {
        $p = [RomPatch2]::VcdiffInfo($d); $info.P = $p; $info.Secondary = $p.Secondary; $info.SrcName = $p.SrcName; $info.SrcMin = $p.SrcMin; $info.Checked = $p.Checked
    } elseif ($fmt -eq 'APS') {
        $p = [RomPatch2]::ApsGbaInfo($d); $info.P = $p; $info.SrcSize = $p.SrcSize
        $info.Test = { param($x) [RomPatch2]::ApsGbaTest($p, $x) }.GetNewClosure()
    } elseif ($fmt -eq 'APS-N64') {
        $p = [RomPatch2]::ApsN64Info($d); $info.P = $p
        if ($p.N64) { $info.Test = { param($x) [RomPatch2]::ApsN64Test($p, $x) }.GetNewClosure() }
    } elseif ($fmt -eq 'PPF') {
        $p = [RomPatch2]::PpfInfo($d); $info.P = $p; $info.SrcSize = if ($p.SrcSize -ge 0) { $p.SrcSize } else { $null }
        if ($p.Block) { $info.Test = { param($x) [RomPatch2]::PpfTest($p, $x, $false) }.GetNewClosure() }
    } elseif ($fmt -eq 'RUP') {
        $r = [RomPatch3]::ReadRup($d); $info.Rup = $r; $info.RupVersion = $r.Version
        if ($r.Title) { $info.Notes = @{ title = $r.Title } }
        $info.RupMd5s = New-Object 'System.Collections.Generic.HashSet[string]'; foreach ($f in $r.Files) { [void]$info.RupMd5s.Add($f.SrcMd5) }
    } elseif ($fmt -eq 'bsdiff') {
        $b = [RomPatch3]::BsdiffInfo($d); $info.DstSize = $b[2]
    }
    return $info
}
function Get-OutName ([string]$T, [string]$V) { Get-SafeName "$T$(if ($V) { " (v$V)" }) (Hack)" }

# What to do with one patch: a plan row (see $PlanColumns), with _Data (the patched game) when it can be made
function New-HackPlan ($Item, [string]$BaseText = '', [string]$Sys = '', [string]$T = '', $V = $null, [string]$FormWanted = '') {
    $row = [ordered]@{ Id = ''; Use = '0'; Title = ''; Version = ''; System = $Sys; Base = ''; BaseName = ''; Form = ''; Format = ''; Status = ''; Output = ''
                       Patch = $Item.Show; PatchFile = $Item.File; Readme = '' }
    $text = if ($Item.ContainsKey('Text')) { $Item.Text } else { Get-Readmes $Item }
    $row.Readme = if ($text) { 'yes' } else { '' }
    try { $info = Read-PatchInfo $Item.File } catch { $row.Status = "not used: $(Get-InnerMessage $_)"; return $row }
    $fmt = $info.Format; $row.Format = $fmt
    $tt, $vv = Get-HackTitle $Item $text $info.Notes $info.Meta
    if ($fmt -eq 'RUP' -and -not $vv -and $info.RupVersion) { $vv = [regex]::Replace($info.RupVersion, '^v(er(sion)?)?\.?\s*', '', $IC) }
    $row.Title = if ($T) { $T } else { $tt }
    $row.Version = if ($null -ne $V) { $V } else { $vv }
    if ($Supported -notcontains $fmt) { $row.Status = "not supported yet: $(if ($Later[$fmt]) { $Later[$fmt] } else { $fmt }) patch"; return $row }
    if ($fmt -eq 'xdelta' -and $info.Secondary -notin -1, 2) {
        $row.Status = "not supported yet: xdelta patch compressed with $(switch ($info.Secondary) { 1 { 'DJW' } 16 { 'FGK' } default { 'an unknown method' } })"; return $row
    }
    $hint = Get-HeaderHint (Get-Stem (Get-Leaf $Item.File))
    if (-not $hint) { $hint = Get-HeaderHint $Item.Container }
    if (-not $hint) { $hint = Get-HeaderHint $text }

    # the base
    $cand = $null; $form = ''; $data = $null; $dat = $null; $how = ''
    $miss = $null   # (system, base name, status) when no cartridge game is it
    if ($BaseText) {
        try { $cand = Resolve-ChosenBase $BaseText $Sys }
        catch { $row.Status = "not used: $($_.Exception.Message)"; return $row }   # (one hack's problem: the others still go)
        if (-not $cand) { $row.Status = "base not usable: $BaseText"; return $row }
        if ($cand.Disc) { return New-DiscPlan $row $cand $null 'the base you chose' $info }
        $data = Read-Base $cand; $form = $FormWanted; $how = 'the base you chose'
    } elseif ($fmt -in 'UPS', 'BPS') {
        $r = Find-BaseByCrc $info.SrcCrc $info.SrcSize
        $cand = $r.C; $form = $r.Form; $data = $r.Data; $dat = $r.Dat; $how = 'the checksum in the patch'
        if (-not $cand) {
            $miss = @($(if ($dat) { $dat.System } else { '' }), $(if ($dat) { $dat.Name } else { '' }), $(if ($dat) { "needs $($dat.Name) (not in your collection, acquired folders or sets)" } else {
                "needs the game it was made for: a $(([long]$info.SrcSize).ToString('N0', $Inv))-byte ROM with CRC32 $($info.SrcCrc.ToString('X8')), which none of your folders has (choose its base)" }))
        }
    } elseif ($fmt -eq 'RUP') {
        $r = Find-BaseByMd5 $info.Rup.Files
        $cand = $r.C; $form = $r.Form; $data = $r.Data; $dat = $r.Dat; $how = 'the checksum in the patch'
        if (-not $cand) {
            $f = $info.Rup.Files[0]
            $miss = @($(if ($dat) { $dat.System } else { '' }), $(if ($dat) { $dat.Name } else { '' }), $(if ($dat) { "needs $($dat.Name) (not in your collection, acquired folders or sets)" } else {
                "needs the game it was made for: a $(([long]$f.SrcSize).ToString('N0', $Inv))-byte ROM with MD5 $($f.SrcMd5), which none of your folders has (choose its base)" }))
        }
    } elseif ($fmt -notin 'IPS', 'IPS32') {
        $r = Find-HackBase $fmt $info $text
        $cand = $r.C; $form = $r.Form; $data = $r.Data; $dat = $r.Dat; $how = $r.How
        if (-not $cand) { $miss = @($(if ($dat) { $dat.System } else { '' }), $(if ($dat) { $dat.Name } else { '' }), $r.Status) }
    } else {
        $r = Find-BaseByReadme $text
        $cand = $r.C; $form = $r.Form; $data = $r.Data; $dat = $r.Dat; $how = $r.How
        if (-not $cand) {
            $miss = @($(if ($dat) { $dat.System } else { '' }), $(if ($dat) { $dat.Name } else { '' }), $(if ($dat) { "needs $($dat.Name) (named by $how; not in your collection, acquired folders or sets)" } else {
                'choose its base: an IPS patch holds no checksums and its readme names no game this tool knows' }))
        }
    }
    if ($miss) {
        # not a cartridge game you have: a disc game?
        $dr = if ($fmt -notin 'APS', 'APS-N64') { Find-DiscBase $fmt $info $text } else { @{ C = $null; Dat = $null } }
        if ($dr.C) { return New-DiscPlan $row $dr.C $dr.Dat $dr.How $info }
        if ($dr.Dat -and -not $miss[1]) { $miss = @($dr.Dat.System, $dr.Dat.Game, $dr.Status) }
        $row.System = $miss[0]; $row.BaseName = $miss[1]; $row.Status = $miss[2]
        return $row
    }
    $sysname = $cand.System
    $row.System = $sysname
    $row.Base = $cand.Path + $(if ($null -ne $cand.Entry) { "|$($cand.Entry)" } else { '' })
    $row.BaseName = if ($dat -and $dat.System -eq $sysname -and $dat.Name) { $dat.Name } elseif ($cand.NoIntro) { $cand.NoIntro } else { Get-Stem $cand.Inner }
    $kind = $SystemOf[$sysname].Kind

    # apply
    $fs = if ($kind -eq 'n64' -and $fmt -eq 'APS-N64') { Get-N64Forms $data } else { Get-Forms $kind $data }
    $test = $info.Test
    $checked = $fmt -in 'UPS', 'BPS', 'RUP' -or $null -ne $test -or ($fmt -eq 'xdelta' -and $info.Checked)
    $wrong = "$($row.BaseName) is not the game the patch was made for (checksum)"
    $out = $null
    try {
        if ($fmt -in 'UPS', 'BPS') {
            $pick = $null
            foreach ($f in $fs) { if ($f.Data.Length -eq $info.SrcSize -and [RomHack]::Crc($f.Data) -eq $info.SrcCrc) { $pick = $f; break } }
            if (-not $pick) { throw (New-Object PatchError $wrong) }
            $form = $pick.Form; $fd = $pick.Data
        } elseif ($fmt -eq 'RUP') {
            $pass = @($fs | Where-Object { $info.RupMd5s.Contains([RomHack]::Md5($_.Data)) })
            if (-not $pass.Count) { throw (New-Object PatchError $wrong) }
            $pick = @($pass | Where-Object { $_.Form -eq $FormWanted }) + $pass | Select-Object -First 1
            $form = $pick.Form; $fd = $pick.Data
        } elseif ($test) {
            $pass = @($fs | Where-Object { & $test $_.Data })
            if (-not $pass.Count) { throw (New-Object PatchError $wrong) }
            $pick = @($pass | Where-Object { $_.Form -eq $FormWanted }) + $pass | Select-Object -First 1
            $form = $pick.Form; $fd = $pick.Data
        } elseif ($fmt -eq 'xdelta' -and $checked) {
            # xdelta checks what it writes: the form of the base that patches without a checksum error is the one
            $order = @($fs | Where-Object { $_.Form -eq $FormWanted }) + @($fs | Where-Object { $_.Form -ne $FormWanted -and $_.Form -eq 'as-is' }) + @($fs | Where-Object { $_.Form -ne $FormWanted -and $_.Form -ne 'as-is' })
            foreach ($f in $order) {
                if ($f.Data.Length -lt $info.SrcMin) { continue }
                try { $out = Invoke-Patch $fmt $f.Data $info.Data; $form = $f.Form; $fd = $f.Data; break } catch { continue }
            }
            if ($null -eq $out) { throw (New-Object PatchError $wrong) }
        } else {
            if (-not $form -or -not (Get-Form $fs $form)) {
                $form = if ($fmt -in 'IPS', 'IPS32') { Get-IpsForm $kind $fs $hint } else {
                    $ok = @($fs | Where-Object { $_.Data.Length -ge [long]$info.SrcMin }); if ($ok.Count) { $ok[0].Form } else { 'as-is' } }
            }
            $fd = (Get-Form $fs $form).Data
        }
        if ($null -eq $out) { $out = Invoke-Patch $fmt $fd $info.Data }
    } catch { $row.Status = "not used: $(Get-InnerMessage $_)"; return $row }
    $ext = (Get-Ext $cand.Inner).ToLower()
    if (-not $ext) { $ext = if ($DefaultExt[$kind]) { $DefaultExt[$kind] } elseif ($SystemOf[$sysname].Ext) { $SystemOf[$sysname].Ext } else { '.bin' } }
    $done = Complete-Patched $kind $form $data $out $ext
    $out = $done.Data; $ext = $done.Ext
    $note = ''
    if ($fmt -in 'IPS', 'IPS32' -and $kind -eq 'snes' -and -not [RomHack]::SnesHeader($out)) { $note = 'the patched game has no valid SNES header: check the base and header (see the readme)' }
    $row.Output = (Get-OutName $row.Title $row.Version) + $ext
    $row.Form = $form
    $msu = if ($kind -eq 'snes') { Get-MsuFiles $Item } else { $null }
    $msuNote = ''
    if ($msu) {
        $row._Msu = $msu
        $msuNote = "MSU-1 audio: $($msu.Tracks.Count) .pcm track$(if ($msu.Tracks.Count -ne 1) { 's' })$(if (-not $msu.Msu) { ' (no .msu file: an empty one is made)' }); goes in its own folder, SNES\$(Get-Stem $row.Output)"
    }
    $row._Data = $out; $row._Ext = $ext; $row._Crc = [RomHack]::Crc($out); $row._PatchCrc = [RomHack]::Crc($info.Data); $row._BaseCrc = [RomHack]::Crc($data); $row._Note = $note
    $nocheck = if ($fmt -in 'IPS', 'IPS32') { 'IPS patches hold no checksums' } else { "this $($fmt -replace '-N64', '') patch holds no checksums" }
    $row.Status = 'ready' + $(if ($checked) { '' } else { " (base from $how; $nocheck, so check the game plays)" }) +
                  $(if ($form -ne 'as-is') { " ($form copy of the base)" } else { '' }) + $(if ($note) { "; $note" } else { '' }) + $(if ($msuNote) { "; $msuNote" } else { '' })
    $row.Use = '1'
    return $row
}

function New-HackRecord ($Row, [string]$File, [string]$BaseCrc, [string]$Crc) {
    [ordered]@{ File = $File; Title = $Row.Title; Version = $Row.Version; Base = $Row.BaseName; BaseCrc = $BaseCrc; Patch = $Row.Patch; Format = $Row.Format
                PatchCrc = (Format-Crc $Row._PatchCrc); Crc = $Crc; Added = (Get-Date -Format 'yyyy-MM-dd') }
}
# Writes a planned hack into its system folder and records it. Returns what happened.
function Save-Hack ($Row) {
    if ($Row.Contains('_Msu')) { return Save-MsuHack $Row }
    $folder = Join-Path $CuratedRoot $SystemOf[$Row.System].Folder
    $stem = Get-Stem $Row.Output
    $file = Join-Path $folder ($stem + $(if ($NoZip) { $Row._Ext } else { '.zip' }))
    $mine = Get-HackFiles $folder
    if (Test-Path -LiteralPath $file) {
        if (-not $mine.Contains((Get-Leaf $file).ToLowerInvariant())) { return "skipped: $(Get-Leaf $file) is already in $folder and is not a hack this tool added" }
        if (-not $Replace) { return "already there: $(Get-Leaf $file) (-Replace to make it again)" }
    }
    $tmp = "$file.tmp"
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
    if ($NoZip) { [IO.File]::WriteAllBytes($tmp, $Row._Data) } else { [RomHack]::WriteZip($tmp, $stem + $Row._Ext, $Row._Data) }
    if (Test-Path -LiteralPath $file) { Remove-CollectionFile $file }
    Move-Item -LiteralPath $tmp -Destination $file -Force
    Write-HackRecord $folder (New-HackRecord $Row (Get-Leaf $file) (Format-Crc $Row._BaseCrc) (Format-Crc $Row._Crc))
    return "added: $(Join-Path $SystemOf[$Row.System].Folder (Get-Leaf $file))"
}
# An MSU-1 hack: its own folder in the SNES folder, holding the game (not zipped: the emulator looks for the audio beside it),
# its .msu file and its .pcm tracks, all named like the game
function Save-MsuHack ($Row) {
    $folder = Join-Path $CuratedRoot $SystemOf[$Row.System].Folder
    $stem = Get-Stem $Row.Output
    $sub = Join-Path $folder $stem
    $rel = "$stem/$stem$($Row._Ext)"
    if (Test-Path -LiteralPath $sub) {
        if (-not (Get-HackFiles $folder).Contains($rel.ToLowerInvariant())) { return "skipped: $stem is already in $folder and is not a hack this tool added" }
        if (-not $Replace) { return "already there: $stem\ (-Replace to make it again)" }
    }
    $tmp = "$sub.tmp"
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    [void](New-Item -ItemType Directory -Force -Path $tmp)
    [IO.File]::WriteAllBytes((Join-Path $tmp "$stem$($Row._Ext)"), $Row._Data)
    $msu = $Row._Msu
    if ($msu.Msu) { [IO.File]::Copy($msu.Msu, (Join-Path $tmp "$stem.msu")) }
    else { [IO.File]::WriteAllBytes((Join-Path $tmp "$stem.msu"), (New-Object byte[] 0)) }   # empty: it tells the emulator the game has MSU-1 audio
    foreach ($t in $msu.Tracks) { [IO.File]::Copy($t.F, (Join-Path $tmp "$stem-$($t.N).pcm")) }
    if (Test-Path -LiteralPath $sub) { [RomRewind]::RemoveTree($sub) }
    Move-Item -LiteralPath $tmp -Destination $sub
    Write-HackRecord $folder (New-HackRecord $Row $rel (Format-Crc $Row._BaseCrc) (Format-Crc $Row._Crc))
    return "added: $(Join-Path $SystemOf[$Row.System].Folder $stem)\ (the game, its .msu file and $($msu.Tracks.Count) .pcm tracks)"
}
# Patches one track of a disc into a file: PPF and IPS write into a copy of the track, xdelta reads the track and writes the
# new one window by window; the other formats are patched in memory
function Invoke-DiscPatch ($R, [string]$Out, [string]$Src) {
    $c = $R._Disc.Cand; $info = $R._Disc.Info; $fmt = $info.Format; $d = $info.Data
    if ($fmt -in 'PPF', 'IPS', 'IPS32') {
        [RomPatch3]::ExtractEntry($c.Path, $c.Entry, $Out)
        if ($fmt -eq 'PPF') { [RomPatch3]::PpfInPlace($Out, $d, $info.P) } else { [RomPatch3]::IpsInPlace($Out, $d) }
    } elseif ($fmt -eq 'xdelta') {
        [RomPatch3]::ExtractEntry($c.Path, $c.Entry, $Src)
        try { [void][RomPatch2]::ApplyVcdiffFile($Src, $d, $Out) } finally { if (Test-Path -LiteralPath $Src) { Remove-Item -LiteralPath $Src -Force } }
    } else {
        [IO.File]::WriteAllBytes($Out, (Invoke-Patch $fmt (Read-Base $c) $d))
    }
}
# A disc hack: a copy of the base's zip with its patched tracks, its files (and the names in its .cue / .gdi / .m3u) renamed
# after the hack. Group: the plan rows for one hack (one per disc it patches).
function Save-DiscHack ($Group) {
    $r0 = $Group[0]; $base = $r0._Disc.Cand
    $folder = Join-Path $CuratedRoot $DiscOf[$r0.System].Folder
    $stem = Get-Stem $r0.Output
    $file = Join-Path $folder "$stem.zip"
    foreach ($r in $Group) { if ($r._Disc.Cand.Path -ne $base.Path) { return 'not used: its patches are for different games' } }
    if (Test-Path -LiteralPath $file) {
        if (-not (Get-HackFiles $folder).Contains((Get-Leaf $file).ToLowerInvariant())) { return "skipped: $(Get-Leaf $file) is already in $folder and is not a hack this tool added" }
        if (-not $Replace) { return "already there: $(Get-Leaf $file) (-Replace to make it again)" }
    }
    $work = Join-Path $WorkRoot 'hacks-discs'
    [void](New-Item -ItemType Directory -Force -Path $work)
    $patched = New-Object 'System.Collections.Generic.Dictionary[int,string]'
    $crcs = New-Object System.Collections.Generic.List[string]
    $tmp = "$file.tmp"
    try {
        $n = 0
        foreach ($r in $Group) {
            $c = $r._Disc.Cand
            Write-Host "  Patching $($c.Inner) ($(([double]$c.Size / 1MB).ToString('N0', $Inv)) MB)..."
            $out = Join-Path $work "$n.bin"
            try { Invoke-DiscPatch $r $out (Join-Path $work "$n.src") } catch { if (Test-Path -LiteralPath $out) { Remove-Item -LiteralPath $out -Force }; throw }
            $patched[[int]$c.Entry] = $out; $crcs.Add((Format-Crc ([RomPatch3]::FileCrc($out)))); $n++
        }
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
        [RomPatch3]::RepackDisc($base.Path, $tmp, $base.NoIntro, $stem, $patched)
        if (Test-Path -LiteralPath $file) { Remove-CollectionFile $file }
        Move-Item -LiteralPath $tmp -Destination $file -Force
    } catch { return "not used: $(Get-InnerMessage $_)" }
    finally {
        foreach ($f in $patched.Values) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
        try { [IO.Directory]::Delete($work) } catch { }
    }
    $rec = New-HackRecord $r0 (Get-Leaf $file) (@($Group | ForEach-Object { Format-Crc $_._BaseCrc }) -join ' ') ($crcs -join ' ')
    if ($Group.Count -gt 1) {
        $rec.Patch = @($Group | ForEach-Object { $_.Patch }) -join ' + '
        $rec.Format = @($Group | ForEach-Object { $_.Format } | Select-Object -Unique) -join ' + '
        $rec.PatchCrc = @($Group | ForEach-Object { Format-Crc $_._PatchCrc }) -join ' '
    }
    Write-HackRecord $folder $rec
    return "added: $(Join-Path $DiscOf[$r0.System].Folder (Get-Leaf $file))"
}
# Patches in one download that are the same hack (headered and unheadered copies...): keep the best that works,
# a checked one (UPS, BPS) before an IPS, and one whose result has a valid header before one without
function Merge-SameHacks ($Rows) {
    $groups = [ordered]@{}
    # (a disc hack's patches, one per disc of the game, all go in one zip: copies only when for the same track)
    foreach ($r in $Rows) { if ($r.Use -eq '1') { $k = "$($r.System)|$($r.Output.ToLowerInvariant())|$(if ($r.Contains('_Disc')) { $r.Base.ToLowerInvariant() })"; if (-not $groups.Contains($k)) { $groups[$k] = New-Object System.Collections.Generic.List[object] }; $groups[$k].Add($r) } }
    foreach ($same in $groups.Values) {
        $best = @($same | Sort-Object { [int]($_.Format -in 'IPS', 'IPS32') }, { [int][bool]$_._Note }, { [int]"0$($_.Id)" })[0]
        foreach ($r in $same) { if (-not [object]::ReferenceEquals($r, $best)) { $r.Use = '0'; $r.Status = "not used: another copy of $($best.Patch) (the same hack)" } }
    }
}
function Show-HackRows ($Rows) {
    foreach ($r in $Rows) {
        $where = if ($r.System) { "$($r.System): " } else { '' }
        Write-Host "  $($r.Patch)"
        Write-Host "    $(if ($r.Format) { $r.Format } else { '?' }) -> $where$(if ($r.Output) { $r.Output } else { $r.Title })$(if ($r.BaseName) { "  [base: $($r.BaseName)]" })"
        Write-Host "    $($r.Status)"
    }
}
function Write-PlanFile ($Rows, [string]$File) {
    [void](New-Item -ItemType Directory -Force -Path (Split-Path $File))
    $Rows | ForEach-Object { $o = [ordered]@{}; foreach ($c in $PlanColumns) { $o[$c] = $_[$c] }; [pscustomobject]$o } | Export-Csv -LiteralPath $File -NoTypeInformation -Encoding UTF8
}
function Complete-Rows ($Rows) {
    $added = 0
    $discs = [ordered]@{}
    foreach ($r in $Rows) {
        if ($r.Use -eq '1' -and $r.Contains('_Data')) { $r.Status = Save-Hack $r; if ($r.Status.StartsWith('added')) { $added++ } }
        elseif ($r.Use -eq '1' -and $r.Contains('_Disc')) {
            $k = "$($r.System)|$($r.Output.ToLowerInvariant())|$($r._Disc.Cand.Path.ToLowerInvariant())"
            if (-not $discs.Contains($k)) { $discs[$k] = New-Object System.Collections.Generic.List[object] }
            $discs[$k].Add($r)
        }
    }
    foreach ($g in $discs.Values) { $st = Save-DiscHack $g; foreach ($r in $g) { $r.Status = $st }; if ($st.StartsWith('added')) { $added++ } }
    Show-HackRows $Rows
    Write-Host "`n$added hack$(if ($added -ne 1) { 's' }) added."
    $bad = @($Rows | Where-Object { $_.Use -eq '1' -and -not ($_.Status.StartsWith('added') -or $_.Status.StartsWith('already')) })
    if ($bad.Count) { exit 1 }
    exit 0
}

# ------------------------------------------------------------------ main
if (-not $PlanFile) { $PlanFile = Join-Path $ReportsHome 'hacks-plan.csv' }
if (-not $script:BuiltSystems.Count -and -not $script:BuiltDiscs.Count) { throw "No built system folders in ${CuratedRoot}: build the collection first (a hack goes in its system's folder)." }
Write-Host '##### ROM hacks'
if ($ApplyPlan) {
    $rows = New-Object System.Collections.Generic.List[object]
    foreach ($p in @((Import-AnyCsv $ApplyPlan).Rows)) {
        if ("$($p.Use)".Trim() -ne '1') { continue }
        $item = @{ File = $p.PatchFile; Show = $p.Patch; Dir = (Split-Path $p.PatchFile); Root = (Split-Path $p.PatchFile); Container = ''; Single = $true; Text = '' }
        if (-not (Test-Path -LiteralPath $item.File -PathType Leaf)) {
            $o = [ordered]@{}; foreach ($c in $PlanColumns) { $o[$c] = "$($p.$c)" }; $o.Status = 'not used: the patch is gone (scan again)'; $o.Use = '0'; $rows.Add($o); continue
        }
        $r = New-HackPlan $item "$($p.Base)" "$($p.System)" "$($p.Title)" "$($p.Version)" "$($p.Form)"
        $r.Id = "$($p.Id)"
        $rows.Add($r)
    }
    if (-not $rows.Count) { Write-Host 'Nothing ticked in the plan.'; exit 0 }
    Merge-SameHacks $rows
    Complete-Rows $rows
}
if (-not $Path.Count) { throw 'Name a patch, an archive or a folder (or -ApplyPlan FILE).' }
$keep = Join-Path $ReportsHome 'hack-patches'
if (Test-Path -LiteralPath $keep) { Remove-Item -LiteralPath $keep -Recurse -Force }
$unpack = Join-Path $keep 'unpacked'
[void](New-Item -ItemType Directory -Force -Path $unpack)
$items = Get-Patches $Path $unpack
if (-not $items.Count) { Write-Host 'No patches found (.ips, .bps, .ups...).'; exit 1 }
if (($Base -or $Title -or $HackVersion) -and $items.Count -gt 1) { throw "-Base, -Title and -HackVersion are for one patch; this found $($items.Count)" }
Write-Host "$($items.Count) patch$(if ($items.Count -ne 1) { 'es' }) found"
$rows = New-Object System.Collections.Generic.List[object]
$n = 0
foreach ($item in $items) {
    $n++
    $r = New-HackPlan $item $Base $System $Title $(if ($PSBoundParameters.ContainsKey('HackVersion')) { $HackVersion } else { $null })
    $r.Id = "$n"
    $rows.Add($r)
}
Merge-SameHacks $rows
Write-PlanFile $rows $PlanFile
if ($Plan) {
    Show-HackRows $rows
    Write-Host "`nPlan: $PlanFile"
    Write-Host "$(@($rows | Where-Object { $_.Use -eq '1' }).Count) of $($rows.Count) can be added. Nothing was changed (-Plan)."
    exit 0
}
Complete-Rows $rows
