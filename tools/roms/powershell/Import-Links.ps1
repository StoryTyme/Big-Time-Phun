#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Downloads the files at links you give, works out which system each game
    belongs to, and adds it to the curated collection with the usual rules.

.DESCRIPTION
    Use it only for files you have the right to download, such as your own
    backups or homebrew its authors share. It fetches only the links you give.

    For each link (from -Url and/or -UrlFile) it:
      1. downloads it to links in the workspace (a link that gives a web
         page instead of a file is reported and skipped);
      2. cartridge games: unpacks 7z/rar files and zips holding several games
         (a zip holding one game is kept as it is). Disc games (an archive
         holding .cue/.gdi/.iso/.chd, or one of those files) are kept whole;
      3. identifies each game by checksum against the No-Intro and Redump
         databases of every system and your extra databases, else by file
         type (.gdi means Dreamcast; a disc image of unknown system needs
         -Only PS1, PS2 or DC);
      4. files it under <acquired folder>\<system>\Links <date and time>\, or
         <acquired folder>\_unsorted when it cannot tell the system;
      5. adds the new games to <target>\<system> with Clean-Roms.ps1 or
         Clean-Discs.ps1 -Mode Add, so they get the same choice of version,
         names, zipping and rules as the rest; then fetches their cover art and
         refreshes the system's missing list. A system not built yet is left
         for Clean-Roms/Clean-Discs -Mode Copy (or Update-Collection.ps1).

    Every link is logged in romtools\reports\link-imports.csv. Links already
    imported are skipped next time unless you add -Force.

    Use the same rule switches you build the collection with (e.g.
    -DropAll); they are passed on to the steps above.

.PARAMETER Url
    One or more links, e.g. -Url "https://example.com/a.zip","https://example.com/b.gb".

.PARAMETER UrlFile
    A text file of links, one per line. Blank lines and lines starting with #
    are skipped.

.PARAMETER Only
    Put everything from these links in this one system instead of working it
    out: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis), N64, PCE, WSC, NDS, 3DS, PS1, PS2,
    PSP, SAT (Saturn), DC, LYNX (Atari Lynx), A2600 (Atari 2600), A5200 (Atari 5200), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), VECTREX (Vectrex), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64), VB (Virtual Boy), NGP (Neo Geo Pocket and Color) PCECD (TurboGrafx-CD) or SCD (Sega CD).

.PARAMETER Plan
    Download and identify, and show where each game would go, but move and add
    nothing. The downloads stay in the staging folder for you to look at.

.PARAMETER Force
    Download links again even when the log says they were already imported.

.PARAMETER Region
    Your preferred region when a game has several versions. Default: USA
    (World and Canada count as USA). Any No-Intro region works: Japan, Europe
    (or PAL), Germany, France...

.PARAMETER RegionOrder
    The whole order of preference, e.g. -RegionOrder Europe,USA,Japan. With
    -Region, that region goes first and this list follows.

.PARAMETER DropHacks
    Don't add fan hacks (cartridges).

.PARAMETER DropTranslations
    Don't add fan translations (cartridges).

.PARAMETER DropPrototypes
    Don't add prototypes, betas or preproduction discs.

.PARAMETER DropUnlicensed
    Don't add unlicensed games.

.PARAMETER DropHomebrew
    Don't add homebrew.

.PARAMETER DropBoard
    Don't add board, card and casino games.

.PARAMETER DropPuzzle
    Don't add puzzle games.

.PARAMETER DropQuiz
    Don't add quiz and trivia games.

.PARAMETER DropRacing
    Don't add racing games (kart and combat racers are still added).

.PARAMETER DropEducational
    Don't add learning games.

.PARAMETER DropSports
    Don't add sports games (arcade and character sports are still added).

.PARAMETER DropHardware
    Don't add games that need an accessory to play (light gun, Power Pad,
    R.O.B., microphone, camera, buzzers, piano, guitar grip).

.PARAMETER DropMultiPacks
    Don't add multi-game carts when you have each of their games.

.PARAMETER DropAll
    All the category switches and -DropMultiPacks.

.PARAMETER KeepTitle
    Games never left out for their kind, e.g. -KeepTitle "NBA Jam". Added to
    your exceptions file for every later run of every script.

.PARAMETER KeepTitleFile
    Your exceptions file. Default: tools\roms\keep-titles.txt. A path you give
    is remembered (ROM_KEEP_TITLES).

.PARAMETER NoZip
    Cartridges: add unzipped ROMs as they are instead of zipping them.

.PARAMETER DatPath
    Where the game databases are kept. Remembered for every script
    (ROM_DAT_PATH).

.PARAMETER MaxAgeDays
    Download the databases again once they are older than this. Default: 30.

.PARAMETER RefreshDats
    Download all the databases again now.

.PARAMETER ExtraDat
    Another game database to use too, as "SYS=link-or-path" (SYS as in -Only),
    e.g. -ExtraDat "GB=https://example.com/gb-homebrew.zip". Added to your
    extra-databases file for every later run.

.PARAMETER ExtraDatFile
    Your extra-databases file. Default: tools\roms\extra-dats.txt (personal,
    never committed). A path you give is remembered (ROM_EXTRA_DATS).

.EXAMPLE
    .\Import-Links.ps1 -Url "https://example.com/homebrew.gb" -Plan
    See which system a download belongs to, without adding it.

.EXAMPLE
    .\Import-Links.ps1 -UrlFile .\my-links.txt -DropAll
    Download every link in the file and add the games to the collection.

.EXAMPLE
    .\Import-Links.ps1 -Url "https://example.com/my-backup.zip" -Only PS2 -DropAll
    A disc image whose system can't be told from its contents.

.NOTES
    Needs 7-Zip (C:\Program Files\7-Zip). Run in Windows PowerShell
    (powershell.exe). Update-Collection.ps1 -Url / -UrlFile runs this first and
    then updates everything else.
#>
param(
    [string[]]$Url = @(), [string]$UrlFile,
    [ValidateSet('', 'NES', 'SNES', 'GB', 'GBC', 'GBA', 'MD', 'N64', 'PCE', 'WSC', 'NDS', '3DS', 'LYNX', 'A2600', 'A5200', 'GG', 'SMS', 'SG1000', 'A7800', 'COLECO', 'INTV', 'VECTREX', 'CHANF', 'POKEMINI', 'C64', 'VB', 'NGP', 'PS1', 'PS2', 'PSP', 'SAT', 'DC', 'PCECD', 'SCD')][string]$Only = '',
    [switch]$Plan, [switch]$Force,
    [string]$Region, [string[]]$RegionOrder = @('USA', 'Japan', 'Europe'),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
if (-not $AcquiredRoot -or -not (Test-Path -LiteralPath $AcquiredRoot)) {
    Write-Host ("Downloads are filed in your acquired games folder, and " + $(if ($AcquiredRoot) { "$AcquiredRoot is not there (is the drive attached?)" } else { Get-AcquiredWhere }) +
        '. Choose an existing one in the window (Add games tab), or set ROM_ACQUIRED.') -ForegroundColor Red
    exit 1
}
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters
$SevenZip = "$env:ProgramFiles\7-Zip\7z.exe"
$Staging = Join-Path $WorkRoot 'links'
$LogPath = Join-Path $ReportsHome 'link-imports.csv'
$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

# The systems, as Clean-Roms.ps1 names them, with their folders and file types
$Systems = [ordered]@{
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
}
# Disc systems: a download is kept whole (an archive, or a .chd/.iso/.gdi) and added by Clean-Discs.ps1
$DiscSystems = [ordered]@{
    PS1 = @{ Folder = 'PlayStation';   Dat = 'Sony - PlayStation (Redump)' }
    PS2 = @{ Folder = 'PlayStation 2'; Dat = 'Sony - PlayStation 2 (Redump)' }
    PSP = @{ Folder = 'PlayStation Portable'; Dat = 'Sony - PlayStation Portable (Redump)' }
    SAT = @{ Folder = 'Saturn';        Dat = 'Sega - Saturn (Redump)' }
    SCD = @{ Folder = 'Sega CD'; Dat = 'Sega - Mega CD & Sega CD (Redump)' }
    PCECD = @{ Folder = 'TurboGrafx-CD'; Dat = 'NEC - PC Engine CD & TurboGrafx CD (Redump)' }
    DC  = @{ Folder = 'Dreamcast';     Dat = 'Sega - Dreamcast (Redump)' }
}
$DiscExt = '^\.(cue|gdi|iso|chd|cso|cdi|pbp)$'
$TextExt = '^\.(txt|nfo|diz|sfv|md5|sha1|png|jpg|jpeg|gif|htm|html|url|pdf|exe|dll|ini|cfg)$'

if (-not ('LinkCrc' -as [type])) {
    Add-Type -TypeDefinition @'
public static class LinkCrc {
    static uint[] t;
    public static uint Of(byte[] d, int off, int len) {
        if (t == null) { t = new uint[256]; for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; t[i] = c; } }
        uint r = 0xFFFFFFFFu;
        for (int i = off; i < off + len; i++) r = t[(r ^ d[i]) & 0xFF] ^ (r >> 8);
        return r ^ 0xFFFFFFFFu;
    }
    public static string OfFile(string path) {
        Of(new byte[0], 0, 0);
        uint r = 0xFFFFFFFFu; byte[] buf = new byte[1 << 20]; int n;
        using (var f = System.IO.File.OpenRead(path)) { while ((n = f.Read(buf, 0, buf.Length)) > 0) for (int i = 0; i < n; i++) r = t[(r ^ buf[i]) & 0xFF] ^ (r >> 8); }
        return (r ^ 0xFFFFFFFFu).ToString("x8");
    }
}
'@
}

# ------------------------------------------------------------------ links
$links = New-Object System.Collections.Generic.List[string]
foreach ($u in @($Url | ForEach-Object { $_ -split '[,\s]+' } | Where-Object { $_ })) { $links.Add($u.Trim()) }
if ($UrlFile) {
    if (-not (Test-Path -LiteralPath $UrlFile)) { throw "-UrlFile not found: $UrlFile" }
    foreach ($l in [IO.File]::ReadAllLines((Resolve-Path -LiteralPath $UrlFile).Path)) { $t = $l.Trim(); if ($t -and -not $t.StartsWith('#')) { $links.Add($t) } }
}
if (-not $links.Count) { throw 'No links: give -Url and/or -UrlFile.' }
foreach ($u in $links) { if ($u -notmatch '^https?://') { throw "Not a web link: $u" } }

$log = New-Object System.Collections.Generic.List[object]
if (Test-Path -LiteralPath $LogPath) { foreach ($r in (Import-Csv -LiteralPath $LogPath)) { $log.Add($r) } }
$done = New-Object System.Collections.Generic.HashSet[string]
foreach ($r in $log) { if ($r.Result -eq 'imported') { [void]$done.Add($r.Url) } }

# ------------------------------------------------------------------ identifying
# checksum -> system, from every system's databases (and your extra ones)
$crcIndex = $null
function Get-CrcIndex {
    if ($script:crcIndex) { return $script:crcIndex }
    Update-Dats
    $idx = @{}
    foreach ($name in $Systems.Keys) {
        $files = @(foreach ($d in $Systems[$name].Dats) { Get-ChildItem -LiteralPath $DatDir -Filter "pc - *$d*" | Select-Object -First 1 }) + @(Get-ExtraDatFiles $name)
        foreach ($f in $files) {
            [xml]$x = [IO.File]::ReadAllText($f.FullName)
            foreach ($g in $x.datafile.game) { foreach ($rom in @($g.rom)) { if ($rom.crc) { $idx["$($rom.crc.ToLower()):$($rom.size)"] = $name } } }
        }
    }
    $script:crcIndex = $idx
    return $idx
}

# Checksums of the files in an archive, from 7-Zip's listing: @{ name = @(crc, size) }
function Get-ArchiveList ([string]$Path) {
    $list = [ordered]@{}; $name = $null; $size = 0
    foreach ($l in (& $SevenZip l -slt -ba $Path)) {
        if ($l -match '^Path = (.+)$') { $name = $Matches[1]; $size = 0 }
        elseif ($l -match '^Size = (\d+)$') { $size = [long]$Matches[1] }
        elseif ($l -match '^CRC = (\w+)$' -and $name) { $list[$name] = @($Matches[1].ToLower(), $size) }
    }
    return $list
}

# checksum -> disc system, from the Redump databases (and your extra ones for PS2/DC)
$discIndex = $null
function Get-DiscIndex {
    if ($script:discIndex) { return $script:discIndex }
    Update-Dats
    $idx = @{}
    foreach ($name in $DiscSystems.Keys) {
        $files = @(Get-ChildItem -LiteralPath $DatDir -Filter "pc - $($DiscSystems[$name].Dat)*" | Select-Object -First 1) + @(Get-ExtraDatFiles $name)
        foreach ($f in $files) {
            [xml]$x = [IO.File]::ReadAllText($f.FullName) -replace '<!DOCTYPE[^>]*>', ''
            foreach ($g in $x.datafile.game) { foreach ($rom in @($g.rom)) { if ($rom.crc -and $rom.name -notmatch '\.(cue|gdi)$') { $idx["$($rom.crc.ToLower()):$($rom.size)"] = $name } } }
        }
    }
    $script:discIndex = $idx
    return $idx
}

# For a disc download (an archive holding .cue/.gdi/.iso/.chd, or one of those): @(system, how).
# $null when it is not a disc download.
function Get-DiscSystem ([string]$Path) {
    if ($Only -and -not $DiscSystems.Contains($Only)) { return $null }
    $ext = [IO.Path]::GetExtension($Path).ToLower()
    $sums = @(); $exts = @()
    if ($ext -match '^\.(zip|7z|rar)$') {
        $list = Get-ArchiveList $Path
        $exts = @($list.Keys | ForEach-Object { [IO.Path]::GetExtension($_).ToLower() })
        if (-not @($exts | Where-Object { $_ -match $DiscExt }).Count) { return $null }
        $sums = @($list.Keys | ForEach-Object { "$($list[$_][0]):$($list[$_][1])" })
    } elseif ($ext -match $DiscExt) {
        $exts = @($ext)
        if ($ext -eq '.iso') { $sums = @("{0}:{1}" -f [LinkCrc]::OfFile($Path), (Get-Item -LiteralPath $Path).Length) }
    } else { return $null }
    if ($Only) { return @($Only, '-Only') }
    $idx = Get-DiscIndex
    foreach ($c in $sums) { if ($idx.ContainsKey($c)) { return @($idx[$c], 'checksum') } }
    foreach ($x in '.gdi', '.cdi') { if ($exts -contains $x) { return @('DC', "extension $x") } }
    if ($exts -contains '.cso') { return @('PSP', 'extension .cso') }
    if ($ext -eq '.pbp') {
        . (Join-Path $PSScriptRoot 'DiscImages.ps1')
        return $(if (Test-Ps1Pbp $Path) { @('PS1', 'a PlayStation game in it') } else { @($null, 'a PSP program, not a game this tool sorts') })
    }
    if ($ext -eq '.iso') { $iso = Get-IsoSystem $Path; if ($iso) { return @($iso, 'disc header') } }
    return @($null, 'disc image of unknown system (use -Only PS2, -Only PSP, -Only SAT, -Only DC, -Only PCECD or -Only SCD)')
}

# The system a ROM file belongs to, and how that was decided
function Get-RomSystem ([string]$Path) {
    if ($Only) { return @($Only, '-Only') }
    $idx = Get-CrcIndex
    $ext = [IO.Path]::GetExtension($Path).ToLower()
    $inner = $Path; $crcs = @()
    if ($ext -eq '.zip') {
        $list = Get-ArchiveList $Path
        $rom = @($list.Keys | Where-Object { [IO.Path]::GetExtension($_).ToLower() -notmatch $TextExt } | Sort-Object { $list[$_][1] } -Descending)[0]
        if ($rom) { $inner = $rom; $crcs += "$($list[$rom][0]):$($list[$rom][1])" }
    } elseif ((Get-Item -LiteralPath $Path).Length -gt 128MB) {
        # a big game (3DS: up to 4 GB), read a piece at a time
        $crcs += "{0}:{1}" -f [LinkCrc]::OfFile($Path), (Get-Item -LiteralPath $Path).Length
    } else {
        $b = [IO.File]::ReadAllBytes($Path)
        $crcs += "{0}:{1}" -f [LinkCrc]::Of($b, 0, $b.Length).ToString('x8'), $b.Length
        if ($b.Length -gt 16 -and $b[0] -eq 0x4E -and $b[1] -eq 0x45 -and $b[2] -eq 0x53 -and $b[3] -eq 0x1A) { $crcs += "{0}:{1}" -f [LinkCrc]::Of($b, 16, $b.Length - 16).ToString('x8'), ($b.Length - 16) }
        if ($b.Length % 1024 -eq 512) { $crcs += "{0}:{1}" -f [LinkCrc]::Of($b, 512, $b.Length - 512).ToString('x8'), ($b.Length - 512) }
    }
    foreach ($c in $crcs) { if ($idx.ContainsKey($c)) { return @($idx[$c], 'checksum') } }
    $ie = [IO.Path]::GetExtension($inner).ToLower()
    foreach ($name in $Systems.Keys) { if ($ie -match $Systems[$name].Ext) { return @($name, "extension $ie") } }
    if ($ie -eq '.bin' -and $ext -ne '.zip') {
        $b = [IO.File]::ReadAllBytes($Path)
        if ($b.Length -gt 0x104 -and [Text.Encoding]::ASCII.GetString($b, 0x100, 4) -eq 'SEGA') { return @('MD', 'Sega header') }
    }
    return @($null, 'unknown')
}

# The games in a download: the file itself, or what it unpacks to
function Expand-Download ([string]$Path, [string]$Work, [int]$Depth = 0) {
    $ext = [IO.Path]::GetExtension($Path).ToLower()
    if ($ext -notmatch '^\.(zip|7z|rar)$') { if ($ext -notmatch $TextExt) { return @($Path) } else { return @() } }
    $list = Get-ArchiveList $Path
    $roms = @($list.Keys | Where-Object { [IO.Path]::GetExtension($_).ToLower() -notmatch $TextExt })
    if ($ext -eq '.zip' -and $roms.Count -eq 1 -and [IO.Path]::GetExtension($roms[0]).ToLower() -notmatch '^\.(zip|7z|rar)$') { return @($Path) }
    if (-not (Test-Path $SevenZip)) { throw "7-Zip is needed to unpack $Path" }
    $out = Join-Path $Work ('x' + $Depth + '-' + [IO.Path]::GetFileNameWithoutExtension($Path))
    & $SevenZip x $Path "-o$out" -y -bso0 -bsp0
    if ($LASTEXITCODE) { throw "7-Zip could not unpack $(Split-Path $Path -Leaf)" }
    $found = @()
    foreach ($f in @(Get-ChildItem -LiteralPath $out -Recurse -File)) {
        if ($Depth -lt 2) { $found += @(Expand-Download $f.FullName $Work ($Depth + 1)) }
        elseif ($f.Extension -notmatch $TextExt) { $found += $f.FullName }
    }
    return $found
}

# A file name for a download: from the server, else from the link
function Get-DownloadName ($Response, [string]$Link) {
    $cd = "$($Response.Headers['Content-Disposition'])"
    if ($cd -match "filename\*=UTF-8''([^;]+)") { return [Uri]::UnescapeDataString($Matches[1]) }
    if ($cd -match 'filename="?([^";]+)"?') { return $Matches[1] }
    $final = try { $Response.BaseResponse.ResponseUri.AbsolutePath } catch { ([Uri]$Link).AbsolutePath }
    $leaf = [Uri]::UnescapeDataString(($final -split '/')[-1])
    if ($leaf) { return $leaf } else { return 'download.bin' }
}

function Get-SafeFileName ([string]$Name) {
    $n = ($Name -replace '[\\/:*?"<>|]', '_').Trim().TrimEnd('.')
    if (-not $n) { $n = 'download.bin' }
    return $n
}

# ------------------------------------------------------------------ download and sort
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$batch = 'Links ' + (Get-Date -Format 'yyyy-MM-dd HHmmss')
$placed = @{}      # system -> batch folder
$n = 0
foreach ($link in $links) {
    $n++
    if (-not $Force -and $done.Contains($link)) { Write-Host "[$n/$($links.Count)] already imported: $link" -ForegroundColor DarkGray; continue }
    Write-Host "[$n/$($links.Count)] $link" -ForegroundColor Cyan
    $work = Join-Path $Staging ([guid]::NewGuid().ToString('n').Substring(0, 8))
    $null = [IO.Directory]::CreateDirectory($work)
    $entry = [ordered]@{ Url = $link; Time = (Get-Date -Format 's'); File = ''; System = ''; Result = '' }
    try {
        $tmp = Join-Path $work 'download.part'
        $old = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
        try { $resp = Invoke-WebRequest -Uri $link -OutFile $tmp -PassThru -UseBasicParsing -MaximumRedirection 10 -UserAgent 'rom-tools/1.0' }
        finally { $ProgressPreference = $old }
        $name = Get-SafeFileName (Get-DownloadName $resp $link)
        $head = [IO.File]::ReadAllBytes($tmp) | Select-Object -First 256
        if ("$($resp.Headers['Content-Type'])" -match 'text/html' -and ([Text.Encoding]::ASCII.GetString([byte[]]$head) -match '<(!doctype|html)')) {
            throw 'the link gave a web page, not a file (it may need a sign-in or a click-through)'
        }
        $file = Join-Path $work $name
        Move-Item -LiteralPath $tmp -Destination $file
        $entry.File = $name
        Write-Host "  Downloaded $name ($([math]::Round((Get-Item -LiteralPath $file).Length / 1MB, 1)) MB)"

        $disc = Get-DiscSystem $file
        $roms = if ($disc) { @($file) } else { @(Expand-Download $file $work) }
        if (-not $roms.Count) { throw 'no ROM inside' }
        $systemsHere = @()
        foreach ($rom in $roms) {
            $sys, $how = if ($disc) { $disc } else { Get-RomSystem $rom }
            $leaf = Split-Path $rom -Leaf
            if (-not $sys) {
                $dest = Join-Path $AcquiredRoot '_unsorted'
                Write-Host "  ? $leaf : could not tell which system; left in $dest" -ForegroundColor Yellow
            } else {
                $folder = if ($DiscSystems.Contains($sys)) { $DiscSystems[$sys].Folder } else { $Systems[$sys].Folder }
                $dest = Join-Path (Join-Path $AcquiredRoot $folder) $batch
                Write-Host "  $leaf -> $sys ($how)"
                $systemsHere += $sys
            }
            if ($Plan) { continue }
            $null = [IO.Directory]::CreateDirectory($dest)
            $target = Join-Path $dest $leaf
            $k = 2
            while (Test-Path -LiteralPath $target) {
                $target = Join-Path $dest ('{0} ({1}){2}' -f [IO.Path]::GetFileNameWithoutExtension($leaf), $k, [IO.Path]::GetExtension($leaf)); $k++
            }
            Move-Item -LiteralPath $rom -Destination $target
            if ($sys) { $placed[$sys] = $dest }
        }
        $entry.System = (@($systemsHere | Sort-Object -Unique) -join ' ')
        $entry.Result = if ($Plan) { 'planned' } elseif ($systemsHere.Count) { 'imported' } else { 'unsorted' }
    } catch {
        $entry.Result = "failed: $($_.Exception.Message)"
        Write-Warning "  $($_.Exception.Message)"
    } finally {
        if (-not $Plan -and (Test-Path -LiteralPath $work)) { Remove-Item -LiteralPath $work -Recurse -Force }
    }
    $log.Add([pscustomobject]$entry)
}
$null = [IO.Directory]::CreateDirectory((Split-Path $LogPath))
$log | Export-Csv -LiteralPath $LogPath -NoTypeInformation -Encoding UTF8
if ($Plan) { Write-Host "`n-Plan: nothing moved or added. Downloads are in $Staging" -ForegroundColor Gray; return }

# ------------------------------------------------------------------ add to the collection
$pass = New-Object System.Collections.Generic.List[string]
foreach ($s in 'DropHacks', 'DropTranslations', 'DropPrototypes', 'DropUnlicensed', 'DropHomebrew', 'NoZip') { if ($PSBoundParameters[$s]) { $pass.Add("-$s") } }
foreach ($a in @(Get-KeepArgs $PSBoundParameters) + @(Get-DatArgs) + @('-RegionOrder', ($RegionOrder -join ','))) { $pass.Add([string]$a) }
$missingArgs = @($pass | Where-Object { $_ -notin '-DropHacks', '-DropTranslations', '-DropPrototypes', '-NoZip' })
foreach ($sys in $placed.Keys) {
    Write-Host "`n=== adding to $sys" -ForegroundColor Cyan
    $isDisc = $DiscSystems.Contains($sys)
    $tool = if ($isDisc) { 'Clean-Discs.ps1' } else { 'Clean-Roms.ps1' }
    $curated = Join-Path $CuratedRoot $(if ($isDisc) { $DiscSystems[$sys].Folder } else { $Systems[$sys].Folder })
    if (-not (Test-Path -LiteralPath (Join-Path $curated '_cleanup report.csv'))) {
        Write-Host "  $curated is not built yet: run $tool -Mode Copy -Only $sys (it reads $($placed[$sys]) too)" -ForegroundColor Yellow
        continue
    }
    if ($isDisc) {
        # Clean-Discs reads <acquired folder>\<system> every time, so the batch folder is already a source
        $discPass = @($pass | Where-Object { $_ -ne '-DropHacks' })
        & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Clean-Discs.ps1') -Mode Add -Only $sys @discPass
    } else {
        & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Clean-Roms.ps1') -Mode Add -Only $sys -AddSource $placed[$sys] @pass
    }
    & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Get-CoverArt.ps1') -Only $sys @(Get-DatArgs) | Out-Null
    & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Find-MissingGames.ps1') -Only $sys -NoAdd @missingArgs | Out-Null
    Write-Host '  Cover art and missing list updated'
}
Write-Host "`nLog: $LogPath"
