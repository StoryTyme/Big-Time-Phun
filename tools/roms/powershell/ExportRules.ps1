#Requires -PSEdition Desktop
# What a device is given of the collection: its own leave-out rules and "only the best-rated games" (Export-Roms.ps1 -LeaveOut,
# -Top; kept with a saved device). They decide only what an export copies: the collection never changes. Loaded by
# Export-Roms.ps1 after RomDats.ps1; the Python version (export_rules.py) is its twin.
$DeviceKinds = [ordered]@{ board = 'DropBoard'; puzzle = 'DropPuzzle'; quiz = 'DropQuiz'; racing = 'DropRacing'; educational = 'DropEducational'; sports = 'DropSports'; hardware = 'DropHardware'
    multipacks = 'DropMultiPacks'; translations = 'DropTranslations'; prototypes = 'DropPrototypes'; unlicensed = 'DropUnlicensed'; homebrew = 'DropHomebrew'
    regions = 'OnlyRegions' }   # games of none of the regions in the order (-RegionOrder)
# a system of the export's list -> the collection's system it is part of
$PartOf = @{ '32X' = 'MD'; SGX = 'PCE'; FBNEO = 'ARCADE'; MAME = 'ARCADE' }

# -LeaveOut's values as a list of $DeviceKinds names, in their order
function Get-DeviceKinds ([string[]]$Values) {
    $want = @($Values -split ',' | ForEach-Object { $_.Trim().ToLower() -replace '-', '' } | Where-Object { $_ -and $_ -ne 'none' })
    if ($want -contains 'all') { $want = @($want | Where-Object { $_ -ne 'all' }) + @($Categories.Keys | ForEach-Object { $_.ToLower() }) + 'multipacks' }
    foreach ($k in $want) { if (-not $DeviceKinds.Contains($k)) { throw "-LeaveOut: unknown kind '$k'. Use: $(@($DeviceKinds.Keys) -join ', '), all (every category) or none" } }
    @($DeviceKinds.Keys | Where-Object { $want -contains $_ })
}

# A file of the collection, as the rules know games (PullGames.ps1)
function Get-DeviceGame ([string]$Sys, [string]$Dir, $File, $Rows, [bool]$Regions) {
    $rel = $File.FullName.Substring($Dir.TrimEnd('\').Length + 1).Replace('\', '/'); $parts = @($rel -split '/'); $genre = ''
    if ($Sys -eq 'ARCADE') {
        $rel = "$(Split-Path $Dir -Leaf)/$rel"
        $x = $Rows[(@($rel -split '/' | Select-Object -Last 2) -join '/')]
        $genre = [string]$x.Genre; $name = $rel
        $game = if ($x.Game) { [string]$x.Game } else { $File.BaseName }
        $type = if ($genre -in 'BIOS', 'Samples') { $genre } else { 'Arcade' }
    } else {
        $x = $Rows[$parts[-1]]
        $game = $File.BaseName -replace '\s*\(Disc \d+[^)]*\)', ''
        $name = if ($x.NoIntro) { [string]$x.NoIntro } else { $rel }
        $type = if ($parts[0] -eq 'Hacks') { 'Hack' } else { Get-MissingKind $(if ($x.NoIntro) { [string]$x.NoIntro } else { $game }) }
    }
    # (no region unless the device leaves some out: it takes any region the collection holds)
    [pscustomobject]@{ Game = $game; Genre = $genre; Name = $name; Type = $type; Sys = $Sys; Region = $(if ($Regions) { [string]$x.Region } else { '' }); Paths = @($rel); File = $File; Why = ''; Ruled = $false }
}
# The names a rating can know a game by; none for what is never ranked (hacks, packs)
function Get-RatedNames ($G) {
    if ($G.Sys -eq 'ARCADE') { return @("set:$(Get-LeafStem $G.Paths[0])", ($G.Game -replace '\s*\(.*$', '')) }
    $title = Get-PlainTitle $G.Game
    if ($G.Type -eq 'Hack' -or (Test-Compilation $title)) { return @() }
    @($title, $(if ($G.Name.Contains('/')) { '' } else { $G.Name -replace '\s*\(.*$', '' }))
}

# $Files: @{ system of the export's list = @{ Dir; Files } }. Leaves only the files the device takes in it, and says what was left out.
# $Always: the full names of files that go along whatever the rules say; $Reasons: a hashtable that gets why the rules leave out each file (those too)
function Select-DeviceGames ([string]$Source, $Files, $Names, [string[]]$Kinds, [int]$Top, $Always, $Reasons, [switch]$Quiet) {
    if (-not $Kinds.Count -and -not $Top) { return }
    $script:CuratedRoot = $Source
    $bound = @{}; foreach ($k in $Kinds) { $bound[$DeviceKinds[$k]] = $true }
    Set-KeepOptions $bound
    $DropHacks = $false   # (what Get-GameRule looks at)
    $DropTranslations = [bool]$bound.DropTranslations; $DropPrototypes = [bool]$bound.DropPrototypes; $DropUnlicensed = [bool]$bound.DropUnlicensed; $DropHomebrew = [bool]$bound.DropHomebrew
    $null = $DropHacks, $DropTranslations, $DropPrototypes, $DropUnlicensed, $DropHomebrew
    $bySys = [ordered]@{}
    foreach ($n in $Names) { $s = if ($PartOf.ContainsKey($n)) { $PartOf[$n] } else { $n }; if (-not $bySys.Contains($s)) { $bySys[$s] = @() }; $bySys[$s] += $n }
    $ranks = ''
    try {
        if ($Top) {
            $rated = @($bySys.Keys | Where-Object { @($bySys[$_] | Where-Object { @($Files[$_].Files).Count }).Count })
            if ($rated.Count) {
                Write-Host '  Ratings, for the best games of each system:'
                $ranks = Join-Path ([IO.Path]::GetTempPath()) ('romtools-ranks-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($ranks)
                & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Get-TopGames.ps1') -RanksTo $ranks -Top $Top -Fill -Plan -Only ($rated -join ',') | Out-Host
                if ($LASTEXITCODE) { throw 'The ratings could not be read, so nothing was copied. Try again with internet, or without -Top.' }
                $env:ROM_TOP_RANKS = $ranks; $script:TopCache = @{}
            }
        }
        foreach ($sys in $bySys.Keys) {
            $rows = @{}; $report = Join-Path (Get-Folder $sys) $ReportName
            if (Test-Path -LiteralPath $report) {
                foreach ($x in (Import-Csv -LiteralPath $report)) {
                    if (-not $x.Output -or $x.Action -notlike 'kept*') { continue }
                    $p = @($x.Output -split '[\\/]'); $rows[$(if ($sys -eq 'ARCADE') { @($p | Select-Object -Last 2) -join '/' } else { $p[-1] })] = $x
                }
            }
            $games = @{}; $all = New-Object Collections.Generic.List[object]
            foreach ($n in $bySys[$sys]) { $games[$n] = @(foreach ($f in $Files[$n].Files) { Get-DeviceGame $sys $Files[$n].Dir $f $rows ($Kinds -contains 'regions') }); foreach ($g in $games[$n]) { $all.Add($g) } }
            if (-not $all.Count) { continue }
            $play = @($all | Where-Object { $_.Type -notin 'BIOS', 'Samples' })
            if ($Kinds.Count) {
                $here = Get-Here $sys
                foreach ($g in $play) { $g.Why = [string](Get-GameRule $here $g) }
            }
            $ruled = 0; foreach ($g in $all) { $g.Ruled = [bool]$g.Why; if ($g.Why) { $ruled++ } }
            $isRated = $false
            if ($Top) {
                $t = Get-TopRanks $sys; $isRated = [bool]($t.Keys.Count + $t.Sets.Count)
                if ($isRated) { $null = Select-TopGames $sys @($play | Where-Object { -not $_.Why }) { param($g) Get-RatedNames $g } { param($g, $why) $g.Why = $why } }
                else { Write-Warning "${sys}: no ratings found, so all its games go to the device" }
            }
            $ours = 0
            foreach ($g in $all) {
                if (-not $g.Why) { continue }
                if ($null -ne $Reasons) { $Reasons[$g.File.FullName] = $g.Why }
                if ($Always -and $Always.Contains($g.File.FullName)) { $ours++; if ($g.Ruled) { $ruled-- }; $g.Why = '' }
            }
            $out = @($all | Where-Object { $_.Why }).Count
            foreach ($n in $bySys[$sys]) { $Files[$n].Files = @($games[$n] | Where-Object { -not $_.Why } | ForEach-Object { $_.File }) }
            if ($Quiet) { continue }
            Write-Host ("  ${sys}: $($all.Count - $out) of $($all.Count) games for this device" +
                $(if ($out) { " ($ruled left out by its rules$(if ($isRated) { ", $($out - $ruled) not in its top $Top" }))" }) + $(if ($ours) { "; $ours kept as its exceptions" }))
        }
    } finally {
        if ($ranks) { Remove-Item Env:ROM_TOP_RANKS -ErrorAction SilentlyContinue; Remove-Item -LiteralPath $ranks -Recurse -Force -ErrorAction SilentlyContinue }
    }
}
