#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Cold storage: packs the games you acquired into a zip or 7z once they are
    in your collection, checks every file in it, and then deletes the unpacked
    originals.

.DESCRIPTION
    A new archive is made, or files are added to one you have. Nothing in it is
    ever changed or taken out. Originals are deleted only when every file of
    this run has been read back from the archive and matches, and a file
    changed meanwhile is never deleted. zip needs nothing installed; 7z needs
    7-Zip.

.PARAMETER Archive
    The .zip or .7z: a new one, or one to add to.

.PARAMETER Everything
    Also files whose game isn't in your collection (otherwise they stay in the
    folder).

.PARAMETER RepeatsOnce
    Store a file that is there under several names once; a list in the archive
    tells the other names.

.PARAMETER DeleteOriginals
    Delete the packed files from the acquired folder, once all of them have
    been read back and match.

.PARAMETER AcquiredPath
    Your acquired folder(s): several separated with a comma or ; (remembered).

.PARAMETER Plan
    Only show what would go in and what would stay.

.PARAMETER Recover
    Only clean up after a run that was stopped half way: a zip is put back as
    it was. (Every run does this first.)

.EXAMPLE
    .\Cold-Storage.ps1 -Archive "D:\Cold storage\N64.zip" -Plan

.EXAMPLE
    .\Cold-Storage.ps1 -Archive "D:\Cold storage\N64.zip" -DeleteOriginals
#>
param([string]$Archive, [switch]$Everything, [switch]$RepeatsOnce, [switch]$DeleteOriginals, [string[]]$AcquiredPath, [switch]$Plan, [switch]$Recover)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\ColdArchive.ps1"
$null = Assert-Target
Set-AcquiredOption $PSBoundParameters

$SevenZip = Get-SevenZip
$Mark = 'cold-storage.json'   # what an unfinished run was doing, so that the next one can clean up after it
$Stored = '\.(zip|7z|rar|gz|xz|chd|cso|rvz|wbfs|png|jpe?g|mp3|ogg|flac)$'   # packed already
$Skip = '^(thumbs\.db|desktop\.ini|\.ds_store)$|\.(part|partial|crdownload|tmp)$'

function Stop-Here ([string]$Text) { Write-Host $Text -ForegroundColor Red; exit 1 }
function Format-Size ([double]$N) { if ($N -ge 1e8) { '{0:N1} GB' -f ($N / 1e9) } else { '{0:N1} MB' -f ($N / 1e6) } }
function Format-Count ($N) { '{0:N0}' -f $N }

function Get-FreeSpace ([string]$Path) { try { (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Path))).AvailableFreeSpace } catch { $null } }   # ($null: a network folder)

# ------------------------------------------------------------------ which files
# The newest plan report of each system: Rows (file -> row), Names (folder|file name or game name -> row), When (file -> the report's date)
function Read-Reports {
    $rows = @{}; $names = @{}; $when = @{}
    foreach ($s in $AcquiredNames) {
        $p = Join-Path $ReportsHome "$($s[0]).csv"
        if (-not [IO.File]::Exists($p)) { continue }
        $t = [IO.File]::GetLastWriteTimeUtc($p)
        foreach ($r in (Import-Csv -LiteralPath $p)) {
            $r | Add-Member NoteProperty Folder $s[1]
            $src = [string]$r.Source
            if (-not $when.ContainsKey($src) -or $t -ge $when[$src]) { $rows[$src] = $r; $when[$src] = $t }
            foreach ($n in ($src -split '[\\/]')[-1], [string]$r.NoIntro) {
                $k = "$($s[1])|$n"
                if ($n -and (-not $names.ContainsKey($k) -or $r.Action -notlike 'dropped*')) { $names[$k] = $r }
            }
        }
    }
    return @{ Rows = $rows; Names = $names; When = $when }
}

# '' when the game of a report row is in the collection; else why not
function Get-WhyNot ($r, $Names, [int]$Depth = 0) {
    $out = Join-Path $CuratedRoot $r.Folder; $reason = [string]$r.Reason
    if ($r.Action -like 'kept*') { return $(if ($r.Output -and [IO.File]::Exists((Join-Path $out (Get-RelOut $r.Output $out)))) { '' } else { 'not in the collection (add it first)' }) }
    if ($r.Action -eq 'not added') {
        $f = if ($reason -match '^you have it already: (.+)$' -or $reason -match '^better than (.+\.\w+) \([^()]*\), but not swapped in$') { $Matches[1] }
        return $(if ($f -and ([IO.File]::Exists((Join-Path $out $f)) -or [IO.File]::Exists((Join-Path $out "Hacks\$f")))) { '' } else { 'not in the collection (add it first)' })
    }
    if ($reason -match '^(?:other version of|identical copy of|another copy of) (.+)$' -and $Depth -lt 5) {
        $next = $Names["$($r.Folder)|$($Matches[1])"]
        return $(if ($next -and -not [object]::ReferenceEquals($next, $r)) { Get-WhyNot $next $Names ($Depth + 1) } else { 'its game was not found in the collection' })
    }
    if ($reason -eq 'you have another version of this game') { return '' }
    return $(if ($reason) { $reason } else { 'not in the collection' })
}

# The other files of a disc image (its tracks)
function Get-ImageParts ([string]$Path) {
    try {
        if ($Path -match '\.(cue|gdi)$') { return @(Get-DescriptorFiles $Path) }
        if ($Path -match '\.(mds|ccd)$') { $b = $Path.Substring(0, $Path.Length - 4); return @("$b.mdf", "$b.img", "$b.sub") }
    } catch { }
}

# Every file in the acquired folders: Path, Name (in the archive), Size, Mtime, Why ('': its game is in the collection)
function Get-Acquired {
    $rep = Read-Reports
    $files = New-Object System.Collections.Generic.List[object]; $tops = @{}
    $seen = New-Object System.Collections.Generic.HashSet[string]([StringComparer]::OrdinalIgnoreCase)
    $notHere = @($CuratedRoot, $WorkRoot | Where-Object { $_ } | ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd('\') })
    foreach ($r in $AcquiredRoots) {
        $root = [IO.Path]::GetFullPath("$($r.TrimEnd('\'))\")
        if (-not [IO.Directory]::Exists($root)) { continue }
        $base = [IO.Path]::GetFileName($root.TrimEnd('\')); if (-not $base) { $base = 'Acquired ROMs' }
        $top = $base; $n = 2; while ($tops.ContainsKey($top)) { $top = "$base ($n)"; $n++ }
        $tops[$top] = $true
        $todo = New-Object System.Collections.Generic.Stack[string]; $todo.Push($root)
        while ($todo.Count) {
            $dir = New-Object IO.DirectoryInfo($todo.Pop())
            try { $entries = @($dir.GetFileSystemInfos() | Sort-Object Name) } catch { continue }   # (no access)
            $subs = @()
            foreach ($e in $entries) {
                $link = $false
                if ($e.Attributes -band [IO.FileAttributes]::ReparsePoint) { $link = [bool](Get-Item -LiteralPath $e.FullName -Force).LinkType }   # (not a cloud folder's files)
                if ($e -is [IO.DirectoryInfo]) {
                    if (-not $link -and $e.Name -notlike '$*' -and $e.Name -ne 'System Volume Information' -and $notHere -notcontains $e.FullName) { $subs += $e.FullName }
                    continue
                }
                $p = $e.FullName
                if ($link -or $e.Name -match $Skip -or ($Archive -and $p -in $Archive, "$Archive.restore", "$Archive.part") -or -not $seen.Add($p)) { continue }
                $row = $rep.Rows[$p]
                $why = if ($row) { Get-WhyNot $row $rep.Names } else { 'not looked at yet, or not a game' }
                if ($row -and $e.LastWriteTimeUtc -gt $rep.When[$p].AddSeconds(2)) { $why = 'changed since games were last added' }
                $files.Add([pscustomobject]@{ Path = $p; Root = $root; Top = $top; Name = $top + '/' + $p.Substring($root.Length).Replace('\', '/'); Size = $e.Length
                        Mtime = $e.LastWriteTimeUtc.Ticks; Why = $why; Row = [bool]$row; Crc = [uint32]0; As = '' })
            }
            [array]::Reverse($subs); foreach ($x in $subs) { $todo.Push($x) }
        }
    }
    $by = @{}; foreach ($f in $files) { $by[$f.Path] = $f }
    foreach ($f in $files) {
        if (-not $f.Row) { continue }
        foreach ($p in @(Get-ImageParts $f.Path)) {   # a disc's tracks go where the disc goes
            $t = if ($p) { $by[[IO.Path]::GetFullPath($p)] }
            if ($t -and -not $t.Row) { $t.Why = $f.Why }
        }
    }
    return , $files
}

# ------------------------------------------------------------------ the archives
# Shows how far a piece of work in the background is, until it ends
function Wait-Cold ($Job, [string]$What, [long]$Total) {
    $mb = [math]::Max(1, $Total -shr 20); $last = [Diagnostics.Stopwatch]::StartNew()
    while (-not $Job.Wait(200)) {
        if ($last.ElapsedMilliseconds -ge 3000) { $last.Restart(); Write-Host "  $What $([math]::Min($mb, [ColdZip]::Done -shr 20)) of $mb MB" }
    }
    if ($Job.Problem) { throw $Job.Problem }
}

# Runs 7-Zip, showing how far it is. Returns its exit code; the end of its output is in $script:Said7
function Invoke-7z ([string[]]$Arguments, [string]$What, [string]$Folder) {
    $i = New-Object Diagnostics.ProcessStartInfo
    $i.FileName = $SevenZip; $i.Arguments = (@($Arguments + '-sccUTF-8') | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' '
    $i.UseShellExecute = $false; $i.CreateNoWindow = $true; $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.StandardOutputEncoding = [Text.Encoding]::UTF8
    if ($Folder) { $i.WorkingDirectory = $Folder }
    $p = [Diagnostics.Process]::Start($i); $p.StandardInput.Close()
    try { $p.PriorityClass = 'BelowNormal' } catch { }   # (the computer stays usable)
    $buf = New-Object char[] 4096; $text = ''; $last = [Diagnostics.Stopwatch]::StartNew(); $told = ''
    try {
        while (($n = $p.StandardOutput.Read($buf, 0, 4096)) -gt 0) {
            $text += New-Object string($buf, 0, $n); if ($text.Length -gt 6000) { $text = $text.Substring($text.Length - 6000) }
            if ($What -and $last.ElapsedMilliseconds -ge 3000) {
                $m = [regex]::Matches($text, '(\d+)%')
                if ($m.Count -and $m[$m.Count - 1].Groups[1].Value -ne $told) { $told = $m[$m.Count - 1].Groups[1].Value; $last.Restart(); Write-Host "  $What $told of 100 %" }
            }
        }
        $p.WaitForExit()
    } finally { if (-not $p.HasExited) { $p.Kill() } }
    $script:Said7 = (($text -replace '[\x08\r]+', "`n").Trim() -replace '(?s)^.*(.{600})$', '$1')
    return $p.ExitCode
}

# What an archive holds: name (with /) -> @{ Name; Crc; Size }
function Get-ArchiveFiles ([string]$Path) {
    $out = New-Object System.Collections.Hashtable([StringComparer]::OrdinalIgnoreCase)
    if ($Path -like '*.zip') {
        foreach ($e in [ColdZip]::Read($Path).Files) {
            if ($e.Name.EndsWith('/')) { continue }
            if ($e.Flags -band 1) { throw "$Path has a password; choose another archive" }
            $out[$e.Name] = $e
        }
        return $out
    }
    $i = New-Object Diagnostics.ProcessStartInfo
    $i.FileName = $SevenZip; $i.Arguments = "l -slt -ba -sccUTF-8 -p- `"$Path`""
    $i.UseShellExecute = $false; $i.CreateNoWindow = $true; $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.StandardOutputEncoding = [Text.Encoding]::UTF8
    $p = [Diagnostics.Process]::Start($i); $p.StandardInput.Close(); $text = $p.StandardOutput.ReadToEnd(); $p.WaitForExit()
    if ($p.ExitCode) { throw "$Path can't be read as a 7z archive (7-Zip says $($p.ExitCode))" }
    foreach ($block in $text -split '\r?\n\r?\n') {
        $v = @{}; foreach ($m in [regex]::Matches($block, '(?m)^(\w[\w ]*) = ?(.*?)\r?$')) { $v[$m.Groups[1].Value] = $m.Groups[2].Value }
        if (-not $v['Path'] -or "$($v['Attributes'])".StartsWith('D') -or $v['Folder'] -eq '+') { continue }
        if ($v['Encrypted'] -eq '+') { throw "$Path has a password; choose another archive" }
        $crc = if ($v['CRC']) { [Convert]::ToUInt32($v['CRC'], 16) } else { [uint32]0 }
        $out[$v['Path'].Replace('\', '/')] = [pscustomobject]@{ Name = $v['Path']; Crc = $crc; Size = [long]$(if ($v['Size']) { $v['Size'] } else { 0 }) }
    }
    return $out
}

function Set-ColdMark ([string]$Path) {
    $p = Get-UserFile $Mark
    if (-not $Path) { if ([IO.File]::Exists($p)) { [IO.File]::Delete($p) }; return }
    $null = [IO.Directory]::CreateDirectory((Split-Path $p -Parent))
    [IO.File]::WriteAllText($p, (ConvertTo-Json @{ Archive = $Path } -Compress))
}

# Cleans up after a run that was stopped half way: a zip gets its own table of contents back, a 7z loses its unfinished copy
function Repair-Cold ([string]$Path) {
    $a = ''
    try { $a = [string]([IO.File]::ReadAllText((Get-UserFile $Mark)) | ConvertFrom-Json).Archive } catch { }
    $marked = $a -and [IO.Directory]::Exists((Split-Path $a -Parent))   # (else its drive is not there now)
    foreach ($x in @(@(if ($marked) { $a }) + @(if ($Path) { $Path }) | Select-Object -Unique)) {
        if ($x -like '*.zip' -and [IO.File]::Exists("$x.restore") -and [IO.File]::Exists($x)) {
            if (-not [ColdZip]::Whole($x)) { [ColdZip]::PutBack($x); Write-Host "The last run was stopped half way: $x is as it was before it." }
            [IO.File]::Delete("$x.restore")
        }
    }
    if ($marked) { foreach ($x in "$a.part", "$a.tmp") { if ([IO.File]::Exists($x)) { [IO.File]::Delete($x) } } }
    if ($marked -or -not $a) { Set-ColdMark }
}

# Packs with 7-Zip. It writes the whole archive anew beside the old one and swaps them at the end.
function Write-Cold7z ([string]$Path, $Files, $Notes) {
    $stage = Join-Path ([IO.Path]::GetTempPath()) "romtools-cold-$([guid]::NewGuid().ToString('n').Substring(0, 8))"
    $null = [IO.Directory]::CreateDirectory($stage); $links = @()
    $utf8 = New-Object Text.UTF8Encoding($false)
    try {
        foreach ($f in $Files) {   # each acquired folder is reached through a link here, so that all go in with one run
            $link = Join-Path $stage $f.Top
            if ($links -contains $link) { continue }
            [ColdZip]::Link($link, $f.Root); $links += $link
        }
        foreach ($n in $Notes.Keys) { [IO.File]::WriteAllText((Join-Path $stage $n), $Notes[$n], $utf8) }
        [IO.File]::WriteAllText((Join-Path $stage '.files'), ((@($Files | ForEach-Object { $_.Name.Replace('/', '\') }) + @($Notes.Keys)) -join "`n") + "`n", $utf8)
        $big = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory -ge 15GB
        $code = Invoke-7z @('a', '-t7z', '-mx=9', $(if ($big) { '-md=256m' } else { '-md=64m' }), '-ms=4g', '-mqs=on', $(if ($big) { '-mmt=4' } else { '-mmt=2' }),
            '-bso0', '-bsp1', '-spd', '-y', '-scsUTF-8', $Path, '@.files') 'Packing' $stage
        if ($code) { throw "7-Zip stopped with code ${code}: $script:Said7" }
    } finally {
        foreach ($l in $links) { try { [IO.Directory]::Delete($l) } catch { Write-Warning "$l could not be removed: $($_.Exception.Message)" } }   # (only the links: never what they lead to)
        if (-not @($links | Where-Object { [IO.Directory]::Exists($_) }).Count) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

# Reads files back from the archive ($Wanted: name -> file). Returns those that are not there or not the same.
function Test-Cold ([string]$Path, $Wanted) {
    $have = Get-ArchiveFiles $Path; $bad = @()
    $list = New-Object System.Collections.Generic.List[object]
    foreach ($n in $Wanted.Keys) {
        $h = $have[$n]
        if (-not $h -or $h.Crc -ne $Wanted[$n].Crc -or $h.Size -ne $Wanted[$n].Size) { $bad += $n }
        if ($h) { $list.Add($h) }
    }
    if ($Path -like '*.zip') {
        $total = [long]0; foreach ($h in $list) { $total += $h.Size }
        $job = [ColdZip]::Check($Path, [ColdFile[]]$list.ToArray())
        Wait-Cold $job 'Checking' $total
        return @($bad) + @($job.Bad)
    }
    $lst = Join-Path ([IO.Path]::GetTempPath()) "romtools-cold-$([guid]::NewGuid().ToString('n').Substring(0, 8)).txt"
    try {
        [IO.File]::WriteAllText($lst, ((@($list | ForEach-Object { $_.Name }) -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false)))
        $code = Invoke-7z @('t', '-bso0', '-bsp1', '-spd', '-y', '-p-', '-scsUTF-8', $Path, "@$lst") 'Checking'
    } finally { [IO.File]::Delete($lst) }
    if ($code) { $bad += "7-Zip: $script:Said7" }
    return $bad
}

# ------------------------------------------------------------------ main
if ($Archive) { $Archive = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Archive) }
if ($Recover) { Repair-Cold $Archive; return }
if (-not $AcquiredRoots.Count) { Stop-Here 'No acquired folder is chosen: -AcquiredPath, or the Add games tab' }
if (-not $Archive -and -not $Plan) { Stop-Here 'Which archive? -Archive "D:\Cold storage\My games.zip" (or .7z)' }
if ($Archive -and $Archive -notmatch '\.(zip|7z)$') { Stop-Here 'The archive has to be a .zip or a .7z' }
if ($Archive -and (Test-InFolder $Archive $CuratedRoot)) { Stop-Here 'Keep the archive outside your collection' }
$files = Get-Acquired
$go = @($files | Where-Object { $Everything -or -not $_.Why })
$sum = { param($l) $n = [long]0; foreach ($f in $l) { $n += $f.Size }; $n }
$ready = @($files | Where-Object { -not $_.Why })
Write-Host "In $(Get-AcquiredWhere): $(Format-Count $files.Count) files, $(Format-Size (& $sum $files))"
Write-Host "  $(Format-Count $ready.Count) are for games in your collection ($(Format-Size (& $sum $ready)))"
$stay = @($files | Where-Object { $_.Why } | Group-Object Why | Sort-Object Count -Descending)
foreach ($g in $stay) {
    Write-Host "  $(Format-Count $g.Count) $(if ($g.Count -eq 1) { if ($Everything) { 'goes in too' } else { 'stays in the folder' } } elseif ($Everything) { 'go in too' } else { 'stay in the folder' }): $($g.Name)"
    if ($g.Count -le 3) { foreach ($f in $g.Group) { Write-Host "    $([IO.Path]::GetFileName($f.Path))" } }   # (a few: named here; the window has a list of them all)
}
if ($stay.Count) {
    $null = [IO.Directory]::CreateDirectory($ReportsHome); $p = Join-Path $ReportsHome $ColdListName
    $files | Where-Object { $_.Why } | Select-Object @{ n = 'File'; e = { $_.Path } }, Why | Export-Csv -LiteralPath $p -NoTypeInformation -Encoding UTF8
    Write-Host "  Listed in $p"
}
if ($Plan) { return }
if (-not $go.Count) { Write-Host 'Nothing to pack.'; return }
$is7 = $Archive -like '*.7z'
if ($is7 -and -not (Test-Path -LiteralPath $SevenZip)) { Stop-Here 'A 7z needs 7-Zip, and it is not installed. A zip needs nothing: choose a .zip, or install 7-Zip (www.7-zip.org).' }
Repair-Cold $Archive
$null = [IO.Directory]::CreateDirectory((Split-Path $Archive -Parent))
$exists = [IO.File]::Exists($Archive); $oldSize = [long]0; $have = @{}
if ($exists) {
    try { $have = Get-ArchiveFiles $Archive } catch { Stop-Here $_.Exception.Message }
    $oldSize = (Get-Item -LiteralPath $Archive).Length
    Write-Host "Adding to $Archive ($(Format-Count $have.Count) files, $(Format-Size $oldSize))"
    if ($is7 -and $oldSize -gt 4e9) { Write-Warning "A 7z is written anew as a whole when files are added: $(Format-Size $oldSize) is read and written again, and needs that much free space. A new archive beside it is much quicker." }
} else { Write-Host "Making $Archive" }

$job = [ColdZip]::Sums([string[]]@($go | ForEach-Object { $_.Path }))
Wait-Cold $job 'Reading' (& $sum $go)
for ($i = 0; $i -lt $go.Count; $i++) { $go[$i].Crc = $job.Crcs[$i] }
$byContent = @{}; foreach ($h in $have.Values) { $k = "$($h.Crc):$($h.Size)"; if (-not $byContent.ContainsKey($k)) { $byContent[$k] = $h.Name.Replace('\', '/') } }
$new = New-Object System.Collections.Generic.List[object]; $names = New-Object System.Collections.Hashtable([StringComparer]::OrdinalIgnoreCase)
$taken = @(); $repeats = New-Object System.Collections.Generic.List[object]; $same = 0
foreach ($f in $go) {
    $content = "$($f.Crc):$($f.Size)"; $there = $have[$f.Name]
    if ($there -and "$($there.Crc):$($there.Size)" -eq $content) { $f.As = $f.Name; $same++ }
    elseif ($there -or $names.ContainsKey($f.Name)) { $taken += $f }   # another file has its name there: never replaced
    elseif ($RepeatsOnce -and $f.Size -and $byContent.ContainsKey($content)) { $f.As = $byContent[$content]; $repeats.Add($f) }
    else { $new.Add($f); $names[$f.Name] = $true; if (-not $byContent.ContainsKey($content)) { $byContent[$content] = $f.Name }; $f.As = $f.Name }
}
if ($same) { Write-Host "  $(Format-Count $same) are in the archive already" }
if ($repeats.Count) { Write-Host "  $(Format-Count $repeats.Count) are the same as another file, so they are stored once ($(Format-Size (& $sum $repeats)) saved)" }
if ($taken.Count) { Write-Warning "$(Format-Count $taken.Count) stay in the folder: the archive has another file under the same name (such as $($taken[0].Name))" }
$todo = & $sum $new; $need = $(if ($is7) { $oldSize } else { 0 })
$free = Get-FreeSpace (Split-Path $Archive -Parent)
if ($null -ne $free) {
    if ($free -lt $need + $todo * 0.2) { Stop-Here "Not enough free space for ${Archive}: $(Format-Size $free) free. Nothing was changed." }
    if ($free -lt $need + $todo) { Write-Warning "$(Format-Size $free) is free there: enough only if the games get smaller, as they usually do. If it runs out, nothing is lost." }
}
if ($new.Count) {
    $notes = @{}
    if ($repeats.Count) {
        $notes["_Stored once $((Get-Date).ToString('yyyy-MM-dd HHmmss')).txt"] = "These files are the same as another one, which is in this archive once.`n`n" + (@($repeats | ForEach-Object { "$($_.Name)`n    is $($_.As)`n" }) -join '')
    }
    Write-Host "  Packing $(Format-Count $new.Count) files ($(Format-Size $todo))"
    Set-ColdMark $Archive
    $clock = [Diagnostics.Stopwatch]::StartNew()
    if ($is7) { try { Write-Cold7z $Archive $new $notes } catch { Repair-Cold $Archive; Stop-Here "$($_.Exception.Message)`nThe archive is as it was, and no original was deleted." } }
    else {
        $job = [ColdZip]::Pack($Archive, [string[]]@($new | ForEach-Object { $_.Path }), [string[]]@($new | ForEach-Object { $_.Name }),
            [bool[]]@($new | ForEach-Object { $_.Name -match $Stored }), [string[]]@($notes.Keys), [string[]]@($notes.Values))
        try { Wait-Cold $job 'Packing' $todo } catch { Repair-Cold $Archive; Stop-Here "Packing stopped: $($_.Exception.Message)`nThe archive is as it was, and no original was deleted." }
    }
    $now = (Get-Item -LiteralPath $Archive).Length
    Write-Host "  Packed: $(Format-Size $todo) became $(Format-Size ($now - $oldSize)), in $($clock.Elapsed.ToString('h\:mm\:ss'))"
}
Write-Host '  Reading everything back from the archive'
$wanted = New-Object System.Collections.Hashtable([StringComparer]::OrdinalIgnoreCase)
foreach ($f in $go) { if ($f.As) { $wanted[$f.As] = $f } }
$bad = @(try { Test-Cold $Archive $wanted } catch { $_.Exception.Message })
if ($bad.Count) {
    foreach ($b in @($bad | Select-Object -First 10)) { Write-Warning "Not right in the archive: $b" }
    if ($new.Count -and -not $is7) { if ($exists) { [ColdZip]::PutBack($Archive) } else { [IO.File]::Delete($Archive) } }   # (made just now)
    Repair-Cold $Archive
    Stop-Here "$($bad.Count) file(s) did not come back right, so no original was deleted."
}
if ([IO.File]::Exists("$Archive.restore")) { [IO.File]::Delete("$Archive.restore") }   # (all of it was read back: this is the archive from now on)
Repair-Cold $Archive
Write-Host "  All $(Format-Count $wanted.Count) files are in the archive and match"
if ($DeleteOriginals) {
    $gone = 0; $left = 0; $dirs = @{}
    foreach ($f in $go) {
        if (-not $f.As) { continue }
        try {
            $i = New-Object IO.FileInfo($f.Path)
            if (-not $i.Exists -or $i.Length -ne $f.Size -or $i.LastWriteTimeUtc.Ticks -ne $f.Mtime) { Write-Warning "$($f.Path) changed meanwhile, so it stays"; $left++; continue }
            if ($i.IsReadOnly) { $i.IsReadOnly = $false }
            $i.Delete(); $gone++
            $d = $i.DirectoryName; $top = $f.Root.TrimEnd('\')
            while ($d.Length -gt $top.Length) { $dirs[$d] = $true; $d = [IO.Path]::GetDirectoryName($d) }
        } catch { Write-Warning "$($f.Path) could not be deleted: $($_.Exception.Message)"; $left++ }
    }
    foreach ($d in @($dirs.Keys | Sort-Object Length -Descending)) { try { [IO.Directory]::Delete($d) } catch { } }   # (only when empty)
    Write-Host "  Deleted $(Format-Count $gone) originals from your acquired folder$(if ($left) { "; $left stay" })"
}
Write-Host "Done: $Archive" -ForegroundColor Green
