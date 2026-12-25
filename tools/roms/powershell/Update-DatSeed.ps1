#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Refreshes the copy of the game databases shipped with these tools
    (tools\roms\dat-seed), so someone without internet can still use them.
    The LaunchBox ratings Get-TopGames reads are shipped too.

.DESCRIPTION
    The scripts identify games with databases they download (No-Intro for
    cartridge systems, Redump for disc systems, libretro for genres) into
    tools\roms\dat. A copy of those databases lives in tools\roms\dat-seed and
    is committed to git. When a database is missing and can't be downloaded
    (no internet, a site is down), the scripts copy it from dat-seed and carry
    on. A shipped copy is dated as when it was packed, so it is replaced by a
    download as soon as it is out of date and the internet works.

    This script mirrors your downloaded databases into dat-seed:

      - new and changed databases are copied in;
      - a database replaced by a newer one (No-Intro files carry their date in
        the name) is removed, so there is one copy per database;
      - seed-info.txt records each file's date.

    Databases you added yourself with -ExtraDat are personal and are not
    shipped, nor is the Homebrew Hub index (homebrew needs the internet anyway).
    Nothing is downloaded: run any of the scripts first to refresh the
    databases themselves (they do it when they are over 30 days old, or with
    -RefreshDats).

    Then commit tools\roms\dat-seed. With -InstallHook, git does the check for
    you before every push.

.PARAMETER Check
    After refreshing, fail (exit code 1) if tools\roms\dat-seed has changes
    that are not committed, saying what to do. The pre-push hook uses this.

.PARAMETER InstallHook
    Install a git pre-push hook in this clone that runs this script with
    -Check, so a push stops (with instructions) when the shipped databases are
    out of date or not committed. Hooks are local to your clone: other people
    who only pull don't need it. An existing pre-push hook that isn't this one
    is left alone.

.PARAMETER DatPath
    Where your downloaded databases are. Default: tools\roms\dat (or the
    folder remembered from an earlier -DatPath).

.EXAMPLE
    .\Update-DatSeed.ps1
    Copy the newest downloaded databases into dat-seed; then commit it.

.EXAMPLE
    .\Update-DatSeed.ps1 -InstallHook
    Check the shipped databases automatically before every git push.

.EXAMPLE
    .\Clean-Roms.ps1 -Mode Plan -RefreshDats; .\Update-DatSeed.ps1
    Download every database again now, then ship the new copies.
#>
[CmdletBinding()]
param(
    [switch]$Check,
    [switch]$InstallHook,
    [string]$DatPath
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'RomDats.ps1')
Set-DatOptions $PSBoundParameters

if ($InstallHook) {
    $hooks = @(& git -C $PSScriptRoot rev-parse --git-path hooks 2>$null)[0]
    if ($LASTEXITCODE -or -not $hooks) { throw "$PSScriptRoot is not in a git clone." }
    $top = @(& git -C $PSScriptRoot rev-parse --show-toplevel)[0]
    if (-not [IO.Path]::IsPathRooted($hooks)) { $hooks = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $hooks)) }
    $hook = Join-Path $hooks 'pre-push'
    $mark = '# installed by tools/roms/powershell/Update-DatSeed.ps1 -InstallHook'
    # ours, also from before the scripts moved to tools/roms/powershell
    if ((Test-Path -LiteralPath $hook) -and -not ((Get-Content -Raw -LiteralPath $hook) -match '# installed by tools/roms/(powershell/)?Update-DatSeed\.ps1 -InstallHook')) {
        Write-Warning "$hook exists and isn't ours; left alone. Add this line to it yourself:"
        Write-Host '  "$SYSTEMROOT/System32/WindowsPowerShell/v1.0/powershell.exe" -NoProfile -ExecutionPolicy Bypass -File tools/roms/powershell/Update-DatSeed.ps1 -Check || exit 1'
        exit 1
    }
    $rel = ([IO.Path]::GetFullPath($PSCommandPath)).Substring(([IO.Path]::GetFullPath($top)).Length).TrimStart('\', '/') -replace '\\', '/'
    $text = @"
#!/bin/sh
$mark
# Before a push: make sure the databases shipped with the tools are current and committed.
ps="`$SYSTEMROOT/System32/WindowsPowerShell/v1.0/powershell.exe"
[ -x "`$ps" ] || exit 0
"`$ps" -NoProfile -ExecutionPolicy Bypass -File "$rel" -Check || exit 1
"@
    $null = [IO.Directory]::CreateDirectory($hooks)
    [IO.File]::WriteAllText($hook, ($text -replace "`r`n", "`n") + "`n")
    Write-Host "Installed $hook. Every git push now checks tools\roms\dat-seed first." -ForegroundColor Green
    exit 0
}

$root = $DatDir.TrimEnd('\')
if (-not (Test-Path -LiteralPath $root)) { throw "No downloaded databases in $root. Run any of the scripts once (with internet) first." }

# what is shipped: the No-Intro and Redump databases, and the genre lists
$src = @{}
foreach ($f in @(Get-ChildItem -LiteralPath $root -File -Filter 'pc - *.dat') + @(if (Test-Path -LiteralPath (Join-Path $root 'genre')) { Get-ChildItem -LiteralPath (Join-Path $root 'genre') -File -Filter '*.dat' })) {
    $src[$f.FullName.Substring($root.Length + 1)] = $f
}
# and the LaunchBox ratings Get-TopGames reads (the IGDB and RAWG ones are not shipped: their terms forbid passing them on)
$ratings = Join-Path $root 'ratings\launchbox-ratings-5.tsv'
if (Test-Path -LiteralPath $ratings) { $src['ratings\launchbox-ratings-5.tsv'] = Get-Item -LiteralPath $ratings }
if (-not $src.Count) { throw "No databases in $root. Run any of the scripts once (with internet) first." }

$null = [IO.Directory]::CreateDirectory($SeedDir)
# no line-ending conversion by git, so the shipped copy stays byte-for-byte the downloaded one
$attr = Join-Path $SeedDir '.gitattributes'
if (-not (Test-Path -LiteralPath $attr)) { [IO.File]::WriteAllText($attr, "* -text`n") }

function Test-SameFile ([string]$A, [string]$B) {
    if (-not (Test-Path -LiteralPath $B)) { return $false }
    if ((Get-Item -LiteralPath $A).Length -ne (Get-Item -LiteralPath $B).Length) { return $false }
    $sha = [Security.Cryptography.SHA1]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($A))) -eq [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($B))) } finally { $sha.Dispose() }
}

$added = 0; $changed = 0; $removed = 0
$keys = @{}; foreach ($rel in $src.Keys) { $keys[(Get-DatKey $rel)] = $rel }
foreach ($rel in ($src.Keys | Sort-Object)) {
    $to = Join-Path $SeedDir $rel
    if (Test-SameFile $src[$rel].FullName $to) { continue }
    if (Test-Path -LiteralPath $to) { $changed++; $what = 'updated' } else { $added++; $what = 'added' }
    $null = [IO.Directory]::CreateDirectory((Split-Path $to))
    Copy-Item -LiteralPath $src[$rel].FullName -Destination $to -Force
    Write-Host "  $what  $rel"
}
# a database replaced by a newer one: drop the old copy (others stay, even if you no longer have them)
foreach ($f in @(Get-ChildItem -LiteralPath $SeedDir -Recurse -File | Where-Object { $_.Extension -in '.dat', '.tsv' })) {
    $rel = $f.FullName.Substring($SeedDir.Length + 1)
    $k = Get-DatKey $rel
    if (-not $src.ContainsKey($rel) -and $keys.ContainsKey($k)) { Remove-Item -LiteralPath $f.FullName; $removed++; Write-Host "  Removed  $rel (replaced by $($keys[$k]))" }
}

# the date of each shipped file (git does not keep file dates)
$old = Get-SeedInfo
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add('# Databases shipped with the tools, for use without internet; refreshed by Update-DatSeed.ps1.')
$lines.Add('# <date of the file, UTC><TAB><path>')
foreach ($f in @(Get-ChildItem -LiteralPath $SeedDir -Recurse -File | Where-Object { $_.Extension -in '.dat', '.tsv' } | Sort-Object FullName)) {
    $rel = $f.FullName.Substring($SeedDir.Length + 1)
    $when = if ($src.ContainsKey($rel)) { $src[$rel].LastWriteTimeUtc } elseif ($old[$rel]) { $old[$rel] } else { $f.LastWriteTimeUtc }
    $lines.Add("$($when.ToString('yyyy-MM-ddTHH:mm:ssZ'))`t$rel")
}
$infoFile = Join-Path $SeedDir 'seed-info.txt'
$text = ($lines -join "`n") + "`n"
if (-not (Test-Path -LiteralPath $infoFile) -or [IO.File]::ReadAllText($infoFile) -ne $text) { [IO.File]::WriteAllText($infoFile, $text) }

$size = (Get-ChildItem -LiteralPath $SeedDir -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
if ($added + $changed + $removed) { Write-Host ("dat-seed: {0} added, {1} updated, {2} removed ({3:N1} MB in all)." -f $added, $changed, $removed, $size) -ForegroundColor Green }
else { Write-Host ("dat-seed is up to date ({0:N1} MB)." -f $size) -ForegroundColor Green }

if ($Check) {
    # (in a hook git sets these, and in a second working copy they would point it at the wrong folder)
    foreach ($v in 'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_PREFIX') { [Environment]::SetEnvironmentVariable($v, $null, 'Process') }
    $pending = @(& git -C $SeedDir status --porcelain -- . 2>$null)
    if ($LASTEXITCODE) { Write-Warning 'Could not ask git about tools\roms\dat-seed; not checked.'; exit 0 }
    if ($pending.Count) {
        Write-Host ''
        Write-Host 'The databases shipped with the tools (tools\roms\dat-seed) have changes that are not committed:' -ForegroundColor Yellow
        $pending | Select-Object -First 10 | ForEach-Object { Write-Host "  $_" }
        if ($pending.Count -gt 10) { Write-Host "  ... and $($pending.Count - 10) more" }
        Write-Host 'Commit them, then push again:' -ForegroundColor Yellow
        Write-Host '  Git add tools/roms/dat-seed'
        Write-Host '  Git commit -m "Refresh the shipped game databases"'
        Write-Host '(To push without them this once: git push --no-verify)'
        exit 1
    }
}
