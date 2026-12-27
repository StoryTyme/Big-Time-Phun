#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Rewind: takes back what a run did to the collection (a bad pull, a bad build), or puts it back again.

.DESCRIPTION
    Every run that changes the collection is recorded by itself. What it deletes is moved to "<collection> rewind", next to the
    collection, and the reports and lists are kept as they were. Rewinding a run takes away the games it added, puts back the
    ones it deleted or replaced, and the reports and lists with them. Runs are taken back newest first, so going back to one
    also takes back the ones after it. Without a switch this shows the runs. The Python version uses the same records.
    See docs\rewind.md.

.PARAMETER Target
    The collection folder (default: the usual one).
.PARAMETER Last
    Take back the last run.
.PARAMETER To
    Go back to before this run (as named in the list): it and every run after it are taken back.
.PARAMETER Redo
    Put back what the last rewind took back.
.PARAMETER Clear
    Delete everything kept for a rewind: the runs so far can then no longer be taken back.
.PARAMETER Space
    How much may be kept: a share of the free space on the drive (10%) or a size (50GB). Remembered.
.PARAMETER Plan
    Only say what would be done.
.PARAMETER Force
    Don't ask.

.EXAMPLE
    .\Rewind-Collection.ps1 -Last
#>
param([string]$Target, [switch]$Last, [string]$To, [switch]$Redo, [switch]$Clear, [string]$Space, [switch]$Plan, [switch]$Force, [switch]$Finish)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\Rewind.ps1"
if ($Space) {
    $v = Save-RewindSpace $Space
    Write-Host "Rewind may now keep up to $v$(if ($v.EndsWith('%')) { ' of the free space' })."
    if (-not ($Last -or $To -or $Redo -or $Clear)) { return }
}
$root = Assert-Target $Target
function Confirm-Rewind ([string]$What) {
    if ($Force) { return $true }
    if ([Console]::IsInputRedirected) { Write-Host 'Nothing was done: there is nobody to ask here (-Force does it without asking).'; return $false }
    return (Read-Host "$What [y/N]").Trim() -match '^(y|yes)$'
}
function Write-Turned ($P) {
    Write-Host "  $($P.Title): $([RomRewind]::Games($P.Gone).ToString('N0')) file(s) taken away, $([RomRewind]::Games($P.New).ToString('N0')) put back"
    $out = @($P.Left | Where-Object { -not [RomRewind]::IsList($_[0]) -and -not $_[0].Contains('/Cover Art/') }); if (-not $out.Count) { $out = @($P.Left) }
    foreach ($x in @($out | Select-Object -First 50)) { Write-Host "    Left alone: $($x[0]) ($($x[1]))" -ForegroundColor Yellow }
    if ($out.Count -gt 50) { Write-Host "    ... and $($out.Count - 50) more" }
}
$used = [RomRewind]::Used([RomRewind]::Home($root), $true)
if (-not $Plan -and ($Last -or $To -or $Redo -or $Clear -or $Finish)) {
    Enter-Collection $root
    $cut = @()
    foreach ($p in [RomRewind]::Points($root)) {
        if ($p.State -eq 'running') { $null = [RomRewind]::Finish($root, $p) }
        elseif ($p.State -eq 'turning') { $cut += $p.Id; Write-Host "  Finishing the rewind of $($p.Title) that was cut short..."; Write-Turned ([RomRewind]::Turn($root, $p)) }
    }
    if ($Finish -or $cut.Count -and ($Last -or $Redo -or $cut -contains $To)) { return }
}
$list = [RomRewind]::Points($root)
if ($Clear) {
    if ($Plan -or -not $used) { Write-Host $(if ($used) { "$([RomRewind]::SizeText($used)) would be deleted." } else { 'There is nothing kept for a rewind.' }); return }
    if (-not (Confirm-Rewind "Delete the $([RomRewind]::SizeText($used)) kept for a rewind? $($list.Count) run(s) can then no longer be taken back.")) { return }
    $null = [RomRewind]::Tidy($root, $null, $true)
    Write-Host "Deleted $([RomRewind]::SizeText($used)). The collection itself was not touched."
    return
}
if ($Redo) {
    $todo = @([RomRewind]::ToRedo($list)); $word = 'Put back'
    if (-not $todo.Count) { throw 'There is nothing to redo.' }
} elseif ($Last -or $To) {
    $id = $To; if (-not $id) { $id = @($list | Where-Object { $_.State -in 'done', 'running' } | ForEach-Object { $_.Id })[-1] }
    $todo = @([RomRewind]::ToUndo($list, "$id")); $word = 'Take back'
    if (-not $todo.Count) { throw $(if ($To) { "There is no run '$To' to rewind (Rewind-Collection.ps1 shows them)." } else { 'There is nothing to rewind.' }) }
} else {
    if (-not $list.Count) { Write-Host 'Nothing to rewind: no run that changed this collection is kept.' }
    for ($i = $list.Count - 1; $i -ge 0; $i--) {
        $p = $list[$i]
        $state = switch ($p.State) { 'undone' { '  (rewound; -Redo puts it back)' } 'turning' { '  (a rewind of it was cut short: rewind again to finish)' } 'running' { if ([RomRewind]::GoingOn($p)) { '  (running now)' } else { '  (stopped partway)' } } default { '' } }
        Write-Host ("  {0,-20} {1}: {2}{3}" -f $p.Id, $p.Title, $(if ($p.State -eq 'running') { '...' } else { [RomRewind]::Summary($p) }), $state)
        $n = [RomRewind]::Lost($p).Count; if ($n) { Write-Host "      $($n.ToString('N0')) file(s) it deleted did not fit and cannot be put back" }
    }
    Write-Host "  Kept for this: $([RomRewind]::SizeText($used)) of $([RomRewind]::SizeText([RomRewind]::Limit($root, $used))) at most ($(Read-RewindSpace)), in $([RomRewind]::Home($root))"
    return
}
Write-Host "$word, in this order:"
$n = 0; foreach ($p in $todo) { Write-Host "  $($p.Id)  $($p.Title): $([RomRewind]::Summary($p))"; $n += [RomRewind]::Lost($p).Count }
if ($n) { Write-Host "  $($n.ToString('N0')) file(s) were not kept because there was no room, and cannot be put back." -ForegroundColor Yellow }
if ($Plan) { Write-Host '-Plan: nothing was changed.'; return }
if (-not (Confirm-Rewind 'Go on?')) { return }
$held = 0
foreach ($p in $todo) { $p = [RomRewind]::Turn($root, $p); $held += [RomRewind]::Held($p); Write-Turned $p }
Write-Host "Done. $(if ($word -eq 'Take back') { 'Rewound' } else { 'Put back' }): $(@($todo | ForEach-Object { $_.Title }) -join ', ')." -ForegroundColor Green
if ($word -eq 'Take back') { Write-Host "  What was taken away ($([RomRewind]::SizeText($held))) is kept for a redo until the next run, or until you clear it (-Clear)." }
