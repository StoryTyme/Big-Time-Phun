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
      SCD (none yet)                -> <target>\Sega CD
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
    Systems to do: PS1, PS2, PSP, SAT (Saturn), DC, PCECD (TurboGrafx-CD), SCD (Sega CD), SCD (Sega CD)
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
.PARAMETER SwapBetter
    With -Mode Add: an acquired game that is a better version of one in the
    collection (recognised, a region you prefer, a newer revision) takes its
    place. The old file is moved to "<collection> replaced".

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
    [string[]]$Only = @(), [string[]]$Source = @(), [string[]]$AcquiredPath, [switch]$QuickAdd, [switch]$SwapBetter, [switch]$DeleteLeftOut,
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
. "$PSScriptRoot\Swap.ps1"
$null = Assert-Target   # stops when no collection folder is chosen (no default drive)
Set-AcquiredOption $PSBoundParameters
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$RegionOrder = Resolve-RegionOrder $PSBoundParameters
$SevenZip = Get-SevenZip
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
    @{ Name = 'SCD'; Dat = 'Sega - Mega CD & Sega CD (Redump)'; Out = (Join-Path $CuratedRoot 'Sega CD'); Sources = @() }
)
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-AcquiredFolder (Split-Path $s.Out -Leaf)) }
# ...and the extra sources in your sources file (tools\roms\sources.txt; Sort-Sources.ps1 adds to it)
foreach ($s in $Systems) { $s.Sources = @($s.Sources) + @(Get-ExtraSources $s.Name) }
$Only = @($Only -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Only) { $Systems = @($Systems | Where-Object { $Only -contains $_.Name }) }
if (-not $Systems.Count) { throw '-Only: use PS1, PS2, PSP, SAT, DC, PCECD and/or SCD' }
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
. (Join-Path $PSScriptRoot 'DiscImages.ps1')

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
$DiscMember = '\.(cue|gdi|iso|bin|img|chd|cso|nrg|mds|mdf|ccd|cdi|pbp)$'
$DiscData = '\.(iso|bin|img|chd|cso|nrg|mdf|cdi|raw|pbp)$'   # those holding the disc's data
$DiscImageExt = '\.(nrg|mds|ccd|pbp)$'

# What an archive's files (Name, Size, Crc) say about it: Why it is not a disc game (or ''), and whether its only discs are .cdi images
function Get-ArchiveDiscs ($Members) {
    $res = { param($why, $cdi) [pscustomobject]@{ Why = $why; Cdi = [bool]$cdi } }
    if (-not @($Members | Where-Object { $_.Name -match $DiscMember }).Count) {
        if (@($Members | Where-Object { $_.Name -match '\.(zip|7z|rar)$' }).Count) { return & $res 'no disc image inside, only other archives: unpack it first' $false }
        return & $res 'no disc image inside (not a game)' $false
    }
    $dirOf = { param($n) $i = $n.LastIndexOfAny([char[]]'\/'); if ($i -lt 0) { '' } else { $n.Substring(0, $i + 1).Replace('/', '\').ToLowerInvariant() } }
    $programs = @($Members | Where-Object { $_.Name -match '\.(exe|dll)$' } | ForEach-Object { & $dirOf $_.Name } | Select-Object -Unique)
    $data = @($Members | Where-Object { $_.Name -match $DiscData -and ($_.Size -gt $MinDisc -or $_.Name -like '*.pbp') })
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

# The game's name as its file gives it. A .pbp named EBOOT, as the PSP wants, gives the title in it instead.
function Get-UnitName ($Unit) { if ($Unit.Name) { $Unit.Name } else { [IO.Path]::GetFileNameWithoutExtension($Unit.Path) } }

# A .pbp's units: one per disc in it. One that can't be read is one unit, with the reason in Problem.
function Get-PbpUnits ([string]$F) {
    try { $info = [DiscImage]::PbpFile($F) }
    catch { return [pscustomobject]@{ Kind = 'image'; Path = $F; Files = @($F); Number = 1; Name = ''; Problem = $_.Exception.GetBaseException().Message } }
    $name = [IO.Path]::GetFileNameWithoutExtension($F)
    if ($name -match '^(eboot|pboot)$') {
        $name = ($info.Title -replace '[\s\x00-\x1f]+', ' ').Trim()
        if (-not $name) { $name = Split-Path (Split-Path $F -Parent) -Leaf }
    }
    $n = $info.Discs.Count
    if ($n -lt 2) { return [pscustomobject]@{ Kind = 'image'; Path = $F; Files = @($F); Number = 1; Name = $name; Problem = '' } }
    $base = $name -replace $DiscTag, ''
    foreach ($i in 1..$n) { [pscustomobject]@{ Kind = 'image'; Path = $F; Files = @($F); Number = $i; Name = "$base (Disc $i)"; Problem = '' } }
}

# The game units in a set of source files: archives, .cue/.gdi sets, .chd/.cso (kept as they are), .iso, .cdi,
# and .nrg / .mds / .ccd / .pbp images (converted to .cue/.bin when the game is built).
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
        if ($f.Extension -eq '.pbp') { [void]$used.Add($f.FullName); Get-PbpUnits $f.FullName; continue }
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
        'image'   { if ($Unit.Number) { $sums = @([DiscImage]::Checksums($Unit.Path, $Unit.Number)) } }   # (an .nrg/.mds/.ccd is checked by name: its tracks are only known once converted)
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
    $base = Get-UnitName $Unit
    $title = $base -replace '\s*\(.*$', ''
    $cands = $Db.ByKey[(ConvertTo-Key $title)]
    if (-not $cands) { $cands = Get-LooseMatch $Db $title }
    if ($cands) {
        $disc = if ($base -match '\(Disc (\d+)\)') { [int]$Matches[1] } else { 0 }
        $hint = Get-RegionHint $base
        $fits = { param($e) $base.ToLowerInvariant().Contains(($e.Regions -join ', ').ToLowerInvariant()) -or ($hint -and @($e.Regions) -contains $hint) }
        if ($hint -and -not @($cands | Where-Object { & $fits $_ }).Count) { return @($null, 'unknown') }   # (the set says another region than Redump has)
        $pick = @($cands | Sort-Object { [bool]($_.Name -match $Cd32X) -ne [bool]($base -match '32X') }, { $_.Disc -ne $disc -and -not ($disc -eq 0 -and $_.Disc -eq 1) }, { -not (& $fits $_) }, { $_.Category -eq 'Preproduction' }, { $_.Name })[0]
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
    $n = Get-UnitName $Unit
    $other = if ($n -match $OtherTranslation) { $Matches[1] } else { '' }
    $disc = if ($n -match $DiscTag) { [int]$Matches[1] } else { 0 }
    return [pscustomobject]@{ Translated = [bool]($other -or $n -match $TranslationName); OtherLanguage = $other; Proto = $n -match $ProtoName
        Homebrew = $n -match $HomebrewName; Disc = $disc; Tags = [regex]::Matches($n, '[(\[]').Count
        Release = ($n -replace $DiscTag, '' -replace '\s*\[[A-Z]{4}-\d+\]', '').ToLowerInvariant() }
}

# A Redump name around its disc number: Base (what every disc of the game shares) and Tags (those after the number)
function Get-DiscParts ($Entry) {
    $m = [regex]::Match($Entry.Name, ' \(Disc \d+\)')
    if (-not $m.Success) { return @{ Base = $Entry.Name.ToLower(); Tags = @() } }
    @{ Base = $Entry.Name.Substring(0, $m.Index).ToLower(); Tags = @([regex]::Matches($Entry.Name.Substring($m.Index + $m.Length), '\([^)]*\)') | ForEach-Object { $_.Value.ToLower() } | Select-Object -Unique) }
}
# The other discs of a game whose discs have names of their own ("(Disc 1) (GDI)", "(Disc 2) (NOD)") or revisions of their own:
# for each disc number the best one's release doesn't have, the unit that fits it best
function Get-OtherDiscs ($Db, $Best, $Cands) {
    if (-not $Best.Entry -or (-not $Best.Entry.Disc -and $Best.Entry.Name -notlike '*(Disc 0)*')) { return }
    $parts = Get-DiscParts $Best.Entry; $proto = $Best.Entry.Category -eq 'Preproduction'
    $has = @($Db.ByKey[(ConvertTo-Key $Best.Entry.Title)] | Where-Object { $_ -and $_.Release -eq $Best.Entry.Release } | ForEach-Object { $_.Disc })
    $more = @($Cands | Where-Object { $_.Entry -and $_.Entry.Name -like '*(Disc *' -and $has -notcontains $_.Entry.Disc -and
        (Get-DiscParts $_.Entry).Base -eq $parts.Base -and ($_.Entry.Category -eq 'Preproduction') -eq $proto })
    foreach ($g in @($more | Group-Object { $_.Entry.Disc })) {
        @($g.Group | Sort-Object { - @((Get-DiscParts $_.Entry).Tags | Where-Object { $parts.Tags -contains $_ }).Count }, { - $_.Entry.Revision },
            { $_.How -ne 'checksum' }, { $_.Unit.Kind -eq 'chd' }, { $_.Unit.Path })[0]
    }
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
        # a .pbp (or an archive with no other discs)
        $packed = @($list | Where-Object { $_.Name -like '*.pbp' })[0]
        if (-not $why -and ($u.Number -or ($packed -and -not @($list | Where-Object { $_.Name -match $DiscMember -and $_.Name -notlike '*.pbp' -and $_.Size -gt $MinDisc }).Count))) {
            $why = if ($u.Problem) { $u.Problem } elseif ($System.Name -ne 'PS1') { 'a PlayStation game (.pbp): read for PlayStation only' }
                   elseif ($u.Number) { [DiscImage]::PbpProblem($u.Path) } else { Get-PackedPbpProblem $u.Path $packed.Name }
        }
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
        $title = if ($c.Entry) { $c.Entry.Title } else { (Get-UnitName $c.Unit) -replace '\s*[\(\[].*$', '' }
        $k = ConvertTo-Key $title
        if ($c.Facts.Translated -and -not $c.Entry -and -not $db.ByKey[$k]) {   # ("Segagaga (T)" with "SGGG - Segagaga")
            $near = Get-LooseMatch $db $title -Whole
            if ($near) { $k = ConvertTo-Key @($near)[0].Title }
        }
        if ($c.Entry -and $c.Entry.Name -match $Cd32X) { $k += '|32x' }
        if (-not $groups.ContainsKey($k)) { $groups[$k] = New-Object System.Collections.Generic.List[object] }
        $groups[$k].Add($c)
    }
    $genres = if ($DropCategories.Count) { Read-DiscGenres $System.Name } else { @{ ByName = @{}; ByKey = @{} } }
    $kept = New-Object System.Collections.Generic.List[object]
    $drop = { param($c, $why) $report.Add([pscustomobject]@{ Join = ''; Action = 'dropped'; Reason = $why; Source = $c.Unit.Path; Output = ''; NoIntro = $(if ($c.Entry) { $c.Entry.Name } else { '' }); Region = $(if ($c.Entry) { $c.Entry.Regions -join ', ' } else { '' }); Entry = '' }) }
    foreach ($k in $groups.Keys) {
        $list = $groups[$k].ToArray()
        $ok = @()
        foreach ($c in $list) {
            $e = $c.Entry
            $title = if ($e) { $e.Title } else { (Get-UnitName $c.Unit) -replace '\s*[\(\[].*$', '' }
            $spare = Test-KeepTitle $title
            if ($e -and $OnlyRegions -and -not $spare) { $why = Get-RegionLeftOut @($e.Regions); if ($why) { & $drop $c $why; continue } }
            if (-not $e -and $c.Unit.Path -match $BootDisc) { & $drop $c 'not a game (a boot or swap disc for a real console)'; continue }
            if (-not $e -and (Get-UnitName $c.Unit) -match $BiosPack) { & $drop $c 'not a game (BIOS files)'; continue }
            if (-not $e -and $c.Facts.OtherLanguage) { & $drop $c "translation to $($c.Facts.OtherLanguage), not English"; continue }
            if (-not $e -and $c.Facts.Translated -and $DropTranslations) { & $drop $c 'translation (-DropTranslations)'; continue }
            if (-not $e -and $c.Facts.Homebrew -and $DropHomebrew -and -not $spare) { & $drop $c 'homebrew (-DropHomebrew)'; continue }
            if (-not $e -and $c.Facts.Proto -and $DropPrototypes -and -not $spare) { & $drop $c 'prototype (-DropPrototypes)'; continue }
            if ($e -and $e.Category -notin 'Games', 'Educational', 'Preproduction') { & $drop $c "not a game ($($e.Category))"; continue }
            if ($e -and $DropUnlicensed -and -not $spare -and $e.Name -match '\(Unl\)') { & $drop $c 'unlicensed (-DropUnlicensed)'; continue }
            if ($e -and $e.Category -eq 'Preproduction' -and $DropPrototypes -and -not $spare) { & $drop $c 'prototype (-DropPrototypes)'; continue }
            if ($e -and $e.Category -eq 'Educational' -and $DropCategories -contains 'Educational' -and -not ($title -match $NotBoardWords)) { & $drop $c 'educational (Redump category)'; continue }
            $why = Get-BoardReason $genres @() $title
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
        $more = @(Get-OtherDiscs $db $best $ok)
        foreach ($c in $more) { $c | Add-Member NoteProperty Like $best.Entry }
        foreach ($c in @($ok | Sort-Object { $_.How -ne 'checksum' }, { $_.Unit.Kind -eq 'chd' }, { $_.Unit.Path })) {
            $same = [bool]$c.Entry -eq [bool]$best.Entry -and (& $releaseOf $c) -eq (& $releaseOf $best)
            if (-not $same -and -not @($more | Where-Object { [object]::ReferenceEquals($_, $c) }).Count) { & $drop $c "other version of $(if ($best.Entry) { $best.Entry.Name } else { Split-Path $best.Unit.Path -Leaf })"; continue }
            $d = $c.Disc
            if ($seenDisc.ContainsKey($d)) { & $drop $c "another copy of $(Split-Path $seenDisc[$d] -Leaf)"; continue }
            $seenDisc[$d] = $c.Unit.Path
            $kept.Add($c)
        }
    }

    # A top-games run (experimental): only the best-rated games are kept (all discs of a game together)
    if ($null -ne (Get-TopRanks $System.Name)) {
        $titleOf = { param($c) if ($c.Entry) { $c.Entry.Title } else { (Get-UnitName $c.Unit) -replace '\s*[\(\[].*$', '' } }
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
            $disc = $e.Disc; if ($c.Like) { $e = $c.Like }   # (one zip, named after the disc that was chosen first)
            $tags = @(if ($e.Name -match $Cd32X) { '32X' }); $r = Get-RegionTag $e.Regions; if ($r) { $tags += $r }
            if ($e.Category -eq 'Preproduction') { $tags += $(if ($e.Name -match '\((Beta|Demo|Sample)') { $Matches[1] } else { 'Prototype' }) }
            if ($e.Revision) { $tags += "Rev $($e.Revision)" }
            $c | Add-Member NoteProperty Game (Get-SafeName ((Format-Title $e.Title) + $(if ($tags) { ' (' + ($tags -join ') (') + ')' } else { '' })))
            $c | Add-Member NoteProperty Base ($c.Game + $(if ($disc) { " (Disc $disc)" } else { '' }))
        } else {
            $tag = if ($c.Facts.Translated) { ' (Translated)' } elseif ($c.Facts.Proto -and $c.Unit.Cdi) { ' (Prototype)' } else { '' }
            $c | Add-Member NoteProperty Game (Get-SafeName ((Format-Title ((Get-UnitName $c.Unit) -replace '\s*[\(\[].*$', '')) + $tag))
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
    $swaps = @{}; $off = 0   # a game's name -> @{ Rows = the collection's rows for it; Why = why ours is better }
    $todo = @($games | Where-Object { @($_.Group | Where-Object { -not (Test-Path -LiteralPath $_.Output) }).Count })
    if ($Mode -eq 'Add' -and (Test-Path -LiteralPath $folderReport)) {
        # a game the collection already has in another version (region, revision) is not added again
        $haveFiles = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
        $haveKeys = New-Object System.Collections.Generic.HashSet[string]
        $had = @{}   # a zip -> the Redump names of the discs it was made of
        $keyOf = { param($n) (ConvertTo-Key ($n -replace '\s*\(.*$', '')) + $(if ($n -like '*(32X)*') { '|32x' } else { '' }) }
        foreach ($r in (Import-Csv -LiteralPath $folderReport | Where-Object { $_.Action -like 'kept*' -and $_.Output })) {
            if ($OnlyMissing -and -not (Test-Path -LiteralPath (Join-Path $out (Get-RelOut $r.Output $out)))) { continue }
            [void]$haveFiles.Add($r.Output); [void]$haveKeys.Add((& $keyOf ([IO.Path]::GetFileNameWithoutExtension($r.Output))))
            $rel = Get-RelOut $r.Output $out; if (-not $had.ContainsKey($rel)) { $had[$rel] = @() }; $had[$rel] += [string]$r.NoIntro
        }
        $found = if ($OnlyMissing) { @{} } else { Get-BetterDiscs $out $folderReport $games $db $keyOf }
        if ($SwapBetter) { $swaps = $found } else { $off = $found.Count }
        $todo = @($todo | Where-Object {
            $g = $_
            if ($swaps.ContainsKey($g.Name)) { return $false }
            $other = $haveKeys.Contains((& $keyOf $g.Name)) -and -not @($g.Group | Where-Object { $haveFiles.Contains($_.Output) }).Count
            if ($other) { foreach ($r in $rows) { if (@($g.Group | ForEach-Object { $_.Output }) -contains $r.Output) { $r.Action = 'dropped'; $r.Reason = 'you have another version of this game' } } }
            -not $other
        })
        # a game's zip with fewer discs than there are now (one turned up later): made again, when its other discs are here too
        foreach ($g in $games) {
            if ($swaps.ContainsKey($g.Name)) { $todo += $g; continue }
            $file = $g.Group[0].Output; $was = @($had[(Get-RelOut $file $out)] | Where-Object { $null -ne $_ } | Select-Object -Unique)
            $now = @($g.Group | ForEach-Object { if ($_.Entry) { $_.Entry.Name } else { '' } } | Select-Object -Unique)
            $new = @($now | Where-Object { $was -notcontains $_ })
            if (-not $was.Count -or ($was + $now) -contains '' -or -not $new.Count -or $file -notlike '*.zip' -or -not (Test-Path -LiteralPath $file)) { continue }
            if (-not @($was | Where-Object { $now -notcontains $_ }).Count) {
                Write-Host "  $($g.Name): more of its discs turned up, so its zip is made again with all $($g.Group.Count)"
                $todo += $g
            } else {
                foreach ($r in $rows) { if ($r.Output -eq $file -and $new -contains $r.NoIntro) { $r.Action = 'dropped'; $r.Reason = "its game is in the collection, but the sources of the game's other discs are gone" } }
                Write-Warning "$($g.Name): another disc of it is here ($(@($new | Sort-Object) -join ', ')), but not those it was made of. Keep all its discs in your sets or acquired folder and add again."
            }
        }
        if (-not $OnlyMissing) { $rows | Sort-Object Action, Output, Source | Export-Csv -LiteralPath (Join-Path $ReportDir "$($System.Name).csv") -NoTypeInformation -Encoding UTF8 }   # (again, now with what became of each game)
        $rows = @($rows | Where-Object { $_.Action -ne 'dropped' -or $_.Reason -ne 'you have another version of this game' })
    }
    if ($Mode -eq 'Add') {
        Write-Host "  Adding $($todo.Count - $swaps.Count) not in the folder yet$(if ($swaps.Count) { ", and swapping in $($swaps.Count) better version(s)" })"
        if ($off) { Write-Host "  $off game(s) are better versions of games you have; not swapped in (that is turned off)" }
    }
    $n = 0
    # (a better version is made in a folder of its own first; the old one is moved away once it is finished)
    $madeIn = if ($swaps.Count) { New-SwapFolder $out } else { '' }
    $place = { param($f) if ($swaps.ContainsKey($g.Name)) { Join-Path $madeIn (Split-Path $f -Leaf) } else { $f } }
    $gone = @{}; $movedTo = ''
    foreach ($g in $todo) {
        $n++; Write-Host "  [$n/$($todo.Count)] $($g.Name)"
        $discs = @($g.Group | Sort-Object Disc)
        try {
            if ($discs[0].Output -match '\.(chd|cso)$') {
                foreach ($c in $discs) { $f = & $place $c.Output; if (-not (Test-Path -LiteralPath $f)) { Copy-Item -LiteralPath $c.Unit.Path -Destination "$f.part"; Move-Item -LiteralPath "$f.part" -Destination $f } }
                if ($discs.Count -gt 1) { [IO.File]::WriteAllLines((& $place (Join-Path $out "$($g.Name).m3u")), [string[]]@($discs | ForEach-Object { Split-Path $_.Output -Leaf })) }
            } else { New-GameZip (& $place $discs[0].Output) $discs }
            if ($swaps.ContainsKey($g.Name)) {
                $old = $swaps[$g.Name].Rows; $why = $swaps[$g.Name].Why
                $rels = @($old | ForEach-Object { Get-RelOut $_.Output $out } | Select-Object -Unique)
                $game = [IO.Path]::GetFileNameWithoutExtension($rels[0]) -replace '\s*\(Disc \d+\)', ''
                $files = @($discs | ForEach-Object { $_.Output } | Select-Object -Unique)
                if (Test-Path -LiteralPath (Join-Path $madeIn "$($g.Name).m3u")) { $files += Join-Path $out "$($g.Name).m3u" }
                $movedTo = Switch-Files $out ($rels + "$game.m3u") @($files | ForEach-Object { @{ Made = (& $place $_); Final = $_ } })
                Move-SwappedArt $out $game $g.Name
                Write-Host "  Swapped in $($g.Name): $why$(if ($game -ne $g.Name) { " (was $game)" })" -ForegroundColor Green
                foreach ($r in $old) { $gone["$($r.Source)|$($r.Output)"] = "replaced by $($g.Name): $why" }
            }
        } catch {
            if ($swaps.ContainsKey($g.Name)) { Write-Warning "$($g.Name): the better version could not be put in, so the old one stays ($($_.Exception.Message))" }
            else { Write-Warning "  $($g.Name): $($_.Exception.Message)" }
            $outs = @($discs | ForEach-Object { $_.Output })
            foreach ($r in $rows) { if ($outs -contains $r.Output) { $r.Action = 'failed'; $r.Reason = $_.Exception.Message } }
        }
    }
    if ($swaps.Count) {
        Clear-SwapFolder
        if ($gone.Count) { Write-Host "  The old versions are in $movedTo" }
    }
    if ($Mode -eq 'Add' -and (Test-Path -LiteralPath $folderReport)) {
        $before = @(Import-Csv -LiteralPath $folderReport)
        # (a file under a name that is taken already was not added: the row of the one that is there stays)
        $built = @{}; foreach ($g in $todo) { $built[$g.Name] = $true }
        $idle = @{}; $swapOuts = @{}
        foreach ($g in $games) { foreach ($c in $g.Group) { if (-not $built.ContainsKey($g.Name)) { $idle[$c.Output] = $true }; if ($swaps.ContainsKey($g.Name)) { $swapOuts[$c.Output] = $true } } }
        $theirs = @{}
        foreach ($r in $before) { if ($r.Action -like 'kept*' -and $r.Output) { $k = Get-RelOut $r.Output $out; if (-not $theirs.ContainsKey($k)) { $theirs[$k] = @{} }; $theirs[$k][[string]$r.Source] = $true } }
        $rows = @($rows | Where-Object {
            $t = if ($_.Output) { $theirs[(Get-RelOut $_.Output $out)] }
            -not ($_.Output -and $idle.ContainsKey($_.Output) -and $t -and -not $t.ContainsKey([string]$_.Source)) -and
            -not ($_.Action -eq 'failed' -and $swapOuts.ContainsKey([string]$_.Output))
        })
        foreach ($r in $before) { $why = $gone["$($r.Source)|$($r.Output)"]; if ($why) { $r.Action = 'dropped'; $r.Reason = $why; $r.Output = '' } }
        $srcs = New-Object System.Collections.Generic.HashSet[string]; foreach ($r in $rows) { [void]$srcs.Add($r.Source) }
        $rows = @(@($before | Where-Object { -not $srcs.Contains($_.Source) }) + $rows | Sort-Object Action, Output, Source)
    }
    $rows | Export-Csv -LiteralPath $folderReport -NoTypeInformation -Encoding UTF8
}

# Acquired games that are a better version of one in the collection: the game's name -> @{ Rows = the collection's rows for it; Why }
function Get-BetterDiscs ([string]$Out, [string]$FolderReport, $Games, $Db, $KeyOf) {
    $byName = @{}; foreach ($e in $Db.All) { $byName[$e.Name] = $e }
    $have = @{}; $found = @{}
    foreach ($r in (Import-Csv -LiteralPath $FolderReport)) {
        if ($r.Action -ne 'kept' -or -not $r.Output -or -not [IO.File]::Exists((Join-Path $Out (Get-RelOut $r.Output $Out)))) { continue }
        $game = [IO.Path]::GetFileNameWithoutExtension($r.Output) -replace '\s*\(Disc \d+\)', ''
        $k = & $KeyOf $game
        if (-not $have.ContainsKey($k)) { $have[$k] = @{} }
        $have[$k][$game] = @(if ($have[$k].ContainsKey($game)) { $have[$k][$game] }) + $r
    }
    $folder = Split-Path $Out -Leaf
    $loose = @{}; foreach ($f in @(Get-LooseAcquired $folder)) { $loose[[string]$f] = $true }
    $roots = @(Get-AcquiredFolder $folder | ForEach-Object { $_.TrimEnd('\') + '\' })
    foreach ($g in $Games) {
        $theirs = @($g.Group | Where-Object { $p = $_.Unit.Path; -not $loose.ContainsKey($p) -and -not @($roots | Where-Object { $p.StartsWith($_, [StringComparison]::OrdinalIgnoreCase) }).Count })
        $old = $have[(& $KeyOf $g.Name)]
        if ($theirs.Count -or -not $old -or $old.Count -ne 1) { continue }   # (several games of that title: can't be told which one it would replace)
        $was = @($old.Values | ForEach-Object { $_ })
        $taken = @($was | ForEach-Object { Get-RelOut $_.Output $Out })
        if (@($g.Group | Where-Object { (Test-Path -LiteralPath $_.Output) -and $taken -notcontains (Get-RelOut $_.Output $Out) }).Count) { continue }
        $why = Get-WhyBetterDisc $g.Group $was $byName
        if ($why) { $found[$g.Name] = @{ Rows = $was; Why = $why } }
    }
    return $found
}

# Puts one disc's files in $Dir, named after it (descriptor rewritten to match). Returns the file to load.
function Add-DiscFiles ($c, [string]$Dir, [string]$Work) {
    $unit = $c.Unit
    if ($unit.Kind -eq 'archive') {
        $x = Join-Path $Work ('x' + [guid]::NewGuid().ToString('n').Substring(0, 6))
        & $SevenZip x $unit.Path "-o$x" -y -bso0 -bsp0
        if ($LASTEXITCODE) { throw "7-Zip could not unpack $(Split-Path $unit.Path -Leaf)" }
        $inner = @(Get-Units @($x) -Quiet | Where-Object { $_.Kind -ne 'archive' })
        $bad = @($inner | Where-Object { $_.Problem } | ForEach-Object { $_.Problem })[0]
        $inner = @($inner | Where-Object { -not $_.Problem })
        if (@($inner | Where-Object { -not $_.Number }).Count) { $inner = @($inner | Where-Object { -not $_.Number }) }   # (a .pbp beside the same disc's own image)
        $best = @($inner | Where-Object { $_.Kind -in 'set', 'image' })
        if (-not $best.Count) { $best = @($inner | Where-Object { $_.Kind -ne 'cdi' }) }
        if ($best.Count) { $inner = $best }
        if (-not $inner.Count) { throw "$(Split-Path $unit.Path -Leaf): $(if ($bad) { $bad } else { 'no disc image inside' })" }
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

# One disc's files into Dir as Base.<ext> (a .cue/.gdi set's tracks renamed, an .nrg/.mds/.ccd/.pbp converted). Returns the file to load.
function Add-OneDisc ($unit, [string]$Base, [string]$Dir) {
    if ($unit.Kind -eq 'image') {
        $cue = [DiscImage]::Convert($unit.Path, $Dir, $Base, $(if ($unit.Number) { $unit.Number } else { 1 }))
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
        if ([IO.File]::Exists($Zip)) { Remove-CollectionFile $Zip }   # (made again with more discs)
        Move-Item -LiteralPath $part -Destination $Zip
    } finally { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue }
}

# ------------------------------------------------------------------ main
if ($Mode -eq 'Copy') { foreach ($s in $Systems) { if (Test-Path -LiteralPath $s.Out) { throw "$($s.Out) already exists. Remove it first, or use -Mode Add." } } }
if ($Mode -eq 'Add') { $Systems = @($Systems | Where-Object { Test-Path -LiteralPath (Join-Path $_.Out '_cleanup report.csv') }) }
foreach ($s in $Systems) { Invoke-System $s }
if ($Mode -ne 'Plan' -and (Test-Path -LiteralPath $Staging)) { Remove-Item -LiteralPath $Staging -Recurse -Force }
