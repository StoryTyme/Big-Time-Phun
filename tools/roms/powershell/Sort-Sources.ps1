#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Sorts any folder of games into one folder per system, so the other scripts
    can use it as a source. Your files are never moved or changed.

.DESCRIPTION
    Point it at a folder holding games of any systems, loose or in archives, in
    any layout. For every file and archive it works out the system:

      1. by checksum, against the No-Intro databases (cartridges, headers and
         byte orders allowed for) and the Redump databases (disc tracks);
      2. else by file type (.sfc is SNES, .gdi is Dreamcast, .z64 is N64...);
      3. else, for .bin files, by the Mega Drive "SEGA" header.

    It then builds a sorted view of the folder, the workspace:

      <folder>\_rom-workspace\<system>\...     e.g. ...\_rom-workspace\Nintendo 64\

    made of hard links to your files, so it takes no extra space and your files
    stay where they are. (On a drive without hard links, such as exFAT, files
    are copied instead, and it says so.) A .cue or .gdi is linked with its
    track files. An archive holding one system's games is linked whole; an
    archive mixing systems is unpacked into the workspace and its files sorted.
    Files it cannot place are listed, and left out. Bad dumps, overdumps,
    trainers, sound rips and emulators (GoodTools folders or archives with those
    names) are skipped.

    Each system folder of the workspace is recorded in your sources file
    (tools\roms\sources.txt), which Clean-Roms.ps1 and Clean-Discs.ps1 read as
    extra sources on every run. So after sorting, build or rescan as usual,
    or let Update-Collection.ps1 -Scan do both.

    Running it again on the same folder brings the workspace up to date: new
    files are linked, links to files you deleted are removed.

.PARAMETER Path
    The folder (or folders) to sort. Required. Several: -Path "E:\A","F:\B", or one
    string separated by ; when calling through powershell.exe -File.

.PARAMETER Workspace
    Where to build the sorted view. Default: _rom-workspace inside the (first)
    folder given. Keep it on the same drive as the files, so hard links work.

.PARAMETER Only
    Sort only these systems (NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64, PCE,
    WSC, NDS, 3DS, LYNX, A2600, A5200, GG, SMS, SG1000, A7800, COLECO, INTV, VECTREX, CHANF, POKEMINI, C64, VB, NGP, PS1, PS2, PSP, SAT, DC, PCECD, SCD). Files of other systems are skipped.

.PARAMETER Plan
    Show which system each file belongs to, and change nothing.

.PARAMETER Forget
    Remove this folder's workspace entries from your sources file (the
    workspace itself is left; delete it yourself, or use Remove-Collection.ps1).

.PARAMETER Reconnect
    Record a workspace sorted before, without sorting anything (seconds): after
    moving it to another drive or folder, or with a fresh copy of these tools.
    Its system folders go in your sources file, and entries that point to the
    old place of this folder are moved to the new one.

.PARAMETER DatPath
    Where the game databases are kept (remembered for every script).

.PARAMETER MaxAgeDays
    Download the databases again once they are older than this. Default: 30.

.PARAMETER RefreshDats
    Download all the databases again now.

.PARAMETER ExtraDat
    Another database to identify games with, as "SYS=link-or-path" (remembered).

.PARAMETER ExtraDatFile
    Your list of extra databases (default tools\roms\extra-dats.txt).

.EXAMPLE
    .\Sort-Sources.ps1 -Path "E:\Old ROM dump" -Plan
    See which system every file belongs to.

.EXAMPLE
    .\Sort-Sources.ps1 -Path "E:\Old ROM dump"
    Build E:\Old ROM dump\_rom-workspace\<system>\ and record it as a source.
    Then: .\Update-Collection.ps1 -DropAll

.EXAMPLE
    .\Sort-Sources.ps1 -Path "E:\Old ROM dump" -Forget
    Stop using that folder as a source.

.EXAMPLE
    .\Sort-Sources.ps1 -Path "F:\ROM dump" -Reconnect
    The folder (and its workspace) moved from another drive: record it again
    where it is now, without sorting it again.

.NOTES
    Needs 7-Zip (C:\Program Files\7-Zip) for archives. Run in Windows
    PowerShell (powershell.exe). The sources file is personal (in .gitignore);
    its location can be changed with the ROM_SOURCES environment variable.
#>
param(
    [Parameter(Mandatory)][string[]]$Path,
    [string]$Workspace,
    [string[]]$Only = @(),
    [switch]$Plan, [switch]$Forget, [switch]$Reconnect, [string]$Identify,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
Set-DatOptions $PSBoundParameters
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"

# Several folders may come as one "a;b" or "a,b" string (powershell.exe -File); a path that exists as given is kept whole
$Path = @(foreach ($p in $Path) { if (Test-Path -LiteralPath $p) { $p } else { $p -split '[;,]' | ForEach-Object { $_.Trim() } | Where-Object { $_ } } })
$roots = @(foreach ($p in $Path) { if (-not (Test-Path -LiteralPath $p)) { throw "Not found: $p" }; (Resolve-Path -LiteralPath $p).Path.TrimEnd('\') })
if (-not $Workspace) { $Workspace = Join-Path $roots[0] '_rom-workspace' }
$Workspace = [IO.Path]::GetFullPath($Workspace).TrimEnd('\')

# The systems: folder names as the other scripts use them
$Sys = [ordered]@{
    NES  = @{ Folder = 'NES';              Dats = @('Nintendo Entertainment System (Headerless)'); Ext = '^\.(nes|fds|unf|unif)$' }
    SNES = @{ Folder = 'SNES';             Dats = @('Super Nintendo Entertainment System (Parent'); Ext = '^\.(sfc|smc|fig|swc)$' }
    GB   = @{ Folder = 'Game Boy';         Dats = @('Game Boy (Parent');            Ext = '^\.gb$' }
    GBC  = @{ Folder = 'Game Boy Color';   Dats = @('Game Boy Color (Parent');      Ext = '^\.gbc$' }
    GBA  = @{ Folder = 'Game Boy Advance'; Dats = @('Game Boy Advance (Parent');    Ext = '^\.(gba|agb)$' }
    MD   = @{ Folder = 'Mega Drive';       Dats = @('Mega Drive - Genesis (Parent', '32X (Parent'); Ext = '^\.(md|gen|smd|32x)$' }
    N64  = @{ Folder = 'Nintendo 64';      Dats = @('Nintendo 64 (BigEndian) (Parent'); Ext = '^\.(z64|v64|n64)$' }
    PCE  = @{ Folder = 'TurboGrafx-16';    Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'); Ext = '^\.(pce|sgx)$' }
    WSC  = @{ Folder = 'WonderSwan Color'; Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent'); Ext = '^\.(ws|wsc)$' }
    NDS  = @{ Folder = 'Nintendo DS';      Dats = @('Nintendo DS (Decrypted) (Parent'); Ext = '^\.nds$' }
    '3DS' = @{ Folder = 'Nintendo 3DS';    Dats = @('Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'); Ext = '^\.(3ds|cci)$' }
    LYNX = @{ Folder = 'Atari Lynx';       Dats = @('Atari Lynx (LYX) (Parent', 'Atari Lynx (LNX) (Parent'); Ext = '^\.(lnx|lyx)$' }
    A2600 = @{ Folder = 'Atari 2600';     Dats = @('Atari - Atari 2600 (Parent'); Ext = '^\.a26$' }
    GG   = @{ Folder = 'Game Gear';        Dats = @('Sega - Game Gear (Parent'); Ext = '^\.gg$' }
    SMS  = @{ Folder = 'Master System';    Dats = @('Sega - Master System - Mark III (Parent'); Ext = '^\.sms$' }
    SG1000 = @{ Folder = 'SG-1000';        Dats = @('Sega - SG-1000 - SC-3000 (Parent'); Ext = '^\.(sg|sc)$' }
    A7800 = @{ Folder = 'Atari 7800'; Dats = @('Atari - Atari 7800 (BIN) (Parent', 'Atari - Atari 7800 (A78) (Parent'); Ext = '^\.a78$' }
    COLECO = @{ Folder = 'ColecoVision'; Dats = @('Coleco - ColecoVision (Parent'); Ext = '^\.col$' }
    VECTREX = @{ Folder = 'Vectrex'; Dats = @('GCE - Vectrex (Parent'); Ext = '^\.(vec|gam)$' }
    A5200 = @{ Folder = 'Atari 5200'; Dats = @('Atari - Atari 5200 (Parent'); Ext = '^\.a52$' }
    INTV = @{ Folder = 'Intellivision'; Dats = @('Mattel - Intellivision (Parent'); Ext = '^\.(int|itv)$' }
    CHANF = @{ Folder = 'Channel F'; Dats = @('Fairchild - Channel F (Parent'); Ext = '^\.chf$' }
    POKEMINI = @{ Folder = 'Pokemon Mini'; Dats = @('Nintendo - Pokemon Mini (Parent'); Ext = '^\.min$' }
    VB   = @{ Folder = 'Virtual Boy';      Dats = @('Nintendo - Virtual Boy (Parent'); Ext = '^\.vb$' }
    NGP  = @{ Folder = 'Neo Geo Pocket';   Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'); Ext = '^\.(ngp|ngc|npc)$' }
    C64  = @{ Folder = 'Commodore 64';     Dats = @('Commodore - Commodore 64 (Parent'); Ext = '^\.crt$' }
    PS1  = @{ Folder = 'PlayStation';      Redump = 'Sony - PlayStation (Redump)' }
    PS2  = @{ Folder = 'PlayStation 2';    Redump = 'Sony - PlayStation 2 (Redump)' }
    PSP  = @{ Folder = 'PlayStation Portable'; Redump = 'Sony - PlayStation Portable (Redump)'; Ext = '^\.cso$' }
    SAT  = @{ Folder = 'Saturn';           Redump = 'Sega - Saturn (Redump)' }
    SCD = @{ Folder = 'Sega CD';   Redump = 'Sega - Mega CD & Sega CD (Redump)' }
    PCECD = @{ Folder = 'TurboGrafx-CD';   Redump = 'NEC - PC Engine CD & TurboGrafx CD (Redump)' }
    DC   = @{ Folder = 'Dreamcast';        Redump = 'Sega - Dreamcast (Redump)'; Ext = '^\.(gdi|cdi)$' }
}
$Only = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
foreach ($o in $Only) { if (-not $Sys.Contains($o)) { throw "-Only: unknown system '$o'. Use: $($Sys.Keys -join ', ')" } }
$TextExt = '^\.(txt|nfo|diz|sfv|md5|sha1|png|jpg|jpeg|gif|bmp|htm|html|url|pdf|exe|dll|ini|cfg|csv|xml|dat|db|jsf|m3u|ccd|sub|mds|sav|srm|state)$'
$DiscExt = '^\.(cue|gdi|iso|chd|cso|cdi|pbp)$'
# Folders and archives of non-games in GoodTools sets: skipped
$SkipNames = '(?i)^(bad ?dumps?|over ?dumps?|trained|sound ?rips?|emulators?)$'

# ------------------------------------------------------------------ notes in the workspace, -Reconnect
function Get-KeepNote {
    "`nKeep $Workspace`: it is your sorted games, including the ones unpacked from multi-game packs, so making it again " +
    "means sorting everything again. Your sources file ($SourcesFile) tells the builds where it is. " +
    "Moved it, or installed a fresh copy of these tools? Run: .\Sort-Sources.ps1 -Path `"$($roots[0])`" -Reconnect " +
    "(seconds, nothing is sorted again)."
}
# _READ ME.txt and _sources.txt in the workspace: what it is, and its lines of the sources file
function Write-WorkspaceNotes {
    $mine = @(Get-SourceList | Where-Object { $_.Where.StartsWith($Workspace + '\', [StringComparison]::OrdinalIgnoreCase) })
    $readme = @(
        "This folder was made by Kid-Boffo's ROM Utilities (sort-sources, or `"Sources to scan`" in the window).", '',
        "What it is: your games from $($roots[0]), sorted into one folder per system. Most files are hard links to your",
        'own files (on NTFS they take no extra space); games unpacked from multi-game packs are real files kept here.', '',
        'Why keep it: the builds read your games from here. Making it again means sorting (and unpacking) everything',
        'again, which for big packs can take hours. It is safe to back up or move with the folder above it.', '',
        "How the builds find it: through your sources file, $SourcesFile",
        "(_sources.txt here is a copy of this folder's lines in it).", '',
        'Moved it to another drive or folder, or installed a fresh copy of the tools? Record it again in seconds,',
        'without sorting anything:',
        '    romtools sort-sources --path "<the folder above this one>" --reconnect',
        '    (PowerShell: .\Sort-Sources.ps1 -Path "<the folder above this one>" -Reconnect;',
        '     in the window: Reconnect, next to Sources to scan)', '',
        'Want the space back? romtools sort-sources --path "<the folder above this one>" --forget, then delete',
        'this folder. Your own files above it are never touched.')
    $src = @("# This workspace's lines of your sources file (a copy; the builds read $SourcesFile).",
             '# --reconnect writes them again from the folders here, wherever this folder now is.') + @($mine | ForEach-Object { "$($_.System) $($_.Where)" })
    $enc = New-Object Text.UTF8Encoding($false)
    try {
        [IO.File]::WriteAllText((Join-Path $Workspace '_READ ME.txt'), (($readme -join "`r`n") + "`r`n"), $enc)
        [IO.File]::WriteAllText((Join-Path $Workspace '_sources.txt'), (($src -join "`r`n") + "`r`n"), $enc)
    } catch { Write-Warning "Could not write the notes in $Workspace`: $($_.Exception.Message)" }
}
# Where a recorded folder that isn't there any more would be if its sets folder moved to $Root: the part after the
# folder named like $Root's, put under $Root (C:\old\ROM dump\SNES -> F:\ROM dump\SNES)
function Get-MovedTo ([string]$Old, [string]$Root) {
    $parts = @($Old -split '[\\/]+')
    $name = Split-Path $Root -Leaf
    for ($i = $parts.Count - 2; $i -ge 0; $i--) {
        if ($parts[$i] -ieq $name) {
            $new = $Root
            foreach ($x in $parts[($i + 1)..($parts.Count - 1)]) { $new = Join-Path $new $x }
            if (Test-Path -LiteralPath $new) { return $new }
        }
    }
    return $null
}
if ($Reconnect) {
    if (-not (Test-Path -LiteralPath $Workspace -PathType Container)) { throw "No workspace at $Workspace`: nothing was sorted there yet. Sort it first (without -Reconnect)." }
    $before = @(Get-SourceList)
    $out = New-Object System.Collections.Generic.List[object]
    $moved = 0; $added = 0
    foreach ($e in $before) {
        if (-not (Test-Path -LiteralPath $e.Where)) {
            $new = $null
            foreach ($r in $roots) { if (-not $new) { $new = Get-MovedTo $e.Where $r } }
            $taken = @($before | Where-Object { $_.System -eq $e.System -and $_.Where -ieq $new }).Count + @($out | Where-Object { $_.System -eq $e.System -and $_.Where -ieq $new }).Count
            if ($new -and -not $taken) {
                Write-Host "  Moved $($e.System): $($e.Where) -> $new"
                $out.Add([pscustomobject]@{ System = $e.System; Where = $new }); $moved++; continue
            }
        }
        $out.Add($e)
    }
    foreach ($name in $Sys.Keys) {
        if ($Only.Count -and $Only -notcontains $name) { continue }
        $dir = Join-Path $Workspace $Sys[$name].Folder
        if ((Test-Path -LiteralPath $dir -PathType Container) -and -not @($out | Where-Object { $_.System -eq $name -and $_.Where -ieq $dir }).Count) {
            $out.Add([pscustomobject]@{ System = $name; Where = $dir }); Write-Host "  Recorded as a $name source: $dir"; $added++
        }
    }
    Set-SourceList $out.ToArray()
    Write-WorkspaceNotes
    Write-Host "`nReconnected $Workspace`: $added folder(s) recorded, $moved moved to their new place, nothing sorted again." -ForegroundColor Green
    foreach ($e in @($out | Where-Object { -not (Test-Path -LiteralPath $_.Where) })) {
        Write-Warning "$($e.System) source still not found: $($e.Where) (on a drive that is not plugged in? Else correct or remove it in $SourcesFile)"
    }
    Write-Host (Get-KeepNote)
    return
}

# ------------------------------------------------------------------ -Forget
if ($Forget) {
    $kept = @(Get-SourceList | Where-Object { -not $_.Where.StartsWith($Workspace + '\', [StringComparison]::OrdinalIgnoreCase) })
    $removed = @(Get-SourceList).Count - $kept.Count
    Set-SourceList $kept
    Write-Host "Removed $removed workspace entries from $SourcesFile. The workspace $Workspace was left as it is."
    return
}

if (-not ('SortCrc' -as [type])) {
    Add-Type -TypeDefinition @'
public static class SortCrc {
    static uint[] t;
    static void Init() { if (t != null) return; t = new uint[256]; for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; t[i] = c; } }
    public static string Of(byte[] d, int off, int len) { Init(); uint r = 0xFFFFFFFFu; for (int i = off; i < off + len; i++) r = t[(r ^ d[i]) & 0xFF] ^ (r >> 8); return (r ^ 0xFFFFFFFFu).ToString("x8"); }
    public static string OfFile(string path) {
        Init(); uint r = 0xFFFFFFFFu; byte[] buf = new byte[1 << 20]; int n;
        using (var f = System.IO.File.OpenRead(path)) { while ((n = f.Read(buf, 0, buf.Length)) > 0) for (int i = 0; i < n; i++) r = t[(r ^ buf[i]) & 0xFF] ^ (r >> 8); }
        return (r ^ 0xFFFFFFFFu).ToString("x8");
    }
    // .v64 (byte-swapped) and .n64 (little-endian) to the .z64 order the database uses
    public static byte[] ToZ64(byte[] d) {
        byte[] o = (byte[])d.Clone();
        if (d.Length >= 4 && d[0] == 0x37) { for (int i = 0; i + 1 < o.Length; i += 2) { byte b = o[i]; o[i] = o[i + 1]; o[i + 1] = b; } }
        else if (d.Length >= 4 && d[0] == 0x40) { for (int i = 0; i + 3 < o.Length; i += 4) { byte a = o[i], b = o[i + 1]; o[i] = o[i + 3]; o[i + 1] = o[i + 2]; o[i + 2] = b; o[i + 3] = a; } }
        return o;
    }
}
'@
}

# ------------------------------------------------------------------ databases
Write-Host 'Loading the game databases...' -ForegroundColor Gray
Update-Dats
$crcIdx = @{}; $nameIdx = @{}
foreach ($name in $Sys.Keys) {
    $s = $Sys[$name]
    $files = @(foreach ($d in @($s.Dats) + @($s.Redump)) { if ($d) { Get-ChildItem -LiteralPath $DatDir -Filter "pc - *$d*" | Select-Object -First 1 } }) + @(Get-ExtraDatFiles $name)
    foreach ($f in $files) {
        try { [xml]$x = [IO.File]::ReadAllText($f.FullName) -replace '<!DOCTYPE[^>]*>', '' } catch { continue }
        foreach ($g in $x.datafile.game) {
            if ($s.Redump) { $k = ConvertTo-Key ("$($g.name)" -replace '\s*\(.*$', ''); if (-not $nameIdx.ContainsKey($k)) { $nameIdx[$k] = New-Object System.Collections.Generic.HashSet[string] }; [void]$nameIdx[$k].Add($name) }
            foreach ($rom in @($g.rom)) { if ($rom.crc -and "$($rom.name)" -notmatch '\.(cue|gdi)$') { $crcIdx["$($rom.crc.ToLower()):$($rom.size)"] = $name } }
        }
    }
}

# ------------------------------------------------------------------ identifying
function Get-ByExt ([string]$Ext) { foreach ($n in $Sys.Keys) { if ($Sys[$n].Ext -and $Ext -match $Sys[$n].Ext) { return $n } }; return $null }

# A loose cartridge file: @(system, how)
function Get-FileSystem ([string]$File) {
    $ext = [IO.Path]::GetExtension($File).ToLower()
    $len = (Get-Item -LiteralPath $File).Length
    if ($len -le 128MB) {
        $b = [IO.File]::ReadAllBytes($File)
        $sums = @("$([SortCrc]::Of($b, 0, $b.Length)):$($b.Length)")
        if ($b.Length -gt 16 -and $b[0] -eq 0x4E -and $b[1] -eq 0x45 -and $b[2] -eq 0x53 -and $b[3] -eq 0x1A) { $sums += "$([SortCrc]::Of($b, 16, $b.Length - 16)):$($b.Length - 16)" }
        if ($b.Length % 1024 -eq 512) { $sums += "$([SortCrc]::Of($b, 512, $b.Length - 512)):$($b.Length - 512)" }
        if ($b.Length -gt 64 -and [Text.Encoding]::ASCII.GetString($b, 0, 4) -eq 'LYNX') { $sums += "$([SortCrc]::Of($b, 64, $b.Length - 64)):$($b.Length - 64)" }
        if ($b.Length -gt 128 -and [Text.Encoding]::ASCII.GetString($b, 1, 9) -eq 'ATARI7800') { $sums += "$([SortCrc]::Of($b, 128, $b.Length - 128)):$($b.Length - 128)" }
        if ($b.Length -ge 4 -and ($b[0] -eq 0x37 -or $b[0] -eq 0x40)) { $z = [SortCrc]::ToZ64($b); $sums += "$([SortCrc]::Of($z, 0, $z.Length)):$($z.Length)" }
        foreach ($c in $sums) { if ($crcIdx.ContainsKey($c)) { return @($crcIdx[$c], 'checksum') } }
        $e = Get-ByExt $ext; if ($e) { return @($e, "file type $ext") }
        if ($ext -eq '.bin' -and $b.Length -gt 0x104 -and ([Text.Encoding]::ASCII.GetString($b, 0x100, 4) -eq 'SEGA' -or [Text.Encoding]::ASCII.GetString($b, 0x101, 4) -eq 'SEGA')) { return @('MD', 'Sega header') }
        return @($null, 'unknown')
    }
    $e = Get-ByExt $ext; if ($e) { return @($e, "file type $ext") }
    return @($null, 'unknown')
}

# A disc image (.cue/.gdi with its tracks, .iso, .chd): @(system, how)
function Get-DiscFileSystem ([string]$File, [string[]]$Tracks) {
    $ext = [IO.Path]::GetExtension($File).ToLower()
    $sums = @()
    if ($ext -in '.cue', '.gdi') { $sums = @($Tracks | ForEach-Object { "$([SortCrc]::OfFile($_)):$((Get-Item -LiteralPath $_).Length)" }) }
    elseif ($ext -eq '.iso') { $sums = @("$([SortCrc]::OfFile($File)):$((Get-Item -LiteralPath $File).Length)") }
    foreach ($c in $sums) { if ($crcIdx.ContainsKey($c)) { return @($crcIdx[$c], 'checksum') } }
    if ($ext -in '.gdi', '.cdi') { return @('DC', "file type $ext") }
    if ($ext -eq '.cso') { return @('PSP', 'file type .cso') }
    if ($ext -eq '.pbp') {
        . (Join-Path $PSScriptRoot 'DiscImages.ps1')
        return $(if (Test-Ps1Pbp $File) { @('PS1', 'a PlayStation game in it') } else { @($null, 'a PSP program') })
    }
    if ($ext -eq '.iso') { $iso = Get-IsoSystem $File; if ($iso) { return @($iso, 'disc header') } }
    # a TurboGrafx-CD's data is on its second track, after an audio warning
    if ($ext -eq '.cue') { foreach ($t in @($Tracks | Select-Object -First 4)) { $iso = Get-IsoSystem $t; if ($iso) { return @($iso, 'disc header') } } }
    $k = ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($File) -replace '\s*[\(\[].*$', '')
    if ($nameIdx.ContainsKey($k) -and $nameIdx[$k].Count -eq 1) { return @(@($nameIdx[$k])[0], 'name') }
    return @($null, 'unknown disc')
}

# What is in an archive, from 7-Zip's listing: name, size, crc
function Get-ArchiveList ([string]$File) {
    $list = New-Object System.Collections.Generic.List[object]; $name = $null; $size = 0
    foreach ($l in (& $SevenZip l -slt -ba -bse0 $File)) {
        if ($l -match '^Path = (.+)$') { $name = $Matches[1]; $size = 0 }
        elseif ($l -match '^Size = (\d+)$') { $size = [long]$Matches[1] }
        elseif ($l -match '^CRC = (\w+)$' -and $name) { $list.Add([pscustomobject]@{ Name = $name; Size = $size; Crc = $Matches[1].ToLower() }) }
    }
    return $list
}

# An archive: the systems of its games by entry (checksum, else type); disc archives by their tracks
function Get-ArchiveSystems ([string]$File, [switch]$NoName) {
    $found = @{}
    $entries = @(Get-ArchiveList $File | Where-Object { [IO.Path]::GetExtension($_.Name).ToLower() -notmatch $TextExt -and $_.Size -gt 0 })
    $disc = @($entries | Where-Object { [IO.Path]::GetExtension($_.Name).ToLower() -match $DiscExt }).Count -gt 0
    foreach ($e in $entries) {
        $ext = [IO.Path]::GetExtension($e.Name).ToLower()
        if ($ext -match '^\.(zip|7z|rar)$') { $found['archive'] = 1 + [int]$found['archive']; continue }
        $s = $crcIdx["$($e.Crc):$($e.Size)"]
        if (-not $s -and -not $disc) { $s = Get-ByExt $ext }
        if (-not $s -and $disc -and $ext -in '.gdi', '.cdi') { $s = 'DC' }
        if (-not $s -and $disc -and $ext -eq '.cso') { $s = 'PSP' }
        if (-not $s -and $ext -eq '.pbp' -and $File -match '\.zip$') {
            . (Join-Path $PSScriptRoot 'DiscImages.ps1')
            if (-not (Get-PackedPbpProblem $File $e.Name)) { $s = 'PS1' }
        }
        if ($s) { $found[$s] = 1 + [int]$found[$s] } elseif (-not $disc) { $found['?'] = 1 + [int]$found['?'] }
    }
    if (-not $NoName -and $disc -and -not @($found.Keys | Where-Object { $_ -notin '?', 'archive' }).Count) {
        $k = ConvertTo-Key ([IO.Path]::GetFileNameWithoutExtension($File) -replace '\s*[\(\[].*$', '')
        if ($nameIdx.ContainsKey($k) -and $nameIdx[$k].Count -eq 1) { $found[@($nameIdx[$k])[0]] = 1 }
    }
    return $found
}

function Get-CueTracks ([string]$File) {
    $dir = Split-Path $File -Parent
    @(foreach ($l in [IO.File]::ReadAllLines($File)) {
        if ($File -match '\.cue$') { if ($l -match '^\s*FILE\s+"([^"]+)"' -or $l -match '^\s*FILE\s+(\S+)') { Join-Path $dir $Matches[1] } }
        elseif ($l -match '^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))') { Join-Path $dir $(if ($Matches[1]) { $Matches[1] } else { $Matches[2] }) }
    })
}

# ------------------------------------------------------------------ -Identify
# (for the other scripts: which system each file listed in this text file is for, written over it as JSON. Nothing big
# is read whole: discs are told by what their first sectors say, and the step that adds the games checks them fully)
# A disc image's (or disc track's) system from its header: Get-IsoSystem's, and DC, PS1 and PS2; else $null
function Get-DiscHeader ([string]$File) {
    $s = Get-IsoSystem $File
    if ($s) { return $s }
    try { $fs = [IO.File]::OpenRead($File) } catch { return $null }
    try {
        $latin = [Text.Encoding]::GetEncoding(28591)
        $b = New-Object byte[] 0x20; $n = $fs.Read($b, 0, 0x20)
        if ($latin.GetString($b, 0, $n).Contains('SEGA SEGAKATANA')) { return 'DC' }
        foreach ($way in @(2048, 0), @(2352, 16), @(2352, 24)) {
            $read = { param([long]$Lba) $null = $fs.Seek($Lba * $way[0] + $way[1], 'Begin'); $part = New-Object byte[] 2048; $null = $fs.Read($part, 0, 2048); , $part }
            $pvd = & $read 16
            if ($latin.GetString($pvd, 1, 5) -cne 'CD001') { continue }
            if (-not $latin.GetString($pvd, 8, 32).StartsWith('PLAYSTATION', [StringComparison]::Ordinal)) { return $null }
            # both PlayStations: a PS2 game's SYSTEM.CNF starts it with BOOT2
            $lba = [BitConverter]::ToUInt32($pvd, 158); $size = [Math]::Min([BitConverter]::ToUInt32($pvd, 166), 64 * 2048)
            for ($i = 0; $i -lt [Math]::Floor($size / 2048); $i++) {
                $d = & $read ($lba + $i)
                $at = $latin.GetString($d).IndexOf('SYSTEM.CNF', [StringComparison]::Ordinal)
                if ($at -ge 33) { $cnf = & $read ([BitConverter]::ToUInt32($d, $at - 31)); return $(if ($latin.GetString($cnf).Contains('BOOT2')) { 'PS2' } else { 'PS1' }) }
            }
            return 'PS1'
        }
    } catch { } finally { $fs.Dispose() }
    return $null
}

if ($Identify) {
    $files = @([IO.File]::ReadAllLines($Identify) | Where-Object { $_ })
    $own = @{}; $unknownFiles = New-Object System.Collections.Generic.List[string]
    $used = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)   # a disc image's tracks and companions
    $put = { param($System, $File)
        if ($System) { $k = $Sys[$System].Folder; if (-not $own.ContainsKey($k)) { $own[$k] = New-Object System.Collections.Generic.List[string] }; $own[$k].Add($File) }
        else { $unknownFiles.Add($File) }
    }
    $first = { param($Files) foreach ($part in $Files) { $h = Get-DiscHeader $part; if ($h) { return $h } } }
    foreach ($f in $files) {
        if ($f -notmatch '\.(cue|gdi)$') { continue }
        try {
            $tracks = @(Get-CueTracks $f)
            if (@($tracks | Where-Object { -not (Test-Path -LiteralPath $_) }).Count) { continue }   # (a .ccd beside it may be the one to use)
            foreach ($part in @($f) + $tracks) { [void]$used.Add($part) }
            & $put $(if ($f -match '\.gdi$') { 'DC' } else { & $first @($tracks | Select-Object -First 4) }) $f
        } catch { [void]$used.Add($f); & $put $null $f }
    }
    $companions = @{ '.mds' = @('.mdf'); '.ccd' = @('.img', '.sub') }
    foreach ($f in $files) {
        if ($f -match '\.pbp$') { . (Join-Path $PSScriptRoot 'DiscImages.ps1'); [void]$used.Add($f); & $put $(if (Test-Ps1Pbp $f) { 'PS1' }) $f; continue }
        if ($f -notmatch '\.(nrg|mds|ccd)$' -or $used.Contains($f)) { continue }
        $parts = @($companions[[IO.Path]::GetExtension($f).ToLower()] | Where-Object { $_ } | ForEach-Object { [IO.Path]::ChangeExtension($f, $_) } | Where-Object { Test-Path -LiteralPath $_ })
        [void]$used.Add($f)
        if (@($parts | Where-Object { $used.Contains($_) }).Count) { continue }   # the same disc, already read through its .cue
        foreach ($part in $parts) { [void]$used.Add($part) }
        & $put (& $first $(if ($parts.Count) { $parts } else { $f })) $f
    }
    $n = 0
    foreach ($f in $files) {
        $n++; if ($n % 200 -eq 0) { Write-Host "  Looked at $n files..." }
        if ($used.Contains($f)) { continue }
        $ext = [IO.Path]::GetExtension($f).ToLower()
        try {
            if ($ext -in '.zip', '.7z', '.rar') {
                if ($f -match '\.part0*(\d+)\.rar$' -and [int]$Matches[1] -ne 1) { continue }
                $found = Get-ArchiveSystems $f -NoName
                & $put $(if ($found.Count -eq 1 -and -not $found.ContainsKey('?') -and -not $found.ContainsKey('archive')) { @($found.Keys)[0] }) $f
            } elseif ($ext -eq '.cdi') { & $put 'DC' $f }
            elseif ($ext -eq '.cso') { & $put 'PSP' $f }
            elseif ($ext -in '.chd', '.cue', '.gdi', '.ccd', '.mds', '.nrg') { & $put $null $f }
            else {
                $s = if ($ext -in '.iso', '.bin', '.img' -and (Get-Item -LiteralPath $f).Length -gt 2MB) { Get-DiscHeader $f }
                if (-not $s -and $ext -notin '.iso', '.img') { $s = @(Get-FileSystem $f)[0] }
                & $put $s $f
            }
        } catch { & $put $null $f }   # (unreadable, or not really an archive)
    }
    $o = @{}; foreach ($k in $own.Keys) { $o[$k] = $own[$k].ToArray() }
    [IO.File]::WriteAllText($Identify, (@{ Own = $o; Unknown = $unknownFiles.ToArray() } | ConvertTo-Json -Depth 4 -Compress))
    return
}

# ------------------------------------------------------------------ sorting
$placements = New-Object System.Collections.Generic.List[object]    # system, source file, path inside the system folder
$unknown = New-Object System.Collections.Generic.List[string]
$skippedNames = New-Object System.Collections.Generic.List[string]
$unpackRoot = Join-Path $Workspace '_unpacked'

function Add-Place ([string]$System, [string]$File, [string]$Rel, [string]$How) {
    if ($Only.Count -and $Only -notcontains $System) { return }
    $placements.Add([pscustomobject]@{ System = $System; File = $File; Rel = $Rel; How = $How })
}

function Join-Rel ([string]$A, [string]$B) { if ($A) { Join-Path $A $B } else { $B } }

function Invoke-Folder ([string]$Root, [string]$RelBase) {
    # (an archive unpacked into the workspace is sorted from there)
    $outside = -not ($Root + '\').StartsWith($Workspace + '\', [StringComparison]::OrdinalIgnoreCase)
    $files = @(Get-ChildItem -LiteralPath $Root -Recurse -File | Where-Object { -not $outside -or -not $_.FullName.StartsWith($Workspace + '\', [StringComparison]::OrdinalIgnoreCase) })
    $skipped = @($files | Where-Object { $_.BaseName -match $SkipNames -or @($_.FullName.Substring($Root.Length).Split('\') | Select-Object -SkipLast 1 | Where-Object { $_ -match $SkipNames }).Count })
    foreach ($f in $skipped) { $skippedNames.Add($f.FullName) }
    $files = @($files | Where-Object { $skipped -notcontains $_ })
    $used = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    $n = 0
    # disc sets first, so their track files are not sorted on their own
    foreach ($f in @($files | Where-Object { $_.Extension -match '^\.(cue|gdi)$' })) {
        $tracks = @(Get-CueTracks $f.FullName)
        if (@($tracks | Where-Object { -not (Test-Path -LiteralPath $_) }).Count) { $unknown.Add("$($f.FullName) (track files missing)"); continue }
        $s, $how = Get-DiscFileSystem $f.FullName $tracks
        [void]$used.Add($f.FullName); foreach ($t in $tracks) { [void]$used.Add($t) }
        if (-not $s) { $unknown.Add($f.FullName); continue }
        $setDir = Join-Rel $RelBase ([IO.Path]::GetFileNameWithoutExtension($f.Name))
        foreach ($x in @($f.FullName) + $tracks) { Add-Place $s $x (Join-Path $setDir (Split-Path $x -Leaf)) $how }
    }
    foreach ($f in $files) {
        if ($used.Contains($f.FullName)) { continue }
        $n++; if ($n % 200 -eq 0) { Write-Host "  Looked at $n files..." -ForegroundColor Gray }
        $ext = $f.Extension.ToLower()
        if ($ext -match $TextExt) { continue }
        $rel = Join-Rel $RelBase $f.FullName.Substring($Root.Length).TrimStart('\')
        if ($ext -match '^\.(zip|7z|rar)$') {
            if ($f.Name -match '\.part0*(\d+)\.rar$' -and [int]$Matches[1] -ne 1) { continue }
            $found = Get-ArchiveSystems $f.FullName
            $systems = @($found.Keys | Where-Object { $_ -notin '?', 'archive' })
            # a zip holding many cartridge games is unpacked: the other scripts read a zip as one game
            $setZip = $ext -eq '.zip' -and $systems.Count -eq 1 -and -not $Sys[$systems[0]].Redump -and $found[$systems[0]] -gt 1
            if ($systems.Count -eq 1 -and -not $found.ContainsKey('archive') -and -not $setZip) {
                Add-Place $systems[0] $f.FullName $rel 'archive contents'
                if ($f.Name -match '\.part0*1\.rar$') {   # the other parts of a split RAR go with it
                    $stem = $f.Name -replace '\.part0*1\.rar$', ''
                    foreach ($part in @($files | Where-Object { $_.DirectoryName -eq $f.DirectoryName -and $_.Name -match ('^' + [regex]::Escape($stem) + '\.part0*\d+\.rar$') -and $_.FullName -ne $f.FullName })) {
                        Add-Place $systems[0] $part.FullName (Join-Rel (Split-Path $rel -Parent) $part.Name) 'archive part'
                    }
                }
            } elseif ($systems.Count -gt 1 -or $found.ContainsKey('archive') -or $setZip) {
                Invoke-UnpackSort $f $RelBase @($systems + @(if ($found.ContainsKey('archive')) { 'archives' }))
            } else { $unknown.Add($f.FullName) }
            continue
        }
        if ($ext -in '.iso', '.chd', '.cso', '.cdi', '.pbp') {
            $s, $how = Get-DiscFileSystem $f.FullName @()
            if (-not $s -and $ext -eq '.iso') {
                # a ROM pack burned to disc (folders of zipped games), not a game: unpacked and sorted like an archive
                # (7-Zip lists no checksums inside an .iso: told by its archives' names)
                $packed = @(Get-IsoNames $f.FullName | Where-Object { $_ -match '(?i)\.(zip|7z|rar)$' })
                if ($packed.Count -ge 5) {
                    Invoke-UnpackSort $f $RelBase @("$($packed.Count) archives")
                    continue
                }
            }
        }
        else { $s, $how = Get-FileSystem $f.FullName }
        if ($s) { Add-Place $s $f.FullName $rel $how } else { $unknown.Add($f.FullName) }
    }
}

# The files in an .iso (names only), or none when 7-Zip can't read it
function Get-IsoNames ([string]$File) {
    if (-not (Test-Path $SevenZip)) { return }
    $name = $null
    foreach ($l in (& $SevenZip l -slt -ba $File)) {
        if ($l.StartsWith('Path = ')) { $name = $l.Substring(7) }
        elseif ($l.StartsWith('Folder = ') -and $name) { if ($l.Substring(9).Trim() -ne '+') { $name }; $name = $null }
    }
}

# An archive (or ROM pack .iso) holding several games or systems: unpacked to the workspace and sorted
function Invoke-UnpackSort ($f, [string]$RelBase, [string[]]$What) {
    if ($Plan) { Write-Host "  $($f.Name): holds $($What -join ', '); would be unpacked and sorted" -ForegroundColor Gray; return }
    $dest = Join-Path $unpackRoot ([guid]::NewGuid().ToString('n').Substring(0, 8))
    Write-Host "  Unpacking $($f.Name) (it holds several games or systems)" -ForegroundColor Gray
    & $SevenZip x $f.FullName "-o$dest" -y -bso0 -bsp0
    if ($LASTEXITCODE) { $unknown.Add("$($f.FullName) (could not unpack)"); return }
    Invoke-Folder $dest (Join-Rel $RelBase ([IO.Path]::GetFileNameWithoutExtension($f.Name)))
}

foreach ($root in $roots) {
    Write-Host "Sorting $root" -ForegroundColor Cyan
    Invoke-Folder $root ''
}

# ------------------------------------------------------------------ report
Write-Host ''
foreach ($g in @($placements | Group-Object System | Sort-Object Name)) {
    $hows = ($g.Group | Group-Object How | ForEach-Object { "$($_.Count) by $($_.Name)" }) -join ', '
    Write-Host ("  {0,-8} {1,6} files -> {2}   ({3})" -f $g.Name, $g.Count, (Join-Path $Workspace $Sys[$g.Name].Folder), $hows)
}
if ($skippedNames.Count) { Write-Host "  Skipped $($skippedNames.Count) files of bad dumps, overdumps, trainers, sound rips or emulators: $((@($skippedNames | ForEach-Object { Split-Path $_ -Leaf }) | Select-Object -First 6) -join ', ')" -ForegroundColor Gray }
if ($unknown.Count) {
    Write-Host "  $($unknown.Count) files of unknown system, left out:" -ForegroundColor Yellow
    $unknown | Select-Object -First 15 | ForEach-Object { Write-Host "    $_" -ForegroundColor Yellow }
    if ($unknown.Count -gt 15) { Write-Host "    ... and $($unknown.Count - 15) more (see $(Join-Path $Workspace '_unknown files.txt'))" -ForegroundColor Yellow }
}
if ($Plan) { Write-Host "`n-Plan: nothing was linked or recorded." -ForegroundColor Gray; return }

# ------------------------------------------------------------------ linking
$null = [IO.Directory]::CreateDirectory($Workspace)
[IO.File]::WriteAllLines((Join-Path $Workspace '_unknown files.txt'), [string[]]@($unknown))
$copied = 0; $linked = 0; $already = 0
$wanted = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
foreach ($p in $placements) {
    $dest = Join-Path (Join-Path $Workspace $Sys[$p.System].Folder) $p.Rel
    [void]$wanted.Add($dest)
    if (Test-Path -LiteralPath $dest) { $already++; continue }
    $null = [IO.Directory]::CreateDirectory((Split-Path $dest -Parent))
    if ($p.File.StartsWith($unpackRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { Move-Item -LiteralPath $p.File -Destination $dest; $copied++; continue }
    try { $null = New-Item -ItemType HardLink -Path $dest -Target $p.File -ErrorAction Stop; $linked++ }
    catch { Copy-Item -LiteralPath $p.File -Destination $dest; $copied++ }
}
# links to files that are gone, in the system folders this run looked at
$removedLinks = 0
foreach ($name in @($placements | ForEach-Object { $_.System } | Sort-Object -Unique)) {
    $dir = Join-Path $Workspace $Sys[$name].Folder
    foreach ($f in @(Get-ChildItem -LiteralPath $dir -Recurse -File)) { if (-not $wanted.Contains($f.FullName)) { Remove-Item -LiteralPath $f.FullName; $removedLinks++ } }
}
if (Test-Path -LiteralPath $unpackRoot) { Remove-Item -LiteralPath $unpackRoot -Recurse -Force }
Write-Host "`nWorkspace: $Workspace" -ForegroundColor Green
Write-Host "  $linked linked, $copied copied (no hard links on this drive, or unpacked from a mixed archive), $already already there, $removedLinks old links removed"

# record the system folders as sources
$list = New-Object System.Collections.Generic.List[object]
foreach ($e in @(Get-SourceList)) { $list.Add($e) }
foreach ($name in @($placements | ForEach-Object { $_.System } | Sort-Object -Unique)) {
    $dir = Join-Path $Workspace $Sys[$name].Folder
    if (-not @($list | Where-Object { $_.System -eq $name -and $_.Where -eq $dir }).Count) { $list.Add([pscustomobject]@{ System = $name; Where = $dir }); Write-Host "  Recorded as a $name source: $dir" }
}
Set-SourceList $list.ToArray()   # (not @($list): PowerShell 5.1 fails on a list of these)
Write-WorkspaceNotes
Write-Host "Next: .\Update-Collection.ps1 (with your usual switches) builds or updates those systems."
Write-Host (Get-KeepNote)
