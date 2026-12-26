#Requires -PSEdition Desktop
<#
.SYNOPSIS
    Adds games that came from another of your devices to the collection (the
    host uses it for what devices send, Sync-Remote.ps1 Pull for what this
    computer fetches).

.DESCRIPTION
    The games are in a folder laid out like a collection:
    <folder>\<system folder>\<game>. A game is added only when the collection
    has no version of it, and then as in any build: identified, cleaned, named
    and put in its system's folder (the same code as adding acquired games).
    What happened to every file goes to a results file (JSON):

    Added     it is in the collection now, as As
    Have      the collection has that very game file already, as As
    Rejected  the collection has the game in another version or region (As),
              or its region isn't one of those chosen (Why)
    Left out  the rules, or the clean-up, leave it out (Why)
    Waiting   it can't be added yet (Why)

    The files of the first three are removed from the folder: the device that
    sent them still has its own. The rest stays where it is.

.PARAMETER Box
    The folder the games are in.

.PARAMETER Results
    Where to write what happened to each file.

.PARAMETER Everything
    Add every game the collection is missing: the rules given only go to its
    missing-games lists.

.PARAMETER OtherVersions
    Keep a version of a game the collection has in another version or region
    too, beside it, under a name that tells them apart.

.PARAMETER OnlyRegions
    Turn down games of regions that are not in the region order.

.PARAMETER NoArt
    No cover art.

.PARAMETER Target
    Where the collection is (default: your chosen target).

.NOTES
    The rule and database switches are those of Update-Collection.ps1.
    The Python version (romtools take-in) is its twin.
#>
param(
    [Parameter(Mandatory = $true)][string]$Box, [string]$Results, [switch]$Everything, [switch]$OnlyRegions, [switch]$OtherVersions, [switch]$NoArt, [string]$Target,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
$Box = [IO.Path]::GetFullPath($Box).TrimEnd('\')
if ($Target) { $env:ROM_TARGET = [IO.Path]::GetFullPath($Target) }
$env:ROM_ACQUIRED = $Box   # what the add reads, this run only
$env:ROM_ACQUIRED_EXACT = '1'   # (laid out like a collection: nothing else in it is searched)
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
$order = Resolve-RegionOrder $PSBoundParameters
. "$PSScriptRoot\Steps.ps1"
. "$PSScriptRoot\Received.ps1"
if (-not (Test-Path -LiteralPath $Box -PathType Container)) { throw "No folder at $Box" }
$rules = @(Get-RuleSwitches $PSBoundParameters $order)
$common = @(if ($Everything) { $rules | Where-Object { $_ -notlike '-Drop*' } } else { $rules })
$refreshPending = [bool]$RefreshDats
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
if (-not ('ArrivalCrc' -as [type])) {
    Add-Type -TypeDefinition @'
using System.IO;
public static class ArrivalCrc {
    static uint[] t;
    public static uint OfStream(Stream f) {
        if (t == null) { var x = new uint[256]; for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1; x[i] = c; } t = x; }
        uint r = 0xFFFFFFFFu; byte[] buf = new byte[1 << 20]; int n;
        while ((n = f.Read(buf, 0, buf.Length)) > 0) for (int i = 0; i < n; i++) r = t[(r ^ buf[i]) & 0xFF] ^ (r >> 8);
        return r ^ 0xFFFFFFFFu;
    }
    public static uint OfFile(string path) { using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20)) return OfStream(f); }
}
'@
}
$ZipCrcField = [IO.Compression.ZipArchiveEntry].GetField('_crc32', 'NonPublic,Instance')

function Test-Zip ([string]$Path) {
    $f = [IO.File]::OpenRead($Path)
    try { $b = New-Object byte[] 4; $f.Read($b, 0, 4) -eq 4 -and $b[0] -eq 0x50 -and $b[1] -eq 0x4B -and $b[2] -in 3, 5 } finally { $f.Dispose() }
}
# What makes two game files the same: the zip's files by size and checksum (names aside), else the bytes
function Get-Contents ([string]$Path) {
    if (-not (Test-Zip $Path)) { return "$((Get-Item -LiteralPath $Path).Length) $([ArrivalCrc]::OfFile($Path))" }
    $z = [IO.Compression.ZipFile]::OpenRead($Path)
    try { @($z.Entries | Where-Object { $_.Name -and $_.Name -notmatch '\.(cue|gdi|m3u)$' } | ForEach-Object { "$($_.Length) $($ZipCrcField.GetValue($_))" } | Sort-Object) -join '|' } finally { $z.Dispose() }
}
function Test-SameGameFile ([string]$A, [string]$B) {
    try { [IO.File]::Exists($A) -and [IO.File]::Exists($B) -and (Get-Contents $A) -eq (Get-Contents $B) } catch { $false }
}
# A damaged zip, or not one
function Test-BadZip ([string]$Path) {
    try {
        $z = [IO.Compression.ZipFile]::OpenRead($Path)
        try {
            foreach ($e in $z.Entries) { $s = $e.Open(); try { if ([ArrivalCrc]::OfStream($s) -ne [uint32]$ZipCrcField.GetValue($e)) { return $true } } finally { $s.Dispose() } }
        } finally { $z.Dispose() }
        $false
    } catch { $true }
}

$files = Get-ReceivedFiles $Box
$out = New-Object 'System.Collections.Generic.Dictionary[string,object]' ([StringComparer]::Ordinal)
function Get-BoxPath ([string]$Rel) { Join-Path $Box $Rel.Replace('/', '\') }
function Set-Result ([string]$Rel, [string]$What, [string]$As = '', [string]$Why = '') {
    $out[$Rel] = [pscustomobject][ordered]@{ File = $Rel; Size = [long]$files[$Rel]; Result = $What; As = $As; Why = $Why }
}
function Remove-FromBox ([string]$Rel) { [IO.File]::Delete((Get-BoxPath $Rel)) }
function Get-Stem ([string]$Path) { [IO.Path]::GetFileNameWithoutExtension(@($Path -split '[\\/]')[-1]) }
function Get-TitleKey ([string]$Path) { ConvertTo-Key ((Get-Stem $Path) -replace '\s*\(.*$', '') }

# Added, or there already: its file leaves the received folder
function Set-Done ([string]$Rel, [string]$What, [string]$SysDir, [string]$As = '', [string]$Known = '') {
    $p = Get-BoxPath $Rel; $why = ''
    if ($What -eq 'Have' -and $Rel -notmatch $SideFile -and -not ($As -and (Test-SameGameFile $p (Join-Path $SysDir ($As.Substring($As.IndexOf('/') + 1).Replace('/', '\')))))) {
        $What = 'Rejected'; $why = "the collection already has $(if (-not $As) { 'another version of it' } elseif ($Known) { $Known } else { Get-Stem $As })"
    }
    Set-Result $Rel $What $As $why
    [IO.File]::Delete($p)
}

function Set-Rejected ([string]$Rel, [string]$Why) { Set-Result $Rel 'Rejected' '' $Why; Remove-FromBox $Rel }
# why a rule left a game out (Get-BoardReason, the pack rules, and the -Drop switches), not the clean-up
$RuleWords = '\(-{1,2}drop|\((genre|title|tag): |^multi-pack|multicart'
# The rule that leaves out an arcade set or a hack, or ''
$script:arcadeGenres = $null
function Get-PlainRule ([string]$Rel, [bool]$Arcade) {
    if ($Everything) { return '' }
    if (-not $Arcade) { return $(if ($DropHacks) { 'hack (-DropHacks)' } else { '' }) }
    if (-not $DropCategories.Count) { return '' }
    if (-not $script:arcadeGenres) { $script:arcadeGenres = Get-ArcadeGenres }
    [string](Get-BoardReason $script:arcadeGenres @(Get-Stem $Rel) (Get-Stem $Rel))
}

# Puts a version of a game the collection has beside the one there, under a name that tells them apart; gives its report row
$script:beside = @{}
function Add-Version ([string]$Rel, $Row, [string]$Name, [string]$SysDir) {
    $base = Get-Stem $Rel; $ext = [IO.Path]::GetExtension($Rel).ToLower()
    $disc = [regex]::Match($base, '(?i)\s*\(Disc \d+[^)]*\)').Value
    $game = if ($disc) { $base.Replace($disc, '') } else { $base }
    $k = Get-GameOf $Rel
    if (-not $script:beside.ContainsKey($k)) {
        $taken = @{}; foreach ($x in [IO.Directory]::GetFileSystemEntries($SysDir)) { $taken[(Get-GameOf (Split-Path $x -Leaf))] = $true }
        $region = [string]$Row.Region
        $tags = @([regex]::Matches([string]$Row.NoIntro, '\(([^)]+)\)') | ForEach-Object { $_.Groups[1].Value } | Where-Object { $_ -ne $region })
        $tries = @($game) + @(foreach ($t in @($region) + @(if ($tags.Count) { (@($region) + $tags | Where-Object { $_ }) -join ', ' })) { if ($t -and -not $game.Contains("($t)")) { "$game ($t)" } }) + @(2..99 | ForEach-Object { "$game (Version $_)" })
        $new = @($tries | ForEach-Object { ($_ -replace '[<>:"/\\|?*]', '_').Trim() } | Where-Object { -not $taken.ContainsKey($_.ToLower()) })[0]
        $script:beside[$k] = @{ Name = $new; Files = New-Object System.Collections.Generic.List[string] }
    }
    $b = $script:beside[$k]; $leaf = "$($b.Name)$disc$ext"; $dst = Join-Path $SysDir $leaf
    [IO.File]::Copy((Get-BoxPath $Rel), "$dst.part", $true)
    [IO.File]::Move("$dst.part", $dst)
    $b.Files.Add($leaf)
    $r = [pscustomobject]@{ Join = ''; Action = 'kept (version)'; Reason = 'another version, from another device'; Source = Get-BoxPath $Rel; Output = $dst; NoIntro = [string]$Row.NoIntro; Region = [string]$Row.Region; Entry = '' }
    $report = Join-Path $SysDir '_cleanup report.csv'
    $old = @(Import-Csv -LiteralPath $report | Where-Object { $_.Output -ne $dst })
    Write-Rows $report ($old + $r) $(if ($old.Count) { @($old[0].PSObject.Properties.Name) } else { $RomColumns })
    Set-Done $Rel 'Added' $SysDir "$Name/$leaf"
    $r
}

# A CSV as these tools write it, put in place whole; with no rows, just its first line
function Write-Rows ([string]$Path, $Rows, [string[]]$Columns) {
    if (@($Rows).Count) { $Rows | Select-Object $Columns | Export-Csv -LiteralPath "$Path.part" -NoTypeInformation -Encoding UTF8 }
    else { [IO.File]::WriteAllText("$Path.part", (@($Columns | ForEach-Object { "`"$_`"" }) -join ',') + "`r`n", (New-Object Text.UTF8Encoding $true)) }
    Move-Item -LiteralPath "$Path.part" -Destination $Path -Force
}
$RomColumns = 'Join', 'Action', 'Reason', 'Source', 'Output', 'NoIntro', 'Region', 'Entry'
$ArcadeColumns = 'Game', 'Set', 'Emulator', 'Action', 'Reason', 'Title', 'Genre', 'Year', 'Maker', 'Output', 'Sources'

# Arcade sets go by their set names, and hacks were made and named by these tools: put in place as they are
function Add-AsTheyAre ([string]$Name, [string]$SysDir, [string[]]$Rels, [bool]$Arcade) {
    $new = @(foreach ($rel in $Rels) {
        $inside = $rel.Substring($rel.IndexOf('/') + 1)
        $dst = Join-Path $SysDir $inside.Replace('/', '\')
        if (Test-Path -LiteralPath $dst) { Set-Done $rel 'Have' $SysDir $rel; continue }
        $why = Get-PlainRule $rel $Arcade
        if ($why) { Set-Rejected $rel $why; continue }
        if ($rel -match '\.zip$' -and (Test-BadZip (Get-BoxPath $rel))) { Set-Result $rel 'Left out' '' 'a damaged zip'; continue }
        $null = [IO.Directory]::CreateDirectory((Split-Path $dst -Parent))
        [IO.File]::Copy((Get-BoxPath $rel), "$dst.part", $true)
        [IO.File]::Move("$dst.part", $dst)
        if ($Arcade) { [pscustomobject]@{ Game = Get-Stem $rel; Set = Get-Stem $rel; Emulator = ($inside -split '/')[0]; Action = 'kept'; Reason = 'from another device'; Output = $dst } }
        elseif ($rel -notmatch $SideFile) { [pscustomobject]@{ Action = 'kept (hack)'; Reason = 'from another device'; Source = Get-BoxPath $rel; Output = $dst } }
        Set-Done $rel 'Added' $SysDir "$Name/$inside"
    })
    if (-not $new.Count) { return }
    $report = Join-Path $SysDir '_cleanup report.csv'
    $outs = @($new | ForEach-Object { $_.Output.ToLower() })
    $old = @(if (Test-Path -LiteralPath $report) { Import-Csv -LiteralPath $report | Where-Object { $outs -notcontains "$($_.Output)".ToLower() } })
    $cols = if ($old.Count) { @($old[0].PSObject.Properties.Name) } elseif ($Arcade) { $ArcadeColumns } else { $RomColumns }
    Write-Rows $report ($old + $new) $cols
}

# The folders this computer builds a system from (its own sets, and the sources file)
function Test-HasSources ([string]$Sys) {
    if (@(Get-ExtraSources $Sys | Where-Object { Test-Path -LiteralPath $_ }).Count) { return $true }
    $script = if ($Disc.Contains($Sys)) { 'Clean-Discs.ps1' } else { 'Clean-Roms.ps1' }
    # (the same lists, read from the script that builds it)
    $text = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $script))
    $at = $text.IndexOf("@{ Name = '$Sys';"); if ($at -lt 0) { return $false }
    $end = $text.IndexOf('@{ Name = ', $at + 5); if ($end -lt 0) { $end = $text.IndexOf("`n)", $at) }
    $m = [regex]::Match($text.Substring($at, $end - $at), 'Sources = @\(Join-SetsPath ([^\r\n]+)')
    if ($m.Success) { foreach ($p in [regex]::Matches($m.Groups[1].Value, "'([^']+)'")) { if (@(Join-SetsPath $p.Groups[1].Value | Where-Object { Test-Path -LiteralPath $_ }).Count) { return $true } } }
    $false
}

function Add-Games ([string[]]$Games, [string]$Name, [string]$Sys, [string]$SysDir, [string]$Report) {
    $real = @($Games | Where-Object { $_ -and $_ -notmatch $SideFile })
    if ($real.Count) {
        $before = @{}; foreach ($x in [IO.Directory]::GetFileSystemEntries($SysDir)) { $before[(Split-Path $x -Leaf).ToLower()] = $true }
        $tmp = Join-Path ([IO.Path]::GetTempPath()) "romtools-$([guid]::NewGuid().ToString('N').Substring(0, 8))"
        $failed = $failures.Count
        $a = @('-Mode', 'Add', '-Only', $Sys, '-QuickAdd', '-OnlyMissing', '-ReportDir', $tmp) + @(if ($OnlyRegions) { '-OnlyRegions' })
        Invoke-Step "Add $Name" $(if ($Disc.Contains($Sys)) { 'Clean-Discs.ps1' } else { 'Clean-Roms.ps1' }) $a | Out-Host
        $planFile = Join-Path $tmp "$Sys.csv"
        $plan = @(if (Test-Path -LiteralPath $planFile) { Import-Csv -LiteralPath $planFile })
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
        if ($failures.Count -gt $failed -or -not $plan.Count) { $why = $(if ($failures.Count -gt $failed) { 'adding it failed; see the log' } else { 'no game was found inside it' }); foreach ($f in $real) { Set-Result $f 'Waiting' '' $why }; return }
        $now = @{}; $planned = @{}; $byLeaf = @{}   # (hashtables here ignore case, as file names do)
        foreach ($r in (Import-Csv -LiteralPath $Report)) { if ($r.Action -like 'kept*' -and $r.Output) { $now[[string]$r.Source] = $r } }
        foreach ($r in $plan) { $k = [string]$r.Source; if (-not $planned.ContainsKey($k)) { $planned[$k] = New-Object System.Collections.Generic.List[object] }; $planned[$k].Add($r); $byLeaf[(Split-Path $k -Leaf)] = $r }
        $there = { param($R) "$Name/" + (Get-RelOut $R.Output $SysDir).Replace('\', '/') }
        $isThere = { param($R) [IO.File]::Exists((Join-Path $SysDir (Get-RelOut $R.Output $SysDir))) }
        $have = @($now.Values | Where-Object { & $isThere $_ })
        foreach ($f in $real) {
            $k = Get-BoxPath $f
            if ($now.ContainsKey($k) -and (& $isThere $now[$k]) -and -not $before.ContainsKey((@((& $there $now[$k]) -split '/')[-1]).ToLower())) { Set-Done $f 'Added' $SysDir (& $there $now[$k]); continue }
            $rows = @(if ($planned.ContainsKey($k)) { $planned[$k].ToArray() })
            $row = @(@($rows | Where-Object { $_.Action -like 'kept*' }) + $rows)[0]
            if (-not $row) { Set-Result $f 'Left out' '' 'not a game these tools know how to add'; continue }
            if ($row.Reason -like 'region not ticked*') { Set-Rejected $f $row.Reason; continue }
            $own = $row
            if ($row.Action -notlike 'kept*') {
                $m = [regex]::Match($row.Reason, '^(?:other version of|identical copy of|another copy of) (.+)$')
                if ($row.Action -eq 'failed' -or -not ($m.Success -or $row.Reason -like 'you have another version*')) {
                    if (-not $Everything -and $row.Action -ne 'failed' -and $row.Reason -match $RuleWords) { Set-Rejected $f $row.Reason; continue }
                    Set-Result $f $(if ($row.Action -eq 'failed') { 'Waiting' } else { 'Left out' }) '' $row.Reason; continue
                }
                if ($m.Success -and $byLeaf.ContainsKey($m.Groups[1].Value)) { $row = $byLeaf[$m.Groups[1].Value] }
            }
            # its own output, else the version of the game the collection has
            $title = Get-TitleKey $(if ($row.Output) { $row.Output } else { $f })
            $same = @(if ($row.Output) { $w = & $there $row; $have | Where-Object { (& $there $_) -eq $w } })
            if (-not $same.Count) { $same = @($have | Where-Object { (Get-TitleKey $_.Output) -eq $title }) }
            if ($OtherVersions) {   # (another version of it may go by a title of its own)
                $k2 = Get-TitleKey $f
                $same = @($same) + @($have | Where-Object { $same -notcontains $_ -and ((Get-TitleKey (& $there $_)) -eq $k2 -or ($_.NoIntro -and $_.NoIntro -eq $own.NoIntro)) })
            }
            $exact = $null
            foreach ($r in $same) { if (Test-SameGameFile $k (Join-Path $SysDir (Get-RelOut $r.Output $SysDir))) { $exact = $r; break } }
            if (-not $same.Count) { Set-Done $f 'Have' $SysDir; continue }
            if ($OtherVersions -and -not $exact) { $have += Add-Version $f $own $Name $SysDir; continue }
            Set-Done $f 'Have' $SysDir (& $there $(if ($exact) { $exact } else { $same[0] })) ([string]$same[0].NoIntro)
        }
    }
    $settled = @($real | Where-Object { $out.ContainsKey($_) -and $out[$_].Result -in 'Added', 'Have', 'Rejected' } | ForEach-Object { Get-GameOf $_ })
    foreach ($f in $Games) {
        if (-not $f -or $f -notmatch $SideFile) { continue }
        $b = $script:beside[(Get-GameOf $f)]
        if ($b -and $b.Files.Count -gt 1 -and $f -like '*.m3u') { [IO.File]::WriteAllText((Join-Path $SysDir "$($b.Name).m3u"), (@($b.Files | Sort-Object | ForEach-Object { "$_`r`n" }) -join ''), $Utf8) }
        if ($settled -contains (Get-GameOf $f) -or -not $real.Count) { Set-Done $f 'Have' $SysDir } else { Set-Result $f 'Left out' '' 'not a game' }
    }
}

# Cover art that came along: put beside its game, under the game's name here, when there is none yet
function Add-Art ([string[]]$Art, [string]$Name, [string]$SysDir) {
    if ($NoArt) { foreach ($f in $Art) { Set-Result $f 'Left out' '' 'cover art is off'; Remove-FromBox $f }; return }
    $up = { param($P, $N) $x = $P -split '/'; ($x[0..($x.Count - 1 - $N)] -join '/').ToLower() }
    $as = @{}; $refused = @{}
    foreach ($r in @($out.Values)) {
        $k = "$(& $up $r.File 1)|$(Get-GameOf $r.File)"
        if ($r.Result -in 'Added', 'Have' -and $r.As -and $r.File -notmatch $SideFile -and -not $as.ContainsKey($k)) { $as[$k] = $r.As }
        if ($r.Result -eq 'Rejected') { $refused[$k] = $r.Why }
    }
    foreach ($f in $Art) {
        $parts = $f -split '/'
        $k = "$(& $up $f 2)|$(Get-GameOf $f)"   # (Cover Art is in the folder of its games)
        if ($refused.ContainsKey($k)) { Set-Result $f 'Rejected' '' $refused[$k]; Remove-FromBox $f; continue }
        $to = $as[$k]
        $folder = if ($to) { $to.Substring(0, $to.LastIndexOf('/')) } else { $parts[0..($parts.Count - 3)] -join '/' }
        $game = if ($to) { (Get-Stem $to) -replace '\s*\(Disc \d+[^)]*\)', '' } else { Get-Stem $f }
        $inside = @(@($folder -split '/') | Select-Object -Skip 1)
        $d = if ($inside.Count) { Join-Path $SysDir ($inside -join '\') } else { $SysDir }
        $dst = Join-Path $d "Cover Art\$game.png"
        if (-not ($to -or @('.zip', '.chd', '.cso', '.7z' | Where-Object { [IO.File]::Exists((Join-Path $d "$game$_")) }).Count)) { Set-Result $f 'Left out' '' 'its game is not in the collection'; continue }
        if ($f -match '\.png$' -and -not [IO.File]::Exists($dst)) { $null = [IO.Directory]::CreateDirectory((Split-Path $dst -Parent)); [IO.File]::Copy((Get-BoxPath $f), $dst) }
        Set-Result $f 'Have' ((@($Name) + $inside + @('Cover Art', "$game.png")) -join '/')
        Remove-FromBox $f
    }
}

# One system's files; $true when it could be worked on
function Add-System ([string]$Name, [string]$Sys) {
    $sysDir = Get-Folder $Sys
    $mine = @(@($files.Keys) | Where-Object { ($_ -split '/')[0] -eq $Name } | Sort-Object)
    $art = @($mine | Where-Object { $_ -match '/cover art/' })
    $games = @($mine | Where-Object { $_ -notmatch '/cover art/' })
    $report = Join-Path $sysDir '_cleanup report.csv'
    if (-not (Test-Path -LiteralPath $report)) {
        if ($Sys -ne 'ARCADE' -and (((Test-Path -LiteralPath $sysDir) -and [IO.Directory]::GetFileSystemEntries($sysDir).Count) -or (Test-HasSources $Sys))) {
            # (made now, it would never be built from the sets this computer has for it)
            foreach ($f in $mine) { Set-Result $f 'Waiting' '' "$Name is not built here yet: build it, and these are added to it" }
            return
        }
        $null = [IO.Directory]::CreateDirectory($sysDir)
        if ($Sys -ne 'ARCADE') { Write-Rows $report @() $RomColumns }
    }
    if ($Sys -eq 'ARCADE') {
        $ok = @($games | Where-Object { $_ -match '^[^/]+/(FBNeo|MAME 2003-Plus)/.+\.zip$' })
        foreach ($f in $games) { if ($ok -notcontains $f) { Set-Result $f 'Left out' '' 'not an arcade set' } }
        Add-AsTheyAre $Name $sysDir $ok $true
    } else {
        $hacks = @($games | Where-Object { $_ -match '^[^/]+/hacks/.' })
        Add-AsTheyAre $Name $sysDir $hacks $false
        Add-Games @($games | Where-Object { $hacks -notcontains $_ }) $Name $Sys $sysDir $report
    }
    Add-Art $art $Name $sysDir
}

$names = @{}; foreach ($s in $AllSystems) { $names[(Split-Path (Get-Folder $s) -Leaf)] = $s }
$added = @()
foreach ($n in @(@($files.Keys) | Where-Object { $_.Contains('/') } | ForEach-Object { ($_ -split '/')[0].ToLower() } | Sort-Object -Unique)) {
    if (-not $names.ContainsKey($n)) { continue }
    $s = $names[$n]
    Add-System (Split-Path (Get-Folder $s) -Leaf) $s
    if (@($out.Values | Where-Object { $_.Result -eq 'Added' -and ($_.File -split '/')[0] -eq $n }).Count) { $added += $s }
}
foreach ($f in @($files.Keys)) { if (-not $out.ContainsKey($f)) { Set-Result $f 'Left out' '' 'not in a system folder' } }
Remove-EmptyFolders $Box
$common = $rules
$lists = @($added | Where-Object { $_ -ne 'ARCADE' })
if ($lists.Count) { Invoke-Step 'Missing games' 'Find-MissingGames.ps1' @('-Only', ($lists -join ','), '-NoAdd') }
if ($added.Count -and -not $NoArt) { Invoke-Step 'Cover art' 'Get-CoverArt.ps1' @('-Only', (@(foreach ($s in $added) { if ($s -eq 'ARCADE') { 'FBNEO'; 'MAME' } else { $s } }) -join ',')) }
if ($Results) { Write-JsonFile $Results @($out.Values) }
$shown = @($out.Values | Where-Object { $_.File -notmatch '(?i)cover art' -and $_.File -notmatch $SideFile })
$count = { param($W) @($shown | Where-Object { $_.Result -eq $W }).Count }
Write-Host "Taken in: $(& $count 'Added') added, $(& $count 'Have') already in the collection, $(& $count 'Rejected') rejected, $(& $count 'Left out') left out, $(& $count 'Waiting') waiting."
foreach ($r in @($out.Values)) { if ($r.Result -in 'Rejected', 'Left out', 'Waiting' -and $r.File -notmatch '(?i)cover art') { Write-Host "  $($r.Result): $($r.File) ($($r.Why))" } }
exit 0
