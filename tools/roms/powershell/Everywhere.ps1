#Requires -PSEdition Desktop
# Push to, or pull from, all of your own servers in one go (Sync-Remote.ps1 Push -All, Pull -All; the window's Push to all...
# and Pull from all...). Loaded by Sync-Remote.ps1; the Python version (everywhere.py) is its twin.
#
# One server after the other: a game pulled from the first is in your collection by the time the next one is looked at, so it is
# not fetched twice. A server that is off, or not set up yet, is skipped, and one that has trouble doesn't stop the others. A push
# here never deletes anything (-Mirror works on one server at a time). A host decides itself what it takes, as always.

# How a push or pull went in a few words, for the summary of -All (which runs each server as a step of its own)
function Set-Result ([string]$Text) { if ($env:ROM_RESULT_FILE) { [IO.File]::WriteAllText($env:ROM_RESULT_FILE, $Text, $Utf8) } }

# $Extra: the switches each step gets as well. Gives the exit code
function Invoke-Everywhere ([string]$What, [string[]]$LeaveOut, [string[]]$Systems, [string[]]$Extra) {
    $skip = @{}; foreach ($n in $LeaveOut) { $skip[[string](Get-Remote $n).Name] = $true }
    $remotes = @(Read-Remotes)
    if (-not $remotes.Count) { Write-Host 'No servers saved yet (.\Sync-Remote.ps1 Add).' -ForegroundColor Red; return 1 }
    $look = @(Start-Look @($remotes | Where-Object { -not $skip[[string]$_.Name] }))
    while (-not (Test-LookDone $look)) { Start-Sleep -Milliseconds 50 }
    $told = @{}; $todo = @(); $bad = 0
    foreach ($r in $remotes) {
        if ($skip[[string]$r.Name]) { $told[$r.Name] = 'left out, as you asked.'; continue }
        $l = @($look | Where-Object { $_.Name -eq $r.Name })[0]
        $why = Get-NotReady $r ([bool]@(Get-KnownKeys $r).Count) $l.Outside
        $pair = $why -match 'paired'
        if ($why) { $told[$r.Name] = "skipped: $why ($(if ($pair) { 'Pair...' } else { 'Test' }) on the Servers tab, or .\Sync-Remote.ps1 $(if ($pair) { 'Pair' } else { 'Test' }) $($r.Name))." }
        elseif (-not $l.Answers) { $told[$r.Name] = 'skipped: it does not answer (off, or out of reach).' }
        else { $todo += $r }
    }
    $text = $(if ($What -eq 'Push') { 'Push to' } else { 'Pull from' }); $i = 0
    $file = [IO.Path]::GetTempFileName()
    try {
        foreach ($r in $todo) {
            $i++; Write-Host "`n##### $text $(Get-Title $r) ($i of $($todo.Count))" -ForegroundColor Magenta
            $own = @($r.Systems | Where-Object { $_ }); $some = @($Systems | Where-Object { -not $own.Count -or $own -contains $_ })   # (-Only narrows each server's own systems here: it never adds one)
            if ($Systems.Count -and -not $some.Count) { $told[$r.Name] = "nothing to do: it is only for $($own -join ', ')."; continue }
            [IO.File]::WriteAllText($file, '')
            $a = @($What, $r.Name) + @(if ($some.Count) { '-Only', ($some -join ',') }) + $Extra
            $env:ROM_RESULT_FILE = $file
            try { & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'Sync-Remote.ps1') @a | Out-Host } finally { $env:ROM_RESULT_FILE = $null }
            $code = $LASTEXITCODE; $result = [IO.File]::ReadAllText($file).Trim()
            $told[$r.Name] = $(if ($code -and $result) { 'not everything worked, see above. ' }) + $(if ($result) { $result } elseif ($code) { 'failed, see above.' } else { 'nothing to do.' })
            if ($code) { $bad++ }
        }
    } finally { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
    Write-Host "`n$text all: $($todo.Count - $bad) of $($remotes.Count) server(s) done$(if ($bad) { ", $bad with problems" })."
    foreach ($r in $remotes) { Write-Host "  $(Get-Title $r): $($told[$r.Name])" }
    if ($bad) { 1 } else { 0 }
}
