# Shared by the ROM scripts: keeps a local copy of the No-Intro parent/clone
# databases, which say which ROM is which game and where it was released.
# Dot-source it:  . "$PSScriptRoot\RomDats.ps1"

# Where the downloaded databases are kept: -DatPath, else the folder remembered
# from an earlier -DatPath (user environment variable ROM_DAT_PATH), else tools\roms\dat
# The scripts live in tools\roms\powershell; what both versions share (databases, settings,
# assets) is one folder up, in tools\roms
$ToolsRoot = Split-Path $PSScriptRoot -Parent

# Your own files (settings, sources file, exceptions, saved devices, export profiles, window picture, logs) live in
# your user profile, so a new copy of the tools finds them: %LOCALAPPDATA%\romtools on Windows (the Python version
# uses the same folder). ROM_USER_DIR chooses another folder; a file named portable.txt in tools\roms keeps them in
# tools\roms (a copy on a USB stick).
$PersonalFiles = @('gui-settings.json', 'sources.txt', 'keep-titles.txt', 'extra-dats.txt', 'devices.json', 'export-profiles.json', 'custom-picture.png')
$Portable = -not ($env:ROM_USER_DIR -and $env:ROM_USER_DIR.Trim()) -and (Test-Path -LiteralPath (Join-Path $ToolsRoot 'portable.txt'))
$ComputerDir = if ((Get-Variable IsMacOS -ValueOnly -ErrorAction SilentlyContinue)) { Join-Path $HOME 'Library/Application Support/romtools' }
    elseif ((Get-Variable IsLinux -ValueOnly -ErrorAction SilentlyContinue)) { Join-Path $(if ($env:XDG_CONFIG_HOME) { $env:XDG_CONFIG_HOME } else { Join-Path $HOME '.config' }) 'romtools' }
    else { Join-Path $(if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { $HOME }) 'romtools' }   # where a copy that isn't portable keeps them
$UserDir = if ($env:ROM_USER_DIR -and $env:ROM_USER_DIR.Trim()) { [IO.Path]::GetFullPath($env:ROM_USER_DIR.Trim()) } elseif ($Portable) { $ToolsRoot } else { $ComputerDir }
$RomLogDir = if ((Get-Variable IsLinux -ValueOnly -ErrorAction SilentlyContinue) -and $UserDir -ne $ToolsRoot -and -not $env:ROM_USER_DIR) {
    Join-Path (Join-Path $(if ($env:XDG_STATE_HOME) { $env:XDG_STATE_HOME } else { Join-Path $HOME '.local/state' }) 'romtools') 'logs'
} else { Join-Path $UserDir 'logs' }
$StuckFiles = @{}   # files that could not be moved: still read where they were
function Get-UserFile ([string]$Name) { if ($script:StuckFiles.ContainsKey($Name)) { Join-Path $ToolsRoot $Name } else { Join-Path $script:UserDir $Name } }
function Test-SameBytes ([string]$A, [string]$B) {
    $x = [IO.File]::ReadAllBytes($A); $y = [IO.File]::ReadAllBytes($B)
    if ($x.Length -ne $y.Length) { return $false }
    for ($i = 0; $i -lt $x.Length; $i++) { if ($x[$i] -ne $y[$i]) { return $false } }
    return $true
}
# Once: your own files from tools\roms (where versions before 1.14.0 kept them) to the user folder. Each is copied,
# checked, and only then removed from tools\roms.
function Move-PersonalFiles {
    if ([IO.Path]::GetFullPath($script:UserDir).TrimEnd('\') -ieq [IO.Path]::GetFullPath($ToolsRoot).TrimEnd('\')) { return }
    $moved = @()
    foreach ($name in $script:PersonalFiles) {
        $old = Join-Path $ToolsRoot $name; $new = Join-Path $script:UserDir $name
        if (-not (Test-Path -LiteralPath $old -PathType Leaf)) { continue }
        try {
            if (Test-Path -LiteralPath $new) {
                if (-not (Test-SameBytes $old $new)) {
                    Move-Item -LiteralPath $old -Destination "$old.old" -Force -ErrorAction Stop
                    Write-Warning "$name is in $($script:UserDir) already, which is the one used; the older copy in $ToolsRoot was renamed $name.old"
                } else { Remove-Item -LiteralPath $old -Force -ErrorAction Stop }
                continue
            }
            $null = [IO.Directory]::CreateDirectory($script:UserDir)
            Copy-Item -LiteralPath $old -Destination "$new.part" -Force -ErrorAction Stop
            if (-not (Test-SameBytes $old "$new.part")) { throw 'the copy differs' }
            Move-Item -LiteralPath "$new.part" -Destination $new -Force -ErrorAction Stop
            Remove-Item -LiteralPath $old -Force -ErrorAction Stop
            $moved += $name
        } catch {
            $script:StuckFiles[$name] = $true
            Write-Warning "Could not move $name to $($script:UserDir) ($($_.Exception.Message)); still using it in $ToolsRoot"
        }
    }
    $oldLogs = Join-Path $ToolsRoot 'logs'
    if ((Test-Path -LiteralPath $oldLogs -PathType Container) -and $oldLogs -ine $script:RomLogDir) {
        try {
            $null = [IO.Directory]::CreateDirectory($script:RomLogDir)
            foreach ($f in @(Get-ChildItem -LiteralPath $oldLogs -File)) {
                if (-not (Test-Path -LiteralPath (Join-Path $script:RomLogDir $f.Name))) { Move-Item -LiteralPath $f.FullName -Destination $script:RomLogDir -ErrorAction Stop }
            }
            Remove-Item -LiteralPath $oldLogs -ErrorAction Stop
            $moved += 'logs'
        } catch { }
    }
    if ($moved.Count) { Write-Host "Your own files ($($moved -join ', ')) now live in $($script:UserDir), so new copies of the tools find them. (They were in $ToolsRoot.)" }
}
Move-PersonalFiles
# The plan reports, saved checksums and import list: on this computer, beside the logs (the tools may be opened from another one)
$ReportsHome = Join-Path (Split-Path $RomLogDir -Parent) 'reports'
# Once: the reports kept in tools\roms before 1.20.0. They are copied, not moved: each computer that opens these tools takes them.
function Copy-Reports {
    $old = Join-Path $ToolsRoot 'reports'; $part = "$($script:ReportsHome).$PID.part"
    if (($env:ROM_USER_DIR -and $env:ROM_USER_DIR.Trim()) -or (Test-Path -LiteralPath $script:ReportsHome) -or -not (Test-Path -LiteralPath $old -PathType Container)) { return }
    try {
        $null = [IO.Directory]::CreateDirectory($part)
        foreach ($f in @(Get-ChildItem -LiteralPath $old -Force | Where-Object { $_.Name -ne 'hack-patches' -and $_.Name -notlike '*.tmp' })) { Copy-Item -LiteralPath $f.FullName -Destination $part -Recurse -Force -ErrorAction Stop }
        [IO.Directory]::Move($part, $script:ReportsHome)
        Write-Host "Reports now live in $($script:ReportsHome), on this computer. (They were in $old, and are copied from there.)"
    } catch { Remove-Item -LiteralPath $part -Recurse -Force -ErrorAction SilentlyContinue }   # (only plans and saved time: they are made again)
}
Copy-Reports
# What is remembered for you between runs: in your user environment variables, but a copy on a drive (portable.txt) keeps it in its own
# settings.json, not on the computers it is used on
function Get-Remembered ([string]$Name) {
    if (-not $script:Portable) { return [Environment]::GetEnvironmentVariable($Name, 'User') }
    try { return [string]([IO.File]::ReadAllText((Join-Path $script:UserDir 'settings.json')) | ConvertFrom-Json).$Name } catch { return $null }
}
function Set-Remembered ([string]$Name, [string]$Value) {
    if (-not $script:Portable) { [Environment]::SetEnvironmentVariable($Name, $(if ($Value) { $Value } else { $null }), 'User'); return }
    $f = Join-Path $script:UserDir 'settings.json'; $h = [ordered]@{}
    try { foreach ($p in ([IO.File]::ReadAllText($f) | ConvertFrom-Json).PSObject.Properties) { $h[$p.Name] = $p.Value } } catch { }
    if ($Value) { $h[$Name] = $Value } else { $h.Remove($Name) }
    [IO.File]::WriteAllText($f, ($h | ConvertTo-Json))
}
# 7-Zip: the installed one, else the one the Windows package brings
function Get-SevenZip {
    $own = "$env:ProgramFiles\7-Zip\7z.exe"; $here = Join-Path $ToolsRoot 'runtime\7-Zip\7z.exe'
    if (-not (Test-Path -LiteralPath $own) -and (Test-Path -LiteralPath $here)) { $here } else { $own }
}

# ------------------------------------------------------------------ folders on a drive that has another letter now
$PathSettings = @('Target', 'HostTarget', 'Sources', 'Acquired', 'Workspace', 'SetsFolder', 'TopTarget')
$script:savedPlaces = $null
# @{ 'E:' = the serial number of the volume there now }
function Get-DriveIds {
    if (-not ('RomVolumes' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Collections;
using System.Runtime.InteropServices;
using System.Text;
public static class RomVolumes {
    [DllImport("kernel32.dll")] static extern int SetErrorMode(int m);
    [DllImport("kernel32.dll")] static extern int GetLogicalDrives();
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern int GetDriveTypeW(string r);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool GetVolumeInformationW(string r, StringBuilder n, int ns, out uint serial, IntPtr a, IntPtr b, IntPtr c, int d);
    public static Hashtable Now() {
        var o = new Hashtable(StringComparer.OrdinalIgnoreCase); int old = SetErrorMode(1);   // (no "insert a disk" box for an empty card reader)
        try {
            int bits = GetLogicalDrives();
            for (int i = 0; i < 26; i++) {
                string d = (char)(65 + i) + ":"; uint n;
                if ((bits >> i & 1) == 0) continue;
                int t = GetDriveTypeW(d + "\\");
                if ((t == 2 || t == 3) && GetVolumeInformationW(d + "\\", null, 0, out n, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, 0) && n != 0) o[d] = (long)n;
            }
        } finally { SetErrorMode(old); }
        return o;
    }
}
'@
    }
    return [RomVolumes]::Now()
}
# @{ letter = volume } of these folders, to find them again. A drive that isn't there now keeps what was known of it ($Before), also
# when another drive has its letter.
function Get-DrivesUsed ([string[]]$Paths, $Before) {
    $was = @{}; if ($Before) { foreach ($p in $Before.PSObject.Properties) { $was[$p.Name] = $p.Value } }
    $now = Get-DriveIds; $out = [ordered]@{}
    foreach ($p in $Paths) {
        $p = "$p".Trim(); if ($p.Length -lt 2) { continue }
        $d = $p.Substring(0, 2).ToUpper()
        if ($now[$d] -and (Test-Path -LiteralPath $p)) { $out[$d] = $now[$d] } elseif ($was.ContainsKey($d) -and -not $out.Contains($d)) { $out[$d] = $was[$d] }
    }
    return $out
}
# A saved folder that isn't there: where it is now, when its drive has another letter (told by the volume's serial number) or these
# tools moved along with it (a drive plugged into another computer). The path as it is when it can't be found.
function Find-Again ([string]$Path) {
    if (-not $Path -or $Path.Length -lt 2) { return $Path }
    if ($null -eq $script:savedPlaces) {
        $script:savedPlaces = @{ ToolsAt = ''; Drives = @{}; Now = @{} }
        try {
            $s = [IO.File]::ReadAllText((Get-UserFile 'gui-settings.json')) | ConvertFrom-Json
            $script:savedPlaces.ToolsAt = "$($s.ToolsAt)"
            if ($s.Drives) { foreach ($p in $s.Drives.PSObject.Properties) { $script:savedPlaces.Drives[$p.Name] = $p.Value } }
            if ($script:savedPlaces.Drives.Count) { $script:savedPlaces.Now = Get-DriveIds }
        } catch { }
    }
    $s = $script:savedPlaces; $letter = $Path.Substring(0, 2).ToUpper(); $serial = $s.Drives[$letter]
    $other = $serial -and $s.Now[$letter] -ne $serial
    $moved = $Portable -and $s.ToolsAt -and $s.ToolsAt.TrimEnd('\') -ne $ToolsRoot.TrimEnd('\')
    if (-not ($other -or $moved) -or (Test-Path -LiteralPath $Path)) { return $Path }   # (only then looked at: a server that is off takes long to say so)
    if ($other) { foreach ($d in @($s.Now.Keys)) { if ($s.Now[$d] -eq $serial -and (Test-Path -LiteralPath ($d + $Path.Substring(2)))) { return $d + $Path.Substring(2) } } }
    if ($moved -and $s.ToolsAt -match '^([A-Za-z]:|\\\\)' -and [IO.Path]::GetPathRoot($s.ToolsAt).TrimEnd('\') -eq [IO.Path]::GetPathRoot($Path).TrimEnd('\')) {
        # the same way from the tools to the folder as it was
        $a = @($s.ToolsAt.TrimEnd('\') -split '\\'); $b = @($Path.TrimEnd('\') -split '\\'); $n = 0
        while ($n -lt $a.Count -and $n -lt $b.Count -and $a[$n] -eq $b[$n]) { $n++ }
        $new = $ToolsRoot.TrimEnd('\'); for ($i = $n; $i -lt $a.Count -and $new; $i++) { $new = Split-Path $new -Parent }
        if ($new) { $new = [IO.Path]::Combine($new, (@($b | Select-Object -Skip $n) -join '\')).TrimEnd('\'); if (Test-Path -LiteralPath $new) { return $new } }
    }
    return $Path
}
$DefaultDatDir = Join-Path $ToolsRoot 'dat'
$SavedDatDir = $(if ($env:ROM_DAT_PATH) { $env:ROM_DAT_PATH } else { Get-Remembered 'ROM_DAT_PATH' })
$DatDir = $(if ($SavedDatDir) { $SavedDatDir } else { $DefaultDatDir })
$MaxAgeDays = 30          # No-Intro and genre databases are downloaded again when older (-MaxAgeDays)
$HubMaxAgeDays = 7        # the Homebrew Hub index changes more often
$RefreshDats = $false     # -RefreshDats: download everything again now
$Refreshed = @{}          # files already downloaded in this run

# Reads a script's -DatPath / -MaxAgeDays / -RefreshDats
function Set-DatOptions ($Bound) {
    if ($Bound.ContainsKey('MaxAgeDays')) { $script:MaxAgeDays = [int]$Bound['MaxAgeDays'] }
    $script:RefreshDats = [bool]$Bound['RefreshDats']
    if ($Bound['DatPath']) {
        $new = [IO.Path]::GetFullPath($Bound['DatPath']).TrimEnd('\')
        $null = [IO.Directory]::CreateDirectory($new)
        # moving to an empty folder: bring the databases already downloaded
        if ($new -ne $script:DatDir -and (Test-Path -LiteralPath $script:DatDir) -and -not (Get-ChildItem -LiteralPath $new -Filter 'pc - *.dat')) {
            Write-Host "Copying the databases from $($script:DatDir) to $new" -ForegroundColor Gray
            Copy-Item -Path (Join-Path $script:DatDir '*') -Destination $new -Recurse -Force
        }
        if ($new -ne $script:DatDir.TrimEnd('\')) {
            Set-Remembered 'ROM_DAT_PATH' $new
            Write-Host "Databases are kept in $new from now on (saved as ROM_DAT_PATH)" -ForegroundColor Gray
        }
        $script:DatDir = $new
    }
    $script:GenreDir = Join-Path $script:DatDir 'genre'
    Set-ExtraDats $Bound
}

# Databases shipped with the tools (tools\roms\dat-seed), so a first run works without internet.
# A shipped database is copied in only when that database is missing, dated as when it was packed
# (seed-info.txt), so a download replaces it as soon as it is out of date and the internet works.
# Update-DatSeed.ps1 refreshes the shipped copy from the downloaded one.
$SeedDir = Join-Path $ToolsRoot 'dat-seed'
$SeedRestored = $false
$DownHosts = @{}          # sites that failed in this run: not asked again
function Get-DatKey ([string]$RelPath) { $RelPath -replace ' \(\d{8}-\d{6}\)\.dat$', '' }   # No-Intro names carry their date
function Get-SeedInfo {
    $info = @{}; $file = Join-Path $script:SeedDir 'seed-info.txt'
    if (Test-Path -LiteralPath $file) {
        foreach ($line in [IO.File]::ReadAllLines($file)) {
            if ($line -match '^(\d{4}-\d\d-\d\dT\S+)\t(.+)$') { $info[$Matches[2]] = [DateTime]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind).ToUniversalTime() }
        }
    }
    return $info
}
function Restore-SeedDats {
    if ($script:SeedRestored -or -not (Test-Path -LiteralPath $script:SeedDir)) { return }
    $script:SeedRestored = $true
    $root = $script:DatDir.TrimEnd('\')
    $have = @{}
    if (Test-Path -LiteralPath $root) { foreach ($f in Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.dat') { $have[(Get-DatKey $f.FullName.Substring($root.Length + 1))] = $true } }
    $info = Get-SeedInfo; $n = 0
    foreach ($f in Get-ChildItem -LiteralPath $script:SeedDir -Recurse -File -Filter '*.dat') {
        $rel = $f.FullName.Substring($script:SeedDir.Length + 1)
        if ($have[(Get-DatKey $rel)]) { continue }
        $to = Join-Path $root $rel; $null = [IO.Directory]::CreateDirectory((Split-Path $to))
        Copy-Item -LiteralPath $f.FullName -Destination $to
        if ($info[$rel]) { (Get-Item -LiteralPath $to).LastWriteTimeUtc = $info[$rel] }
        $n++
    }
    if ($n) {
        $when = @($info.Values | Sort-Object)[-1]
        $when = if ($when) { " (packed $($when.ToLocalTime().ToString('yyyy-MM-dd')))" } else { '' }
        Write-Host "Using $n database(s) shipped with the tools$when; newer ones are downloaded when the internet works." -ForegroundColor Gray
    }
}
# A download failed: remember the site so the rest of this run doesn't wait on it again
function Set-HostDown ([string]$Url, $Err) { try { $script:DownHosts[([Uri]$Url).Host] = $true } catch { } }
function Test-HostDown ([string]$Url) { try { return [bool]$script:DownHosts[([Uri]$Url).Host] } catch { return $false } }
function Get-FileDate ([string]$Path) { if (Test-Path -LiteralPath $Path) { (Get-Item -LiteralPath $Path).LastWriteTime.ToString('yyyy-MM-dd') } }

# True when a downloaded file should be fetched again
function Test-Stale ([string]$Path, [int]$Days) {
    if ($script:Refreshed[$Path]) { return $false }
    if ($script:RefreshDats) { return $true }
    return (-not (Test-Path -LiteralPath $Path)) -or (Get-Item -LiteralPath $Path).LastWriteTime -lt (Get-Date).AddDays(-$Days)
}

# The same options as arguments, for another script run in the same run (no -RefreshDats: already done)
function Get-DatArgs {
    return @('-DatPath', $script:DatDir, '-MaxAgeDays', $script:MaxAgeDays, '-ExtraDatFile', $script:ExtraDatFile)
}

# ------------------------------------------------------------------ your extra databases
# Game databases besides No-Intro: Redump, TOSEC, translation or homebrew DATs,
# your own. Logiqx XML (.dat/.xml, or a .zip of them), used to identify and name
# games. Listed in extra-dats.txt (personal, not in git) as "<system> <link or path>";
# also read: any .dat/.xml put in <DatPath>\extra\<system>\.
$ExtraSystems = @('NES', 'SNES', 'GB', 'GBC', 'GBA', 'MD', 'N64', 'PCE', 'WSC', 'NDS', '3DS', 'LYNX', 'A2600', 'A5200', 'GG', 'SMS', 'SG1000', 'A7800', 'COLECO', 'INTV', 'VECTREX', 'CHANF', 'POKEMINI', 'C64', 'VB', 'NGP', 'PS1', 'PS2', 'PSP', 'SAT', 'DC', 'PCECD', 'SCD')
$SavedExtraDatFile = Get-Remembered 'ROM_EXTRA_DATS'
$ExtraDatFile = $(if ($SavedExtraDatFile) { $SavedExtraDatFile } else { Get-UserFile 'extra-dats.txt' })
$ExtraDatHeader = @'
# Your extra game databases, used besides No-Intro to identify and name games.
# One per line: <system> <link or path>. Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS 3DS LYNX A2600 A5200 GG SMS SG1000 A7800 COLECO INTV VECTREX CHANF POKEMINI C64 VB NGP PS1 PS2 PSP SAT DC PCECD SCD.
# Logiqx XML DATs (.dat or .xml, or a .zip holding them), e.g. from DAT-o-matic,
# Redump, TOSEC or a translation group. Links are downloaded to
# <DatPath>\extra\<system> and refreshed like the other databases (-MaxAgeDays).
#   N64 https://example.com/my-n64-homebrew.dat
#   SNES D:\DATs\SNES translations.xml
# Add lines here, or run a script with -ExtraDat "N64=https://...".
# This file is yours: it is listed in .gitignore and never committed.

'@

function Set-ExtraDats ($Bound) {
    if ($Bound['ExtraDatFile']) {
        $new = [IO.Path]::GetFullPath($Bound['ExtraDatFile'])
        $changed = $new -ne $script:ExtraDatFile
        $script:ExtraDatFile = $new
        if ($changed) {
            Set-Remembered 'ROM_EXTRA_DATS' $new
            Write-Host "Extra databases are listed in $new from now on (saved as ROM_EXTRA_DATS)" -ForegroundColor Gray
        }
    }
    if (-not (Test-Path -LiteralPath $script:ExtraDatFile)) {
        $null = [IO.Directory]::CreateDirectory((Split-Path $script:ExtraDatFile -Parent))
        [IO.File]::WriteAllText($script:ExtraDatFile, ($ExtraDatHeader -replace '\r?\n', "`r`n"))
    }
    $have = @(Get-ExtraDatList)
    foreach ($e in @($Bound['ExtraDat'] | Where-Object { $_ })) {
        if ($e -notmatch '^\s*(\w+)\s*[=\s]\s*(.+?)\s*$' -or $Matches[1].ToUpper() -notin $ExtraSystems) {
            throw "-ExtraDat: use <system>=<link or path>, e.g. N64=https://example.com/n64.dat. Systems: $($ExtraSystems -join ' ')"
        }
        $sys = $Matches[1].ToUpper(); $where = $Matches[2]
        if (@($have | Where-Object { $_.System -eq $sys -and $_.Where -eq $where }).Count) { continue }
        [IO.File]::AppendAllText($script:ExtraDatFile, "$sys $where`r`n")
        Write-Host "Added to your extra databases: $sys $where" -ForegroundColor Gray
    }
}

# The lines of extra-dats.txt: System, Where
function Get-ExtraDatList {
    if (-not (Test-Path -LiteralPath $script:ExtraDatFile)) { return @() }
    foreach ($l in [IO.File]::ReadAllLines($script:ExtraDatFile)) {
        $t = $l.Trim()
        if (-not $t -or $t.StartsWith('#')) { continue }
        if ($t -match '^(\w+)\s+(.+)$' -and $Matches[1].ToUpper() -in $ExtraSystems) { [pscustomobject]@{ System = $Matches[1].ToUpper(); Where = $Matches[2].Trim() } }
        else { Write-Warning "extra-dats.txt: not understood: $t" }
    }
}

# The extra database files for one system, downloading or refreshing linked ones
function Get-ExtraDatFiles ([string]$System) {
    $dir = Join-Path (Join-Path $script:DatDir 'extra') $System
    foreach ($e in @(Get-ExtraDatList | Where-Object { $_.System -eq $System })) {
        if ($e.Where -match '^https?://') {
            $leaf = [Uri]::UnescapeDataString((([Uri]$e.Where).AbsolutePath -split '/')[-1]) -replace '[\\/:*?"<>|]', '_'
            if (-not $leaf) { $leaf = 'database.dat' }
            $null = [IO.Directory]::CreateDirectory($dir)
            $marker = Join-Path $dir ('.from-' + $leaf + '.txt')
            if (Test-Stale $marker $script:MaxAgeDays) {
                try {
                    $tmp = Join-Path $dir ($leaf + '.part')
                    Invoke-WebRequest -UseBasicParsing $e.Where -OutFile $tmp
                    if ([IO.Path]::GetExtension($leaf) -eq '.zip') {
                        Add-Type -AssemblyName System.IO.Compression.FileSystem
                        $z = [IO.Compression.ZipFile]::OpenRead($tmp)
                        try { foreach ($en in $z.Entries) { if ($en.Name -match '\.(dat|xml)$') { [IO.Compression.ZipFileExtensions]::ExtractToFile($en, (Join-Path $dir $en.Name), $true) } } }
                        finally { $z.Dispose() }
                        Remove-Item -LiteralPath $tmp
                    } else { Move-Item -LiteralPath $tmp -Destination (Join-Path $dir $leaf) -Force }
                    [IO.File]::WriteAllText($marker, $e.Where)
                    $script:Refreshed[$marker] = $true
                    Write-Host "Downloaded extra database for ${System}: $leaf" -ForegroundColor Gray
                } catch { Write-Warning "Could not download extra database $($e.Where): $($_.Exception.Message)" }
            }
        } elseif (Test-Path -LiteralPath $e.Where -PathType Container) {
            Get-ChildItem -LiteralPath $e.Where -File | Where-Object { $_.Extension -match '^\.(dat|xml)$' }
        } elseif (Test-Path -LiteralPath $e.Where) {
            Get-Item -LiteralPath $e.Where
        } else { Write-Warning "Extra database not found: $($e.Where)" }
    }
    if (Test-Path -LiteralPath $dir) { Get-ChildItem -LiteralPath $dir -File | Where-Object { $_.Extension -match '^\.(dat|xml)$' } }
}
$DatSource = 'https://github.com/dantob/auto-datfile-generator/releases/download/Daily_Rebuild/no-intro_parent-clone.zip'

# The databases each system needs, by the start of their file names
$DatNames = @(
    'Nintendo - Nintendo Entertainment System (Headerless) (Parent'
    'Nintendo - Super Nintendo Entertainment System (Parent'
    'Nintendo - Game Boy (Parent'
    'Nintendo - Game Boy Color (Parent'
    'Nintendo - Game Boy Advance (Parent'
    'Sega - Mega Drive - Genesis (Parent'
    'Sega - 32X (Parent'
    'Nintendo - Nintendo 64 (BigEndian) (Parent'
    'NEC - PC Engine - TurboGrafx-16 (Parent'
    'NEC - PC Engine SuperGrafx (Parent'
    'Bandai - WonderSwan Color (Parent'
    'Bandai - WonderSwan (Parent'
    'Nintendo - Nintendo DS (Decrypted) (Parent'
    'Nintendo - Nintendo 3DS (Decrypted) (Parent'
    'Nintendo - New Nintendo 3DS (Decrypted) (Parent'
    'Nintendo - Nintendo 3DS (Encrypted) (Parent'
    'Nintendo - New Nintendo 3DS (Encrypted) (Parent'
    'Atari - Atari Lynx (LYX) (Parent'
    'Atari - Atari Lynx (LNX) (Parent'
    'Atari - Atari 2600 (Parent'
    'Atari - Atari 5200 (Parent'
    'Sega - Game Gear (Parent'
    'Sega - Master System - Mark III (Parent'
    'Sega - SG-1000 - SC-3000 (Parent'
    'Atari - Atari 7800 (BIN) (Parent'
    'Atari - Atari 7800 (A78) (Parent'
    'Coleco - ColecoVision (Parent'
    'Mattel - Intellivision (Parent'
    'GCE - Vectrex (Parent'
    'Fairchild - Channel F (Parent'
    'Nintendo - Pokemon Mini (Parent'
    'Commodore - Commodore 64 (Parent'
    'Nintendo - Virtual Boy (Parent'
    'SNK - NeoGeo Pocket Color (Parent'
    'SNK - NeoGeo Pocket (Parent'
)

# Downloads the databases when they are missing, older than $MaxAgeDays, or -RefreshDats was given
function Update-Dats {
    $null = [IO.Directory]::CreateDirectory($DatDir)
    Restore-SeedDats
    Update-RedumpDats
    if ($script:Refreshed['nointro']) { return }
    $have = @(Get-ChildItem $DatDir -Filter 'pc - *.dat' | Where-Object { $_.Name -notmatch '\(Redump\)\.dat$' })
    $fresh = -not $script:RefreshDats -and $have.Count -ge $DatNames.Count -and
             @($have | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$script:MaxAgeDays) }).Count -eq 0
    if ($fresh) { return }
    if ($have.Count -and (Test-HostDown $DatSource)) { return }

    Write-Host 'Downloading the No-Intro databases (about 100 MB)...' -ForegroundColor Gray
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $zipPath = Join-Path $DatDir 'download.zip'
    $old = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
    try { Invoke-WebRequest -UseBasicParsing $DatSource -OutFile $zipPath }
    catch {
        Set-HostDown $DatSource $_
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath }
        if (-not $have.Count) { throw "Could not download the No-Intro databases and there is no copy to fall back on (connect to the internet once): $($_.Exception.Message)" }
        $when = @($have | Sort-Object LastWriteTime)[0].LastWriteTime.ToString('yyyy-MM-dd')
        Write-Warning "Could not download the No-Intro databases ($($_.Exception.Message)). Carrying on with the copies you have (oldest from $when)."
        $script:Refreshed['nointro'] = $true
        return
    } finally { $ProgressPreference = $old }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
    try {
        foreach ($name in $DatNames) {
            $entry = $zip.Entries | Where-Object { $_.Name.StartsWith($name) } | Select-Object -First 1
            if (-not $entry) { Write-Warning "Not in the download: $name"; continue }
            Get-ChildItem $DatDir -Filter "pc - $name*" | Remove-Item
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $DatDir "pc - $($entry.Name)"), $true)
        }
    } finally { $zip.Dispose() }
    Remove-Item $zipPath
    $script:Refreshed['nointro'] = $true
}

# A disc image's (or a disc track's) system from its header, when it says: 'PSP' for a PSP UMD image, 'SAT' for
# a Saturn disc (SEGA SEGASATURN at the start, in a 2048- or 2352-byte sector), 'PCECD' for a TurboGrafx-CD /
# PC Engine CD data track (PC Engine CD-ROM SYSTEM in its second sector), 'SCD' for a Sega CD / Mega-CD disc (SEGADISCSYSTEM
# at the start), else $null
function Get-IsoSystem ([string]$Path) {
    try {
        $fs = [IO.File]::OpenRead($Path)
        try {
            $f = New-Object byte[] 0x1400; $nf = $fs.Read($f, 0, 0x1400)
            $null = $fs.Seek(0x8000, 'Begin'); $b = New-Object byte[] 64; $n = $fs.Read($b, 0, 64)
        } finally { $fs.Dispose() }
    } catch { return $null }
    if ($nf -ge 31 -and ([Text.Encoding]::ASCII.GetString($f, 0, 15) -eq 'SEGA SEGASATURN' -or [Text.Encoding]::ASCII.GetString($f, 16, 15) -eq 'SEGA SEGASATURN')) { return 'SAT' }
    if ($nf -ge 32 -and [Text.Encoding]::ASCII.GetString($f, 0, 32) -cmatch '(?s)^(.{16})?SEGA(DISC|BOOTDISC|DATADISC)') { return 'SCD' }
    if ($nf -gt 0 -and [Text.Encoding]::ASCII.GetString($f, 0, $nf).Contains('PC Engine CD-ROM SYSTEM')) { return 'PCECD' }
    if ($n -ge 16 -and [Text.Encoding]::ASCII.GetString($b, 1, 5) -eq 'CD001' -and [Text.Encoding]::ASCII.GetString($b, 8, 8) -eq 'PSP GAME') { return 'PSP' }
    return $null
}

# A Sega CD game's version for the 32X (it needs both add-ons): a game of its own beside the plain one, as 32X cartridges are
$Cd32X = '\((?:Sega|Mega)[- ]CD 32X\)'
# Disc systems: Redump databases (no parent/clone links; versions are grouped by title)
$RedumpDats = [ordered]@{
    'Sony - PlayStation'   = 'http://redump.org/datfile/psx/'
    'Sony - PlayStation 2' = 'http://redump.org/datfile/ps2/'
    'Sega - Dreamcast'     = 'http://redump.org/datfile/dc/'
    'Sega - Saturn'        = 'http://redump.org/datfile/ss/'
    'NEC - PC Engine CD & TurboGrafx CD' = 'http://redump.org/datfile/pce/'
    'Sony - PlayStation Portable' = 'http://redump.org/datfile/psp/'
    'Sega - Mega CD & Sega CD' = 'http://redump.org/datfile/mcd/'
}

# Downloads the Redump databases when missing or older than $MaxAgeDays, saved as
# "pc - <system> (Redump).dat" without the DTD line, so any XML reader takes them
function Update-RedumpDats {
    foreach ($name in $RedumpDats.Keys) {
        $path = Join-Path $DatDir "pc - $name (Redump).dat"
        if (-not (Test-Stale $path $script:MaxAgeDays)) { continue }
        if ((Test-HostDown $RedumpDats[$name]) -and (Test-Path -LiteralPath $path)) { continue }
        Write-Host "Downloading the Redump database for $name..." -ForegroundColor Gray
        $tmp = Join-Path $DatDir 'redump-download.zip'
        try {
            $old = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
            try { Invoke-WebRequest -UseBasicParsing $RedumpDats[$name] -OutFile $tmp -UserAgent 'rom-tools/1.0' } finally { $ProgressPreference = $old }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $z = [IO.Compression.ZipFile]::OpenRead($tmp)
            try {
                $e = @($z.Entries | Where-Object { $_.Name -match '\.dat$' })[0]
                $sr = New-Object IO.StreamReader($e.Open()); $text = $sr.ReadToEnd(); $sr.Close()
            } finally { $z.Dispose() }
            [IO.File]::WriteAllText($path, ($text -replace '<!DOCTYPE[^>]*>', ''))
            $script:Refreshed[$path] = $true
        } catch {
            Set-HostDown $RedumpDats[$name] $_
            $kept = if (Test-Path -LiteralPath $path) { " Carrying on with the copy from $(Get-FileDate $path)." } else { '' }
            Write-Warning "Could not download the Redump database for ${name}: $($_.Exception.Message).$kept"
        }
        finally { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp } }
    }
}

# Loads one database. Returns its games: Name, Parent, Title, Regions, Roms, Category
function Read-DatGames ([string]$NameStart) {
    Restore-SeedDats   # (a new copy of the tools has none unpacked yet)
    $file = Get-ChildItem $DatDir -Filter "pc - *$NameStart*" | Select-Object -First 1
    if (-not $file) { throw "No database for '$NameStart' in $DatDir" }
    [xml]$x = [IO.File]::ReadAllText($file.FullName)
    $clones = [bool]$x.SelectSingleNode('/datafile/game[@cloneof]')
    foreach ($g in $x.datafile.game) {
        $name = $g.name
        $regions = @()
        if ($name -match '^[^(]*\(([^)]+)\)') { $regions = @($Matches[1] -split ',\s*') }
        $title = ($name -replace '\s*\(.*$', '').Trim()
        [pscustomobject]@{
            Name = $name
            # without parent/clone links (Redump), every version of a title is one game
            Parent = $(if ($g.GetAttribute('cloneof')) { $g.GetAttribute('cloneof') } elseif ($clones) { $name } else { $title + $(if ($name -match $Cd32X) { ' (32X)' } else { '' }) })
            Title = $title
            Regions = $regions
            Roms = @($g.rom)
            Category = "$($g.category)"
        }
    }
}

# Puts a moved article back in front, for matching titles written either way:
#   "Legend of Zelda, The - Link's Awakening"  (No-Intro)
#   "Legend of Zelda - Link's Awakening, The"  (our names)
#   -> "The Legend of Zelda - Link's Awakening"
function Move-Article ([string]$Title) {
    $t = ($Title -replace '\s+', ' ').Trim()
    $parts = $t -split ' - ', 2
    if ($parts[0] -match '^(.*?)\s*,\s*(The|A|An|Le|La|Les|Die|Der|Das|El|Los|Las|Il|De)$') {
        $parts[0] = "$($Matches[2]) $($Matches[1])"
        return ($parts -join ' - ')
    }
    if ($parts.Count -gt 1 -and $t -match '^(.*?)\s*,\s*(The)$') { return "$($Matches[2]) $($Matches[1])" }
    return $t
}

# Our names: a leading "The" goes to the very end of the name, after any subtitle:
#   "The Legend of Zelda - A Link to the Past" / "Legend of Zelda, The - A Link to the Past"
#   -> "Legend of Zelda - A Link to the Past, The"
# Any capitalisation; other articles stay in front; a "The" inside the name stays.
# Spelling fixes for names that come out wrong (regex -> replacement), applied to every title
$TitleFixes = [ordered]@{
    '(?i)\bNight Mare Busters\b' = 'Nightmare Busters'
    '^007 - GoldenEye$' = 'GoldenEye 007'
    '^Timon and Pumbaa$' = "Timon & Pumbaa's Jungle Games"   # the internal title of a chip dump of it
}
function Format-Title ([string]$Title) {
    $t = Move-Article $Title
    foreach ($f in $TitleFixes.Keys) { $t = $t -replace $f, $TitleFixes[$f] }
    return $t
}

# ------------------------------------------------------------------ regions
# Which release of a game to prefer. "USA" covers World and Canada releases,
# "Europe" (or "PAL") every PAL country; any other No-Intro region means itself.
$PalCountries = 'Europe|Australia|Germany|France|Spain|Italy|UK|United Kingdom|Sweden|Netherlands|Scandinavia|Denmark|Finland|Norway|Portugal|Greece|Poland|Austria|Switzerland|Belgium|New Zealand'   # (not Russia: releases there are its own, in Russian)
$KnownRegions = @(@('USA', 'World', 'Canada', 'Japan', 'Asia', 'Korea', 'China', 'Taiwan', 'Hong Kong', 'Brazil', 'Mexico', 'Latin America', 'Argentina', 'India', 'South Africa', 'Israel', 'Turkey', 'Russia') + ($PalCountries -split '\|')) | Select-Object -Unique
$DefaultRegionOrder = @('USA', 'Japan', 'Europe')
$RegionOrder = $DefaultRegionOrder

# Reads a script's -Region / -RegionOrder into $RegionOrder, and returns it
function Resolve-RegionOrder ($Bound) {
    $fix = {
        param($r)
        $r = "$r".Trim() -replace '^(PAL|EU|EUR)$', 'Europe' -replace '^(US|U\.S\.|U\.S\.A\.|America)$', 'USA' -replace '^(JP|JPN)$', 'Japan'
        $known = @($KnownRegions | Where-Object { $_ -eq $r })
        if (-not $known) { throw "Unknown region '$r'. Use any of: $($KnownRegions -join ', ') (PAL = Europe)." }
        return $known[0]
    }
    $order = if ($Bound['RegionOrder']) { @($Bound['RegionOrder'] -split ',' | Where-Object { $_.Trim() } | ForEach-Object { & $fix $_ }) } else { $DefaultRegionOrder }
    if ($Bound['Region']) {
        $first = & $fix $Bound['Region']
        $rest = if ($Bound['RegionOrder']) { $order } elseif ($first -ne 'Europe' -and $first -match "^($PalCountries)$") { @('Europe', 'USA', 'Japan') } else { $DefaultRegionOrder }
        $order = @($first) + @($rest | Where-Object { $_ -ne $first })
    }
    $script:RegionOrder = @($order | Select-Object -Unique)
    return $script:RegionOrder
}

# True when a release's regions count as this -RegionOrder entry
function Test-RegionToken ([string[]]$Regions, [string]$Token) {
    switch ($Token) {
        'USA'    { return [bool]($Regions -match '^(USA|World|Canada)$') }
        'Europe' { return [bool]($Regions -match "^($PalCountries)$") }
        default  { return $Regions -contains $Token }
    }
}

# Why a game of these regions isn't taken when only the regions chosen (ticked) are, or ''
function Get-RegionLeftOut ([string[]]$Regions, [string[]]$Order = $script:RegionOrder) {
    $have = @($Regions | Where-Object { $_ })
    if (-not $have.Count) { return '' }
    foreach ($t in $Order) { if (Test-RegionToken $have $t) { return '' } }
    "region not ticked: $($have -join ', ')"
}

# Lower is better, following $RegionOrder; regions not in it come after, unknown last
function Get-RegionIndex ([string[]]$Regions) {
    for ($i = 0; $i -lt $RegionOrder.Count; $i++) {
        if (Test-RegionToken $Regions $RegionOrder[$i]) {
            if ($RegionOrder[$i] -eq 'USA' -and -not ($Regions -match '^(USA|World)$')) { return $i + 0.5 }   # Canada only
            return $i
        }
    }
    return $RegionOrder.Count + $(if (@($Regions).Count) { 0 } else { 1 })
}

# A sort key that orders text the same way everywhere (case ignored, character by character),
# for breaking ties: the Python version sorts by the same key
function Get-OrdinalKey ([string]$Text) { [BitConverter]::ToString([Text.Encoding]::BigEndianUnicode.GetBytes($Text.ToUpperInvariant())) -replace '-', '' }

# A title reduced to letters and digits, for comparing names
function ConvertTo-Key ([string]$Title) {
    $t = Move-Article $Title
    return (($t -replace '&', 'and' -replace '[^\p{L}\p{N}]', '').ToLowerInvariant())
}

# ------------------------------------------------------------------ top games (experimental)
# Top games: where each system's games are in each ratings source: LaunchBox platforms, IGDB platform ids, RAWG platform names
$TopSources = [ordered]@{
    NES = @(@('Nintendo Entertainment System'), @(18), @('NES'))
    SNES = @(@('Super Nintendo Entertainment System'), @(19), @('SNES'))
    GB = @(@('Nintendo Game Boy'), @(33), @('Game Boy'))
    GBC = @(@('Nintendo Game Boy Color'), @(22), @('Game Boy Color'))
    GBA = @(@('Nintendo Game Boy Advance'), @(24), @('Game Boy Advance'))
    MD = @(@('Sega Genesis', 'Sega 32X'), @(29, 30), @('Genesis', 'SEGA 32X'))
    N64 = @(@('Nintendo 64'), @(4), @('Nintendo 64'))
    PCE = @(@('NEC TurboGrafx-16', 'PC Engine SuperGrafx'), @(86, 128), @())
    WSC = @(@('WonderSwan Color', 'WonderSwan'), @(123, 57), @())
    NDS = @(@('Nintendo DS'), @(20), @('Nintendo DS'))
    '3DS' = @(@('Nintendo 3DS'), @(37), @('Nintendo 3DS'))
    LYNX = @(@('Atari Lynx'), @(61), @('Atari Lynx'))
    A2600 = @(@('Atari 2600'), @(59), @('Atari 2600'))
    A5200 = @(@('Atari 5200'), @(66), @('Atari 5200'))
    GG = @(@('Sega Game Gear'), @(35), @('Game Gear'))
    SMS = @(@('Sega Master System'), @(64), @('SEGA Master System'))
    SG1000 = @(@('Sega SG-1000'), @(84), @())
    A7800 = @(@('Atari 7800'), @(60), @('Atari 7800'))
    COLECO = @(@('ColecoVision'), @(68), @())
    INTV = @(@('Mattel Intellivision'), @(67), @())
    VECTREX = @(@('GCE Vectrex'), @(70), @())
    CHANF = @(@('Fairchild Channel F'), @(127), @())
    POKEMINI = @(@('Nintendo Pokemon Mini'), @(166), @())
    C64 = @(@('Commodore 64'), @(15), @())
    VB = @(@('Nintendo Virtual Boy'), @(87), @())
    NGP = @(@('SNK Neo Geo Pocket Color', 'SNK Neo Geo Pocket'), @(120, 119), @())
    PS1 = @(@('Sony Playstation'), @(7), @('PlayStation'))
    PS2 = @(@('Sony Playstation 2'), @(8), @('PlayStation 2'))
    PSP = @(@('Sony PSP'), @(38), @('PSP'))
    SAT = @(@('Sega Saturn'), @(32), @('SEGA Saturn'))
    DC = @(@('Sega Dreamcast'), @(23), @('Dreamcast'))
    PCECD = @(@('NEC TurboGrafx-CD'), @(150), @())
    SCD = @(@('Sega CD', 'Sega CD 32X'), @(78, 482), @('SEGA CD'))
    ARCADE = @(@('Arcade'), @(52), @())
}

# How many games LaunchBox rates for each system (for the window), from Get-TopGames' ratings file: a hashtable, $null
# before the first download, or $false with -CachedOnly when they have not been counted yet. Counting takes a few
# seconds, once per download: the counts are kept next to the ratings.
$script:TopCountsCache = $null
function Get-TopRatedCounts ([switch]$IncludeHacks, [switch]$CachedOnly) {
    $p = Join-Path (Join-Path $DatDir 'ratings') 'launchbox-ratings-5.tsv'
    if (-not (Test-Path -LiteralPath $p)) { return $null }
    $stamp = "$((Get-Item -LiteralPath $p).LastWriteTimeUtc.Ticks)"
    $side = Join-Path (Join-Path $DatDir 'ratings') 'launchbox-counts-5.tsv'
    $col = if ($IncludeHacks) { 2 } else { 1 }
    if (-not $script:TopCountsCache -or $script:TopCountsCache.Stamp -ne $stamp) {
        $script:TopCountsCache = $null
        if (Test-Path -LiteralPath $side) {
            $lines = [IO.File]::ReadAllLines($side)
            if ($lines.Count -and $lines[0] -eq $stamp) {
                $c = @{ Stamp = $stamp; Rows = @{} }
                foreach ($l in $lines[1..($lines.Count - 1)]) { $f = $l.Split("`t"); if ($f.Count -ge 3) { $c.Rows[$f[0]] = @(0, [int]$f[1], [int]$f[2]) } }
                $script:TopCountsCache = $c
            }
        }
    }
    if (-not $script:TopCountsCache) {
        if ($CachedOnly) { return $false }
        $plain = @{}; $hacks = @{}
        foreach ($line in [IO.File]::ReadAllLines($p, [Text.Encoding]::UTF8)) {
            if (-not $line.StartsWith("G`t")) { continue }
            $f = $line.Split("`t")
            if ($f[5] -eq 'DLC' -or (Test-Compilation $f[2])) { continue }
            $k = ConvertTo-TopKey $f[2]
            if (-not $hacks.ContainsKey($f[1])) { $hacks[$f[1]] = New-Object System.Collections.Generic.HashSet[string]; $plain[$f[1]] = New-Object System.Collections.Generic.HashSet[string] }
            [void]$hacks[$f[1]].Add($k)
            if ($f[5] -ne 'ROM Hack') { [void]$plain[$f[1]].Add($k) }
        }
        $c = @{ Stamp = $stamp; Rows = @{} }; $out = New-Object System.Collections.Generic.List[string]; $out.Add($stamp)
        foreach ($s in $TopSources.Keys) {
            $a = New-Object System.Collections.Generic.HashSet[string]; $b = New-Object System.Collections.Generic.HashSet[string]
            foreach ($pl in $TopSources[$s][0]) { if ($plain.ContainsKey($pl)) { $a.UnionWith($plain[$pl]); $b.UnionWith($hacks[$pl]) } }
            $c.Rows[$s] = @(0, $a.Count, $b.Count); $out.Add("$s`t$($a.Count)`t$($b.Count)")
        }
        try { [IO.File]::WriteAllLines($side, [string[]]$out) } catch { }
        $script:TopCountsCache = $c
    }
    $r = @{}
    foreach ($s in $script:TopCountsCache.Rows.Keys) { $r[$s] = $script:TopCountsCache.Rows[$s][$col] }
    return $r
}

# Get-TopGames.ps1 writes one ranking per system to the folder in ROM_TOP_RANKS and runs the build scripts with it:
# they then keep only the best-rated games they find (Select-TopGames). Without ROM_TOP_RANKS nothing changes.
# A ranking file: "N<tab>how many", then "K<tab>title key<tab>rank" and "S<tab>arcade set<tab>rank" lines.
function ConvertTo-TopKey ([string]$Title) {
    # ConvertTo-Key, with accents dropped (Pokemon with or without its accent is the same game)
    $n = "$Title".Normalize([Text.NormalizationForm]::FormKD)
    $sb = New-Object Text.StringBuilder
    foreach ($ch in $n.ToCharArray()) { if ([Globalization.CharUnicodeInfo]::GetUnicodeCategory($ch) -ne 'NonSpacingMark') { [void]$sb.Append($ch) } }
    return (ConvertTo-Key $sb.ToString())
}
$script:TopCache = @{}
function Get-TopRanks ([string]$System) {
    if (-not $env:ROM_TOP_RANKS) { return $null }
    if (-not $script:TopCache.ContainsKey($System)) {
        # "N<tab>how many", "L<tab>last rank above the quality cut" (none: all count), then
        # "K<tab>title key<tab>rank", "S<tab>arcade set<tab>rank" and "X<tab>title key<tab>why it is not ranked" lines
        $t = @{ N = 0; Last = $null; Keys = (New-Object Collections.Hashtable ([StringComparer]::Ordinal)); Sets = (New-Object Collections.Hashtable ([StringComparer]::Ordinal))
                Out = (New-Object Collections.Hashtable ([StringComparer]::Ordinal)) }   # keys compare exactly, as in Python
        $p = Join-Path $env:ROM_TOP_RANKS "$System.tsv"
        if (Test-Path -LiteralPath $p) {   # no file: no ratings for this system, so nothing is a top game
            foreach ($line in [IO.File]::ReadAllLines($p, [Text.Encoding]::UTF8)) {
                $f = $line.Split("`t")
                if ($f[0] -eq 'N') { $t.N = [int]$f[1] }
                elseif ($f[0] -eq 'K' -and -not $t.Keys.ContainsKey($f[1])) { $t.Keys[$f[1]] = [int]$f[2] }
                elseif ($f[0] -eq 'S' -and -not $t.Sets.ContainsKey($f[1])) { $t.Sets[$f[1]] = [int]$f[2] }
                elseif ($f[0] -eq 'L') { $t.Last = [int]$f[1] }
                elseif ($f[0] -eq 'X' -and $f.Count -gt 2 -and -not $t.Out.ContainsKey($f[1])) { $t.Out[$f[1]] = $f[2] }
            }
        }
        $script:TopCache[$System] = $t
    }
    return $script:TopCache[$System]
}
# The best rank of a game known by these names (titles; 'set:<name>' for arcade sets), or $null
function Get-TopRank ([string]$System, [string[]]$Names) {
    $t = Get-TopRanks $System; $best = $null
    foreach ($n in $Names) {
        if (-not $n) { continue }
        $r = $null
        if ($n.StartsWith('set:')) { $k = $n.Substring(4).ToLowerInvariant(); if ($t.Sets.ContainsKey($k)) { $r = $t.Sets[$k] } }
        else { $k = ConvertTo-TopKey $n; if ($k -and $t.Keys.ContainsKey($k)) { $r = $t.Keys[$k] } }
        if ($null -ne $r -and ($null -eq $best -or $r -lt $best)) { $best = $r }
    }
    return $best
}
# Keeps the N best-ranked items (a top-games run), dropping the others with the reason (& $Drop item why); returns
# the kept ones. Outside a top-games run, returns the items unchanged. Writes "<System>.picked.tsv" (rank, a name).
# (unusual variable names: the callbacks run inside this function and see its variables)
function Select-TopGames ([string]$TopSystem, $TopItems, [scriptblock]$TopNamesOf, [scriptblock]$TopOnDrop) {
    $topT = Get-TopRanks $TopSystem
    if ($TopItems -is [System.Collections.Generic.List[object]]) { $TopItems = $TopItems.ToArray() }   # (@() of such a list is an error in Windows PowerShell)
    if ($null -eq $topT) { return ,@($TopItems) }
    $topRanked = New-Object System.Collections.Generic.List[object]
    foreach ($topIt in @($TopItems)) {
        $topNames = @(& $TopNamesOf $topIt)
        $topR = Get-TopRank $TopSystem $topNames
        if ($null -eq $topR) {
            $topWhy = $null
            foreach ($topN in $topNames) { if ($topN -and -not $topN.StartsWith('set:') -and $null -eq $topWhy) { $topK = ConvertTo-TopKey $topN; if ($topT.Out.ContainsKey($topK)) { $topWhy = $topT.Out[$topK] } } }
            & $TopOnDrop $topIt $(if ($topWhy) { "not ranked: $topWhy" } else { 'not a top game (no rating found for it)' })
        }
        elseif ($null -ne $topT.Last -and $topR -gt $topT.Last) { & $TopOnDrop $topIt "rated in this system's bottom third (#$topR)" }
        else { $topRanked.Add(@{ R = $topR; I = $topIt; N = $topRanked.Count }) }
    }
    $topKept = New-Object System.Collections.Generic.List[object]; $topUsed = @{}; $topPicked = New-Object System.Collections.Generic.List[string]
    foreach ($topX in @($topRanked | Sort-Object { $_.R }, { $_.N })) {
        if ($topUsed.ContainsKey($topX.R)) { & $TopOnDrop $topX.I "another version of top game #$($topX.R) is kept" }
        elseif ($topKept.Count -ge $topT.N) { & $TopOnDrop $topX.I "not in the top $($topT.N) (rated #$($topX.R))" }
        else { $topUsed[$topX.R] = $true; $topKept.Add($topX.I); $topPicked.Add("$($topX.R)`t$(@(& $TopNamesOf $topX.I | Where-Object { $_ })[0])") }
    }
    try { [IO.File]::WriteAllText((Join-Path $env:ROM_TOP_RANKS "$TopSystem.picked.tsv"), $(if ($topPicked.Count) { ($topPicked -join "`n") + "`n" } else { '' }), (New-Object Text.UTF8Encoding $false)) } catch { }
    return ,$topKept.ToArray()
}

# Kinds of game a script leaves out only when given -Drop<Name> (or -DropAll).
# Keep: titles kept even then (more exceptions, for every kind, in $NotBoardWords).
# Genres are libretro-database names. Title words are only used for games that
# database doesn't list. Tags are Homebrew Hub tags.
$Categories = [ordered]@{
    Board       = @{ Genres = @('Board', 'Card', 'Gambling')
                     Tags   = @('board', 'board game', 'card game', 'cards', 'chess', 'casino', 'gambling', 'mahjong', 'solitaire')
                     Words  = 'mah-?jongg?|shogi|chess|igo|othello|reversi|backgammon|checkers|draughts|solitaire|poker|blackjack|casino|bingo|monopoly|scrabble|boggle|yahtzee|battleship|cluedo|hanafuda|koi-?koi|pachinko|pachi-?slot|pachislot|slots?|dominoe?s|uno|parcheesi|ludo|connect four|sugoroku|renju|gomoku' }
    Puzzle      = @{ Genres = @('Puzzle', 'Thinking')
                     Tags   = @('puzzle', 'sudoku', 'word game')
                     Words  = 'sudoku|crosswords?|cross words?|picross|nonograms?|illust ?logic|word search|puzzles?|tangram|jigsaw|hangman|tower of hanoi' }
    Quiz        = @{ Genres = @('Quiz')
                     Tags   = @('quiz', 'trivia')
                     Words  = 'trivial|trivia|quiz|jeopardy!?|wheel of fortune' }
    Racing      = @{ Genres = @('Racing')
                     Tags   = @('racing')
                     Words  = 'racing|racer|rally|grand prix|nascar|motocross|drag race' }
    Educational = @{ Genres = @('Educational')
                     Tags   = @('educational', 'education')
                     Words  = 'learn|learning|alphabet|ABCs?|math|spelling|typing|phonics|preschool|educational|lessons?|tutor|flash ?cards?|vocabulary|geography' }
    Sports      = @{ Genres = @('Sports', 'Hunting and Fishing', 'Sports with Animals')
                     Tags   = @('sports', 'sport', 'fishing')
                     Words  = 'baseball|football|soccer|basketball|hoops|tennis|golf|hockey|bowling|boxing|wrestling|wrestle|volleyball|fishing|skateboard(ing)?|snowboard(ing)?|skiing|cricket|rugby|NBA|NFL|NHL|MLB|NCAA|FIFA|billiards|snooker|darts|olympics?|decathlon|track & field|surfing|BMX|yakyuu|oozumou|keiba|jockey'
                     Keep   = '\b(' + (@(
                         # arcade, fantasy and character sports
                         'Mario (Golf|Tennis|Power Tennis|Strikers|Hoops|Superstar Baseball|Sports Mix)', 'NFL Blitz', 'NBA Jam', 'Hang Time', 'NBA Hoopz', 'NBA Show ?Time', 'NHL Hitz', 'MLB SlugFest',
                         'Arch Rivals', 'Barkley Shut Up', 'Bill Laimbeer', 'Pigskin Footbrawl', 'Mutant League', 'Speedball',
                         'Cyberball', 'Base Wars', 'Super Baseball 2020', 'KlashBall', 'Space Football', 'Powerball',
                         'Super High Impact', 'Hit the Ice', 'Punch-Out', 'Ready 2 Rumble', 'Punch King', 'Slam ?Masters',
                         'WrestleMania - The Arcade Game', 'Kinnikuman', 'M\.U\.S\.C\.L\.E', 'Captain Tsubasa', 'Kunio', 'Nekketsu',
                         "Crash 'n' the Boys", 'Nintendo World Cup', 'Dodge ?Ball', 'Dodge League', 'Dodge Danpei', 'Battle Soccer', 'Ultra League',
                         'Kyuukai Douchuuki', 'Baseball Simulator 1\.000', 'Ultra Baseball', 'Mega Man Soccer', 'Looney Tunes B-Ball',
                         'Tiny Toon', 'Snoopy', 'Disney Sports', 'Backyard', 'Sesame Street Sports', 'Rocket Power', 'Berenstain Bears',
                         'Sanrio Cup', 'Heisei Inu Monogatari', 'Zany Golf', 'Itchy & Scratchy', "Kirby's Dream Course", 'Penguin',
                         'Shufflepuck', 'Elf Bowling', 'Caveman Games', 'Alien Olympics', 'Aquatic Games', 'Quidditch',
                         'American Gladiators', 'GUTS', 'SSX', "Skitchin'", 'Barbie',
                         # disc games
                         '(NBA|NFL|FIFA) Street', 'Blitz', 'Def Jam', 'Simpsons', 'Animaniacs', 'Slammin'' D-Ball', 'Klonoa', 'Hot Shots (Golf|Tennis)', 'Minna no (Golf|Tennis)',
                         'Everybody''s (Golf|Tennis)', 'Sega Superstars', 'Outlaw (Golf|Tennis|Volleyball)', 'Rumble Roses', 'Cosmic Smash', 'Bouncers', 'Cyber ?Tiger', 'Pangya', 'Extreme Skate Adventure',
                         # filed under Sports, but not sports games
                         'Paperboy', "Toobin'", 'Pirates!', 'Jet Grind Radio', 'Over the Hedge', 'Metro-Cross', 'Rollergames'
                     ) -join '|') + ')' }
    # Games that need an accessory to play. Titles count whatever the genre (Gyromite is filed under Action);
    # light-gun games that play on a controller stay
    Hardware    = @{ Genres = @('Lightgun Shooter', 'Special Controls')
                     Tags   = @('zapper', 'light gun', 'lightgun', 'power pad')
                     Titles = '(?<!\w)(' + ((@(
                         'Duck Hunt', "Hogan's Alley", 'Wild Gunman', 'Gumshoe', 'Freedom Force', 'Mechanized Attack',
                         'Shooting Range', 'To the Earth', 'Gotcha! - The Sport!', 'Baby Boomer', 'Space Shadow', 'Crime Busters',
                         "Barker Bill's Trick Shooting", 'Super Scope 6', 'Battle Clash', 'Metal Combat', "Yoshi's Safari", 'X-Zone',
                         'Bazooka Blitzkrieg', 'Menacer', 'Gyromite', 'Stack-Up', 'Robot Gyro', 'Robot Block',
                         'Family Trainer', 'Dance Aerobics', 'Short Order', 'Street Cop', 'Athletic World', 'Stadium Events',
                         'World Class Track Meet', 'Super Team Games', 'Miracle Piano', 'Karaoke Studio', 'Karaoke Revolution', 'SingStar',
                         'EyeToy', 'Buzz!', 'Hey You, Pikachu!', 'Pikachu Genki Dechu', 'Guitar Hero - On Tour', 'Easy Piano',
                         "Tony Hawk's Motion"
                     ) | ForEach-Object { [regex]::Escape($_) }) -join '|') + ')(?!\w)'
                     Keep   = '\b(Operation Wolf|T2 - The Arcade Game|Terminator 2 - The Arcade Game|Super Mario Bros\. \+ Duck Hunt)' }
}
$DropCategories = @()      # set by Set-KeepOptions from the -Drop switches
$DropMultiPacks = $false

# Your own exceptions: games never left out for their kind. One title per line in
# keep-titles.txt (personal, not in git), added to with -KeepTitle. -KeepTitleFile
# moves it; that choice is remembered (user environment variable ROM_KEEP_TITLES).
$SavedKeepTitleFile = Get-Remembered 'ROM_KEEP_TITLES'
$KeepTitleFile = $(if ($SavedKeepTitleFile) { $SavedKeepTitleFile } else { Get-UserFile 'keep-titles.txt' })
$KeepTitles = @()
$KeepTitleHeader = @'
# Your exceptions: games the ROM scripts never leave out for their kind (board,
# card, puzzle, quiz, racing, educational, sports, multi-pack).
#
# One title per line, case ignored, matched as whole words anywhere in a game's
# name: "Tetris" keeps Tetris, Tetris 2 and Tetris DX. With = in front it is the
# whole title only: "=Tetris" keeps just Tetris. They hold against leaving out
# prototypes, unlicensed games and homebrew too. Lines starting with # are
# notes. Add to it here, or run any script with -KeepTitle "Name","Other name".
#
# This file is yours: it is listed in .gitignore and never committed.

'@

# One line of the exceptions as a pattern: anywhere in a title, or (=Title) the whole title, tags aside
function Get-KeepPattern ([string]$T) {
    if ($T.StartsWith('=')) { '^' + [regex]::Escape($T.Substring(1).Trim()) + '\s*(?:[(\[].*)?$' } else { '(?<![\p{L}\p{N}])(' + [regex]::Escape($T) + ')(?![\p{L}\p{N}])' }
}

# Puts these titles on the exceptions list, each as a whole title (the ones already covered are not repeated)
function Add-Exceptions ([string[]]$Titles) {
    $new = @($Titles | Where-Object { $_ -and -not (Test-KeepTitle $_) } | Select-Object -Unique | ForEach-Object { "=$_" })
    if (-not $new.Count) { return }
    [IO.File]::AppendAllText($script:KeepTitleFile, (@($new | ForEach-Object { "$_`r`n" }) -join ''))
    $script:KeepTitles = @($script:KeepTitles) + $new
    Write-Host "Added to your exceptions: $(@($new | ForEach-Object { $_.Substring(1) }) -join ', ')" -ForegroundColor Gray
}

function Set-KeepTitles ($Bound) {
    if ($Bound['KeepTitleFile']) {
        $new = [IO.Path]::GetFullPath($Bound['KeepTitleFile'])
        $changed = $new -ne $script:KeepTitleFile
        $script:KeepTitleFile = $new
        if ($changed) {
            Set-Remembered 'ROM_KEEP_TITLES' $script:KeepTitleFile
            Write-Host "Exceptions are kept in $($script:KeepTitleFile) from now on (saved as ROM_KEEP_TITLES)" -ForegroundColor Gray
        }
    }
    if (-not (Test-Path -LiteralPath $script:KeepTitleFile)) {
        $null = [IO.Directory]::CreateDirectory((Split-Path $script:KeepTitleFile -Parent))
        [IO.File]::WriteAllText($script:KeepTitleFile, ($KeepTitleHeader -replace '\r?\n', "`r`n"))
        Write-Host "Created your exceptions file: $($script:KeepTitleFile)" -ForegroundColor Gray
    }
    $titles = New-Object System.Collections.Generic.List[string]
    foreach ($l in [IO.File]::ReadAllLines($script:KeepTitleFile)) { $t = $l.Trim(); if ($t -and -not $t.StartsWith('#')) { $titles.Add($t) } }
    foreach ($t in @($Bound['KeepTitle'] | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })) {
        if (@($titles | Where-Object { $_ -eq $t }).Count) { continue }
        [IO.File]::AppendAllText($script:KeepTitleFile, "$t`r`n")
        $titles.Add($t)
        Write-Host "Added to your exceptions: $t" -ForegroundColor Gray
    }
    $script:KeepTitles = @($titles)
    if ($titles.Count) {
        $script:NotBoardWords = $script:NotBoardWords + '|' + (@($titles | ForEach-Object { Get-KeepPattern $_ }) -join '|')
    }
}

# True when a title is on your exceptions list
# An unlicensed or pirate N-in-1 multicart ('52-in-1', 'Super 11-In-1'), or a game split out of one ('PowerJoy
# 84-in-1 Split Game 07'): -DropMultiPacks leaves it out. Name: its No-Intro name. A dump No-Intro doesn't know
# (Name '') counts when its file name (Good: Read-GoodName) marks it pirate or unlicensed, or gives no region official
# carts were sold in. Official compilations and homebrew (Aftermarket) ones are kept, and so is a title on your
# exceptions list.
$OfficialRegions = @('USA', 'Japan', 'Europe', 'World', 'Australia', 'France', 'Germany', 'Spain', 'Italy', 'UK', 'Canada', 'Brazil', 'Sweden', 'Netherlands')
function Test-Multicart ([string]$Title, [string]$Name, $Good = $null) {
    if ($Title -notmatch '(?i)\b\d+\s*-?\s*in\s*-?\s*(1|one)\b' -or (Test-KeepTitle $Title)) { return $false }
    if ($Name) { return ($Name -match '(?i)\((Unl|Pirate)\)' -and $Name -notmatch '(?i)\(Aftermarket\)') }
    if ($Good -and ($Good.Unl -or $Good.Pirate)) { return $true }
    return -not @(@($(if ($Good) { $Good.Regions })) | Where-Object { $OfficialRegions -contains $_ }).Count
}

function Test-KeepTitle ([string]$Title) {
    foreach ($t in $script:KeepTitles) { if ($Title -match (Get-KeepPattern $t)) { return $true } }
    return $false
}

# Reads a script's -Drop<Category> / -DropMultiPacks / -DropAll switches, and
# -KeepTitle / -KeepTitleFile
function Set-KeepOptions ($Bound) {
    Set-KeepTitles $Bound
    $all = [bool]$Bound['DropAll']
    $script:DropCategories = @($Categories.Keys | Where-Object { $all -or [bool]$Bound["Drop$_"] })
    $script:DropMultiPacks = $all -or [bool]$Bound['DropMultiPacks']
}

# The same switches as arguments, to pass to another script
function Get-KeepArgs ($Bound) {
    $names = @('DropAll', 'DropMultiPacks', 'OnlyRegions') + @($Categories.Keys | ForEach-Object { "Drop$_" })
    # -KeepTitle is not passed on: those titles are already in the file
    return @($names | Where-Object { [bool]$Bound[$_] } | ForEach-Object { "-$_" }) + @('-KeepTitleFile', $script:KeepTitleFile)
}
# Kept anyway: action games filed under Puzzle, and kart and combat racers
$NotBoardWords = '\b(' + (@(
    # filed under Puzzle or Racing, but action, shooter or RPG games
    'Bomberman', 'Pac-Man 2', 'Mario vs\. Donkey Kong', 'Altered Space', 'Rally-X', 'Jackal', 'City Connection',
    'Oratorio Tangram', 'Happy Lesson', 'Typing of the Dead', 'Immortal Grand Prix',
    'Blast Corps', 'Duck Dodgers', 'Rampage', 'Shadowgate', 'S\.C\.A\.R\.S', 'South Park Rally',
    'New Ghostbusters', 'Vice - Project Doom', 'The Terminator', 'Terminator, The', 'Vortex', 'Grand Theft Auto', 'Driver', 'Driv3r',
    'Jungle Book', 'Defender', 'Frogger', 'Namco Museum', 'Bonkers', 'Combat Aces', 'Gunship', 'Madou Monogatari', 'Busytown',
    # art and creative tools, kept though filed under Educational
    'Paint', 'Art Alive', 'Art Tool', 'Animation Factory', 'Creativity Studio', 'Color a Dinosaur', 'Videomation', 'Kid Pix', 'Doodle', 'Drawing',
    # educational games kept on request
    'Rex Ronan', 'Bronkie',
    # kart, combat and item racers
    'F-Zero', 'Kart', 'Krazy Racers', 'Sonic Drift', 'Biker Mice', "Rock ?'?N'? ?Roll Racing", 'Road Rash', 'Street Racer',
    'Death Race', 'Death Rally', 'Mad Max', 'R\.? ?C\.? Pro-Am', 'Championship Pro-Am', 'Wacky Races', 'Battle ?Cars',
    'Combat Cars', 'Battle Racers', 'Battle Cross', 'Battle Mobile', 'Spy Hunter', 'Outlander', 'Cyber-?Cross',
    'Chocobo Racing', 'Mashed', 'Knight Rider', 'Cobra Triangle', "Bump 'n' Jump", 'RoadBlasters', 'Mach Rider',
    'Super Cars', 'Galaxy ?5000', 'Hashire Hebereke', 'Top Gear 3000', 'Chase H\.?Q', 'Carmageddon', 'Vigilante 8',
    'Toy Story Racer', 'Nicktoons Racing', 'Looney Tunes Racing', 'Magical Racing Tour', 'Woody Woodpecker Racing',
    "Mickey's Speedway", "Mickey's Racing Adventure", 'LEGO Racers', 'Antz', 'Armada', 'Car Battler', 'Banjo-Pilot',
    'Cartoon Network Speedway', 'Digimon Racing', 'Gadget Racers', 'Demon Driver', 'Monster Jam', 'Starsky',
    # disc games
    'Crash Team Racing', 'Crash Tag Team', 'Wipe.?out', 'Destruction Derby', 'Demolition Racer', 'Jak X', 'Star Wars.*\bRacer', 'Micro Machines', 'Micro Maniacs',
    'Rollcage', 'Rumble Racing', 'NASCAR Rumble', 'Sonic R(?:iders)?', 'Space Race', 'Motor Toon', 'Speed (Punks|Freaks)', 'Battle & Chase', 'RaceMania',
    'Pac-Man World Rally', 'Smurf Racer', 'Pen Pen', 'Rayman Rush', 'Circuit Breakers', 'Crazy Taxi', 'Road Rage', 'Extreme-?G', 'XGIII',
    'Arctic Thunder', 'Hydro Thunder', 'Cartoon Network Racing',
    'Racing Gears', 'Karnaaj', 'Velocity X', 'BC Racers', 'Metal Fangs', 'Bimini Run', 'Uchuu Race', 'Turbo Toons'
) -join '|') + ')\b'
$GenreUrl = 'https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/genre/'
$GenreDir = Join-Path $DatDir 'genre'

function Read-Genres ([string[]]$Files) {
    # Returns @{ ByName = name -> genre; ByKey = title key -> genre }
    $byName = @{}; $byKey = @{}
    Restore-SeedDats
    foreach ($f in $Files) {
        $path = Join-Path $GenreDir "$f.dat"
        if ((Test-Stale $path $script:MaxAgeDays) -and -not ((Test-HostDown $GenreUrl) -and (Test-Path -LiteralPath $path))) {
            $null = [IO.Directory]::CreateDirectory($GenreDir)
            $tmp = "$path.download"
            try { Invoke-WebRequest ($GenreUrl + [Uri]::EscapeDataString($f) + '.dat') -OutFile $tmp -UseBasicParsing; Move-Item -LiteralPath $tmp -Destination $path -Force; $script:Refreshed[$path] = $true }
            catch {
                Set-HostDown $GenreUrl $_
                if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp }
                $kept = if (Test-Path -LiteralPath $path) { " Carrying on with the copy from $(Get-FileDate $path)." } else { '' }
                Write-Warning "Could not download genres for ${f}: $($_.Exception.Message).$kept"
            }
        }
        if (-not (Test-Path -LiteralPath $path)) { continue }
        $text = [IO.File]::ReadAllText($path)
        foreach ($m in [regex]::Matches($text, 'comment "((?:[^"\\]|\\.)*)"\s*\r?\n\s*genre "([^"]*)"')) {
            $name = $m.Groups[1].Value; $genre = $m.Groups[2].Value
            $byName[$name] = $genre
            $key = ConvertTo-Key ($name -replace '\s*[\(\[].*$', '')
            if (-not $byKey.ContainsKey($key)) { $byKey[$key] = $genre }
        }
    }
    return @{ ByName = $byName; ByKey = $byKey }
}

# Disc games: Redump has no genres, so they come from the LaunchBox ratings (Get-TopGames.ps1), also shipped with the tools
$DiscPlatforms = @{ PS1 = @('Sony Playstation'); PS2 = @('Sony Playstation 2'); PSP = @('Sony PSP'); SAT = @('Sega Saturn'); DC = @('Sega Dreamcast'); PCECD = @('NEC TurboGrafx-CD'); SCD = @('Sega CD', 'Sega CD 32X') }
$DiscGenres = @{ 'Board Game' = 'Board'; 'Casino' = 'Board'; 'Puzzle' = 'Puzzle'; 'Quiz' = 'Quiz'; 'Racing' = 'Racing'; 'Education' = 'Educational'; 'Sports' = 'Sports' }
# LaunchBox gives a game several genres. It is of a kind when it has nothing else, or only these: Resident Evil (Action, Horror,
# Puzzle) and Twisted Metal (Racing, Shooter) are neither puzzle nor racing games, but wrestling (Fighting, Sports) is a sport
$GenresWith = @{ Sports = @('Fighting', 'Construction and Management Simulation', 'Strategy'); Racing = @('Vehicle Simulation'); Board = @('Strategy', 'Party'); Quiz = @('Party') }
# The kinds ($Categories) a disc game with these LaunchBox genres is of; none when it is also something else
function Get-DiscKinds ([string[]]$Genres) {
    $rest = @($Genres | Where-Object { $_ -and $_ -ne 'Compilation' })
    $kinds = @($rest | ForEach-Object { $DiscGenres[$_] } | Where-Object { $_ } | Select-Object -Unique)
    $also = @($kinds | ForEach-Object { $GenresWith[$_] } | Where-Object { $_ })
    if (@($rest | Where-Object { -not $DiscGenres.ContainsKey($_) -and $also -notcontains $_ }).Count) { return @() }
    return $kinds
}
# Read-Genres for a disc system: Discs = title key -> its genres. Nothing is downloaded.
function Read-DiscGenres ([string]$Sys) {
    $out = @{ ByName = @{}; ByKey = @{}; Discs = @{} }
    if (-not $DiscPlatforms.ContainsKey($Sys)) { return $out }
    $path = @((Join-Path $script:DatDir 'ratings\launchbox-ratings-5.tsv'), (Join-Path $script:SeedDir 'ratings\launchbox-ratings-5.tsv') | Where-Object { Test-Path -LiteralPath $_ })[0]
    if (-not $path) { return $out }
    $sep = [string][char]0x1F; $rows = New-Object System.Collections.Generic.List[object]
    foreach ($line in [IO.File]::ReadLines($path)) {
        if (-not $line.StartsWith("G`t")) { continue }
        $p = $line.Split("`t"); if ($p.Count -gt 7 -and $p[7] -and $DiscPlatforms[$Sys] -contains $p[1]) { $rows.Add($p) }
    }
    foreach ($own in $true, $false) {   # (its own name first: another game may have it as another name)
        foreach ($plat in $DiscPlatforms[$Sys]) { foreach ($p in $rows) {
            if ($p[1] -cne $plat) { continue }
            foreach ($n in $(if ($own) { , $p[2] } else { $p[6].Split($sep) })) {
                $k = ConvertTo-Key ($n -replace '\s*[\(\[].*$', '')
                if ($k -and -not $out.Discs.ContainsKey($k)) { $out.Discs[$k] = $p[7].Split($sep); $out.ByKey[$k] = $out.Discs[$k] -join ', ' }
            }
        } }
    }
    return $out
}

# "2 Games in 1 - Sonic Advance + ChuChu Rocket!" -> the games in it; none if it doesn't say
function Get-PackContents ([string]$Title) {
    # Lock-on carts (Sonic & Knuckles + ...) play differently from either game alone
    if ($Title -notmatch ' \+ ' -or $Title -match '^Sonic (&|and) Knuckles \+') { return @() }
    $t = $Title -replace '^.*?\b(\d+|Two|Double|Twin|Combo|Dual|Mega|Super)\b[^-]*?\b(in ?1|in One!?|Pack|Games?)\b[^-]*? - ', ''
    $parts = @($t -split ' \+ ' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    # the pack itself on your exceptions list (not just one of its games): kept as a game of its own
    if ((Test-KeepTitle $Title) -and -not @($parts | Where-Object { Test-KeepTitle $_ }).Count) { return @() }
    return $parts
}

# Arcade boards that play console games (PlayChoice-10, Mega-Tech, Mega Play, Nintendo Super System): their games
# are rated as the console games, so Get-TopGames doesn't rank them
$MultiMachines = @('playch10', 'megatech', 'megaplay', 'nss')
$CompilationRegex = New-Object regex ('\b\d+\s*-?\s*in\s*-?\s*(1|one)\b|\b(collection|compilation|anthology)\b|' +
    '\b(double|twin|combo|triple|dual|value|mega)\s*-?\s*pack\b|\b(\d+|two|three|four)\s+games?\b|\bgames?\s+pack\b|' +
    '\b(\d+|two|three|four)\s*-?\s*paks?\b'), 'IgnoreCase'
# One game each, though they look like (or a source files them as) packs, compilations or bundles: Get-TopGames ranks
# them like any other game
$TopSingleGames = @('Kirby Super Star', 'Super Mario Advance 4: Super Mario Bros. 3', 'Bubble Bobble also featuring Rainbow Islands',
                    'Sonic & Knuckles / Sonic the Hedgehog 3', 'Sonic & Knuckles / Sonic the Hedgehog 2', 'Sonic 3 & Knuckles')
$script:TopSingleKeys = $null
function Test-TopSingle ([string]$Title) {
    if ($null -eq $script:TopSingleKeys) {
        $script:TopSingleKeys = New-Object System.Collections.Generic.HashSet[string]
        foreach ($n in $TopSingleGames) { [void]$script:TopSingleKeys.Add((ConvertTo-TopKey $n)) }
    }
    $script:TopSingleKeys.Contains((ConvertTo-TopKey $Title))
}
# A pack or compilation of several games ("4-in-1 Funpak", "Sonic Mega Collection", "A + B", "2 Pak Special"):
# Get-TopGames doesn't rank them, nor use their ratings. Not the games of $TopSingleGames.
function Test-Compilation ([string]$Title) { ($CompilationRegex.IsMatch("$Title") -or @(Get-PackContents "$Title").Count -gt 0) -and -not (Test-TopSingle $Title) }

# Why a game is left out, e.g. "racing (genre: Racing)", or $null to keep it.
# $Names: its No-Intro names. Only the categories being dropped count.
function Get-BoardReason ($Genres, [string[]]$Names, [string]$Title) {
    if ($Title -match $NotBoardWords) { return $null }
    $genre = @($Names | Where-Object { $_ } | ForEach-Object { $Genres.ByName[$_] } | Where-Object { $_ })[0]
    if (-not $genre) { $genre = $Genres.ByKey[(ConvertTo-Key $Title)] }
    $disc = $Genres.Discs -and $Genres.Discs.ContainsKey((ConvertTo-Key $Title)); $kinds = @()
    if ($disc) {
        $kinds = @(Get-DiscKinds $Genres.Discs[(ConvertTo-Key $Title)])
        if (@($kinds | Where-Object { $DropCategories -notcontains $_ }).Count) { $kinds = @() }   # (a racing and sports game goes only when both kinds do)
    }
    foreach ($cat in $DropCategories) {
        if ($Categories[$cat].Keep -and $Title -match $Categories[$cat].Keep) { continue }
        if ($Categories[$cat].Titles -and $Title -match $Categories[$cat].Titles) { return "$($cat.ToLower()) (title: $($Matches[0]))" }
        if ($disc) { if ($kinds -contains $cat) { return "$($cat.ToLower()) (genre: $genre)" } }
        elseif ($genre) { if ($Categories[$cat].Genres -contains $genre) { return "$($cat.ToLower()) (genre: $genre)" } }
        elseif ($Categories[$cat].Words -and $Title -match ('\b(' + $Categories[$cat].Words + ')\b')) { return "$($cat.ToLower()) (title: $($Matches[0]))" }
    }
    return $null
}

# The arcade genre list (catver.ini) as Get-BoardReason reads genres; downloaded when this computer has none
$CatverUrl = 'https://raw.githubusercontent.com/libretro/mame2003-plus-libretro/master/metadata/catver.ini'
# its genres -> the rule categories (by the genre names $Categories knows)
$GenreMap = @(
    , @('^(Casino|Tabletop|Slot Machine|Medal Game)\b|^Sports / Cards', 'Board')
    , @('^Puzzle\b', 'Puzzle')
    , @('^Quiz\b', 'Quiz')
    , @('^Driving\b', 'Racing')
    , @('^Sports\b', 'Sports')
    , @('^Shooter / Gun\b', 'Lightgun Shooter')
    , @('^(Whac-A-Mole|Music Game / (Dance|Instruments))\b', 'Special Controls')
)
function Get-ArcadeGenres {
    $path = Join-Path $DatDir 'arcade\catver.ini'
    if (Test-Stale $path $script:MaxAgeDays) {
        $null = [IO.Directory]::CreateDirectory((Split-Path $path -Parent))
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        try { Invoke-WebRequest -UseBasicParsing $CatverUrl -OutFile "$path.part"; Move-Item -LiteralPath "$path.part" -Destination $path -Force }
        catch { Write-Warning "  Could not download the arcade genres (catver.ini): $($_.Exception.Message)" }
    }
    $h = @{ ByName = @{}; ByKey = @{} }
    if (-not (Test-Path -LiteralPath $path)) { return $h }
    foreach ($line in [IO.File]::ReadAllLines($path, [Text.Encoding]::GetEncoding(28591))) {
        if (-not $line.Contains('=') -or $line.StartsWith('[') -or $line.StartsWith(';')) { continue }
        $k, $v = $line.Split('=', 2); $v = $v.Replace('* Mature *', '').Trim()
        foreach ($m in $GenreMap) { if ($v -match $m[0]) { $h.ByName[$k.Trim().ToLower()] = $m[1]; break } }
    }
    $h
}

# The same for a Homebrew Hub game, by its tags
function Get-TagReason ([string[]]$Tags, [string]$Title) {
    if ($Title -match $NotBoardWords) { return $null }
    foreach ($cat in $DropCategories) {
        if ($Categories[$cat].Keep -and $Title -match $Categories[$cat].Keep) { continue }
        $t = @($Tags | Where-Object { $Categories[$cat].Tags -contains $_.ToLower() })
        if ($t) { return "$($cat.ToLower()) (tag: $($t[0]))" }
    }
    return $null
}
# The column of "_missing games.csv" where you mark games you have acquired with an X
$AcquiredColumn = 'Manually Acquired'
# A choice the window saved (tools\roms\gui-settings.json), so the scripts use it too; else $null
function Get-GuiSaved ([string]$Name) {
    $f = Get-UserFile 'gui-settings.json'
    try { $v = (Get-Content -LiteralPath $f -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).$Name } catch { return $null }
    if ($v -is [string] -and $v.Trim()) {
        if ($PathSettings -contains $Name) { return @($v.Split(';') | ForEach-Object { $_.Trim() } | Where-Object { $_ } | ForEach-Object { (Find-Again $_).TrimEnd('\', '/') }) -join ';' }
        return $v.Trim().TrimEnd('\', '/')
    }
    return $null
}
# The regions ticked in the window, best first; else the usual order
function Get-GuiRegions {
    try { $v = @((Get-Content -LiteralPath (Get-UserFile 'gui-settings.json') -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).RegionOrder | Where-Object { $_ -and $KnownRegions -contains $_ }) } catch { $v = @() }
    if ($v.Count) { $v } else { $DefaultRegionOrder }
}
# Where the finished collection is written: one folder per system (ROM_TARGET, Update-Collection.ps1 -Target,
# or the window's choice). There is no default: no drive is assumed, and a script that needs one stops until
# you choose (Assert-Target).
$CuratedRoot = if ($env:ROM_TARGET) { $env:ROM_TARGET.TrimEnd('\') } else { [string](Get-GuiSaved 'Target') }
# Temporary folder for unpacking archives (ROM_WORKSPACE, Update-Collection.ps1 -Workspace, or the window's
# choice): by default in your own app data folder, never on another drive
$WorkRoot = if ($env:ROM_WORKSPACE) { $env:ROM_WORKSPACE.TrimEnd('\') } elseif (Get-GuiSaved 'Workspace') { Get-GuiSaved 'Workspace' } else { Join-Path $env:LOCALAPPDATA 'romtools\workspace' }
# True for a whole drive or share (D:\, E:, \\server\share): never a collection folder
function Test-DriveRoot ([string]$Path) {
    $p = "$Path".Trim()
    if ($p -match '^[A-Za-z]:[\\/]?$') { return $true }
    $full = [IO.Path]::GetFullPath($p).TrimEnd('\', '/')
    return ($full -eq [IO.Path]::GetPathRoot($full).TrimEnd('\', '/'))
}
# Which drive a folder is on, for the run summary: "drive D: 'ROMS' (removable, 73 GB free of 120 GB)"
function Get-DriveText ([string]$Path) {
    $root = [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Path))
    try {
        $d = New-Object IO.DriveInfo $root
        $kind = @{ Removable = 'removable'; Fixed = 'internal'; Network = 'network'; CDRom = 'CD/DVD'; Ram = 'RAM disk' }["$($d.DriveType)"]
        $label = if ($d.IsReady) { $d.VolumeLabel } else { '' }
        $space = if ($d.IsReady) { '{0:N0} GB free of {1:N0} GB' -f ($d.AvailableFreeSpace / 1e9), ($d.TotalSize / 1e9) } else { '' }
    } catch { $kind = ''; $label = ''; $space = '' }
    $extra = @($kind, $space | Where-Object { $_ }) -join ', '
    "drive $($root.TrimEnd('\'))$(if ($label) { " '$label'" })$(if ($extra) { " ($extra)" })"
}
$NoTargetText = "No collection folder chosen, so nothing was done. Choose one in the window (Collection tab: Target; it is " +
                "remembered), or run Update-Collection.ps1 -Target <folder>, or set ROM_TARGET. A folder, not a whole drive."
# The collection folder, or stop: there is no default drive. A whole drive is refused. Says once per run where it
# is ("Target: E:\Curated ROMs on drive E: 'ROMS' (removable, ...)") so a wrong pick shows.
function Assert-Target ([string]$Path, [switch]$Quiet) {
    $t = if ($Path) { $Path.Trim() } else { "$script:CuratedRoot".Trim() }
    if (-not $t) { Write-Host $NoTargetText -ForegroundColor Red; exit 1 }
    if (Test-DriveRoot $t) {
        if ($t -match '^[A-Za-z]:$') { $t += '\' }
        Write-Host "The collection folder can't be a whole drive ($t): choose a folder on it, such as $(Join-Path ($t.TrimEnd('\', '/') + '\') 'Curated ROMs')." -ForegroundColor Red
        exit 1
    }
    $t = [IO.Path]::GetFullPath($t).TrimEnd('\')
    $script:CuratedRoot = $t; $env:ROM_TARGET = $t
    if (-not $Quiet -and -not $env:ROMTOOLS_TARGET_SHOWN) {
        Write-Host "Target: $t on $(Get-DriveText $t)" -ForegroundColor Cyan
        $env:ROMTOOLS_TARGET_SHOWN = '1'   # the steps a run starts don't say it again
    }
    return $t
}
# Your extra source folders, one "SYS path" per line (Sort-Sources.ps1 records its
# workspaces here). Clean-Roms.ps1 and Clean-Discs.ps1 read them on every run.
$SourcesFile = if ($env:ROM_SOURCES) { $env:ROM_SOURCES } else { Get-UserFile 'sources.txt' }
# The folder holding your game sets (ROM_SETS; the window's Game sets folder): the built-in source
# folders, Homebrew Downloads and the default Acquired ROMs are in it. No default: none until you choose one.
$SavedSetsRoot = Get-Remembered 'ROM_SETS'
$SetsRoot = ([string]$(if ($env:ROM_SETS) { $env:ROM_SETS } elseif ($SavedSetsRoot) { $SavedSetsRoot } else { Get-GuiSaved 'SetsFolder' })).TrimEnd('\')
if ($SetsRoot -match '^[A-Za-z]:$') { $SetsRoot += '\' }
# Folders in the game sets folder (none when there is no sets folder)
function Join-SetsPath ([string[]]$Names) { if ($SetsRoot) { foreach ($n in $Names) { [IO.Path]::Combine($SetsRoot, $n) } } }
function Get-SourceList {
    if (-not (Test-Path -LiteralPath $SourcesFile)) { return @() }
    @(foreach ($l in [IO.File]::ReadAllLines($SourcesFile)) {
        $t = $l.Trim()
        if ($t -and -not $t.StartsWith('#') -and $t -match '^(\S+)\s+(.+)$') { [pscustomobject]@{ System = $Matches[1].ToUpper(); Where = (Find-Again $Matches[2].Trim()) } }
    })
}
function Set-SourceList ($Entries) {
    $lines = @('# Extra source folders for the ROM scripts, one per line: <system> <folder>',
               '# Systems: NES SNES GB GBC GBA MD N64 PCE WSC NDS 3DS LYNX A2600 A5200 GG SMS SG1000 A7800 COLECO INTV VECTREX CHANF POKEMINI C64 VB NGP PS1 PS2 PSP SAT DC PCECD SCD. Sort-Sources.ps1 adds its workspaces here.') +
             @($Entries | ForEach-Object { "$($_.System) $($_.Where)" })
    [IO.File]::WriteAllLines($SourcesFile, [string[]]$lines)
}
# The extra sources of one system that exist
# A folder that isn't there is skipped, with a warning (once a run): a moved folder or an unplugged drive would
# otherwise leave the build quietly short of those games
$MissingSourcesWarned = @{}
function Get-ExtraSources ([string]$System) {
    $out = @()
    foreach ($e in @(Get-SourceList | Where-Object { $_.System -eq $System })) {
        if (Test-Path -LiteralPath $e.Where) { $out += $e.Where; continue }
        $k = "$($e.System) $($e.Where)"
        if (-not $script:MissingSourcesWarned.ContainsKey($k)) {
            $script:MissingSourcesWarned[$k] = $true
            Write-Warning "$($e.System) source not found, skipped: $($e.Where) (on a drive that is not plugged in? Moved your sets? .\Sort-Sources.ps1 -Path `"<their new folder>`" -Reconnect; else correct or remove it in $SourcesFile)"
        }
    }
    return $out
}
# Where you put games you acquire from the missing lists, in any subfolders and under any names (a folder
# named after a system holds that system's games; elsewhere each game is identified). One folder or several
# (separated by ;). -AcquiredPath sets them and is remembered (user environment variable
# ROM_ACQUIRED). Default: Acquired ROMs in the game sets folder; none without one. Only read, never made;
# imported links are filed in the first one.
$DefaultAcquiredRoot = if ($SetsRoot) { [IO.Path]::Combine($SetsRoot, 'Acquired ROMs') } else { '' }
function Split-Paths ([string[]]$Paths) {
    $seen = @{}
    @(foreach ($p in @($Paths | ForEach-Object { "$_" -split ';' })) {
        $p = $p.Trim().TrimEnd('\', '/')
        if ($p -and -not $seen.ContainsKey($p.ToLower())) { $seen[$p.ToLower()] = $true; $p }
    })
}
$SavedAcquiredRoot = Get-Remembered 'ROM_ACQUIRED'
$AcquiredRoots = @(Split-Paths $(if ($env:ROM_ACQUIRED) { $env:ROM_ACQUIRED } elseif ($SavedAcquiredRoot) { $SavedAcquiredRoot } elseif (Get-GuiSaved 'Acquired') { Get-GuiSaved 'Acquired' } else { $DefaultAcquiredRoot }))
$AcquiredRoot = if ($AcquiredRoots.Count) { $AcquiredRoots[0] } else { '' }
function Set-AcquiredOption ($Bound) {
    if (-not $Bound['AcquiredPath']) { return }
    $new = @(Split-Paths $Bound['AcquiredPath'] | ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd('\') })
    if (-not $new.Count) { return }
    # only read, never made: a missing one is usually a drive that isn't attached
    foreach ($p in $new) { if (-not (Test-Path -LiteralPath $p)) { Write-Warning "Acquired folder not found (is the drive attached?): $p" } }
    $text = $new -join ';'
    if ($text -ne (@(Split-Paths ([string](Get-Remembered 'ROM_ACQUIRED'))) -join ';')) {
        Set-Remembered 'ROM_ACQUIRED' $text
        Write-Host "Acquired games are read from $($new -join ', ') from now on (saved as ROM_ACQUIRED)" -ForegroundColor Gray
    }
    $script:AcquiredRoots = $new; $script:AcquiredRoot = $new[0]; $env:ROM_ACQUIRED = $text   # scripts run from this one use it too
}
# All the acquired folders, for messages
# Makes a device's card the acquired folder of this run and its steps (nothing is saved, and the card is only read). Returns
# the kind of device it is.
function Read-FromDevice ([string]$Card, [string]$Device) {
    $Card = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Card)
    if (-not [IO.Directory]::Exists($Card)) { Write-Host "$Card is not there. Is the card in?" -ForegroundColor Red; exit 1 }
    $out = Join-Path ([IO.Path]::GetTempPath()) "romtools-card-$PID.json"
    try {
        & "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Export-Roms.ps1') -Destination $Card -Device $(if ($Device) { $Device } else { 'Generic' }) -ReadFolders $out |
            Where-Object { "$_" -notmatch '^(Log|Target): ' } | Out-Host
        if ($LASTEXITCODE -ne 0) { exit 1 }
        $got = [IO.File]::ReadAllText($out) | ConvertFrom-Json
    } finally { if ([IO.File]::Exists($out)) { [IO.File]::Delete($out) } }
    $env:ROM_ACQUIRED_FOLDERS = ConvertTo-Json $got.Folders -Depth 4 -Compress
    $env:ROM_ACQUIRED = $Card; $script:AcquiredRoots = @($Card); $script:AcquiredRoot = $Card
    return [string]$got.Device
}
function Get-AcquiredWhere { if ($script:AcquiredRoots.Count) { $script:AcquiredRoots -join ', ' } else { 'your acquired games folder (none chosen yet: -AcquiredPath, or the window)' } }
$AcquiredNames = @(   # system, its folder, and the other names its folder may have (small letters and digits only)
    @('NES', 'NES', 'nes famicom fc nintendoentertainmentsystem nesfamicom famicomnes fds famicomdisksystem'),
    @('SNES', 'SNES', 'snes superfamicom sfc supernintendo supernes supernintendoentertainmentsystem snessuperfamicom'),
    @('GB', 'Game Boy', 'gb gameboy'),
    @('GBC', 'Game Boy Color', 'gbc gameboycolor gameboycolour'),
    @('GBA', 'Game Boy Advance', 'gba gameboyadvance'),
    @('MD', 'Mega Drive', 'md megadrive genesis megadrivegenesis genesismegadrive 32x sega32x'),
    @('N64', 'Nintendo 64', 'n64 nintendo64'),
    @('PCE', 'TurboGrafx-16', 'pce tg16 turbografx turbografx16 pcengine pcengineturbografx16 turbografx16pcengine supergrafx pcenginesupergrafx sgx'),
    @('WSC', 'WonderSwan Color', 'ws wsc wonderswan wonderswancolor wonderswancolour'),
    @('NDS', 'Nintendo DS', 'nds ds nintendods'),
    @('3DS', 'Nintendo 3DS', '3ds nintendo3ds new3ds newnintendo3ds'),
    @('LYNX', 'Atari Lynx', 'lynx atarilynx'),
    @('A2600', 'Atari 2600', 'a2600 atari2600 2600'),
    @('A5200', 'Atari 5200', 'a5200 atari5200 5200 fiftytwohundred'),
    @('GG', 'Game Gear', 'gg gamegear'),
    @('SMS', 'Master System', 'sms mastersystem mastersystemmarkiii markiii'),
    @('SG1000', 'SG-1000', 'sg1000 sg1000sc3000'),
    @('A7800', 'Atari 7800', 'a7800 atari7800 7800'),
    @('COLECO', 'ColecoVision', 'coleco colecovision'),
    @('INTV', 'Intellivision', 'intv intellivision'),
    @('VECTREX', 'Vectrex', 'vectrex gcevectrex'),
    @('CHANF', 'Channel F', 'chanf channelf'),
    @('POKEMINI', 'Pokemon Mini', 'pokemini pokemonmini pokmonmini'),
    @('C64', 'Commodore 64', 'c64 commodore64'),
    @('VB', 'Virtual Boy', 'vb virtualboy'),
    @('NGP', 'Neo Geo Pocket', 'ngp ngpc neogeopocket neogeopocketcolor neogeopocketcolour'),
    @('PS1', 'PlayStation', 'ps1 psx psone playstation playstation1'),
    @('PS2', 'PlayStation 2', 'ps2 playstation2'),
    @('PSP', 'PlayStation Portable', 'psp playstationportable'),
    @('SAT', 'Saturn', 'sat saturn segasaturn'),
    @('DC', 'Dreamcast', 'dc dreamcast'),
    @('PCECD', 'TurboGrafx-CD', 'pcecd tgcd tg16cd turbografxcd turbografx16cd pcenginecd pcenginecdturbografxcd pcenginecdandturbografxcd'),
    @('SCD', 'Sega CD', 'scd segacd megacd mcd megacdsegacd megacdandsegacd segamegacd segacdmegacd'),
    @('ARCADE', 'Arcade', 'arcade')
)
$NotGameFiles = '^\.(txt|nfo|csv|url|ini|jpe?g|png|pdf|html?|md)$'
$GameFiles = '^\.(nes|fds|unf|unif|sfc|smc|fig|swc|gb|gbc|gba|agb|md|gen|smd|32x|z64|v64|n64|pce|sgx|ws|wsc|nds|3ds|cci|lnx|lyx|a26|a52|gg|sms|sg|sc|a78|col|int|itv|vec|gam|chf|min|vb|ngp|ngc|npc|crt|bin|zip|7z|rar|cue|pbp|gdi|iso|img|chd|cso|cdi|nrg|mds|ccd)$'
# The system folder a folder's name stands for ('PSX', 'Sega - Mega Drive - Genesis (Parent-Clone)', 'SNES ROMs'), or ''
function Get-AcquiredSystem ([string]$Name) {
    if (-not $script:acquiredByName) {
        $script:acquiredByName = @{}
        foreach ($s in $AcquiredNames) { foreach ($n in $s[2] -split ' ') { if (-not $script:acquiredByName.ContainsKey($n)) { $script:acquiredByName[$n] = $s[1] } } }
    }
    $n = ($Name -replace '\s*[(\[][^)\]]*[)\]]', '').Trim() -replace '[\s_-]+(roms?|games?|isos?|romset|set|collection)$', ''
    foreach ($x in $n, ($n -replace '^(nintendo|sega|sony|atari|nec|snk|bandai|commodore|coleco|mattel|fairchild)[\s_-]+', '')) {
        $k = $x.Replace('&', 'and').ToLowerInvariant() -replace '[^a-z0-9]', ''
        if ($k -and $script:acquiredByName.ContainsKey($k)) { return $script:acquiredByName[$k] }
    }
    return ''
}
# True when a path is inside a folder (or is it)
# Files a .cue or .gdi refers to, as full paths
function Get-DescriptorFiles ([string]$Path) {
    $dir = Split-Path $Path -Parent
    $names = foreach ($l in [IO.File]::ReadAllLines($Path)) {
        if ($Path -match '\.cue$') { if ($l -match '^\s*FILE\s+"([^"]+)"' -or $l -match '^\s*FILE\s+(\S+)') { $Matches[1] } }
        elseif ($l -match '^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))') { if ($Matches[1]) { $Matches[1] } else { $Matches[2] } }
    }
    return @($names | ForEach-Object { Join-Path $dir $_ })
}
function Test-InFolder ([string]$Path, [string]$Root) {
    $r = $Root.TrimEnd('\')
    return $Path.TrimEnd('\') -ieq $r -or $Path.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase)
}
# What is in the acquired folders, looked through once a run: Folders (a system's folders, at any depth; inside one,
# everything is that system's), Files (possible games outside them), and Other (files of other kinds).
# An acquired folder named after a system is that system's. Of a whole drive only the top is read.
function Get-AcquiredScan {
    $key = $script:AcquiredRoots -join ';'
    if ($script:acquiredScan -and $script:acquiredScan.Key -eq $key) { return $script:acquiredScan }
    if ($env:ROM_ACQUIRED_FOLDERS) {   # a device's card: its own system folders (see Read-FromDevice)
        $folders = @{}
        foreach ($p in ($env:ROM_ACQUIRED_FOLDERS | ConvertFrom-Json).PSObject.Properties) {
            $l = New-Object System.Collections.Generic.List[string]
            foreach ($d in @($p.Value)) { if ([IO.Directory]::Exists($d)) { $l.Add($d) } }
            if ($l.Count) { $folders[$p.Name] = $l }
        }
        $script:acquiredScan = @{ Key = $key; Folders = $folders; Files = @(); Other = @() }
        return $script:acquiredScan
    }
    $folders = @{}; $files = New-Object System.Collections.Generic.List[string]; $other = New-Object System.Collections.Generic.List[string]
    if ($env:ROM_ACQUIRED_EXACT) {   # Add-Arrivals.ps1's folder: only <folder>\<system folder>
        foreach ($s in $AcquiredNames) {
            $l = New-Object System.Collections.Generic.List[string]
            foreach ($r in $script:AcquiredRoots) { $p = Join-Path $r $s[1]; if (Test-Path -LiteralPath $p -PathType Container) { $l.Add($p) } }
            if ($l.Count) { $folders[$s[1]] = $l }
        }
        $script:acquiredScan = @{ Key = $key; Folders = $folders; Files = @(); Other = @() }
        return $script:acquiredScan
    }
    $seen = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
    $notHere = @($script:CuratedRoot, $script:WorkRoot | Where-Object { $_ } | ForEach-Object { "$_".TrimEnd('\') })
    $add = { param($System, $Path)
        if (-not $folders.ContainsKey($System)) { $folders[$System] = New-Object System.Collections.Generic.List[string] }
        if (-not @($folders[$System] | Where-Object { Test-InFolder $Path $_ }).Count) { $folders[$System].Add($Path) }
    }
    foreach ($r in $script:AcquiredRoots) {
        if (-not (Test-Path -LiteralPath $r -PathType Container)) { continue }
        $root = if ($r.EndsWith(':')) { "$r\" } else { $r }
        $wholeDrive = Test-DriveRoot $root
        $own = if ($wholeDrive) { '' } else { Get-AcquiredSystem (Split-Path $root -Leaf) }
        if ($own) { & $add $own $root }
        $todo = New-Object System.Collections.Generic.Queue[string]; $todo.Enqueue($root)
        while ($todo.Count) {
            $d = $todo.Dequeue(); $top = $d -eq $root
            try { $entries = @((New-Object IO.DirectoryInfo($d)).GetFileSystemInfos() | Sort-Object Name) } catch { continue }   # (no access)
            foreach ($e in $entries) {
                $p = $e.FullName
                if ($e -is [IO.DirectoryInfo]) {
                    if ($e.Name -match '^([.$].*|_rom-workspace|System Volume Information)$' -or $notHere -contains $p.TrimEnd('\')) { continue }
                    $system = Get-AcquiredSystem $e.Name
                    $link = ($e.Attributes -band [IO.FileAttributes]::ReparsePoint) -and (Get-Item -LiteralPath $p -Force).LinkType
                    if ($system -and ($top -or -not $link)) { & $add $system $p }
                    elseif (-not $link -and -not $wholeDrive) { $todo.Enqueue($p) }
                } elseif (-not $own -and $seen.Add($p)) {
                    if ($e.Extension -match $GameFiles) { $files.Add($p) } elseif ($e.Extension -notmatch $NotGameFiles) { $other.Add($p) }
                }
            }
        }
    }
    # (one acquired folder inside another's system folder: that system's)
    $mine = @($folders.Values | ForEach-Object { $_ })
    $left = @($files | Where-Object { $f = $_; -not @($mine | Where-Object { Test-InFolder $f $_ }).Count })
    $script:acquiredScan = @{ Key = $key; Folders = $folders; Files = $left; Other = $other.ToArray() }
    return $script:acquiredScan
}
# One system's folders in the acquired folders; where they would be when there are none
function Get-AcquiredFolder ([string]$FolderName) {
    $f = (Get-AcquiredScan).Folders[$FolderName]
    if ($f) { return $f.ToArray() }
    foreach ($r in $script:AcquiredRoots) { Join-Path $r $FolderName }
}
# The games outside a system's folder, by the system they are for: Own (its folder: files) and Unknown (files no
# system was found for). Worked out once by Find-MissingGames.ps1, which leaves it for the steps it starts
# (ROM_ACQUIRED_FOUND). Sort-Sources.ps1 knows how to tell; it runs in a process of its own.
function Get-AcquiredFound {
    $key = $script:AcquiredRoots -join ';'
    if ($script:acquiredFound -and $script:acquiredFound.Key -eq $key) { return $script:acquiredFound }
    $got = $null
    if ($env:ROM_ACQUIRED_FOUND -and (Test-Path -LiteralPath $env:ROM_ACQUIRED_FOUND)) { $got = [IO.File]::ReadAllText($env:ROM_ACQUIRED_FOUND) | ConvertFrom-Json }
    if (-not $got -or $got.Key -ne $key) {
        $files = @((Get-AcquiredScan).Files)
        $got = [pscustomobject]@{ Key = $key; Own = [pscustomobject]@{}; Unknown = @() }
        if ($files.Count) {
            $null = New-Item -ItemType Directory -Force -Path $script:WorkRoot
            $io = Join-Path $script:WorkRoot "identify-$PID.txt"
            try {
                [IO.File]::WriteAllLines($io, [string[]]$files)
                & "$PSHOME\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Sort-Sources.ps1') -Path $script:WorkRoot -Identify $io @(Get-DatArgs) | Where-Object { "$_" -notmatch '^Log: ' } | Out-Host
                if ($LASTEXITCODE -ne 0) { throw 'Could not tell which systems the acquired games are for (see above).' }
                $r = [IO.File]::ReadAllText($io) | ConvertFrom-Json
                $got.Own = $r.Own; $got.Unknown = @($r.Unknown)
            } finally { if (Test-Path -LiteralPath $io) { Remove-Item -LiteralPath $io -Force } }
        }
    }
    $script:acquiredFound = $got
    return $got
}
# True in a step Find-MissingGames.ps1 started to add acquired games
function Test-AddingAcquired { return [bool]$env:ROM_ACQUIRED_FOUND }
# A system's games in the acquired folders outside its own folder (added only when the databases know them)
function Get-LooseAcquired ([string]$FolderName) {
    $f = (Get-AcquiredFound).Own.PSObject.Properties[$FolderName]
    if ($f) { @($f.Value) }
}
# True when there are acquired files for a system: in its folders or (not with -OwnOnly) elsewhere
function Test-AcquiredFiles ([string]$FolderName, [switch]$OwnOnly) {
    foreach ($own in @(Get-AcquiredFolder $FolderName)) {
        if ((Test-Path -LiteralPath $own) -and @(Get-ChildItem -LiteralPath $own -Recurse -File | Select-Object -First 1).Count) { return $true }
    }
    return (-not $OwnOnly -and @(Get-LooseAcquired $FolderName).Count -gt 0)
}
# What was found in the acquired folders, in words: for the log, and for the window to show before adding
function Get-AcquiredLines ([string[]]$Only = @()) {
    $scan = Get-AcquiredScan; $found = Get-AcquiredFound; $any = $false; $other = @($scan.Other)
    $say = { param($n) "$n file$(if ($n -ne 1) { 's' })" }
    foreach ($s in $AcquiredNames) {
        $more = @(Get-LooseAcquired $s[1]).Count; $n = $more
        foreach ($d in @($scan.Folders[$s[1]])) { if ($d) { foreach ($f in @(Get-ChildItem -LiteralPath $d -Recurse -File)) { if ($f.Extension -match $GameFiles) { $n++ } elseif ($f.Extension -notmatch $NotGameFiles) { $other += $f.FullName } } } }
        if (-not $n) { continue }
        $any = $true
        $why = if ($s[0] -eq 'ARCADE') { ' - skipped: arcade games are added by a normal run' }
            elseif ($Only.Count -and $Only -notcontains $s[0]) { ' - skipped: this system is not ticked' }
            elseif (-not (Test-Path -LiteralPath ([IO.Path]::Combine($script:CuratedRoot, $s[1], '_cleanup report.csv')))) { ' - skipped: not in your collection yet, build it with a normal run first' }
        "$($s[1]): $(& $say $n)$(if ($more -and $more -lt $n) { " ($more outside its folder)" })$why"
    }
    if (-not $any) { 'No games found' }
    $u = @($found.Unknown | Where-Object { $_ })
    if ($u.Count) {
        $where = @($u | ForEach-Object { Split-Path (Split-Path $_ -Parent) -Leaf } | Select-Object -Unique)
        "Not recognized: $(& $say $u.Count), in $(@($where | Select-Object -First 4) -join ', ')$(if ($where.Count -gt 4) { ' and more' }) (to add them anyway, put them in a folder named after their system)"
    }
    if ($other.Count) {
        $kinds = @($other | ForEach-Object { $x = [IO.Path]::GetExtension($_).ToLower(); if ($x) { $x } else { 'no file type' } } | Select-Object -Unique)
        "Other kinds of files: $(& $say $other.Count) ($(@($kinds | Select-Object -First 5) -join ', ')$(if ($kinds.Count -gt 5) { '...' }))"
    }
}
# Where Get-FreeHomebrew.ps1 saves what it downloads
$HomebrewRoot = if ($SetsRoot) { [IO.Path]::Combine($SetsRoot, 'Homebrew Downloads') } else { '' }

# Reads a CSV that a spreadsheet may have re-saved with ; or tabs between fields.
# Returns @{ Rows; Delimiter }.
function Import-AnyCsv ([string]$Path) {
    $first = "$(Get-Content -LiteralPath $Path -TotalCount 1 -Encoding UTF8)"
    $delim = ','
    foreach ($d in @(';', "`t")) { if ($first.Split($d).Count -gt $first.Split($delim).Count) { $delim = $d } }
    return @{ Rows = @(Import-Csv -LiteralPath $Path -Delimiter $delim -Encoding UTF8); Delimiter = $delim }
}

# "<system folder>\_export picks.csv": which games an export copies to a device (the window's Pick games...).
# One row per game (its path in the folder, with /), Export = X to copy it; the row "*" is for games added
# later. No file: every game. Returns a hashtable of lower-case path -> $true/$false, or $null.
# A saved device has its own, "_export picks (<device>).csv"; until it has one, it uses the shared file.
$ExportPicksFile = '_export picks.csv'
function Get-PicksFile ([string]$Device) {
    if (-not $Device) { return $ExportPicksFile }
    return "_export picks ($(($Device -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.'))).csv"
}
# "<system folder>\_export always.csv": a device's exceptions, the games its own rules (kinds left out, top games, no hacks)
# never leave out. One row per game, by its path as in the picks. A saved device has its own, as with the picks.
$ExportAlwaysFile = '_export always.csv'
function Get-AlwaysFile ([string]$Device) { return ((Get-PicksFile $Device) -replace '^_export picks', '_export always') }
# Where the picks of one of the export's systems are: Folder (the system's) and Prefix (the start of its games' paths there).
# An arcade set's are in the Arcade folder, with the set's own folder in front.
function Get-DeviceFolder ([string]$Target, [string]$Source) {
    $p = @($Source -split '[\\/]')
    @{ Folder = (Join-Path $Target $p[0]); Name = $p[0]; Prefix = -join @($p | Select-Object -Skip 1 | ForEach-Object { "$_/" }) }
}
# The games a device always gets (its own list, else the shared one): lower-case path -> the path as written
function Read-ExportAlways ([string]$Folder, [string]$Device) {
    $path = Join-Path $Folder (Get-AlwaysFile $Device); $all = @{}
    if ($Device -and -not (Test-Path -LiteralPath $path)) { $path = Join-Path $Folder $ExportAlwaysFile }
    if (Test-Path -LiteralPath $path) { foreach ($r in (Import-AnyCsv $path).Rows) { $f = ([string]$r.File).Replace('\', '/').Trim(); if ($f) { $all[$f.ToLowerInvariant()] = $f } } }
    return $all
}
# Writes that list; without games it is removed (a device's stays, empty, while there is a shared one it would fall back to)
function Save-ExportAlways ([string]$Folder, [string[]]$Files, [string]$Device) {
    $path = Join-Path $Folder (Get-AlwaysFile $Device)
    if (-not $Files.Count -and -not ($Device -and (Test-Path -LiteralPath (Join-Path $Folder $ExportAlwaysFile)))) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
        return
    }
    $lines = @('"File"') + @($Files | Sort-Object | ForEach-Object { '"' + $_.Replace('"', '""') + '"' })
    [IO.File]::WriteAllText("$path.part", ($lines -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding $true))
    Move-Item -LiteralPath "$path.part" -Destination $path -Force
}
# Deletes a device's picks and exceptions in every system folder of a collection (when the device is deleted)
function Remove-DevicePicks ([string]$Target, [string]$Device) {
    if (-not $Device -or -not $Target -or -not (Test-Path -LiteralPath $Target)) { return 0 }
    $names = @((Get-PicksFile $Device), (Get-AlwaysFile $Device)); $n = 0
    foreach ($f in @(Get-ChildItem -LiteralPath $Target -Recurse -File -Filter '_export *.csv' -ErrorAction SilentlyContinue | Where-Object { $names -contains $_.Name })) {
        Remove-Item -LiteralPath $f.FullName -Force; $n++
    }
    return $n
}
function Read-ExportPicks ([string]$Folder, [string]$Device) {
    $path = Join-Path $Folder (Get-PicksFile $Device)
    if ($Device -and -not (Test-Path -LiteralPath $path)) { $path = Join-Path $Folder $ExportPicksFile }
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    $p = @{}
    foreach ($r in (Import-AnyCsv $path).Rows) { if ($r.File) { $p[([string]$r.File).Replace('\', '/').Trim().ToLowerInvariant()] = ([string]$r.Export -match '^\s*x\s*$') } }
    return $p
}
# True when a game (path relative to its system folder) is to be exported
function Test-ExportPicked ($Picks, [string]$Rel) {
    if ($null -eq $Picks) { return $true }
    $k = $Rel.Replace('\', '/').ToLowerInvariant()
    if ($Picks.ContainsKey($k)) { return $Picks[$k] }
    if ($Picks.ContainsKey('*')) { return $Picks['*'] }
    return $true
}

# ------------------------------------------------------------------ saved devices
# tools\roms\devices.json: one entry per device you copy to (an OnionOS handheld, a Pocket, RetroArch on a phone...): its kind,
# where it is, hacks and cover art on or off. Its game picks are its own (Get-PicksFile). Shared with the Python version.
$DevicesFile = Get-UserFile 'devices.json'
$DeviceKeys = 'Name', 'Device', 'Layout', 'Destination', 'RetroArchPath', 'NoHacks', 'NoArt', 'Exact', 'Systems', 'LeaveOut', 'Top'
function Read-Devices {
    if (-not (Test-Path -LiteralPath $DevicesFile)) { return @() }
    try { $all = @((Get-Content -LiteralPath $DevicesFile -Raw -Encoding UTF8 | ConvertFrom-Json).Devices | Where-Object { $_.Name }) } catch { return @() }
    # (up to 1.17 an empty list was written as {}, which then counted as one system without a name)
    foreach ($d in $all) { foreach ($k in 'Systems', 'LeaveOut') { if ($d.$k -is [Management.Automation.PSCustomObject]) { $d.$k = @() } } }
    return $all
}
function Write-Devices ($Devices) {
    $json = ConvertTo-Json -Depth 4 -InputObject ([ordered]@{ Devices = @($Devices) })
    [IO.File]::WriteAllText($DevicesFile + '.part', $json, (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath ($DevicesFile + '.part') -Destination $DevicesFile -Force
}
function Get-Device ([string]$Name) {
    if (-not $Name) { return $null }
    return @(Read-Devices | Where-Object { $_.Name -eq $Name })[0]   # (-eq ignores case)
}
# Adds or replaces a saved device (by name, case ignored); returns it
function Save-Device ($Dev) {
    $d = [ordered]@{}
    foreach ($k in $DeviceKeys) {
        $v = $Dev.$k
        if ($k -in 'Systems', 'LeaveOut') { $d[$k] = [string[]]@($v | Where-Object { $_ }); continue }   # (an empty list out of an if is nothing at all)
        $d[$k] = if ($k -in 'NoHacks', 'NoArt', 'Exact') { [bool]$v } elseif ($k -eq 'Top') { [int]$v } elseif ($null -eq $v) { '' } else { [string]$v }
    }
    # a number of games per system (system -> number); when it isn't given, a saved device keeps its own
    $by = if ($Dev -is [Collections.IDictionary] -and $Dev.Contains('TopBy')) { $Dev.TopBy } else { (Get-Device $d.Name).TopBy }
    $d.TopBy = if ($by) { $by } else { [ordered]@{} }
    Write-Devices (@(Read-Devices | Where-Object { $_.Name -ne $d.Name }) + [pscustomobject]$d)
    return [pscustomobject]$d
}
# Removes a saved device; $true when there was one
function Remove-Device ([string]$Name) {
    $all = @(Read-Devices); $rest = @($all | Where-Object { $_.Name -ne $Name })
    if ($rest.Count -ne $all.Count) { Write-Devices $rest }
    return ($rest.Count -ne $all.Count)
}

# No-Intro names of the rows marked acquired in a "_missing games.csv"
# Where a missing game can come from, shown in the missing list's Where column
$FoundFile = '_found games.csv'
$WhereSets = 'In your sets'; $WhereGet = 'Get a copy first'

# The games a search of the full sets found that the folder doesn't have (No-Intro names), for the missing list
function Write-FoundList ([string]$Folder, [string[]]$Names) {
    $set = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::Ordinal)
    foreach ($n in $Names) { if ($n) { [void]$set.Add($n) } }
    $vals = [string[]]@($set); $keys = [string[]]@($vals | ForEach-Object { $_.ToLowerInvariant() })
    [Array]::Sort($keys, $vals, [StringComparer]::Ordinal)
    $path = Join-Path $Folder $FoundFile
    if ($vals.Count) { @($vals | ForEach-Object { [pscustomobject]@{ 'No-Intro name' = $_ } }) | Export-Csv -LiteralPath $path -NoTypeInformation -Encoding UTF8 }
    else { [IO.File]::WriteAllText($path, '"No-Intro name"' + "`r`n", (New-Object Text.UTF8Encoding $true)) }
}

# The No-Intro names in a folder's found list (case ignored); empty before the first search of the full sets
function Read-FoundList ([string]$Folder) {
    $set = New-Object System.Collections.Generic.HashSet[string] ([StringComparer]::OrdinalIgnoreCase)
    $path = Join-Path $Folder $FoundFile
    if (Test-Path -LiteralPath $path) { foreach ($r in @(Import-Csv -LiteralPath $path)) { if ($r.'No-Intro name') { [void]$set.Add($r.'No-Intro name') } } }
    return ,$set
}

function Get-AcquiredNames ([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return @() }
    return @((Import-AnyCsv $Path).Rows | Where-Object { "$($_.$AcquiredColumn)" -match '^\s*x\s*$' } | ForEach-Object { $_.'No-Intro name' })
}

# ------------------------------------------------------------------ -DeleteLeftOut (Clean-Roms.ps1, Clean-Discs.ps1)
# A report's Output path inside its system folder (reports may hold paths from before the folder moved)
# The arrivals, trash or replaced folder: next to the collection, on the same drive; inside it only when the collection is a whole drive
function Get-Beside ([string]$Root, [string]$What) {
    $parent = [IO.Path]::GetDirectoryName($Root)
    if (-not $parent) { Join-Path $Root "_$What" } else { Join-Path $parent ((Split-Path $Root -Leaf) + " $What") }
}
function Get-RelOut ([string]$Out, [string]$OutDir) {
    $root = $OutDir.TrimEnd('\') + '\'
    if ($Out.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { return $Out.Substring($root.Length) }
    $parts = $Out -split '[\\/]'
    if ($parts.Count -gt 1 -and $parts[-2] -eq 'Hacks') { return "Hacks\$($parts[-1])" }
    return $parts[-1]
}

# Games that are in a system folder twice, under two names (up to 1.17 adding a source folder could add one again): @{ Old = the
# report row of the copy to delete; Now = its row from now on }. The shortest name stays. $Gone: those left out already.
function Get-SameTwice ([string]$OutDir, $Gone) {
    $same = @{}; $have = @{}; foreach ($g in $Gone) { $have[$g.Old.Output] = $true }
    foreach ($r in (Import-Csv -LiteralPath (Join-Path $OutDir '_cleanup report.csv'))) {
        if ($r.Action -ne 'kept' -or -not $r.NoIntro -or -not $r.Output -or -not [IO.File]::Exists((Join-Path $OutDir (Get-RelOut $r.Output $OutDir)))) { continue }
        if (-not $same.ContainsKey($r.NoIntro)) { $same[$r.NoIntro] = @() }; $same[$r.NoIntro] += $r
    }
    foreach ($k in @($same.Keys | Sort-Object)) {
        if ($same[$k].Count -lt 2) { continue }
        $rows = @($same[$k] | Sort-Object { (Split-Path $_.Output -Leaf).Length }, { (Split-Path $_.Output -Leaf).ToLower() }); $stays = Split-Path $rows[0].Output -Leaf
        foreach ($r in @($rows | Select-Object -Skip 1)) {
            if ((Split-Path $r.Output -Leaf) -eq $stays -or $have.ContainsKey($r.Output)) { continue }
            $now = $r.PSObject.Copy(); $now.Action = 'dropped'; $now.Reason = "identical copy of $stays"; $now.Output = ''
            @{ Old = $r; Now = $now }
        }
    }
}

# Games in a system folder that this run's rules leave out: Gone = @{ Old = old report row; Now = this run's row for its
# file }, and Swaps = old row -> the kept row that replaces it, when it was dropped for a better version of the same game.
# A game is only counted when this run read the same file (by name) and dropped it; files whose source is gone, or that
# are still kept under another name, are left alone. A byte-for-byte copy of a kept game is not counted.
function Get-LeftOutNow ([string]$OutDir, $Report) {
    $keptRel = @{}; $byLeaf = @{}; $keptByLeaf = @{}; $rowByLeaf = @{}
    foreach ($r in $Report) {
        $leaf = (Split-Path $r.Source -Leaf).ToLower()
        if ($r.Action -like 'kept*') { $keptRel[(Get-RelOut $r.Output $OutDir).ToLower()] = $r; $keptByLeaf[$leaf] = $r }
        $k = "$leaf|$($r.Entry)"
        if (-not $byLeaf.ContainsKey($k)) { $byLeaf[$k] = New-Object System.Collections.Generic.List[object] }
        $byLeaf[$k].Add($r)
        $rowByLeaf[$leaf] = $r
    }
    $gone = New-Object System.Collections.Generic.List[object]; $swaps = @{}
    foreach ($old in (Import-Csv -LiteralPath (Join-Path $OutDir '_cleanup report.csv'))) {
        if ($old.Action -notlike 'kept*' -or -not $old.Output -or $old.Action -eq 'kept (version)') { continue }   # (another version, kept on purpose: see Add-Arrivals.ps1)
        $rel = Get-RelOut $old.Output $OutDir
        $same = $keptRel[$rel.ToLower()]
        if (($same -and (Split-Path $same.Source -Leaf) -eq (Split-Path $old.Source -Leaf)) -or -not [IO.File]::Exists((Join-Path $OutDir $rel))) { continue }
        $now = $byLeaf["$((Split-Path $old.Source -Leaf).ToLower())|$($old.Entry)"]
        if (-not $now -or @($now | Where-Object { $_.Action -like 'kept*' }).Count) { continue }
        $better = $null
        if ($now[0].Reason -match '^(other version of|identical copy of) (.+)$') { $better = $keptByLeaf[$Matches[2].ToLower()]; $how = $Matches[1] }
        if ($better -and $how -eq 'identical copy of') { continue }   # the same game, byte for byte: only its source file changed
        # follows "other version of X" to X's own row when X was left out too (the real reason)
        $final = $now[0]
        for ($i = 0; $i -lt 5; $i++) {
            if ($final.Reason -notmatch '^(other version of|identical copy of) (.+)$') { break }
            $nxt = $rowByLeaf[$Matches[2].ToLower()]
            if (-not $nxt -or $nxt.Action -like 'kept*') { break }
            $final = $nxt
        }
        $gone.Add(@{ Old = $old; Now = $final })
        if ($same) { $swaps[$old] = $same } elseif ($better) { $swaps[$old] = $better }
    }
    return @{ Gone = $gone.ToArray(); Swaps = $swaps }   # (not @($gone): PowerShell 5.1 fails on some lists)
}

# For a plan that would delete these: how much room they need, for the window's ?! box
function Get-RewindNote ([string[]]$Paths) {
    $n = 0; foreach ($f in $Paths) { if ([IO.File]::Exists($f)) { $n += ([IO.FileInfo]$f).Length } }
    if ($n) { ' ({0} MB for Rewind to keep)' -f ($n / 1MB).ToString('0.0', [Globalization.CultureInfo]::InvariantCulture) } else { '' }
}

# A log of every run in tools\roms\logs, as the Python version keeps: everything the script shows (a PowerShell
# transcript), with the command and settings at the top. The steps Update-Collection starts get files named after
# the run's own ("<run> - Clean-Roms.log"). The newest 30 runs are kept.
function Start-RomLog ([string]$Caller) {
    $name = [IO.Path]::GetFileNameWithoutExtension($Caller)
    if (-not $name -or $name -eq 'Start-RomGui' -or $name -eq 'RomDats') { return }
    if ($name -eq 'Update-DatSeed' -and (Get-Variable -Name Check -ValueOnly -ErrorAction SilentlyContinue)) { return }
    try {
        $null = [IO.Directory]::CreateDirectory($script:RomLogDir)
        $top = -not $env:ROM_LOG_FILE
        if ($top) {
            $path = Join-Path $script:RomLogDir ("{0} {1}.log" -f (Get-Date -Format 'yyyy-MM-dd HHmmss'), $name)
            $env:ROM_LOG_FILE = $path   # the steps it starts log next to it
            $runs = @(Get-ChildItem -LiteralPath $script:RomLogDir -Filter '*.log' | Group-Object { $_.Name.Substring(0, [Math]::Min(17, $_.Name.Length)) } |
                      Sort-Object Name -Descending)
            foreach ($old in ($runs | Select-Object -Skip 30)) { $old.Group | Remove-Item -Force -ErrorAction SilentlyContinue }
        } else {
            $path = $env:ROM_LOG_FILE -replace '\.log$', " - $name.log"
        }
        $head = @("===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $name $([Environment]::CommandLine)",
                  "Kid-Boffo's ROM Utilities $(Get-Content -LiteralPath (Join-Path $ToolsRoot 'VERSION') -TotalCount 1), PowerShell version",
                  "System: $([Environment]::OSVersion.VersionString); PowerShell $($PSVersionTable.PSVersion); $([Environment]::ProcessorCount) processors") +
                @(Get-ChildItem Env: | Where-Object { $_.Name -like 'ROM_*' -and $_.Name -ne 'ROM_LOG_FILE' } | Sort-Object Name | ForEach-Object { if ($_.Name -match 'PASSWORD') { "$($_.Name)=***" } else { "$($_.Name)=$($_.Value)" } })
        [IO.File]::AppendAllText($path, (($head -join "`r`n") + "`r`n"), (New-Object Text.UTF8Encoding($false)))
        $null = Start-Transcript -LiteralPath $path -Append
        if ($top) { Write-Host "Log: $path" }
    } catch { }
}
Start-RomLog $MyInvocation.PSCommandPath

$InUseName = '_collection in use.lock'   # in the collection's folder while a run changes it, for runs on other computers
# @(computer, since) of the run that has the collection; $null when that can't be read
function Get-CollectionHolder ([string]$Path) {
    try {   # (the run that holds it lets others read it, if they let it go on writing and deleting)
        $fs = New-Object IO.FileStream $Path, 'Open', 'Read', 'ReadWrite, Delete'
        try { $buf = New-Object byte[] 500; $n = $fs.Read($buf, 0, 500) } finally { $fs.Dispose() }
        $p = [Text.Encoding]::UTF8.GetString($buf, 0, $n).Trim() -split "`t"
        if ($p.Count -gt 1 -and $p[0]) { return , @($p[0], $p[1]) }
    } catch { }
    return $null
}
# The same for other computers: a file in the collection's folder, gone when this program ends. A run on another computer has it:
# stops (-Wait: waits). A folder that takes no such file (read-only...) is used without.
function Enter-CollectionFolder ([string]$Root, [switch]$Wait) {
    $path = Join-Path $Root $InUseName; $me = [Environment]::MachineName; $said = $false; $odd = 0
    while (Test-Path -LiteralPath $Root -PathType Container) {
        $code = 0
        try {
            $fs = [IO.FileStream]::new($path, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::Read, 512, [IO.FileOptions]::DeleteOnClose)   # others may only read it
            $note = [Text.Encoding]::UTF8.GetBytes("$me`t$(Get-Date -Format 'yyyy-MM-dd HH:mm')`t$PID`n"); $fs.Write($note, 0, $note.Length); $fs.Flush()
            $global:RomFolderLock = $fs
            return
        } catch { $x = $_.Exception; while ($x.InnerException) { $x = $x.InnerException }; $code = $x.HResult -band 0xFFFF }
        if ($code -notin 32, 33) {   # (being deleted this moment, or no such file possible here)
            $odd++; if ($odd -gt 10) { return }
            Start-Sleep -Milliseconds 200; continue
        }
        $who = Get-CollectionHolder $path
        $other = $who -and $who[0] -ine $me
        if ($other -and -not $Wait) {
            if ($global:RomCollectionLock) { $global:RomCollectionLock.Dispose(); $global:RomCollectionLock = $null }
            # (not "exit": while this file is being loaded, that would leave only this file and the script would carry on)
            throw "$($who[0]) is working on this collection now (since $($who[1])), so nothing was changed here. Run this again when it has finished."
        }
        if (-not $said) { $said = $true; Write-Host "Waiting for $(if ($other) { "the run on $($who[0])" } else { 'another run' }) to finish with the collection..." }
        Start-Sleep -Seconds 1
    }
}
# Waits until no other run on this computer is changing the collection, then keeps others out until this script is done (however it
# ends). A run on another computer stops this one (-Wait: is waited for). The steps a run starts are part of it. The Python version
# holds the same files.
function Enter-Collection ([string]$Root, [switch]$Wait) {
    if ($env:ROM_HOLDS_COLLECTION) { return }
    $path = Get-UserFile 'collection.lock'
    $said = $false
    while ($true) {
        try {
            $null = [IO.Directory]::CreateDirectory((Split-Path $path -Parent))
            $global:RomCollectionLock = [IO.File]::Open($path, 'OpenOrCreate', 'ReadWrite', 'None')
            break
        } catch [IO.IOException] {
            if (($_.Exception.HResult -band 0xFFFF) -notin 32, 33) { break }   # (no such file possible here: carry on without)
            if (-not $said) { $said = $true; Write-Host 'Waiting for another run to finish with the collection...' }
            Start-Sleep -Seconds 1
        } catch { break }
    }
    if (-not $Root) { $Root = $CuratedRoot }
    if ($Root) { Enter-CollectionFolder ([IO.Path]::GetFullPath($Root)) -Wait:$Wait }
    $env:ROM_HOLDS_COLLECTION = '1'
    # typed at a PowerShell prompt, the script ends but this program doesn't: let go when the prompt is back
    $null = Register-EngineEvent -SourceIdentifier PowerShell.OnIdle -SupportEvent -MaxTriggerCount 1 -Action {
        if ($global:RomRewindEnd) { & $global:RomRewindEnd }
        foreach ($n in 'RomCollectionLock', 'RomFolderLock') { $v = Get-Variable -Name $n -Scope Global -ValueOnly -ErrorAction SilentlyContinue; if ($v) { $v.Dispose(); Set-Variable -Name $n -Scope Global -Value $null; $env:ROM_HOLDS_COLLECTION = $null } }
    }
}
# the scripts that write to the collection's folders and reports (not when they only plan)
if ([IO.Path]::GetFileNameWithoutExtension($MyInvocation.PSCommandPath) -in 'Update-Collection', 'Clean-Roms', 'Clean-Discs', 'Clean-Arcade', 'Find-MissingGames', 'Get-FreeHomebrew',
        'Import-Links', 'Add-RomHacks', 'Get-TopGames', 'Remove-Collection', 'Add-Arrivals', 'Get-CoverArt' -and
    -not (Get-Variable -Name Plan -ValueOnly -ErrorAction SilentlyContinue) -and (Get-Variable -Name Mode -ValueOnly -ErrorAction SilentlyContinue) -ne 'Plan') {
    $first = -not $env:ROM_HOLDS_COLLECTION   # (the steps a run starts are part of it)
    $here = [IO.Path]::GetFileNameWithoutExtension($MyInvocation.PSCommandPath); $where = [string](Get-Variable -Name Target -ValueOnly -ErrorAction SilentlyContinue)
    Enter-Collection $where -Wait:($here -eq 'Add-Arrivals')   # (what devices send waits its turn)
    if ($here -ne 'Get-TopGames') {   # (that writes a folder of its own)
        . "$PSScriptRoot\Rewind.ps1"
        $asked = @{}; foreach ($n in 'Only', 'AddAcquired', 'FromDevice') { $asked[$n] = Get-Variable -Name $n -ValueOnly -ErrorAction SilentlyContinue }
        if ($first -and -not (Get-Variable -Name NoRewind -ValueOnly -ErrorAction SilentlyContinue)) {
            Start-RewindPoint $(if ($where) { $where } else { $CuratedRoot }) (Get-RewindTitle $here $asked) -Pinned:($here -eq 'Remove-Collection')
        }
    }
}
