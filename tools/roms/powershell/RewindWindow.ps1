#Requires -PSEdition Desktop
# The Rewind window (Collection tab, Rewind...): the runs that changed the collection, and taking them back. The work itself is
# done by Rewind-Collection.ps1, in a run of its own like any other. Also the red ?! box: what Rewind could not put back.
# Loaded by Start-RomGui.ps1; the Python window has it in rewindwin.py.
$script:rewindNeed = $null; $script:planned = 0.0   # what the last plan would delete, in bytes; the same while it runs
$script:oddBoxes = @()

# Rewind.ps1 is loaded the first time it is needed (making its code ready takes half a second)
function Initialize-Rewind {
    if (Test-Path function:Read-RewindSpace) { return }
    . "$PSScriptRoot\Rewind.ps1"
    $script:RewindSpaceFile = $RewindSpaceFile; $script:RewindDefault = $RewindDefault
    foreach ($n in 'Read-RewindSpace', 'Save-RewindSpace') { Set-Item "function:script:$n" (Get-Item "function:$n").ScriptBlock }
}
# What the list shows, newest first: a run each, the parts of one pull together
function Get-RewindRows ([string]$Root) {
    $out = New-Object Collections.Generic.List[object]
    foreach ($p in [RomRewind]::Points($Root)) {
        $last = $(if ($out.Count) { $out[$out.Count - 1] })
        if ($last -and $p.Group -and $last.Points[-1].Group -eq $p.Group -and $last.State -eq $p.State) { $last.Points += $p }
        else { $out.Add(@{ Id = $p.Id; State = $p.State; Points = @($p) }) }
    }
    foreach ($r in $out) {
        $whole = New-Object RewindPoint; $lost = New-Object Collections.Generic.List[RewindRow]; $held = 0L
        foreach ($p in $r.Points) { $whole.New.AddRange($p.New); $whole.Gone.AddRange($p.Gone); $lost.AddRange([RomRewind]::Lost($p)); $held += [RomRewind]::Held($p) }
        $r.Title = $r.Points[0].Title; $r.Started = $r.Points[0].Started; $r.Held = $held; $r.Lost = $lost; $r.Whole = $whole; $r.Busy = [RomRewind]::GoingOn($r.Points[-1])
        $r.What = $(if ($r.Busy) { 'running now' } elseif ($r.State -eq 'running') { 'stopped partway' } elseif ($r.State -eq 'turning') { 'its rewind was cut short' } else { "$(if ($r.State -eq 'undone') { 'rewound: ' })$([RomRewind]::Summary($whole))" })
    }
    for ($i = $out.Count - 1; $i -ge 0; $i--) { $out[$i] }
}

# The little red box with ?! in it
function New-OddBox ($Parent, [int]$X, [int]$Y) { $b = Add-Button $Parent '?!' $X $Y 24 20; $b.Name = 'odd'; $b.Padding = New-Object Windows.Forms.Padding 0; $b }
function Set-OddLook ($B) { $B.BackColor = $Theme.Danger; $B.ForeColor = $Theme.Back; $B.Font = $boldFont; $B.FlatAppearance.BorderSize = 0; $B.FlatAppearance.MouseOverBackColor = $Theme.Text }
function Show-Note ($Owner, [string]$Title, [string]$Text, [string]$Snapshot) {
    $f = New-Over $Title 520 360
    $t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.ReadOnly = $true; $t.ScrollBars = 'Vertical'; $t.Location = New-Object Drawing.Point(16, 14); $t.Size = New-Object Drawing.Size(488, 294)
    $t.Text = $Text -replace "`r?`n", "`r`n"; $t.TabStop = $false; $f.Controls.Add($t)
    $b = Add-Button $f 'Close' 416 318 88 28; $b.Tag = 'primary'; $b.Add_Click({ $this.FindForm().Close() })
    Set-Dark $f; $f.ActiveControl = $b; $f.Tag = 'note'
    Show-Over $f $Owner $Snapshot
}

function Show-Rewind ([string]$Snapshot) {
    $t = $txtTarget.Text.Trim(); if (-not $t) { return }
    Initialize-Rewind
    $f = New-Over 'Rewind' 680 456
    $head = Add-Label $f "$([char]0x23EA) Rewind" 16 8 200 -Bold; $head.Font = New-Object Drawing.Font('Segoe UI', 13, [Drawing.FontStyle]::Bold); $head.Size = New-Object Drawing.Size(200, 28)
    $null = Add-Label $f 'Pick a run to go back to before it. The runs after it are taken back too, newest first.' 16 38 648
    $v = New-Object Windows.Forms.ListView; $v.View = 'Details'; $v.FullRowSelect = $true; $v.MultiSelect = $false; $v.HideSelection = $false; $v.Location = New-Object Drawing.Point(16, 64); $v.Size = New-Object Drawing.Size(648, 250)
    $v.BackColor = $Theme.Input; $v.ForeColor = $Theme.Text; $v.BorderStyle = 'FixedSingle'; $v.HeaderStyle = 'Nonclickable'; $v.OwnerDraw = $true
    foreach ($c in @('When', 116), @('Run', 208), @('What it did', 222), @('Kept aside', 80)) { [void]$v.Columns.Add($c[0], $c[1]) }
    $v.Columns[3].TextAlign = 'Right'
    $v.Add_DrawColumnHeader({
        $b = New-Object Drawing.SolidBrush($Theme.Surface); $_.Graphics.FillRectangle($b, $_.Bounds); $b.Dispose()
        $p = New-Object Drawing.Pen($Theme.Border); $_.Graphics.DrawLine($p, $_.Bounds.Right - 1, $_.Bounds.Top + 4, $_.Bounds.Right - 1, $_.Bounds.Bottom - 4); $p.Dispose()
        $flags = [Windows.Forms.TextFormatFlags]'VerticalCenter, EndEllipsis'; if ($_.ColumnIndex -eq 3) { $flags = $flags -bor [Windows.Forms.TextFormatFlags]::Right }
        [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $_.Header.Text, $boldFont, $_.Bounds, $Theme.Gold, $flags)
    })
    $v.Add_DrawItem({ $_.DrawDefault = $false })
    $v.Add_DrawSubItem({
        $b = New-Object Drawing.SolidBrush($(if ($_.Item.Selected) { $Theme.Border } else { $Theme.Input })); $_.Graphics.FillRectangle($b, $_.Bounds); $b.Dispose()
        $flags = [Windows.Forms.TextFormatFlags]'VerticalCenter, EndEllipsis, NoPrefix'; if ($_.ColumnIndex -eq 3) { $flags = $flags -bor [Windows.Forms.TextFormatFlags]::Right }
        [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $_.SubItem.Text, $font, $_.Bounds, $_.Item.ForeColor, $flags)
    })
    $fill = { $w = $this.ClientSize.Width; for ($i = 0; $i -lt 3; $i++) { $w -= $this.Columns[$i].Width }; if ($w -gt 60 -and $w -ne $this.Columns[3].Width) { $this.Columns[3].Width = $w } }
    $v.Add_Resize($fill); $v.Columns[2].Width = 218; $v.Columns[3].Width = 104; $f.Controls.Add($v)
    $note = Add-Label $f '' 46 324 524
    $odd = New-OddBox $f 16 322; $files = Add-Button $f 'Files...' 576 321 88 24
    $null = Add-Label $f 'Keep up to' 16 358 66
    $space = New-Object Windows.Forms.TextBox; $space.Location = New-Object Drawing.Point(84, 355); $space.Size = New-Object Drawing.Size(70, 23); $f.Controls.Add($space)
    $set = Add-Button $f 'Set' 160 354 50 24
    $room = Add-Label $f '' 220 358 444
    $go = Add-Button $f 'Rewind to before this' 16 408 170 30; $go.Tag = 'primary'
    $redo = Add-Button $f 'Redo' 194 408 80 30
    $clear = Add-Button $f 'Clear rewind data' 354 408 214 30; $clear.Tag = 'danger'
    $x = Add-Button $f 'Close' 576 408 88 30; $x.DialogResult = 'Cancel'
    Set-Dark $f; Set-OddLook $odd; $head.ForeColor = $Theme.Gold
    $script:rewindUi = @{ Form = $f; Root = [RomRewind]::Full($t); List = $v; Rows = @(); Note = $note; Odd = $odd; Files = $files; Space = $space; Room = $room; Go = $go; Redo = $redo; Clear = $clear; Used = 0L; Run = $null }
    $v.Add_SelectedIndexChanged({ Update-RewindPick })
    $odd.Add_Click({
        $lost = @(Get-RewindBack | ForEach-Object { $_.Lost }); $size = 0L; foreach ($g in $lost) { $size += $g.Size }; $one = $lost.Count -eq 1
        Show-Note $script:rewindUi.Form "What Rewind can't put back" ("$($lost.Count.ToString('N0')) $(if ($one) { 'file' } else { 'files' }) ($([RomRewind]::SizeText($size))) didn't fit in the space Rewind may use, so the run really deleted $(if ($one) { 'it' } else { 'them' }). Everything else comes back.`n`n" +
            "To keep more next time, raise `"Keep up to`" in this window. A build from your own sets can also make these games again.`n`n" + ((@($lost | ForEach-Object { $_.Rel }) | Sort-Object) -join "`n"))
    })
    $files.Add_Click({ Show-RewindFiles })
    $set.Add_Click({
        $u = $script:rewindUi
        try { $u.Space.Text = Save-RewindSpace $u.Space.Text } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.GetBaseException().Message, 'Rewind'); $u.Space.Text = Read-RewindSpace }
        Update-Rewind
    })
    $go.Add_Click({
        $u = $script:rewindUi; $r = Get-RewindRow; $l = @(Get-RewindBack); if (-not $l.Count -or $script:Busy) { return }
        $names = (@($l | Select-Object -First 12 | ForEach-Object { "  $($_.Title): $($_.What)" }) -join "`n") + $(if ($l.Count -gt 12) { "`n  ... and $($l.Count - 12) more" })
        $lost = 0; foreach ($y in $l) { $lost += $y.Lost.Count }
        $ask = "Take back $(if ($l.Count -eq 1) { 'this run' } else { "these $($l.Count) runs" })?`n`n$names`n`nGames they added leave the collection, and games they deleted or replaced come back, with the reports and lists as they were. Files you changed since are left alone." +
            $(if ($lost) { "`n`n$($lost.ToString('N0')) deleted $(if ($lost -eq 1) { 'file was' } else { 'files were' }) not kept, and can't come back." }) + "`n`nRedo puts it all back, until the next run."
        if ([Windows.Forms.MessageBox]::Show($ask, 'Rewind', 'YesNo', 'Warning', 'Button2') -eq 'Yes') { $u.Run = @(@('-To', $r.Id), 'Rewind'); $u.Form.Close() }
    })
    $redo.Add_Click({ if (-not $script:Busy) { $script:rewindUi.Run = @(@('-Redo'), 'Redo'); $script:rewindUi.Form.Close() } })
    $clear.Add_Click({
        $u = $script:rewindUi; $n = $u.Rows.Count; if ($script:Busy) { return }
        if ([Windows.Forms.MessageBox]::Show("Delete the $([RomRewind]::SizeText($u.Used)) kept for Rewind?`n`nYour collection stays as it is, but the $(if ($n -eq 1) { 'run' } else { "$n runs" }) listed here can't be taken back any more.", 'Clear rewind data', 'YesNo', 'Warning', 'Button2') -eq 'Yes') {
            $u.Run = @(@('-Clear'), 'Clear rewind data'); $u.Form.Close() }
    })
    $space.Text = Read-RewindSpace
    Update-Rewind
    Show-Over $f $form $Snapshot
    $u = $script:rewindUi
    if ($u.Run) { Start-Script 'Rewind-Collection.ps1' (@('-Force', '-Target', $u.Root) + $u.Run[0]) $u.Run[1] }
}
function Update-Rewind {
    $u = $script:rewindUi; $u.Rows = @(Get-RewindRows $u.Root); $at = [RomRewind]::Home($u.Root)
    $u.Used = $(if ([IO.Directory]::Exists($at)) { [RomRewind]::Used($at, $true) } else { 0L })
    $u.List.BeginUpdate(); $u.List.Items.Clear(); $first = $null
    foreach ($r in $u.Rows) {
        $when = (New-Object DateTime 1970, 1, 1, 0, 0, 0, ([DateTimeKind]::Utc)).AddSeconds($r.Started).ToLocalTime()
        $i = New-Object Windows.Forms.ListViewItem(, [string[]]@($when.ToString($(if ($when.Year -eq (Get-Date).Year) { 'dd MMM HH:mm' } else { 'dd MMM yyyy' })), $r.Title, "$(if ($r.Lost.Count) { '?!  ' })$($r.What)", $(if ($r.Held) { [RomRewind]::SizeText($r.Held) } else { '' })))
        $i.ForeColor = $(if ($r.State -eq 'undone' -or $r.Busy) { $Theme.Muted } elseif ($r.Lost.Count) { $Theme.Danger } else { $Theme.Text })
        [void]$u.List.Items.Add($i); if (-not $first -and $r.State -ne 'undone' -and -not $r.Busy) { $first = $i }
    }
    $u.List.EndUpdate(); if ($first) { $first.Selected = $true }
    $u.Room.Text = "(such as 10% of the free space, or 50 GB). In use now: $([RomRewind]::SizeText($u.Used)) of $([RomRewind]::SizeText([RomRewind]::Limit($u.Root, $u.Used)))."
    $u.Clear.Text = $(if ($u.Used) { "Clear rewind data ($([RomRewind]::SizeText($u.Used)))" } else { 'Clear rewind data' })
    Set-ButtonOn $u.Clear ([bool]$u.Used); Set-ButtonOn $u.Redo ([bool]@($u.Rows | Where-Object { $_.State -eq 'undone' }).Count)
    Update-RewindPick
}
function Get-RewindRow { $u = $script:rewindUi; if ($u.List.SelectedIndices.Count) { $u.Rows[$u.List.SelectedIndices[0]] } }
# The runs that go when the picked one does: itself and those after it
function Get-RewindBack { $u = $script:rewindUi; if ($u.List.SelectedIndices.Count) { $u.Rows[0..$u.List.SelectedIndices[0]] | Where-Object { $_.State -ne 'undone' } } }
function Update-RewindPick {
    $u = $script:rewindUi; $r = Get-RewindRow; $n = 0; $lost = 0
    $text = $(if (-not $u.Rows.Count) { 'No run has changed this collection yet. From now on, each one that does is listed here.' }
        elseif (-not $r) { '' } elseif ($r.State -eq 'undone') { 'Rewound. Redo puts it back, until the next run.' }
        elseif ($r.Busy) { 'Still running: it can be rewound when it has ended, or when you stop it.' }
        else {
            $l = @(Get-RewindBack); $n = $l.Count; foreach ($x in $l) { $lost += $x.Lost.Count }
            "Rewinding takes back $(if ($n -eq 1) { 'this run' } else { "these $n runs" }).$(if ($lost) { " $($lost.ToString('N0')) deleted $(if ($lost -eq 1) { 'file was' } else { 'files were' }) not kept." })"
        })
    $u.Note.Text = $text; $u.Odd.Visible = [bool]$lost
    Set-ButtonOn $u.Go ([bool]$n); Set-ButtonOn $u.Files ([bool]($r -and ($r.Whole.New.Count + $r.Whole.Gone.Count)))
}
# The files of the picked run: added, taken out, changed, renamed
function Show-RewindFiles {
    $r = Get-RewindRow; if (-not $r) { return }
    $new = @($r.Whole.New | ForEach-Object { $_.Rel }); $gone = $r.Whole.Gone; $inNew = @{}; foreach ($x in $new) { $inNew[$x] = $true }
    $ren = @{}; $goneAt = @{}; foreach ($g in $gone) { $goneAt[$g.Rel] = $true; if ($g.Where.StartsWith('>')) { $ren[$g.Where.Substring(1)] = $g.Rel } }
    $a = @($new | Where-Object { -not $goneAt[$_] -and -not $ren.ContainsKey($_) }); $b = @($gone | Where-Object { -not $inNew[$_.Rel] -and -not $_.Where.StartsWith('>') } | ForEach-Object { $_.Rel })
    $off = $r.State -eq 'undone'   # (its record is turned round)
    $part = { param([string]$T, $L) if (@($L).Count) { "$T ($(@($L).Count.ToString('N0')))"; foreach ($x in @($L | Sort-Object)) { "  $x" }; '' } }
    $lines = @(& $part 'Added' $(if ($off) { $b } else { $a })) + @(& $part 'Taken out' $(if ($off) { $a } else { $b })) + @(& $part 'Changed or replaced' @($new | Where-Object { $goneAt[$_] } | Select-Object -Unique)) +
        @(& $part 'Renamed' @($ren.Keys | ForEach-Object { if ($off) { "$_  ->  $($ren[$_])" } else { "$($ren[$_])  ->  $_" } }))
    Show-Note $script:rewindUi.Form $r.Title ($lines -join "`n")
}

# ------------------------------------------------------------------ before a run: will what it deletes fit?
# @{ Fits = everything the next run deletes can be kept ($null: not known); Need = bytes the last plan said; Top = bytes allowed }
function Get-RewindFit {
    $top = $null; $t = $txtTarget.Text.Trim()
    if ($null -ne $script:rewindNeed -and $t) { try { Initialize-Rewind; $r = [RomRewind]::Full($t); $at = [RomRewind]::Home($r); $top = [RomRewind]::Limit($r, $(if ([IO.Directory]::Exists($at)) { [RomRewind]::Used($at, $true) } else { 0L })) } catch { $null = $_ } }
    @{ Fits = $(if ($null -ne $top) { $script:rewindNeed -le $top }); Need = $script:rewindNeed; Top = $top }
}
# The red ?! boxes: there while a run may delete more than Rewind can keep
function Show-Odd { $on = $chkDeleteLeftOut.Checked -and (Get-RewindFit).Fits -ne $true; foreach ($b in $script:oddBoxes) { $b.Visible = $on } }
function Show-OddWhy {
    Initialize-Rewind
    $x = Get-RewindFit; $space = Read-RewindSpace
    $text = "`"Also delete left-out games`" is ticked on the Rules tab, so the next run deletes the games your rules now leave out.`n`n" +
        "Rewind keeps what a run deletes, next to your collection, so you can take the run back. But it only keeps as much as you allow it: $space$(if ($space.EndsWith('%')) { ' of the free space on the drive' }).`n`n"
    $text += $(if ($x.Fits -eq $false) {
        "Your last plan would delete $([RomRewind]::SizeText($x.Need)), and Rewind may keep $([RomRewind]::SizeText($x.Top)). The rest would be really deleted: rewinding this run would then bring back everything except those games.`n`n" +
        'To be able to go all the way back, raise the limit (Collection tab, Rewind..., "Keep up to"), or untick the option.'
    } else {
        "How much this run would delete isn't known yet. Press Plan to find out: this box goes away when it all fits.`n`nIf it doesn't fit, the rest is really deleted, and rewinding the run brings back everything except those games." })
    Show-Note $form "What Rewind can't promise" $text
}
# After Stop: what the run did until then is written down now, before anything else changes there
function Complete-StoppedRun {
    $t = $txtTarget.Text.Trim(); if (-not $t -or [IO.Path]::GetPathRoot($t).TrimEnd('\') -eq $t.TrimEnd('\')) { return }
    try { Initialize-Rewind; $open = @([RomRewind]::Points([RomRewind]::Full($t)) | Where-Object { $_.State -eq 'running' }).Count } catch { return }
    if ($open) { $r = New-Object RomGuiRunner; $r.Start($PS51, ((@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Rewind-Collection.ps1'), '-Finish', '-Target', $t) | ForEach-Object { ConvertTo-Arg $_ }) -join ' ')) }
}
