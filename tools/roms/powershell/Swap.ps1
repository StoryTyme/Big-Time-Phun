# Better versions of games the collection already has, when acquired games are added (Clean-Roms.ps1 and Clean-Discs.ps1 -SwapBetter).
#
# A copy is better when a full build would have picked it over the one in the collection: one the game database recognises over
# one it doesn't, a released game over a prototype, your regions in their order, then the newest revision. The old file is never
# deleted: it is moved to a folder next to the collection, "<collection> replaced", where it stays until you empty it.

function Get-ReplacedFolder { Get-Beside ([IO.Path]::GetFullPath($CuratedRoot)) 'replaced' }

# Where a better version is made before the old one is touched: on the collection's drive, outside the collection
function New-SwapFolder ([string]$OutDir) {
    $d = Join-Path (Get-ReplacedFolder) ".new-$PID\$(Split-Path $OutDir -Leaf)"
    $null = [IO.Directory]::CreateDirectory($d)
    return $d
}

# Takes the folder for new files away, and the replaced folder itself when nothing was replaced
function Clear-SwapFolder {
    $top = Get-ReplacedFolder; $new = Join-Path $top ".new-$PID"
    if ([IO.Directory]::Exists($new)) { Remove-Item -LiteralPath $new -Recurse -Force -ErrorAction SilentlyContinue }
    try { [IO.Directory]::Delete($top) } catch { }   # (only when empty)
}

# Moves the old files (paths inside $OutDir) to the replaced folder and puts the new ones (@{ Made; Final }) in their place.
# Undone completely when any step fails. Returns the folder the old files are in.
function Switch-Files ([string]$OutDir, [string[]]$OldFiles, $NewFiles) {
    $to = Join-Path (Get-ReplacedFolder) (Split-Path $OutDir -Leaf)
    $done = New-Object System.Collections.Generic.List[object]
    try {
        foreach ($rel in $OldFiles) {
            $src = Join-Path $OutDir $rel; $dst = Join-Path $to $rel
            if (-not [IO.File]::Exists($src)) { continue }
            $ext = [IO.Path]::GetExtension($dst); $base = $dst.Substring(0, $dst.Length - $ext.Length); $n = 2
            while (Test-Path -LiteralPath $dst) { $dst = "$base [$n]$ext"; $n++ }   # replaced before: every one is kept
            $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
            if ($env:ROM_REWIND) { if (-not ('RomRewind' -as [type])) { . "$PSScriptRoot\Rewind.ps1" }; [RomRewind]::Moved($src, $dst) }
            [IO.File]::Move($src, $dst)
            $done.Add(@($src, $dst))
        }
        foreach ($f in $NewFiles) {
            if (Test-Path -LiteralPath $f.Final) { throw "$($f.Final) is there already" }
            [IO.File]::Move($f.Made, $f.Final)
            $done.Add(@($f.Made, $f.Final))
        }
    } catch {
        for ($i = $done.Count - 1; $i -ge 0; $i--) { [IO.File]::Move($done[$i][1], $done[$i][0]) }
        throw
    }
    return $to
}

# The cover goes along when the game's name changes (names without their file type)
function Move-SwappedArt ([string]$OutDir, [string]$Old, [string]$New) {
    $a = Join-Path $OutDir "Cover Art\$Old.png"; $b = Join-Path $OutDir "Cover Art\$New.png"
    if ($Old -ne $New -and [IO.File]::Exists($a) -and -not (Test-Path -LiteralPath $b)) { try { [IO.File]::Move($a, $b) } catch { } }
}

# ------------------------------------------------------------------ cartridges
# A folder report row as Clean-Roms sees a file: what its score is worked out from. $null when it can't be told.
function Get-OldCandidate ($r, $ByName) {
    $m = if ($r.NoIntro) { $ByName[[string]$r.NoIntro] }
    if ($r.NoIntro -and -not $m) { return $null }   # (renamed in a newer database)
    $src = [string]$r.Source
    $good = Read-GoodName ([IO.Path]::GetFileNameWithoutExtension(($src -split '[\\/]')[-1])) $(if ($src) { [IO.Path]::GetDirectoryName($src) } else { '' })
    $c = @{ Source = $src; Ext = '.zip'; Match = $m; Good = $good }
    if ($m) { foreach ($k in 'Regions', 'Proto', 'Pirate', 'Revision', 'Rerelease') { $c[$k] = $m[$k] } }
    else { $c.Regions = $good.Regions; $c.Proto = $good.Proto; $c.Pirate = $good.Pirate; $c.Revision = 0; $c.Rerelease = $false }
    $c.Rank = Get-RegionRank @($c.Regions); $c.Class = Get-RegionClass @($c.Regions)
    return $c
}

# Clean-Roms' score; the labels in a recognised file's own name count for nothing
function Get-SwapScore ($c) {
    $x = @{}; foreach ($k in $c.Keys) { $x[$k] = $c[$k] }
    $x.Ext = '.zip'; $x.Kind = ''
    if ($c.Match) { $x.Good = @{ Patched = $false; Pirate = $false; Trained = $false; Bad = $false; Overdump = $false; Alt = $false; Verified = $false } }
    return Get-Score $x
}
function Get-TransVersion ([string]$Text) {
    $n = 0.0
    [void][double]::TryParse(('0' + ($Text -replace '(?s)^[^\d]*([\d.]+).*$', '$1' -replace '[^\d.]', '' -replace '^(\d+\.\d+).*$', '$1')), 'Float', [Globalization.CultureInfo]::InvariantCulture, [ref]$n)
    return $n
}

# Why this run's pick is better than the collection's copy, in a few words; '' when it is not (or can't be told)
function Get-WhyBetter ($New, $OldRow, $ByName) {
    $old = Get-OldCandidate $OldRow $ByName
    if (-not $old) { return '' }
    $wasTranslated = $OldRow.Action -eq 'kept (translation)'
    if ($New.Translated) {
        if ($wasTranslated) {
            $t = $New.Good.Translation; $o = $old.Good.Translation
            if (-not $o) { return '' }
            $a = [int][bool]$t.Complete; $b = [int][bool]$o.Complete
            return $(if ($a -gt $b -or ($a -eq $b -and (Get-TransVersion $t.Text) -gt (Get-TransVersion $o.Text))) { 'a newer English translation' } else { '' })
        }
        return $(if ($old.Match -and $old.Class -notin 'USA', 'Europe') { 'an English translation' } else { '' })
    }
    $m = $New.Match
    if (-not $m -or ($old.Match -and $old.Match.Name -eq $m.Name)) { return '' }
    if ($New.Proto -and -not $old.Proto) { return '' }
    if ($wasTranslated) { return $(if ($New.Class -in 'USA', 'Europe' -and (Test-InEnglish $New) -and -not $New.Proto) { 'an official English version' } else { '' }) }
    if (-not $old.Match) {
        if ($New.Pirate) { return '' }
        return $(if ((Get-SwapScore $old) -ge 100000 -or $New.Rank -le $old.Rank) { 'the game database knows it; the old copy it does not' } else { '' })
    }
    if ($old.Proto -and -not $New.Proto) { return 'the released game' }
    if ((Get-SwapScore $New) -ge (Get-SwapScore $old)) { return '' }
    if ($New.Rank -lt $old.Rank) { return 'a region you prefer' }
    return $(if ($New.Revision -gt $old.Revision) { 'a newer revision' } else { 'the version your rules prefer' })
}

# ------------------------------------------------------------------ discs
# The same for a disc game: $Group is all its discs here, $OldRows the collection's rows for it
function Get-WhyBetterDisc ($Group, $OldRows, $ByName) {
    $Group = @($Group); $OldRows = @($OldRows)
    if (@($Group | Where-Object { $_.How -ne 'checksum' }).Count) { return '' }
    $known = @()
    foreach ($r in $OldRows) {
        $e = if ($r.NoIntro) { $ByName[[string]$r.NoIntro] }
        if (($r.NoIntro -and -not $e) -or $r.Output -like '*(Translated)*') { return '' }
        if ($e) { $known += $e }
    }
    $here = @($Group | ForEach-Object { $_.Disc })
    if ($Group.Count -lt $OldRows.Count -or @($known | Where-Object { $here -notcontains $_.Disc }).Count) { return '' }   # (never fewer discs than there are now)
    $new = @($Group | Sort-Object Disc)[0].Entry
    $newProto = $new.Category -eq 'Preproduction'
    if ($known.Count -lt $OldRows.Count) {
        if ($newProto) { return '' }
        $hint = Get-RegionHint (([string]$OldRows[0].Source -split '[\\/]')[-1])
        $order = if ($hint) { Get-RegionIndex @(@{ usa = 'USA'; europe = 'Europe'; japan = 'Japan' }[$hint]) } else { 99 }
        return $(if ((Get-RegionIndex @($new.Regions)) -le $order) { 'the game database knows it; the old copy it does not' } else { '' })
    }
    $was = @($known | Sort-Object Disc)[0]
    if ($newProto -ne ($was.Category -eq 'Preproduction')) { return $(if ($newProto) { '' } else { 'the released game' }) }
    $a = Get-RegionIndex @($new.Regions); $b = Get-RegionIndex @($was.Regions)
    if ($a -ne $b) { return $(if ($a -lt $b) { 'a region you prefer' } else { '' }) }
    if ($new.Revision -ne $was.Revision) { return $(if ($new.Revision -gt $was.Revision) { 'a newer revision' } else { '' }) }
    return $(if (@($OldRows | Where-Object { $_.Reason -like 'identified by name*' }).Count) { 'its checksum matches the game database; the old copy was only known by name' } else { '' })
}
