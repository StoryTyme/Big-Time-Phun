# Getting games from your own server (Sync-Remote.ps1 Games and Pull), and what a push needs to know of what a ROM tools
# host would turn down. Loaded by Sync-Remote.ps1 after RomDats.ps1, RemoteTools.ps1, Steps.ps1 and Received.ps1; its rule
# switches are in effect. The Python version (pull.py) is its twin.
$GamesDir = Join-Path $UserDir 'server-games'
$GamesColumns = 'System', 'Game', 'Region', 'Type', 'Genre', 'Here', 'Rule', 'Size', 'Name', 'Files'
$ReportName = '_cleanup report.csv'
$PullSmall = 16MB    # files up to this size: mostly waiting for the line, so a ROM tools host sends more of them at once
$PullBatch = 20GB   # fetched and added at a time, so a big pull needs little spare room and can be picked up where it stopped

function Get-SafeName ($R) { ($R.Name -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.') }
function Get-GamesFile ($R) { Join-Path $GamesDir "$(Get-SafeName $R).csv" }
function Get-PlainTitle ([string]$N) { ($N -replace '\s*[(\[].*$', '').Trim() }
function Get-Leaf ([string]$P) { @($P -split '[\\/]')[-1] }
function Get-LeafStem ([string]$P) { [IO.Path]::GetFileNameWithoutExtension((Get-Leaf $P)) }
function Get-SizeText ([long]$N) { if ($N -ge 1GB) { '{0:n1} GB' -f ($N / 1GB) } else { '{0:n1} MB' -f [Math]::Max($N / 1MB, 0.1) } }

# @{ No-Intro name = its game (all its versions share it) } of one system
function Get-ParentsOf ([string]$Sys) {
    $h = @{}
    foreach ($d in @(@($ListSystems | Where-Object { $_.Name -eq $Sys })[0].Dats | Where-Object { $_ })) {
        try { foreach ($g in (Read-DatGames $d)) { $h[$g.Name] = "$d|$($g.Parent)".ToLower() } } catch { Write-Warning $_.Exception.Message }
    }
    $h
}

# The server's own reports of these folders (which game each file is), fetched into $Tmp\got
function Get-ServerReports ([string]$Rclone, $R, [string[]]$Names, [string]$Tmp, [switch]$Quiet) {
    if (-not $Names.Count) { return }
    $want = Join-Path $Tmp 'want.txt'
    [IO.File]::WriteAllText($want, (@($Names | ForEach-Object { "$_/$ReportName`n" }) -join ''), $Utf8)
    $res = Invoke-Capture $Rclone @('copy', (Get-RemotePath $R), (Join-Path $Tmp 'got'), '--files-from-raw', $want, '--no-traverse', $NoConfig)
    if ($res[0] -and -not $Quiet) { Write-Warning "Could not read the server's reports: $(Get-LastError $res[2])" }
}

# What this collection has of one system, for the three functions below
function Get-Here ([string]$Sys) {
    $dir = Get-Folder $Sys
    $info = @($ListSystems | Where-Object { $_.Name -eq $Sys })[0]
    $h = @{ Sys = $Sys; Parent = @{}; ByKey = @{}; Files = @{}; Parents = @{}; Keys = @{}; Genres = @{ ByName = @{}; ByKey = @{} } }
    if ($info) {
        foreach ($d in $info.Dats) {
            try { foreach ($g in (Read-DatGames $d)) { $p = "$d|$($g.Parent)".ToLower(); $h.Parent[$g.Name] = $p; $k = ConvertTo-Key $g.Title; if (-not $h.ByKey.ContainsKey($k)) { $h.ByKey[$k] = $p } } }
            catch { Write-Warning $_.Exception.Message }
        }
        if ($DiscPlatforms.ContainsKey($Sys)) { $h.Genres = Read-DiscGenres $Sys } elseif ($info.Genres.Count) { $h.Genres = Read-Genres $info.Genres }
    }
    if (Test-Path -LiteralPath $dir -PathType Container) { $h.Files = Get-LocalFiles $dir }
    $names = @{}; foreach ($f in $h.Files.Keys) { $names[(Get-Leaf $f)] = $true }   # (a game deleted by hand is still in the report)
    $report = Join-Path $dir $ReportName
    if ($Sys -ne 'ARCADE' -and (Test-Path -LiteralPath $report)) {
        foreach ($x in (Import-Csv -LiteralPath $report)) {
            if ($x.Action -notin 'kept', 'kept (translation)' -or -not $x.Output -or -not $names.ContainsKey((Get-Leaf $x.Output))) { continue }
            $p = $h.Parent[[string]$x.NoIntro]
            if ($p) { $h.Parents[$p] = $true }
            $h.Keys[(ConvertTo-Key (Get-PlainTitle (Get-LeafStem $x.Output)))] = $true
        }
    }
    $h
}
function Test-GameHere ($H, $G) {
    foreach ($f in $G.Paths) { if ($H.Files.ContainsKey($f)) { return $true } }
    if ($H.Sys -eq 'ARCADE' -or $G.Type -eq 'Hack') { return $false }
    $p = $H.Parent[[string]$G.Name]
    if ($p) { $H.Parents.ContainsKey($p) } else { $H.Keys.ContainsKey((ConvertTo-Key (Get-PlainTitle $G.Game))) }
}
function Get-GameGenre ($H, $G) {
    $x = $H.Genres.ByName[[string]$G.Name]; if (-not $x) { $x = $H.Genres.ByKey[(ConvertTo-Key (Get-PlainTitle $G.Game))] }
    if ($x) { $x } elseif ($G.Type -eq 'Hack') { 'Hack' } elseif ($G.Genre) { $G.Genre } else { 'Unknown' }
}
# Which of this computer's rules leaves the game out, or ''. Exceptions come first, as everywhere.
function Get-GameRule ($H, $G) {
    $title = if ($G.Name -and -not $G.Name.Contains('/')) { Get-PlainTitle $G.Name } else { Get-PlainTitle $G.Game }
    if ($G.Type -eq 'Hack') { return $(if ($DropHacks) { 'hack (-DropHacks)' } else { '' }) }
    $translated = $G.Game -match '\(Translated\)'
    if ($DropTranslations -and $translated) { return 'translation (-DropTranslations)' }
    if ($H.Sys -ne 'ARCADE' -and -not $translated) { $why = Get-RegionLeftOut @($G.Region -split ',\s*'); if ($why -and -not (Test-KeepTitle $title)) { return $why } }
    if (-not (Test-KeepTitle $title)) {
        if ($DropUnlicensed -and $G.Type -eq 'Unlicensed') { return 'unlicensed (-DropUnlicensed)' }
        if ($DropHomebrew -and $G.Type -eq 'Homebrew') { return 'homebrew (-DropHomebrew)' }
        if ($DropPrototypes -and "$($G.Game)$($G.Name)" -match '\((?:[^)]*\b)?(Proto(type)?|Beta|Demo|Sample)\b[^)]*\)') { return 'prototype (-DropPrototypes)' }
    }
    if ($H.Sys -eq 'ARCADE') {   # its genres go by the set's name
        if (-not $H.Arcade) { $H.Arcade = if ($DropCategories.Count) { Get-ArcadeGenres } else { $H.Genres } }
        $why = Get-BoardReason $H.Arcade @(Get-LeafStem $G.Paths[0]) $title
    } else { $why = Get-BoardReason $H.Genres @([string]$G.Name) $title }
    if ($why) { return $why }
    if ($DropMultiPacks) {
        if (Test-Multicart $title $G.Name) { return 'unlicensed multicart (N-in-1), or a game split out of one' }
        $parts = @(Get-PackContents $title)
        if ($parts.Count -ge 2) {
            $lacks = @($parts | Where-Object { $p = $H.ByKey[(ConvertTo-Key $_)]; -not ($p -and $H.Parents.ContainsKey($p)) -and -not (Get-BoardReason $H.Genres @() $_) })
            if (-not $lacks.Count) { return "multi-pack; you have $($parts -join ', ')" }
        }
    }
    ''
}

# Every game on the server (the login is set and stays set); $null when it can't be read
function Get-GamesThere ([string]$Rclone, $R, [string[]]$Systems) {
    $use = if ($Systems.Count) { $Systems } else { @($R.Systems | Where-Object { $_ }) }
    $picked = if ($use.Count) { @($use | ForEach-Object { $_.ToUpper() }) } else { @($Folders.Keys) }
    $null = Get-SystemFolders $picked   # stops on an unknown system
    if (-not @(Get-KnownKeys $R).Count) {
        Write-Host "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($R.Name) first (or the window's Test button)." -ForegroundColor Red; exit 1
    }
    if (-not (Confirm-ServerKey $R $false)) { return }
    $names = @{}; foreach ($s in $picked) { $names[$Folders[$s]] = $s }
    Set-RcloneEnv $R $Rclone
    $there = Get-ServerListing $Rclone $R @($names.Keys)
    if ($null -eq $there) { return }
    $out = New-Object Collections.Generic.List[object]
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('romlists-' + [Guid]::NewGuid().ToString('N'))
    $null = [IO.Directory]::CreateDirectory($tmp)
    try {
        Get-ServerReports $Rclone $R @($names.Keys | Where-Object { $there.ContainsKey($_) -and $there[$_].ContainsKey($ReportName) }) $tmp
        foreach ($n in @($there.Keys | Sort-Object)) {
            $sys = $names[$n]; if (-not $sys) { continue }
            $here = Get-Here $sys; $info = @{}
            $report = [IO.Path]::Combine($tmp, 'got', $n, $ReportName)
            if (Test-Path -LiteralPath $report) {
                foreach ($x in (Import-Csv -LiteralPath $report)) {
                    if (-not $x.Output -or $x.Action -notlike 'kept*') { continue }
                    $parts = @($x.Output -split '[\\/]')
                    $info[$(if ($sys -eq 'ARCADE') { $parts[-2..-1] -join '/' } else { $parts[-1] })] = $x
                }
            }
            $games = [ordered]@{}
            foreach ($rel in @($there[$n].Keys | Sort-Object)) {
                $size = [Math]::Max([long]$there[$n][$rel], 0)
                $parts = @($rel -split '/')
                if (($parts.Count -eq 1 -and $parts[0].StartsWith('_')) -or $rel -match '(^|/)Cover Art/') { continue }
                $hack = $parts[0] -eq 'Hacks'
                if ($hack -and $parts.Count -gt 2) { $key = $parts[0] + '/' + $parts[1]; $game = $parts[1] }   # a hack in a folder of its own is one game
                else { $game = (Get-LeafStem $rel) -replace '\s*\(Disc \d+[^)]*\)', ''; $key = (@($parts | Select-Object -First ($parts.Count - 1)) + $game) -join '/' }
                $g = $games[$key]
                if (-not $g) {
                    $g = [pscustomobject]@{ System = $n; Sys = $sys; Game = $game; Region = ''; Type = ''; Genre = ''; Here = ''; Rule = ''; Size = 0L; Name = ''
                        Paths = (New-Object Collections.Generic.List[string]); Sizes = (New-Object Collections.Generic.List[long]) }
                    $games[$key] = $g
                }
                $g.Paths.Add($rel); $g.Sizes.Add($size); $g.Size += $size
                $x = $info[$(if ($sys -eq 'ARCADE') { @($parts | Select-Object -Last 2) -join '/' } else { $parts[-1] })]
                if ($sys -eq 'ARCADE') {
                    if ($x -and $x.Game) { $g.Game = $x.Game; $g.Genre = [string]$x.Genre }
                    $g.Region = $(if ($parts.Count -gt 1) { $parts[0] } else { '' })
                    $g.Type = $(if ($x -and $x.Genre -in 'BIOS', 'Samples') { $x.Genre } else { 'Arcade' })
                } elseif ($hack) { $g.Type = 'Hack' }
                elseif ($x) { $g.Name = [string]$x.NoIntro; $g.Region = [string]$x.Region }
            }
            foreach ($g in $games.Values) {
                if (-not $g.Type) { $g.Type = Get-MissingKind $(if ($g.Name) { $g.Name } else { $g.Game }) }
                if (-not $g.Name) { $g.Name = $g.Paths[0] }
                if (-not $g.Region -and $g.Game -match '\(((?:USA|Japan|Europe|World)[^)]*)\)') { $g.Region = $Matches[1] }
                $g.Here = $(if (Test-GameHere $here $g) { 'In your collection' } else { 'Not in your collection' })
                $g.Genre = Get-GameGenre $here $g; $g.Rule = [string](Get-GameRule $here $g)
                $out.Add($g)
            }
        }
    } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    , $out
}

# Games NAME: the server's full list, written to a file the window shows
function Get-ServerGames ($R, [string[]]$Systems) {
    $rclone = Assert-Rclone
    Write-Host "Games on $(Get-RemoteText $R)"
    try { $rows = Get-GamesThere $rclone $R $Systems } finally { Clear-RcloneEnv }
    if ($null -eq $rows) { return 1 }
    $null = [IO.Directory]::CreateDirectory($GamesDir)
    $file = Get-GamesFile $R
    if ($rows.Count) { $rows | Select-Object ($GamesColumns[0..8] + @{ n = 'Files'; e = { $_.Paths -join '|' } }) | Export-Csv -LiteralPath "$file.part" -NoTypeInformation -Encoding UTF8 }
    else { [IO.File]::WriteAllText("$file.part", (@($GamesColumns | ForEach-Object { "`"$_`"" }) -join ',') + "`r`n", (New-Object Text.UTF8Encoding $true)) }
    Move-Item -LiteralPath "$file.part" -Destination $file -Force
    $new = @($rows | Where-Object { $_.Here -like 'Not*' }); $ruled = @($new | Where-Object { $_.Rule }).Count
    Write-Host "  $($rows.Count) games there, $($new.Count) of them not in your collection$(if ($ruled) { " ($ruled your rules leave out)" })."
    Write-Host "  List: $file"
    0
}

# Pull NAME: the games this collection lacks and its rules want; or (-Pick FILE) the picked ones, whatever the rules say:
# those go on this computer's exceptions, so they stay from then on
function Invoke-Pull ($R, [string[]]$Systems, [bool]$PlanOnly, [string]$PickFile, [string[]]$Rules) {
    $rclone = Assert-Rclone
    $root = $CuratedRoot
    Write-Host "Pull from $(Get-RemoteText $R)"
    Write-Host "  To $root"
    $picks = $null
    if ($PickFile) { $picks = @{}; foreach ($l in [IO.File]::ReadAllLines([IO.Path]::GetFullPath($PickFile))) { if ($l.Trim()) { $picks[$l.Trim()] = $true } } }
    $leftFile = Join-Path $GamesDir "$(Get-SafeName $R) left out.json"
    $left = @{}; $x = Read-JsonFile $leftFile; if ($x) { foreach ($p in $x.PSObject.Properties) { $left[$p.Name] = @($p.Value) } }
    try {
        $rows = Get-GamesThere $rclone $R $Systems
        if ($null -eq $rows) { return 1 }
        $isPicked = { param($G) foreach ($p in $G.Paths) { if ($picks.ContainsKey("$($G.System)/$p")) { return $true } }; $false }
        $todo = New-Object Collections.Generic.List[object]; $nHere = 0; $nRule = 0; $nBefore = 0
        foreach ($g in $rows) {
            if ($null -ne $picks -and -not (& $isPicked $g)) { continue }
            if ($g.Here -eq 'In your collection') { $nHere++; continue }
            if ($null -eq $picks) {
                if ($g.Rule) { $nRule++; continue }
                $before = $true
                for ($i = 0; $i -lt $g.Paths.Count; $i++) { $l = $left["$($g.System)/$($g.Paths[$i])"]; if (-not $l -or [long]$l[0] -ne $g.Sizes[$i]) { $before = $false } }
                if ($before) { $nBefore++; continue }
            }
            $todo.Add($g)
        }
        $total = 0L; foreach ($g in $todo) { $total += $g.Size }
        Write-Host "  $($todo.Count) game(s) to fetch$(if ($todo.Count) { " ($(Get-SizeText $total))" }), $nHere already in your collection$(if ($nRule) { ", $nRule left out by your rules" })$(if ($nBefore) { ", $nBefore left out when they were fetched before" })."
        if ($null -ne $picks -and -not $PlanOnly) {   # wanted from now on, whatever the rules say (also when it is here already)
            Add-Exceptions @($rows | Where-Object { $_.Type -notin 'Hack', 'BIOS', 'Samples' -and (& $isPicked $_) } | ForEach-Object { if ($_.Name.Contains('/')) { Get-PlainTitle $_.Game } else { Get-PlainTitle $_.Name } })
        }
        if ($PlanOnly) {
            foreach ($g in $todo) { Write-Host "    Would fetch: $($g.System)/$($g.Game) ($(Get-SizeText $g.Size))" }
            Write-Host '  Plan only: nothing was fetched.'; Set-Result "$($todo.Count) would be fetched, $nHere already in your collection (plan only)."
            return 0
        }
        if (-not $todo.Count) { Set-Result "nothing new, $nHere already in your collection."; return 0 }
        $parent = [IO.Path]::GetDirectoryName($root)
        $stage = if ($parent) { Join-Path $parent ((Split-Path $root -Leaf) + ' pulled') } else { Join-Path $root '_pulled' }
        $null = [IO.Directory]::CreateDirectory($stage)
        $free = (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($stage))).AvailableFreeSpace
        if ($free -lt $total + 2 * [Math]::Min($total, $PullBatch)) {
            Write-Host "Not enough room in $($root): $(Get-SizeText $total) to fetch, $(Get-SizeText $free) free. Pull fewer systems (-Only), or make room." -ForegroundColor Red; return 1
        }
        $batches = New-Object Collections.Generic.List[object]; $now = New-Object Collections.Generic.List[object]; $sum = 0L
        foreach ($g in $todo) {   # (in system order: each batch is added before the next is fetched)
            if ($now.Count -and $sum + $g.Size -gt $PullBatch) { $batches.Add($now); $now = New-Object Collections.Generic.List[object]; $sum = 0L }
            $now.Add($g); $sum += $g.Size
        }
        $batches.Add($now)
        $added = 0; $failed = 0; $notKept = 0; $waiting = [ordered]@{}
        $list = Join-Path $stage '_romtools-list.txt'; $arts = Join-Path $stage '_romtools-art.txt'
        for ($i = 0; $i -lt $batches.Count; $i++) {
            $b = $batches[$i]
            if ($batches.Count -gt 1) { $sum = 0L; foreach ($g in $b) { $sum += $g.Size }; Write-Host "  Part $($i + 1) of $($batches.Count): $($b.Count) game(s), $(Get-SizeText $sum)" }
            Set-RcloneEnv $R $rclone
            $files = @(foreach ($g in $b) { for ($k = 0; $k -lt @($g.Paths).Count; $k++) { [pscustomobject]@{ Path = "$($g.System)/$(@($g.Paths)[$k])`n"; Small = [bool]$R.ToolsHost -and [long]@($g.Sizes)[$k] -le $PullSmall } } })
            $code = 0; $res = @(0, '')
            foreach ($small in $true, $false) {   # (small ones 8 at a time from a ROM tools host, big ones 4)
                $some = @($files | Where-Object { $_.Small -eq $small } | ForEach-Object { $_.Path })
                if (-not $some.Count -or $code) { continue }
                [IO.File]::WriteAllText($list, ($some -join ''), $Utf8)
                $res = Invoke-Rclone $rclone @('copy', (Get-RemotePath $R), $stage, '--files-from-raw', $list, '--no-traverse', '--transfers', $(if ($small) { '8' } else { '4' }), '--stats', '30s', '--stats-one-line', '--stats-log-level', 'NOTICE', '--log-level', 'INFO')
                $code = $res[0]
            }
            if ($code) { Write-Warning "Fetching from $(Get-Title $R) failed (rclone exit code $code).$(if ($res[1]) { ' ' + $res[1] }) Run it again: what came through is kept."; $failed++ }
            elseif (-not $NoArt) {
                $lines = foreach ($g in $b) {
                    $p = $g.Paths[0]; $j = $p.LastIndexOf('/'); $d = if ($j -ge 0) { $p.Substring(0, $j + 1) } else { '' }
                    $stem = Get-LeafStem $p
                    foreach ($a in @(@($stem, ($stem -replace '\s*\(Disc \d+[^)]*\)', '')) | Select-Object -Unique)) { "$($g.System)/$($d)Cover Art/$a.png`n" }
                }
                [IO.File]::WriteAllText($arts, (@($lines) -join ''), $Utf8)
                $null = Invoke-Capture $rclone @('copy', (Get-RemotePath $R), $stage, '--files-from-raw', $arts, '--no-traverse', '--retries', '1', $NoConfig)
            }
            Clear-RcloneEnv
            $results = Join-Path $UserDir 'pull-result.json'
            if ([IO.File]::Exists($results)) { [IO.File]::Delete($results) }
            if ((Get-ReceivedFiles $stage).Count) {
                $a = @('-Box', $stage, '-Results', $results) + @(if ($null -ne $picks) { '-Everything' } else { '-OnlyRegions' }) + @(if ($NoArt) { '-NoArt' }) + $Rules
                & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Add-Arrivals.ps1') @a | Out-Host
            }
            $did = Read-JsonFile $results
            if (-not [IO.File]::Exists($results)) { Write-Warning "Adding the games failed (see above). They stay in $stage and are added by the next pull."; return 1 }
            foreach ($x in @($did | Where-Object { $_ })) {
                $p = Join-Path $stage $x.File.Replace('/', '\')
                if ($x.File -match 'cover art' -or $x.File -match $SideFile) { [IO.File]::Delete($p) }
                elseif ($x.Result -eq 'Added') { $added++ }
                elseif ($x.Result -in 'Left out', 'Rejected') { $left[$x.File] = @([long]$x.Size, [string]$x.Why); $notKept++; [IO.File]::Delete($p) }   # fetched for nothing: not again
                elseif ($x.Result -eq 'Waiting') { $failed++; $waiting[[string]$x.Why] = 1 + [int]$waiting[[string]$x.Why] }
            }
            Write-JsonFile $leftFile $left
            if ($code) { break }
        }
        foreach ($f in $list, $arts) { [IO.File]::Delete($f) }
        Remove-EmptyFolders $stage
        if (-not [IO.Directory]::GetFileSystemEntries($stage).Count) { [IO.Directory]::Delete($stage) }
        $sum = "$added added, $nHere already in your collection$(if ($notKept) { ", $notKept not added" })$(if ($waiting.Count) { ", $(($waiting.Values | Measure-Object -Sum).Sum) waiting" })."
        Write-Host "Pull from $(Get-Title $R) done: $sum" -ForegroundColor Green; Set-Result $sum
        if ($waiting.Count) {   # (said last, where it is seen)
            Write-Warning "$(($waiting.Values | Measure-Object -Sum).Sum) file(s) you fetched are not in your collection yet. They wait in $($stage):"
            foreach ($w in $waiting.Keys) { Write-Host "  $($waiting[$w]): $w" }
            Write-Host '  The next pull adds what is waiting there.'
        }
        if ($failed) { 1 } else { 0 }
    } finally { Clear-RcloneEnv }
}

# Which of these new games a ROM tools host would turn down, @{path = why}: those of regions it hasn't ticked, and those it
# has in another version or region. Told from both collections' reports, so nothing is sent for nothing. (The login is set.)
function Get-Refusals ([string]$Rclone, $R, $HostNote, [string]$Sys, [string]$Name, [string[]]$Files) {
    $no = @{}
    $Files = @($Files | Where-Object { $_ -and $_ -notlike 'Hacks/*' })
    $report = Join-Path (Get-Folder $Sys) $ReportName
    if ($Sys -eq 'ARCADE' -or -not $Files.Count -or -not (Test-Path -LiteralPath $report)) { return $no }
    $info = @{}
    foreach ($x in (Import-Csv -LiteralPath $report)) { if ($x.Output -and $x.Action -like 'kept*') { $info[(Get-Leaf $x.Output)] = $x } }
    $parents = Get-ParentsOf $Sys; $theirs = @{}; $titles = @{}; $same = @{}
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('romlists-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($tmp)
    try {
        Get-ServerReports $Rclone $R @($Name) $tmp -Quiet
        $got = [IO.Path]::Combine($tmp, 'got', $Name, $ReportName)
        if (Test-Path -LiteralPath $got) {
            foreach ($x in (Import-Csv -LiteralPath $got)) {
                if ($x.Action -notin 'kept', 'kept (translation)', 'kept (version)' -or -not $x.Output) { continue }
                $game = if ($x.NoIntro) { $x.NoIntro } else { Get-LeafStem $x.Output }
                $p = $parents[[string]$x.NoIntro]; if ($p) { $theirs[$p] = $game; $same[[string]$x.NoIntro] = $true }
                $k = ConvertTo-Key (Get-PlainTitle $game); if (-not $titles.ContainsKey($k)) { $titles[$k] = $game }
            }
        }
    } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    foreach ($f in $Files) {
        $x = $info[(Get-Leaf $f)]
        if (-not $x) { continue }
        $why = if ($f.Contains('(Translated)') -or -not @($HostNote.Regions | Where-Object { $_ }).Count) { '' } else { Get-RegionLeftOut @($x.Region -split ',\s*') @($HostNote.Regions) }
        $p = $parents[[string]$x.NoIntro]
        $has = if ($p) { $theirs[$p] } else { $titles[(ConvertTo-Key (Get-PlainTitle (Get-LeafStem $f)))] }
        if ($HostNote.OtherVersions) { $has = if ($p -and $same[[string]$x.NoIntro]) { [string]$x.NoIntro } else { '' } }
        if ($why) { $no[$f] = $why } elseif ($has) { $no[$f] = "the collection already has $has" }
    }
    $no
}

# Which of these files only the host has are its own version of a game it turned down here (with their cover art). A mirror
# leaves those: the host would be left with no version of the game at all.
function Get-KeptThere ([string]$Rclone, $R, [string]$Sys, [string]$Name, [string[]]$Turned, [string[]]$Extra) {
    $parents = $(if ($Sys -ne 'ARCADE') { Get-ParentsOf $Sys } else { @{} })
    $games = { param($Path) $h = @{}; if (Test-Path -LiteralPath $Path) { foreach ($x in (Import-Csv -LiteralPath $Path)) { if ($x.Output) { $h[(Get-Leaf $x.Output)] = [string]$x.NoIntro } } }; $h }
    # the game a file is: its family in the database, and its plain title
    $keys = { param($F, $Names) $known = [string]$Names[(Get-Leaf $F)]; "title|$(ConvertTo-Key (Get-PlainTitle $(if ($known) { $known } else { Get-LeafStem $F })))"; if ($known -and $parents[$known]) { "family|$($parents[$known])" } }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('romlists-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($tmp)
    try {
        Get-ServerReports $Rclone $R @($Name) $tmp -Quiet
        $theirs = & $games ([IO.Path]::Combine($tmp, 'got', $Name, $ReportName))
    } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    $mine = & $games (Join-Path (Get-Folder $Sys) $ReportName)
    $want = @{}; foreach ($f in $Turned) { if ($f -notlike '*Cover Art/*') { foreach ($k in @(& $keys $f $mine)) { $want[$k] = $true } } }
    $stems = @{}
    foreach ($f in $Extra) {
        if ($f -like '*Cover Art/*' -or -not @(& $keys $f $theirs | Where-Object { $want.ContainsKey($_) }).Count) { continue }
        $stems["$($f.Substring(0, [Math]::Max($f.LastIndexOf('/'), 0)))|$(Get-GameOf $f)"] = $true; $f
    }
    foreach ($f in $Extra) { if ($f -like '*Cover Art/*' -and $stems.ContainsKey("$($f.Substring(0, $f.LastIndexOf('Cover Art/')).TrimEnd('/'))|$(Get-GameOf $f)")) { $f } }
}

# Which of these files, there under the same names, are another version of the game than the one there (by both reports)
function Get-OtherVersions ([string]$Rclone, $R, [string]$Sys, [string]$Name, [string[]]$Files) {
    $mine = Join-Path (Get-Folder $Sys) $ReportName
    if (-not $Files.Count -or $Sys -eq 'ARCADE' -or -not (Test-Path -LiteralPath $mine)) { return }
    $names = { param($Path) $h = @{}; foreach ($x in (Import-Csv -LiteralPath $Path)) { if ($x.Output -and $x.Action -in 'kept', 'kept (version)') { $h[(Get-Leaf $x.Output)] = [string]$x.NoIntro } }; $h }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('romlists-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($tmp)
    try {
        Get-ServerReports $Rclone $R @($Name) $tmp -Quiet
        $got = [IO.Path]::Combine($tmp, 'got', $Name, $ReportName)
        if (-not (Test-Path -LiteralPath $got)) { return }
        $a = & $names $mine; $b = & $names $got
        foreach ($f in $Files) { if ($a[$f] -and $b[$f] -and $a[$f] -ne $b[$f]) { $f } }
    } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}
