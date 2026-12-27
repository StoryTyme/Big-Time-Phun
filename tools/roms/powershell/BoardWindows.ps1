#Requires -PSEdition Desktop
# The window's part for being connected to your servers: the connection window with your devices and the message board
# (Board.ps1), the boards of all your servers together (All boards), and Push to all... and Pull from all... (Everywhere.ps1).
# Loaded by Start-RomGui.ps1. The Python window has the same in boardwin.py, allboards.py, allwin.py and gui.py.
#
# A connection is @{ Remote; Runner; Name; Dir }. The one with a window of its own is $script:conn; those without (Connect to
# all) are in $script:links. Closing the connection window disconnects; on the host it only closes.
$script:conn = $null         # the window of the server this computer is connected to
$script:links = [ordered]@{} # {server: a connection without a window}
$script:ending = @{}         # {server: its connection, still saying goodbye}
$script:joining = $false     # Connect to all is starting them
$script:hostBoard = $null    # the window of this computer's own board, while it hosts
$script:boardsWin = $null    # a window with only All boards
$script:pushFor = ''
$script:allUntick = @{}      # the servers unticked in Push to all... (kept while the program is open)
$BoardNewest = 1000          # messages shown on All boards

function New-Connection ($R, $Runner) { @{ Remote = $R; Runner = $Runner; Name = Get-RemoteTitle $R; Dir = Get-ConnectFolder $R } }
# The server this computer is connected to now, or $null
function Get-ConnectedRemote { if ($script:conn -and (Get-BoardStatus $script:conn)[0] -in 'on', 'lost') { $script:conn.Remote } else { $null } }
# The connection to that server, with a window or without, or $null
function Get-ConnectionTo ([string]$Name) { if ($script:conn -and $script:conn.Remote.Name -eq $Name) { $script:conn } else { $script:links[$Name] } }
# @('on', 'lost', 'connecting', 'refused' or 'off'; what to show)
function Get-BoardStatus ($B) {
    if (-not $B.Remote) { return $(if (Test-HostOn) { @('on', 'Hosting is on. Every device that connects sees these messages.') } else { @('off', 'Hosting is off: start it to leave messages.') }) }
    $s = Read-JsonFile (Join-Path $B.Dir 'state.json')
    if (-not $B.Runner.Running -and $s.State -ne 'refused') { return @('off', 'Not connected any more.') }
    $what = if ($s.State) { [string]$s.State } else { 'connecting' }
    @($what, $(if ($what -eq 'on') { "Connected to $($B.Name)" } elseif ($what -eq 'connecting') { "Connecting to $($B.Name)..." } elseif ($s.Why) { [string]$s.Why } else { 'Not connected.' }))
}
# How a device is shown in a list: here, or since when it is gone
function Get-DeviceLine ($D, [string]$Me, [bool]$On) {
    if ($D.Now -and $On) { return "$($D.Name)$(if ($Me -and $D.Name -eq $Me) { ', this computer' })" }
    if ($D.Seen) { "$($D.Name): left $(Get-BoardClock $D.Seen)" } else { [string]$D.Name }
}
function Get-DeviceGem ($D, [bool]$On) { if (-not $On) { -1 } elseif ($D.Now) { 1 } else { 0 } }

# ------------------------------------------------------------------ starting and ending connections
# Starts staying connected to a server. An earlier connection to it that is still saying goodbye ends first: they use the same files
function Start-Connection ($R, $Envs) {
    $old = $script:ending[$R.Name]; $script:ending.Remove($R.Name)
    if ($old -and $old.Running) { $old.Kill() }
    try { Remove-Folder (Get-ConnectFolder $R) } catch { $null = $_ }
    $run = New-Object RomGuiRunner; $run.Guard = $true
    foreach ($k in $Envs.Keys) { [Environment]::SetEnvironmentVariable($k, $Envs[$k], 'Process') }
    try { $run.Start($PS51, ((@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), 'Connect', $R.Name, '-StdinGuard') | ForEach-Object { ConvertTo-Arg $_ }) -join ' ')) }
    finally { foreach ($k in $Envs.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
    $run
}
function Stop-Connections ($Gone) {
    foreach ($c in @($Gone | Where-Object { $_ })) { Clear-RefusedPassword $c; $script:ending[$c.Remote.Name] = $c.Runner; $c.Runner.EndLater(8000) }
}
# The password a server refused is asked for again the next time
function Clear-RefusedPassword ($C) { if ($C -and (Get-BoardStatus $C)[0] -eq 'refused') { Clear-RemotePasswords $C.Remote.Name } }
function Get-BoardWindows { foreach ($w in $script:conn, $script:hostBoard, $script:boardsWin) { if ($w -and -not $w.Form.IsDisposed) { $w } } }
# A window with the boards was closed. The connections without a window end with the last one, or when it showed all of them
function Close-Links ([bool]$EndAll) {
    if (-not $script:links.Count -or -not ($EndAll -or -not @(Get-BoardWindows).Count)) { return }
    $gone = @($script:links.Values); $script:links = [ordered]@{}
    Stop-Connections $gone; foreach ($c in $gone) { Clear-RemotePasswords $c.Remote.Name }
}
# When the program closes: all of them, at the same time
function Stop-AllConnections {
    $all = @(@($script:conn) + @($script:links.Values) | Where-Object { $_ } | ForEach-Object { $_.Runner }) + @($script:ending.Values | Where-Object { $_.Running })
    $script:conn = $null; $script:links = [ordered]@{}
    foreach ($r in $all) { $r.EndLater(3000) }
    $until = [DateTime]::UtcNow.AddSeconds(5); while (@($all | Where-Object { $_.Running }).Count -and [DateTime]::UtcNow -lt $until) { Start-Sleep -Milliseconds 50 }
}
# Connects to a server, in its window
function Connect-Remote ($R) {
    $old = $script:conn
    if ($old -and $old.Remote.Name -eq $R.Name -and $old.Runner.Running) { Show-BoardTab $old $false; return $true }
    $link = $script:links[$R.Name]   # (connected already, without a window)
    if (-not $link -or -not $link.Runner.Running) {
        Clear-RefusedPassword $(if ($link) { $link } elseif ($old -and $old.Remote.Name -eq $R.Name) { $old })
        $envs = Get-RemoteEnv @($R); if ($null -eq $envs) { return $false }
        $link = New-Connection $R (Start-Connection $R $envs)
    }
    if ($old) {
        $old.Kept = $true   # (closed here, not by the user)
        if ($script:links.Count -and $old.Runner.Running -and $old.Remote.Name -ne $R.Name) { $script:links[$old.Remote.Name] = New-Connection $old.Remote $old.Runner }   # (connected to all: it stays connected, without its window)
        elseif ($old.Runner -ne $link.Runner -and $old.Remote.Name -ne $R.Name) { Stop-Connections @($old) }
    }
    $script:links.Remove($R.Name)
    $chkAutoPush.Checked = [bool]$R.AutoPush; $script:pushFor = ''
    $script:conn = New-BoardWindow $R $link.Runner
    if ($old) { $old.Form.Close() }
    Show-Connection
    $true
}
# Connects to every paired ROM tools host, and shows their boards together
function Connect-AllRemotes {
    if ($script:joining) { return }
    $hosts = @(Read-RemoteList | Where-Object { $_.ToolsHost })
    if (-not $hosts.Count) { [void][Windows.Forms.MessageBox]::Show('There is no computer to connect to yet: add one that hosts with these tools first (Add...).', 'Connect to all'); return }
    if (-not @(Get-BoardWindows).Count) { if (Test-HostOn) { Show-HostBoard } else { $script:boardsWin = New-BoardsWindow } }
    Show-BoardTab @(Get-BoardWindows)[0] $true
    $todo = @($hosts | Where-Object { $c = Get-ConnectionTo $_.Name
        -not (Get-NotReady $_ (Test-RemoteKnown $_) $false) -and (-not (Test-NeedsPairing $_) -or $script:remotePasswords.ContainsKey($_.Name.ToLower())) -and -not ($c -and $c.Runner.Running) })
    if (-not $todo.Count) { return }
    $script:joining = $true
    $script:joinLook = @(Start-Look $todo -OnlyWhere)   # (a name that can't be found takes seconds)
    $t = New-Object Windows.Forms.Timer; $t.Interval = 100
    $t.Add_Tick({
        if (-not (Test-LookDone $script:joinLook)) { return }
        $this.Stop(); $this.Dispose()
        $outside = @($script:joinLook | Where-Object { $_.Outside } | ForEach-Object { $_.Name })
        try {
            foreach ($r in @($script:joinLook | ForEach-Object { $_.Remote })) {
                if (-not @(Get-BoardWindows).Count) { break }   # (closed meanwhile)
                if ((Test-NeedsPairing $r) -and $outside -contains $r.Name) { continue }
                $c = Get-ConnectionTo $r.Name
                if ($c -and $c.Runner.Running) { continue }
                Clear-RefusedPassword $c
                $envs = Get-RemoteEnv @($r) $outside
                if ($null -eq $envs) { continue }   # (no password given: not this one)
                if ($c -and $c -eq $script:conn) { $c.Runner = Start-Connection $r $envs; continue }   # (the server of the open window, which had stopped)
                $script:links[$r.Name] = New-Connection $r (Start-Connection $r $envs)
            }
        } finally { $script:joining = $false }
        Close-Links $false
    })
    $t.Start()
}

# ------------------------------------------------------------------ messages as rich text
# Plain text as it goes inside rich text
function ConvertTo-Rtf ([string]$Text) {
    if ($Text -notmatch '[^\x20-\x7e]|[\\{}]') { return $Text }
    [regex]::Replace(($Text -replace '([\\{}])', '\$1' -replace "`r?`n", '\line '), '[^\x20-\x7e]', { param($c) $n = [int][char]$c.Value; '\u' + $(if ($n -gt 32767) { $n - 65536 } else { $n }) + '?' })
}
# (written as one piece of rich text: adding hundreds of messages bit by bit takes seconds)
function New-BoardText {
    $sb = New-Object Text.StringBuilder; $colors = @($Theme.Gold, $Theme.Muted, $Theme.Text, $Theme.Info, $Theme.Direct | ForEach-Object { "\red$($_.R)\green$($_.G)\blue$($_.B);" }) -join ''
    [void]$sb.Append("{\rtf1\ansi\deff0{\fonttbl{\f0 $($font.Name);}}{\colortbl;$colors}\f0\fs$([int]($font.SizeInPoints * 2)) ")
    @{ Text = $sb; Length = 0 }
}
# One message: the board's name on All boards, who and to whom, when, and what. A direct one has a colour of its own
function Add-BoardText ($T, [string]$Board, [string]$Who, [string]$When, [string]$Text, [bool]$Direct) {
    $a, $b = $(if ($Direct) { 5, 5 } else { 1, 3 }); $board_ = $(if ($Board) { "[$Board] " })
    if ($board_) { [void]$T.Text.Append('\cf4\b ').Append((ConvertTo-Rtf $board_)) }
    [void]$T.Text.Append("\cf$a\b ").Append((ConvertTo-Rtf $Who)).Append('\b0\cf2    ').Append((ConvertTo-Rtf $When)).Append("\par\cf$b ").Append((ConvertTo-Rtf $Text)).Append('\par\par ')
    $T.Length += $board_.Length + $Who.Length + 3 + $When.Length + 1 + $Text.Length + 2
}
# Shows it. Reading back: stay there; at the newest message, or with one of your own on its way: follow
function Show-BoardText ($R, $T, [bool]$Follow) {
    $top = [RomGuiRunner]::TopLine($R.Handle); $atEnd = $R.GetPositionFromCharIndex($R.TextLength).Y -le $R.ClientSize.Height
    [RomGuiRunner]::Redraw($R.Handle, $false); $R.Rtf = $T.Text.Append('}').ToString()
    if ($atEnd -or $Follow) { $R.SelectionStart = $R.TextLength; $R.ScrollToCaret() }
    else { $R.SelectionStart = 0; [RomGuiRunner]::ScrollLines($R.Handle, $top - [RomGuiRunner]::TopLine($R.Handle)) }
    [RomGuiRunner]::Redraw($R.Handle, $true); $R.Invalidate()
}
function New-BoardList ($Parent, [int]$X, [int]$Y, [int]$W, [int]$H) {
    $l = New-Object Windows.Forms.RichTextBox; $l.Location = New-Object Drawing.Point($X, $Y); $l.Size = New-Object Drawing.Size($W, $H); $l.Anchor = 'Top, Bottom, Left, Right'
    $l.ReadOnly = $true; $l.DetectUrls = $false; $l.BorderStyle = 'FixedSingle'; $l.BackColor = $Theme.Input; $l.ForeColor = $Theme.Text; $Parent.Controls.Add($l); $l
}
function New-BoardCombo ($Parent, [string]$First, [int]$X, [int]$Y, [int]$W) {
    $c = New-Object Windows.Forms.ComboBox; $c.DropDownStyle = 'DropDownList'; $c.Location = New-Object Drawing.Point($X, $Y); $c.Width = $W; $c.Anchor = 'Bottom, Left'
    [void]$c.Items.Add($First); $c.SelectedIndex = 0; $Parent.Controls.Add($c); $c
}
# Shows these choices in a combo, with this one picked
function Set-BoardCombo ($C, [string[]]$All, [string]$Pick) {
    if ($Pick -and $All -notcontains $Pick) { $All += $Pick }   # (one that is gone from the board stays picked: never everybody instead)
    if (($All -join '|') -cne (@($C.Items) -join '|')) { $C.Items.Clear(); $C.Items.AddRange([object[]]$All) }
    $i = [Math]::Max(0, [Array]::IndexOf($All, $Pick)); if ($C.SelectedIndex -ne $i) { $C.SelectedIndex = $i }
}

# ------------------------------------------------------------------ the connection window
# A window for boards: $b.Pages holds one panel, or two with buttons to turn them
function New-BoardForm ([string]$Title) {
    $f = New-Object Windows.Forms.Form; $f.Font = $font; $f.Icon = $form.Icon; $f.BackColor = $Theme.Surface; $f.Text = $Title   # (not tied to the main window: it can go behind it, or to another screen)
    $f.StartPosition = 'Manual'; $f.Location = New-Object Drawing.Point(($form.Left + 60), [Math]::Max(0, $form.Top + 60)); $f.ClientSize = New-Object Drawing.Size(720, 440)
    $f.MinimumSize = New-Object Drawing.Size((600 + $f.Width - 720), (280 + $f.Height - 440)); $f
}
function New-BoardPage ($F, [int]$Y) {
    $p = New-Object Windows.Forms.Panel; $p.Location = New-Object Drawing.Point(0, $Y); $p.Size = New-Object Drawing.Size(720, (400 - $Y)); $p.Anchor = 'Top, Bottom, Left, Right'; $p.BackColor = $Theme.Surface; $F.Controls.Add($p); $p
}
# $R: the server this computer is connected to, through $Runner (Sync-Remote.ps1 Connect); without: the host's own board
function New-BoardWindow ($R, $Runner) {
    $name = if ($R) { Get-RemoteTitle $R } else { '' }
    $title = $(if ($R) { "Connected to $name" } else { 'Message board (this computer is the server)' })
    $f = New-BoardForm $title
    $dir = if ($R) { Get-ConnectFolder $R } else { Join-Path $BoardBoxes $BoardHere }
    $b = @{ Form = $f; Remote = $R; Runner = $Runner; Name = $name; Dir = $dir; Out = $(if ($R) { Join-Path $dir 'out' } else { $dir }); HasBoard = (-not $R -or [bool]$R.ToolsHost); OnAll = $false; Kept = $false
        Title = $title; Pending = [ordered]@{}; Known = $null; To = ''; Others = @(); Names = @(); Unread = 0; Shown = ''; Said = ''; Push = $null }
    $f.Tag = $b
    $t1 = Add-Button $f $(if ($R) { 'This server' } else { 'This board' }) 12 10 100 26; $t2 = Add-Button $f 'All boards' 118 10 110 26
    $t1.Add_Click({ Show-BoardTab $this.FindForm().Tag $false }); $t2.Add_Click({ Show-BoardTab $this.FindForm().Tag $true })
    $tips.SetToolTip($t2, 'The message boards of all your servers together, by time.')
    $b.Tabs = @($t1, $t2)
    $p = $b.One = New-BoardPage $f 40
    $b.State = Add-Label $p '' 12 8 696 -Bold; $b.State.Size = New-Object Drawing.Size(696, 34); $b.State.Anchor = 'Top, Left, Right'
    $b.Spin = New-Spinner $p 14 10
    $b.Leave = Add-Button $f $(if ($R) { 'Disconnect' } else { 'Close' }) 596 404 112 28; $b.Leave.Anchor = 'Bottom, Right'; $b.Leave.Add_Click({ $this.FindForm().Close() })
    if ($R) {
        $b.Push = Add-Check $f 'Auto push to it when a run ends (asks first)' 12 407 $chkAutoPush.Checked '' 400
        $b.Push.Add_Click({ $chkAutoPush.Checked = $this.Checked; Save-AutoPush })
    } else {
        $b.Push = Add-Button $f 'Kick...' 12 404 90 28   # (on its own tab only, like the tick box)
        $b.Push.Add_Click({ $w = $this.FindForm().Tag; $i = $w.Devices.SelectedIndex; Invoke-HostKick $(if ($i -gt 0) { $w.Names[$i] } else { '' }) })
        $tips.SetToolTip($b.Push, 'Disconnects the device picked in the list, now. It keeps its key: after five minutes it can connect again.')
    }
    $b.Push.Anchor = 'Bottom, Left'
    if ($b.HasBoard) {
        $null = (Add-Label $p 'Your devices' 12 46 200 -Bold), (Add-Label $p 'Messages' 222 46 200 -Bold)
        $b.Devices = New-Object RomGemList; $b.Devices.FaintOffline = $true; $b.Devices.Location = New-Object Drawing.Point(12, 66); $b.Devices.Size = New-Object Drawing.Size(200, 254)
        $b.Devices.Anchor = 'Top, Bottom, Left'; $p.Controls.Add($b.Devices)
        $b.List = New-BoardList $p 222 66 486 254
        $toLbl = Add-Label $p 'To:' 12 333 28; $toLbl.Anchor = 'Bottom, Left'
        $b.Pick = New-BoardCombo $p 'Everyone' 42 329 170
        $b.Pick.Add_SelectionChangeCommitted({ $this.FindForm().Tag.To = $(if ($this.SelectedIndex -gt 0) { [string]$this.SelectedItem } else { '' }) })
        $tips.SetToolTip($b.Pick, "Everyone, or one device: a direct message, shown only there and here.`nDouble-click a device in the list to pick it.")
        $b.Text = New-Object Windows.Forms.TextBox; $b.Text.Location = New-Object Drawing.Point(222, 330); $b.Text.Size = New-Object Drawing.Size(364, 23); $b.Text.MaxLength = $BoardMaxText; $b.Text.Anchor = 'Bottom, Left, Right'; $p.Controls.Add($b.Text)
        $b.Devices.Add_MouseDoubleClick({
            $w = $this.FindForm().Tag; $i = $this.IndexFromPoint($_.Location)
            if ($i -ge 0 -and $i -lt $w.Names.Count -and $w.Others -contains $w.Names[$i]) { $w.To = $w.Names[$i]; Set-BoardCombo $w.Pick (@('Everyone') + $w.Others) $w.To; [void]$w.Text.Focus() }
        })
        $b.Go = Add-Button $p 'Leave message' 596 328 112 26; $b.Go.Tag = 'primary'; $b.Go.Anchor = 'Bottom, Right'
        $b.Go.Add_Click({ Send-BoardText $this.FindForm().Tag })
        $b.Text.Add_KeyDown({ if ($_.KeyCode -eq 'Return') { $_.SuppressKeyPress = $true; Send-BoardText $this.FindForm().Tag } })
    } else {
        $l = Add-Label $p ('This server is not a ROM tools host, so it has no list of devices and no message board. You are connected to it: ' +
            'push and pull from the Servers tab, or tick auto push here.') 12 48 696
        $l.Size = New-Object Drawing.Size(696, 60); $l.Anchor = 'Top, Left, Right'
    }
    $b.All = New-AllBoards $f 40 $(if ($R) { [string]$R.Name } else { '' })
    Set-Dark $f
    $b.Timer = New-Object Windows.Forms.Timer; $b.Timer.Interval = 500; $b.Timer.Tag = $b
    $b.Timer.Add_Tick({ Update-BoardWindow $this.Tag })
    $f.Add_Activated({ $b = $this.Tag; if ($b.Unread) { $b.Unread = 0; Show-BoardNames $b } })
    $f.Add_FormClosed({
        $b = $this.Tag; $b.Timer.Stop(); $b.Timer.Dispose()
        if ($b.Kept) { return }   # (another server's window takes its place)
        if ($b.Remote) {
            Stop-Connections @($b); Clear-RemotePasswords $b.Remote.Name
            if ($script:conn -eq $b) { $script:conn = $null; Show-Connection }
        } else { $script:hostBoard = $null }
        Close-Links $b.OnAll
    })
    Show-BoardTab $b $false
    $b.Timer.Start()
    $b
}
# Shows one of its two tabs, and the window
function Show-BoardTab ($B, [bool]$OnAll) {
    if ($B.Tabs) {
        $B.OnAll = $OnAll
        for ($i = 0; $i -lt 2; $i++) { $on = $i -eq [int]$OnAll; $B.Tabs[$i].BackColor = $(if ($on) { $Theme.Border } else { $Theme.Input }); $B.Tabs[$i].ForeColor = $(if ($on) { $Theme.Gold } else { $Theme.Text }) }
        $B.One.Visible = -not $OnAll; $B.All.Page.Visible = $OnAll; $B.Push.Visible = -not $OnAll
        Show-BoardNames $B
    }
    if (-not $B.Form.Visible) { $B.Form.Show() }
    if ($B.Form.WindowState -eq 'Minimized') { $B.Form.WindowState = 'Normal' }
    $B.Form.Activate()
    $box = $(if ($OnAll) { $B.All.Text } else { $B.Text }); if ($box) { [void]$box.Focus() }
}
# The titles of the tabs and the window, with what is not read yet
function Show-BoardNames ($B) {
    $n = $B.All.Unread; $set = { param($C, $T) if ($C.Text -cne $T) { $C.Text = $T } }
    & $set $B.Tabs[1] $(if ($n) { "All boards ($n)" } else { 'All boards' })
    & $set $B.Leave $(if ($B.OnAll -and ($B.Remote -or $script:links.Count)) { 'Disconnect all' } elseif ($B.Remote) { 'Disconnect' } else { 'Close' })
    & $set $B.Form "$(if ($B.Unread + $n) { "($($B.Unread + $n)) " })$($B.Title)"
}
function Send-BoardText ($B) {
    if (-not $B.Go.Enabled) { return }
    $t = Get-CleanMessage $B.Text.Text
    if (-not $t) { return }
    if ($B.To -and -not $B.Others.Count) {   # (it would show it to everybody)
        [void][Windows.Forms.MessageBox]::Show('This server does not know direct messages. Update its ROM tools, or pick Everyone.', 'Message board'); return
    }
    $B.Pending[(Add-Message $B.Out $t $B.To)] = @($t, $B.To); $B.Text.Text = ''
    Update-BoardWindow $B
}
function Update-BoardWindow ($B) {
    if ($B.Form.IsDisposed) { return }
    if ($B.Runner) { $l = $null; while ($B.Runner.Lines.TryDequeue([ref]$l)) { $null = $l } }
    $s = Get-BoardStatus $B
    if ("$s" -cne $B.Said) {
        $wait = $B.Remote -and $s[0] -eq 'connecting'; $B.Spin.On = $wait; $B.State.Left = $(if ($wait) { 32 } else { 12 })
        $B.Said = "$s"; $B.State.Text = $s[1]; $B.State.ForeColor = $(if ($s[0] -eq 'on') { $Theme.Good } elseif ($s[0] -eq 'refused') { $Theme.Danger } else { $Theme.Muted })
        if ($B.HasBoard) { Set-ButtonOn $B.Go ($s[0] -in 'on', 'connecting', 'lost') }
        if ($B.Remote) { Show-Connection }
    }
    if ($B.HasBoard) { Show-Board $B $s[0] }
    Update-AllBoards $B.All ($B.OnAll -and [Windows.Forms.Form]::ActiveForm -eq $B.Form)
    Show-BoardNames $B
}
function Show-Board ($B, [string]$What) {
    $x = Read-JsonFile (Join-Path $B.Dir 'board.json')
    if (-not $x) { return }
    $msgs = @(Get-SortedMessages $x.Messages); $ids = @{}; foreach ($m in $msgs) { $ids[[string]$m.Id] = $true }
    foreach ($i in @($B.Pending.Keys)) { if ($ids.ContainsKey($i)) { $B.Pending.Remove($i) } }
    $view = (ConvertTo-Json -InputObject $x -Depth 5 -Compress) + ($B.Pending.Keys -join ',') + $What
    if ($view -ceq $B.Shown) { return }
    $B.Shown = $view; $on = $What -eq 'on'; $was = $(if ($B.Devices.SelectedIndex -ge 0) { $B.Names[$B.Devices.SelectedIndex] })
    $all = @($x.Devices | Where-Object { $_ })
    $B.Names = @("$($x.Host) (server)") + @($all | ForEach-Object { [string]$_.Name })
    $B.Others = @(if ($x.Direct) { Get-BoardOthers $x })
    if (-not $B.Pick.DroppedDown) { Set-BoardCombo $B.Pick (@('Everyone') + $B.Others) $B.To } else { $B.Shown = '' }   # (open: the next look)
    $B.Devices.BeginUpdate(); $B.Devices.Items.Clear()
    [void]$B.Devices.Items.Add("$($x.Host) (server)$(if (-not $B.Remote) { ', this computer' })")
    foreach ($d in $all) { [void]$B.Devices.Items.Add((Get-DeviceLine $d $(if ($B.Remote) { $x.You }) $on)) }
    if ($was -and $B.Names -contains $was) { $B.Devices.SelectedIndex = [Array]::IndexOf($B.Names, $was) }   # (what was picked stays picked)
    $B.Devices.EndUpdate()
    $B.Devices.Gems = [int[]](@([int]$on) + @($all | ForEach-Object { Get-DeviceGem $_ $on }))
    $new = 0; if ($null -ne $B.Known) { foreach ($i in $ids.Keys) { if (-not $B.Known.ContainsKey($i)) { $new++ } } }
    $first = $null -eq $B.Known; $B.Known = $ids
    $t = New-BoardText; $me = $(if ($x.You) { [string]$x.You } else { "$($x.Host) (server)" })
    foreach ($m in $msgs) { Add-BoardText $t '' (Get-Headline $m $me) (Get-BoardClock $m.Time) $m.Text ([bool]$m.To) }
    foreach ($p in $B.Pending.Values) { Add-BoardText $t '' $(if ($p[1]) { "You to $($p[1])$BoardDirect" } else { 'You' }) 'Sending...' $p[0] ([bool]$p[1]) }
    if (-not $msgs.Count -and -not $B.Pending.Count) { [void]$t.Text.Append('\cf2 No messages yet. What you leave here can be read from this server and all your devices, also later.') }
    Show-BoardText $B.List $t ($first -or $B.Pending.Count)
    if ($new -and [Windows.Forms.Form]::ActiveForm -ne $B.Form) { $B.Unread += $new }
}

# ------------------------------------------------------------------ the boards of all your servers in one list
# Each message stays on its own board; they are only shown together here, so no device sees a message from a server it isn't
# paired with. $Own: the board the window shows on its other tab, whose new messages that one counts ('': this computer's own)
function New-AllBoards ($F, [int]$Y, $Own) {
    $p = New-BoardPage $F $Y
    $a = @{ Page = $p; Own = $Own; Shown = $null; Pending = [ordered]@{}; Known = @{}; Unread = 0; At = $null; To = ''; Cache = @{}; Src = @(); Rows = @(); Lines = @(); Keys = @() }   # At: the board to write on
    $a.State = Add-Label $p '' 12 8 560 -Bold; $a.State.Size = New-Object Drawing.Size(560, 34); $a.State.Anchor = 'Top, Left, Right'
    $a.Join = Add-Button $p 'Connect to all' 588 6 120 28; $a.Join.Anchor = 'Top, Right'; $a.Join.Add_Click({ Connect-AllRemotes })
    $tips.SetToolTip($a.Join, "Connects to every ROM tools host this computer is paired with, without pushing or pulling anything.`nOne that is off is tried again until it answers. Closing the window disconnects.")
    $null = (Add-Label $p 'Servers and devices' 12 46 200 -Bold), (Add-Label $p 'Messages of all boards' 242 46 300 -Bold)
    $a.Devices = New-Object RomGemList; $a.Devices.Location = New-Object Drawing.Point(12, 66); $a.Devices.Size = New-Object Drawing.Size(220, (294 - $Y)); $a.Devices.Anchor = 'Top, Bottom, Left'
    $a.Devices.FaintOffline = $true; $a.Devices.HeadColor = $Theme.Gold; $p.Controls.Add($a.Devices)
    $a.Devices.Add_MouseDoubleClick({
        $a = $this.FindForm().Tag.All; $i = $this.IndexFromPoint($_.Location)
        if ($i -ge 0 -and $i -lt $a.Rows.Count) { Set-BoardTo $a $a.Rows[$i][0] $a.Rows[$i][1] }   # a server's own line: its whole board
    })
    $a.List = New-BoardList $p 242 66 466 (294 - $Y); $a.List.Cursor = 'Arrow'
    $a.List.Add_MouseUp({ if ($_.Button -eq 'Left') { Set-BoardAnswer $this.FindForm().Tag.All $_.Location } })
    $low = 369 - $Y
    $toLbl = Add-Label $p 'To:' 12 ($low + 4) 28; $toLbl.Anchor = 'Bottom, Left'
    $a.Board = New-BoardCombo $p 'Pick a board' 42 $low 140; $a.Pick = New-BoardCombo $p 'Everyone' 188 $low 140
    $a.Board.Add_SelectionChangeCommitted({ $a = $this.FindForm().Tag.All; if ($this.SelectedIndex -lt $a.Keys.Count) { Set-BoardTo $a $a.Keys[$this.SelectedIndex] '' } })
    $a.Pick.Add_SelectionChangeCommitted({ $this.FindForm().Tag.All.To = $(if ($this.SelectedIndex -gt 0) { [string]$this.SelectedItem } else { '' }) })
    $tips.SetToolTip($a.Board, 'The board the message goes to. Click a message to answer on its board.')
    $tips.SetToolTip($a.Pick, "Everyone on that board, or one device: a direct message, shown only there and here.`nDouble-click a device in the list to pick it.")
    $a.Text = New-Object Windows.Forms.TextBox; $a.Text.Location = New-Object Drawing.Point(336, ($low + 1)); $a.Text.Size = New-Object Drawing.Size(250, 23); $a.Text.MaxLength = $BoardMaxText; $a.Text.Anchor = 'Bottom, Left, Right'; $p.Controls.Add($a.Text)
    $a.Go = Add-Button $p 'Leave message' 596 ($low - 1) 112 26; $a.Go.Tag = 'primary'; $a.Go.Anchor = 'Bottom, Right'
    $a.Go.Add_Click({ Send-AllBoardsText $this.FindForm().Tag.All })
    $a.Text.Add_KeyDown({ if ($_.KeyCode -eq 'Return') { $_.SuppressKeyPress = $true; Send-AllBoardsText $this.FindForm().Tag.All } })
    $a
}
# A board's file, read again only when it changed: @{ Stamp; Data }
function Read-Board ($A, [string]$Folder) {
    $i = New-Object IO.FileInfo (Join-Path $Folder 'board.json')
    if (-not $i.Exists) { return @{ Stamp = ''; Data = $null } }
    $stamp = "$($i.LastWriteTimeUtc.Ticks) $($i.Length)"; $was = $A.Cache[$Folder]
    if (-not $was -or $was.Stamp -ne $stamp) {
        $d = Read-JsonFile $i.FullName; if (-not $d) { return $(if ($was) { $was } else { @{ Stamp = ''; Data = $null } }) }   # (being written: the next look)
        $was = $A.Cache[$Folder] = @{ Stamp = $stamp; Data = $d }
    }
    $was
}
# The boards, this computer's own first while it hosts: @{ Key; Name; State; Why; Board; Stamp; Out }
function Get-BoardSources ($A) {
    $out = @(
        if (Test-HostOn) {
            $d = Join-Path $BoardBoxes $BoardHere; $x = Read-Board $A $d
            @{ Key = ''; Name = $(if ($x.Data.Host) { [string]$x.Data.Host } else { 'This computer' }); State = 'on'; Why = ''; Board = $x.Data; Stamp = $x.Stamp; Out = $d }
        }
        foreach ($r in @(Read-RemoteList | Where-Object { $_.ToolsHost })) {
            $c = Get-ConnectionTo $r.Name; $name = Get-RemoteTitle $r
            if ($c) {
                if ($c -ne $script:conn) { $l = $null; while ($c.Runner.Lines.TryDequeue([ref]$l)) { $null = $l } }
                $d = Get-ConnectFolder $r; $s = Get-BoardStatus $c; $x = Read-Board $A $d
                @{ Key = [string]$r.Name; Name = $name; State = $s[0]; Why = $s[1]; Board = $x.Data; Stamp = $x.Stamp; Out = (Join-Path $d 'out') }
            } else {
                $why = Get-NotReady $r (Test-RemoteKnown $r) $false; if (-not $why -and (Test-NeedsPairing $r)) { $why = 'not paired yet' }
                @{ Key = [string]$r.Name; Name = $name; State = 'off'; Why = $why; Board = $null; Stamp = ''; Out = '' }
            }
        })
    $names = @($out | ForEach-Object { $_.Name })
    foreach ($s in $out) { if (@($names | Where-Object { $_ -eq $s.Name }).Count -gt 1) { $s.Name += " ($(if ($s.Key) { $s.Key } else { 'this computer' }))" }; $s }   # (two that are called the same)
}
function Get-BoardSource ($A, $Key) { if ($null -ne $Key) { $A.Src | Where-Object { $_.Key -ceq $Key } | Select-Object -First 1 } }
function Get-BoardMe ($X) { if ($X.You) { [string]$X.You } else { "$($X.Host) (server)" } }
# Looks for news. $Seen: this tab is what the user is looking at
function Update-AllBoards ($A, [bool]$Seen) {
    $A.Src = $src = @(Get-BoardSources $A)
    foreach ($s in $src) {
        if (-not $s.Board) { continue }
        $was = $A.Known[$s.Key]
        if ($was -and $was.Stamp -eq $s.Stamp) { continue }
        $ids = @{}; $me = Get-BoardMe $s.Board
        foreach ($m in @($s.Board.Messages | Where-Object { $_ -and $_.Id })) {
            $ids[[string]$m.Id] = $true; if ($A.Pending.Contains([string]$m.Id)) { $A.Pending.Remove([string]$m.Id) }
            if ($was -and $s.Key -cne $A.Own -and -not $was.Ids.ContainsKey([string]$m.Id) -and $m.From -ne $me) { $A.Unread++ }
        }
        $A.Known[$s.Key] = @{ Stamp = $s.Stamp; Ids = $ids }
    }
    if ($Seen) { $A.Unread = 0 }
    $view = (@($src | ForEach-Object { "$($_.Key)|$($_.Name)|$($_.State)|$($_.Why)|$($_.Stamp)" }) -join "`n") + "`n$($A.Pending.Keys -join ',')$($script:joining)"
    if ($view -cne $A.Shown) {
        $first = $null -eq $A.Shown; $A.Shown = $view
        if ($A.Board.DroppedDown -or $A.Pick.DroppedDown) { $A.Shown = '' }   # (open: the next look)
        Show-AllBoards $A $first
    }
    $at = Get-BoardSource $A $A.At
    Set-ButtonOn $A.Go ([bool]($at -and $at.State -in 'on', 'connecting', 'lost'))
}
function Show-AllBoards ($A, [bool]$First) {
    $src = $A.Src; $away = @($src | Where-Object { $_.Key }); $on = @($away | Where-Object { $_.State -eq 'on' }).Count
    $text = $(if ($script:joining) { 'Connecting to your servers...' } elseif ($away.Count) { "Connected to $on of $($away.Count) server$(if ($away.Count -ne 1) { 's' })" } else { 'No ROM tools hosts saved yet (Servers tab, Add...)' })
    foreach ($s in $away) { if ($s.State -eq 'refused') { $text += "`n$($s.Name): $($s.Why)" } }
    $A.State.Text = $text; $A.State.ForeColor = $(if ($on) { $Theme.Good } else { $Theme.Muted })
    Set-ButtonOn $A.Join (-not $script:joining -and @($away | Where-Object { $_.State -in 'off', 'refused' -and $_.Why -cnotlike 'not *' }).Count)
    if ($null -eq $A.At -and $src.Count -eq 1 -and $src[0].State -eq 'on' -and -not $script:joining) { $A.At = $src[0].Key }   # (the only board there is)
    Show-BoardMenus $A
    $lb = $A.Devices; $top = $lb.TopIndex; $gems = New-Object Collections.Generic.List[int]; $heads = New-Object Collections.Generic.List[bool]; $rows = New-Object Collections.ArrayList
    $lb.BeginUpdate(); $lb.Items.Clear()
    foreach ($s in $src) {
        $up = $s.State -eq 'on'
        $how = $(if (-not $s.Key) { 'this computer' } elseif (-not $up) { if ($s.Why -clike 'not *') { $s.Why } else { @{ connecting = 'connecting...'; lost = 'not reached, trying again'; refused = 'login refused'; off = 'not connected' }[$s.State] } })
        [void]$lb.Items.Add("$($s.Name)$(if ($how) { " ($how)" })"); $heads.Add($up); [void]$rows.Add(@($s.Key, ''))
        $gems.Add($(if ($up) { 1 } elseif ($s.State -in 'connecting', 'off') { -1 } else { 0 }))
        if ($up) { foreach ($d in @($s.Board.Devices | Where-Object { $_ })) { [void]$lb.Items.Add("    $(Get-DeviceLine $d $s.Board.You $true)"); $heads.Add($false); $gems.Add((Get-DeviceGem $d $true)); [void]$rows.Add(@($s.Key, [string]$d.Name)) } }
    }
    if ($top -ge 0 -and $top -lt $lb.Items.Count) { $lb.TopIndex = $top }
    $lb.EndUpdate(); $A.Rows = $rows; $lb.Heads = $heads.ToArray(); $lb.Gems = $gems.ToArray()
    $n = 0; $i = 0
    $every = @(foreach ($s in $src) { if ($s.Board) { $me = Get-BoardMe $s.Board; foreach ($m in @($s.Board.Messages | Where-Object { $_ -and $_.Id })) { [pscustomobject]@{ At = Get-Exact $m; I = $i; N = $n++; M = $m; S = $s; Me = $me } } }; $i++ })
    $every = @($every | Sort-Object At, I, N | Select-Object -Last $BoardNewest)
    $t = New-BoardText; $lines = New-Object Collections.ArrayList
    foreach ($e in $every) { [void]$lines.Add(@($t.Length, $e.S.Key, $e.M)); Add-BoardText $t $e.S.Name (Get-Headline $e.M $e.Me) (Get-BoardClock $e.M.Time) $e.M.Text ([bool]$e.M.To) }
    foreach ($p in $A.Pending.Values) {   # (@(board, text, to))
        $s = Get-BoardSource $A $p[0]
        Add-BoardText $t $(if ($s) { $s.Name } else { $p[0] }) $(if ($p[2]) { "You to $($p[2])$BoardDirect" } else { 'You' }) $(if ($s -and $s.State -eq 'on') { 'Sending...' } else { 'Waiting for the connection...' }) $p[1] ([bool]$p[2])
    }
    if (-not $every.Count -and -not $A.Pending.Count) { [void]$t.Text.Append('\cf2 No messages yet. The boards of all servers you are connected to are shown together here.') }
    $A.Lines = $lines
    Show-BoardText $A.List $t ($First -or $A.Pending.Count)
}
function Show-BoardMenus ($A) {
    $at = Get-BoardSource $A $A.At
    if ($null -ne $A.At -and -not $at) { $A.At = $null; $A.To = '' }   # (hosting stopped, or the server was removed: never another board instead)
    if ($A.Board.DroppedDown -or $A.Pick.DroppedDown) { return }
    $can = @($A.Src | Where-Object { $_.State -in 'on', 'lost', 'connecting' -or ($at -and $_.Key -ceq $at.Key) })
    $A.Keys = @(if (-not $at) { $null }) + @($can | ForEach-Object { $_.Key })
    Set-BoardCombo $A.Board (@(if (-not $at) { 'Pick a board' }) + @($can | ForEach-Object { $_.Name })) $(if ($at) { $at.Name } else { 'Pick a board' })
    Set-BoardCombo $A.Pick (@('Everyone') + @(Get-BoardCan $A)) $A.To
}
# The devices a direct message can go to, on the board that is picked
function Get-BoardCan ($A) { $at = Get-BoardSource $A $A.At; if ($at -and $at.Board.Direct) { Get-BoardOthers $at.Board } }
function Set-BoardTo ($A, $Key, [string]$To) {
    if ($null -eq $Key) { return }
    $A.At = $Key; $A.To = $(if ($To -and @(Get-BoardCan $A) -contains $To) { $To } else { '' })
    Show-BoardMenus $A
    $at = Get-BoardSource $A $A.At; Set-ButtonOn $A.Go ([bool]($at -and $at.State -in 'on', 'connecting', 'lost'))
    [void]$A.Text.Focus()
}
# A click on a message: what is written next goes to its board, and to the same device when it was a direct one
function Set-BoardAnswer ($A, $Point) {
    if ($A.List.SelectionLength -or -not $A.Lines.Count) { return }
    $at = $A.List.GetCharIndexFromPosition($Point); $line = $null
    foreach ($l in $A.Lines) { if ($l[0] -le $at) { $line = $l } else { break } }
    if (-not $line) { return }
    $s = Get-BoardSource $A $line[1]; $m = $line[2]; if (-not $s) { return }
    $other = $(if (-not $m.To) { '' } elseif ($m.From -eq (Get-BoardMe $s.Board)) { [string]$m.To } else { [string]$m.From })
    Set-BoardTo $A $line[1] $other
    if ($other -and $A.To -ne $other) { $A.To = $other; Show-BoardMenus $A }   # (it was only between two: don't answer everybody by accident)
}
function Send-AllBoardsText ($A) {
    $at = Get-BoardSource $A $A.At; $t = Get-CleanMessage $A.Text.Text
    if (-not $t -or -not $at -or -not $A.Go.Enabled) { return }
    if ($A.To -and -not $at.Board.Direct) {   # (it would show it to everybody)
        [void][Windows.Forms.MessageBox]::Show('That server does not know direct messages. Update its ROM tools, or pick Everyone.', 'All boards'); return
    }
    $A.Pending[(Add-Message $at.Out $t $A.To)] = @($A.At, $t, $A.To); $A.Text.Text = ''
    Update-AllBoards $A $true
}
# All boards in a window of its own: when this computer is not connected through a window already, and doesn't host
function New-BoardsWindow {
    $f = New-BoardForm 'All boards'
    $b = @{ Form = $f; Title = 'All boards'; Tabs = $null }; $f.Tag = $b
    $b.All = New-AllBoards $f 0 $null
    $x = Add-Button $f 'Disconnect all' 596 404 112 28; $x.Anchor = 'Bottom, Right'; $x.Add_Click({ $this.FindForm().Close() })
    Set-Dark $f
    $b.Timer = New-Object Windows.Forms.Timer; $b.Timer.Interval = 500; $b.Timer.Tag = $b
    $b.Timer.Add_Tick({
        $b = $this.Tag; if ($b.Form.IsDisposed) { return }
        Update-AllBoards $b.All ([Windows.Forms.Form]::ActiveForm -eq $b.Form)
        $t = "$(if ($b.All.Unread) { "($($b.All.Unread)) " })All boards"; if ($b.Form.Text -cne $t) { $b.Form.Text = $t }
    })
    $f.Add_FormClosed({ $b = $this.Tag; $b.Timer.Stop(); $b.Timer.Dispose(); $script:boardsWin = $null; Close-Links $true })
    $b.Timer.Start()
    $b
}

# ------------------------------------------------------------------ auto push, on the Servers tab and in the connection window
function Show-Connection {
    $r = Get-ConnectedRemote
    $chkAutoPush.AutoCheck = [bool]$r; $chkAutoPush.ForeColor = $(if ($r) { $Theme.Text } else { $Theme.Muted })   # (Windows draws a disabled tick's text smeared on a dark window)
    $chkAutoPush.Text = $(if ($r) { "Auto push to $(Get-RemoteTitle $r) when a run ends (asks first)" } else { 'Auto push to a server when a run ends (connect to it first)' })
    if (-not $r) { $chkAutoPush.Checked = $false }
    elseif (-not $script:pushFor) { $chkAutoPush.Checked = [bool]@(Read-RemoteList | Where-Object { $_.Name -eq $r.Name })[0].AutoPush }
    $script:pushFor = $(if ($r) { $r.Name } else { '' })
    if ($script:conn -and $script:conn.Push) { $script:conn.Push.Checked = $chkAutoPush.Checked; $script:conn.Push.AutoCheck = [bool]$r; $script:conn.Push.ForeColor = $chkAutoPush.ForeColor }
}
# Remembered with the server, for the next time this computer is connected to it
function Save-AutoPush {
    $r = Get-ConnectedRemote; if (-not $r) { return }
    if ($script:conn.Push) { $script:conn.Push.Checked = $chkAutoPush.Checked }
    Write-RemoteList @(Read-RemoteList | ForEach-Object { if ($_.Name -eq $r.Name) { $_.AutoPush = $chkAutoPush.Checked }; $_ })
}
# A run has ended: with auto push ticked, and still connected, pushes what it worked on; never without a yes
function Invoke-PushOffer ([int]$Code, [string[]]$Systems) {
    $r = Get-ConnectedRemote
    if (-not $r -or -not $chkAutoPush.Checked) { return }
    $own = @($r.Systems | Where-Object { $_ })
    $mine = @($Systems | Where-Object { -not $own.Count -or $own -contains $_ })
    if (-not $mine.Count) { return }
    $msg = "$(if ($Code -eq 0) { 'The run is finished.' } else { 'The run finished with problems (see the log).' }) Proceed with auto push to $(Get-RemoteTitle $r)?`n`n" +
           "It sends the games that server doesn't have yet ($(if ($mine.Count -lt 12) { $mine -join ', ' } else { "$($mine.Count) systems" }))."
    if ([Windows.Forms.MessageBox]::Show($msg, 'Auto push', 'YesNo', 'Question') -ne 'Yes') { Add-Log 'Auto push: not now.'; return }
    $envs = Get-RemoteEnv @($r); if ($null -eq $envs) { return }
    Start-ScriptWith 'Sync-Remote.ps1' (@('Push', $r.Name, '-Only', ($mine -join ',')) + @(Get-TargetArg)) "Auto push to $(Get-RemoteTitle $r)" $envs
}
function Show-HostBoard { if ($script:hostBoard) { Show-BoardTab $script:hostBoard $false } else { $script:hostBoard = New-BoardWindow $null $null } }

# ------------------------------------------------------------------ Push to all... and Pull from all...
$AllTexts = @{
    Push = @('Push to all', 'Sends each ticked server the games it doesn''t have yet, one server after the other. Nothing there is overwritten or deleted, and each host decides what it takes: one that is pull only for this computer is skipped.', 'Push now', 'Only show what would be sent')
    Pull = @('Pull from all', 'Fetches the games your collection is missing, for the systems ticked on the Collection tab and as your own rules and regions want them, from each ticked server in turn. A game that came from the first one is not fetched again from the next.', 'Pull now', 'Only show what would be fetched')
}
function Show-AllServers ([string]$Action) {
    $title = $AllTexts[$Action][0]
    if (-not (Get-RcloneFound)) { [void][Windows.Forms.MessageBox]::Show('rclone is needed first: press Get rclone (or install it from rclone.org).', $title); return }
    if (-not @(Read-RemoteList).Count) { [void][Windows.Forms.MessageBox]::Show('There are no servers yet: press Add... first.', $title); return }
    if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', $title); return }
    if (-not $txtTarget.Text.Trim()) { [void][Windows.Forms.MessageBox]::Show('Choose your target folder first (Collection tab).', $title); return }
    $f = New-Object Windows.Forms.Form; $f.Text = $title; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false; $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.Add_Load({ Enable-Resize $this }); $f.ClientSize = New-Object Drawing.Size(520, 330); $f.BackColor = $Theme.Surface
    $l = Add-Label $f $AllTexts[$Action][1] 14 12 492; $l.Size = New-Object Drawing.Size(492, 52)
    $lst = New-Object Windows.Forms.CheckedListBox; $lst.Location = New-Object Drawing.Point(14, 72); $lst.Size = New-Object Drawing.Size(492, 206); $lst.IntegralHeight = $false; $lst.CheckOnClick = $true; $f.Controls.Add($lst)
    $go = Add-Button $f $AllTexts[$Action][2] 14 290 100 28; $go.Tag = 'primary'
    $plan = Add-Button $f $AllTexts[$Action][3] 122 290 210 28
    $no = Add-Button $f 'Cancel' 416 290 90 28; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    $u = $script:allWin = @{ Form = $f; Action = $Action; List = $lst; Go = $go; Plan = $plan; Remotes = @(Read-RemoteList); Found = $false; Why = @{}; Run = $null; Filling = $false }
    Set-Dark $f
    $lst.Add_ItemCheck({
        $u = $script:allWin; if ($u.Filling) { return }
        $r = $u.Remotes[$_.Index]
        if (-not $u.Found -or $u.Why[$r.Name]) { $_.NewValue = $_.CurrentValue; return }
        if ($_.NewValue -eq 'Checked') { $script:allUntick.Remove([string]$r.Name) } else { $script:allUntick[[string]$r.Name] = $true }
        Update-AllServerButtons
    })
    $go.Add_Click({ Start-AllServers $false }); $plan.Add_Click({ Start-AllServers $true })
    Update-AllServers
    $u.Look = @(Start-Look $u.Remotes)
    $t = New-Object Windows.Forms.Timer; $t.Interval = 100
    $t.Add_Tick({
        $u = $script:allWin
        if (-not (Test-LookDone $u.Look)) { return }
        $this.Stop()
        foreach ($x in $u.Look) { $why = Get-NotReady $x.Remote (Test-RemoteKnown $x.Remote) $x.Outside; $u.Why[$x.Name] = $(if ($why) { $why } elseif (-not $x.Answers) { 'does not answer: off, or out of reach' } else { '' }) }
        $u.Found = $true; Update-AllServers
    })
    $t.Start(); [void]$f.ShowDialog($form); $t.Dispose(); $f.Dispose(); $script:allWin = $null
    if ($u.Run) { Start-ScriptWith 'Sync-Remote.ps1' $u.Run.Arguments $u.Run.What $u.Run.Envs }
}
function Get-TickedServers { $u = $script:allWin; if ($u.Found) { $u.Remotes | Where-Object { -not $u.Why[$_.Name] -and -not $script:allUntick[[string]$_.Name] } } }
function Update-AllServerButtons { $on = [bool]@(Get-TickedServers).Count; Set-ButtonOn $script:allWin.Go $on; Set-ButtonOn $script:allWin.Plan $on }
function Update-AllServers {
    $u = $script:allWin; $u.Filling = $true; $ticked = @(Get-TickedServers | ForEach-Object { $_.Name })
    $u.List.Items.Clear()
    foreach ($r in $u.Remotes) {
        $own = @($r.Systems | Where-Object { $_ })
        [void]$u.List.Items.Add("$(Get-RemoteTitle $r)   $(if (-not $u.Found) { 'looking...' } elseif ($u.Why[$r.Name]) { $u.Why[$r.Name] } else { "ready$(if ($own.Count) { ", only $($own -join ', ')" })" })", ($ticked -contains $r.Name))
    }
    $u.Filling = $false; Update-AllServerButtons
}
function Start-AllServers ([bool]$Plan) {
    $u = $script:allWin; $on = @(Get-TickedServers); if (-not $on.Count) { return }
    $some = @(if ($u.Action -eq 'Pull') { Get-PullSystems $null }); if ($u.Action -eq 'Pull' -and -not $some.Count) { return }
    $envs = Get-RemoteEnv $on @($u.Look | Where-Object { $_.Outside } | ForEach-Object { $_.Name }); if ($null -eq $envs) { return }
    $names = @($on | ForEach-Object { $_.Name }); $a = @($u.Action, '-All')
    $not = @($u.Remotes | Where-Object { -not $u.Why[$_.Name] -and $names -notcontains $_.Name } | ForEach-Object { $_.Name })   # (the others are looked at again, and the summary says why they are skipped)
    if ($not.Count) { $a += '-Except', ($not -join ',') }
    $a += @(Get-TargetArg)
    if ($u.Action -eq 'Pull') { $a += @('-Only', ($some -join ',')) + @(Get-RuleArgs) }
    if ($Plan) { $a += '-Plan' }
    $what = "$(if ($Plan) { 'Plan: ' })$($AllTexts[$u.Action][0])"
    $u.Run = @{ Arguments = $a; What = $what; Envs = $envs }
    $u.Form.Close()
}
