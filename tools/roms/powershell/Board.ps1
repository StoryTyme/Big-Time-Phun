# Being connected to one of your own servers, and the message board your devices share there. Loaded after RomDats.ps1,
# RemoteTools.ps1 and Received.ps1 by Host-Collection.ps1 (the host keeps the board), Sync-Remote.ps1 (Connect, Message)
# and the window. The Python version (board.py) is its twin, and describes the files:
#   board.json   {Host, You, Direct, Devices: [{Name, Now, Seen}], Messages: [{Id, Time, At, From, Text}]}
#                At: when it reached the host, with parts of a second, to sort by (an older host only gives Time)
#                Direct: this host knows direct messages (an older one would show them to everybody). Those have To as well,
#                and Failed when there is no such device
#   <id>.json    a message to leave: {Id, Text}, a direct one with To: a name of the board, or its server's
#   me.json      a connected device is still here, every few seconds: {Computer} (with Once: only for the name)
# Messages are plain text between your own devices; nothing else travels this way.
$BoardBoxes = Join-Path $UserDir 'host\board'       # a folder per device, and .host for this computer's own window
$BoardHere = '.host'                                # (no device's folder can start with a dot)
$BoardSeen = Join-Path $UserDir 'host\seen'         # written by the login check: which device each folder belongs to
$BoardMessages = Join-Path $UserDir 'host\messages.json'
$ConnectDir = Join-Path $UserDir 'connect'
$BoardMe = [Net.Dns]::GetHostName()                  # as the Python version calls it
$BoardKeep = 500; $BoardMaxText = 1000              # messages kept; letters in one
$BoardAway = 25                                     # seconds without a look before a device counts as gone
$BoardLook = 4                                      # seconds between a device's looks
$BoardHereEvery = 8                                 # seconds between its notes that it is still here

function Get-UnixNowBoard { [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }

# A message as plain text: no control characters, not too long
function Get-CleanMessage ([string]$Text) {
    $t = $Text.Replace("`r`n", "`n") -replace '[\x00-\x09\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]', ' '
    $t = ($t -replace '\n{3,}', "`n`n").Trim()
    $t.Substring(0, [Math]::Min($BoardMaxText, $t.Length))
}

# Puts a message in the folder it is picked up from, for everybody or for one device; gives its id
function Add-Message ([string]$Folder, [string]$Text, [string]$To = '') {
    $t = Get-CleanMessage $Text
    if (-not $t) { return '' }
    $id = [Guid]::NewGuid().ToString('N')
    $q = [ordered]@{ Id = $id; Text = $t }; if ($To) { $q.To = $To }
    Write-JsonFile (Join-Path $Folder "$id.json") $q
    $id
}

# Whom a direct message can go to, as this board (of a device, or of the host's own window) shows them
function Get-BoardOthers ($Board) {
    if ($Board.You) { "$($Board.Host) (server)" }
    $Board.Devices | Where-Object { $_ -and $_.Name -ne $Board.You } | ForEach-Object { [string]$_.Name }
}
# @(the name of the board that is meant by $To, why a direct message can't go there)
function Find-BoardOther ($Board, [string]$To) {
    if (-not $Board.Direct) { return @('', 'That server does not know direct messages yet (everybody would see it), so nothing was sent. Update its ROM tools.') }
    $names = @(Get-BoardOthers $Board); $t = $To.Trim()
    foreach ($n in $names) { if ($n -eq $t -or ($t -eq 'server' -and $n -eq "$($Board.Host) (server)")) { return @($n, '') } }
    @('', "There is no other device named '$t' on the board, so nothing was sent. $(if ($names.Count) { "There are: $($names -join ', ')" } else { 'There is no other device yet.' })")
}
# The messages of a board in the order they reached it
function Get-Exact ($M) { if ($M.At) { [double]$M.At } else { [double]$M.Time } }
function Get-SortedMessages ($Messages) {
    $i = 0; $all = @(foreach ($m in @($Messages | Where-Object { $_ -and $_.Id })) { [pscustomobject]@{ At = Get-Exact $m; N = $i++; M = $m } })
    foreach ($x in @($all | Sort-Object At, N)) { $x.M }
}
# A time as the board shows it: 9:07pm, with the day before it when that isn't today
function Get-BoardClock ($T) {
    $t = [DateTimeOffset]::FromUnixTimeSeconds([long]$T).ToLocalTime()
    "$(if ($t.Date -ne (Get-Date).Date) { $t.ToString('dd MMM ') })$(($t.Hour + 11) % 12 + 1):$($t.Minute.ToString('00'))$(if ($t.Hour -lt 12) { 'am' } else { 'pm' })"
}
# When a file was made here, by this computer's clock (its change time comes from the device that sent it)
function Get-Arrived ([string]$Path) {
    $now = [DateTime]::UtcNow; $at = [IO.File]::GetCreationTimeUtc($Path)
    if ($at -gt $now -or $at -le $now.AddSeconds(-60)) { $at = $now }
    [Math]::Round(($at - (New-Object DateTime 1970, 1, 1)).TotalSeconds, 6)
}
$BoardDirect = " (Thinks you're cute)"   # after the names of a direct message
# Who wrote a message, and to whom when it is a direct one
function Get-Headline ($M, [string]$Me) {
    if (-not $M.To) { return [string]$M.From }
    "$(if ($M.From -eq $Me) { 'You' } else { $M.From }) to $(if ($M.To -eq $Me) { 'you' } else { $M.To })$(if ($M.Failed) { ' (not delivered: no such device)' } else { $BoardDirect })"
}

# ------------------------------------------------------------------ on the host
function Open-Board {
    foreach ($d in $BoardBoxes, $BoardSeen) { if ([IO.Directory]::Exists($d)) { try { [IO.Directory]::Delete($d, $true) } catch { $null = $_ } } }
    $null = [IO.Directory]::CreateDirectory((Join-Path $BoardBoxes $BoardHere)); $null = [IO.Directory]::CreateDirectory($BoardSeen)
    $script:board = @{ Messages = @((Read-JsonFile $BoardMessages).Messages | Where-Object { $_ -and $_.Id }); Devices = @{}; Shown = @{}; Looked = [DateTime]::MinValue }
}

# How a device is shown: its own name; one that used the home password by its computer's name and address
function Get-BoardName ([string]$Box) {
    $d = $script:board.Devices[$Box]
    $who = if ($d) { $d.Who } else { $Box }
    if ($who -like 'Home *' -and $d.Computer) { "$($d.Computer) ($($who.Substring(5)))" } else { $who }
}

# The folder of the device with that name, or ''
function Get-BoardBox ([string]$To) {
    if ($To -eq "$BoardMe (server)") { return $BoardHere }
    foreach ($box in $script:board.Devices.Keys) { if ($To -eq (Get-BoardName $box) -or $To -eq $script:board.Devices[$box].Who) { return $box } }
    foreach ($d in @((Read-JsonFile (Join-Path $UserDir 'host\settings.json')).Devices | Where-Object { $_ -and $_.Name -eq $To })) {
        $n = ([string]$d.Name -replace '[^\w .()-]', '_').Trim(' ', '.'); return $(if ($n) { $n } else { 'device' })   # (as HostLogin.ps1 names it)
    }
    ''
}

function Update-Board {
    $b = $script:board; $utc = [DateTime]::UtcNow
    if (($utc - $b.Looked).TotalSeconds -lt 1) { return }
    $b.Looked = $utc
    foreach ($f in [IO.Directory]::GetFiles($BoardSeen)) {   # who looked, and when
        $box = [IO.Path]::GetFileNameWithoutExtension($f)
        if (-not $b.Devices.ContainsKey($box)) { $w = (Read-JsonFile $f).Who; $b.Devices[$box] = @{ Who = $(if ($w) { [string]$w } else { $box }); Computer = ''; Seen = [DateTime]::MinValue; Here = [DateTime]::MinValue; Now = $false; Left = [DateTime]::MinValue } }
        try { $at = [IO.File]::GetLastWriteTimeUtc($f); if ($at -gt $b.Devices[$box].Seen) { $b.Devices[$box].Seen = $at } } catch { $null = $_ }   # (rclone remembers a login for minutes, so this doesn't tell who is still here)
    }
    foreach ($d in @([IO.Directory]::GetDirectories($BoardBoxes) | Sort-Object)) {
        $files = @([IO.Directory]::GetFiles($d) | Sort-Object { [IO.Path]::GetFileName($_) -ne 'me.json' }, { [IO.File]::GetLastWriteTimeUtc($_) } | Select-Object -First 50)
        foreach ($f in $files) { Read-BoardFile ([IO.Path]::GetFileName($d)) $f }
    }
    foreach ($box in @($b.Devices.Keys)) {
        $d = $b.Devices[$box]
        $on = ([DateTime]::UtcNow - $d.Here).TotalSeconds -lt $BoardAway -and $d.Here -gt $d.Left
        if ($on -ne $d.Now) { $d.Now = $on; Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  $(Get-BoardName $box) $(if ($on) { 'is connected' } else { 'has left' })" }
    }
    $list = @($b.Devices.Keys | Sort-Object { -not $b.Devices[$_].Now }, { Get-BoardName $_ } | ForEach-Object {
        $d = $b.Devices[$_]; [ordered]@{ Name = Get-BoardName $_; Now = [bool]$d.Now; Seen = $(if ($d.Now) { 0 } else { ([DateTimeOffset]$d.Seen).ToUnixTimeSeconds() }) } })
    $names = @($list | ForEach-Object { $_.Name })   # and your devices that were not here since hosting started
    $keyed = @((Read-JsonFile (Join-Path $UserDir 'host\settings.json')).Devices | Where-Object { $_ -and $_.Name } | ForEach-Object { [string]$_.Name } | Sort-Object)
    $list = @($list) + @($keyed | Where-Object { $names -notcontains $_ } | ForEach-Object { [ordered]@{ Name = $_; Now = $false; Seen = 0 } })
    foreach ($dir in [IO.Directory]::GetDirectories($BoardBoxes)) {
        $box = [IO.Path]::GetFileName($dir); $path = Join-Path $dir 'board.json'
        $msgs = @($b.Messages | Where-Object { -not $_.To -or $_.FromBox -eq $box -or $_.ToBox -eq $box } | ForEach-Object {   # (a direct one: only for its two)
            if ($_.To) { $m = [ordered]@{ Id = $_.Id; Time = $_.Time; At = Get-Exact $_; From = $_.From; Text = $_.Text; To = $_.To }; if ($_.Failed) { $m.Failed = $true }; $m } else { $_ } })
        $view = [ordered]@{ Host = $BoardMe; Direct = $true; Messages = [object[]]$msgs; Devices = [object[]]$list; You = $(if ($box -eq $BoardHere) { '' } else { Get-BoardName $box }) }
        $json = ConvertTo-Json -InputObject $view -Depth 5 -Compress
        if ($b.Shown[$box] -cne $json -or -not [IO.File]::Exists($path)) { try { Write-JsonFile $path $view; $b.Shown[$box] = $json } catch { $null = $_ } }   # (being read: next time)
    }
}

# One file a device left: a message, its computer's name, or a goodbye
function Read-BoardFile ([string]$Box, [string]$Path) {
    $n = [IO.Path]::GetFileName($Path); $b = $script:board
    if ($n -cnotmatch '^([0-9a-f]{32}|me|bye)\.json$') { return }
    try {
        $q = if ((New-Object IO.FileInfo $Path).Length -le 20000) { Read-JsonFile $Path } else { $null }; $came = Get-Arrived $Path
        [IO.File]::Delete($Path)
    } catch { return }   # (still being written)
    $d = $b.Devices[$Box]
    if ($n -eq 'me.json') { if ($d) { $d.Computer = Get-DeviceName ([string]$q.Computer); if (-not $q.Once) { $d.Here = $d.Seen = [DateTime]::UtcNow } } }
    elseif ($n -eq 'bye.json') { if ($d) { $d.Left = [DateTime]::UtcNow } }
    else {
        $id = $n.Substring(0, 32); $text = Get-CleanMessage ([string]$q.Text)
        if ([string]$q.Id -cne $id -or -not $text -or @($b.Messages | Where-Object { $_.Id -ceq $id }).Count) { return }
        $m = [pscustomobject][ordered]@{ Id = $id; Time = [long][Math]::Floor($came); At = $came; From = $(if ($Box -eq $BoardHere) { "$BoardMe (server)" } else { Get-BoardName $Box }); Text = $text }
        if ($q.To) {
            $to = [string]$q.To; $to = $to.Substring(0, [Math]::Min(100, $to.Length)); $toBox = Get-BoardBox $to
            $m | Add-Member -NotePropertyMembers ([ordered]@{ To = $to; FromBox = $Box; ToBox = $toBox })
            if (-not $toBox) { $m | Add-Member Failed $true }
        }
        $b.Messages = @(Get-SortedMessages (@($b.Messages) + $m) | Select-Object -Last $BoardKeep)
        Write-JsonFile $BoardMessages ([ordered]@{ Messages = [object[]]$b.Messages })
        $at = (Get-Date).ToString('HH:mm:ss')
        if (-not $m.To -or $BoardHere -in $m.ToBox, $m.FromBox) { Write-Host "  $at  Message from $($m.From)$(if ($m.To) { " to $($m.To) only" }): $($m.Text)" }
        else { Write-Host "  $at  $($m.From) left $($m.To) a direct message$(if ($m.Failed) { ' (no such device)' })" }   # (between two devices: not for this log)
    }
}

# ------------------------------------------------------------------ on a device
$BoardQuick = @('--retries', '1', '--low-level-retries', '1', '--contimeout', '8s', '--timeout', '20s', '--config=')
$BoardNotYet = "not found|doesn't exist|does not exist|no such file|unexpected EOF"

# Where the window finds the board of this server, and leaves messages (in out)
function Get-ConnectFolder ($R) { Join-Path $ConnectDir (($R.Name -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.')) }
function Remove-Folder ([string]$D) { if ([IO.Directory]::Exists($D)) { [IO.Directory]::Delete($D, $true) } }

# The login for the board, once the server's key is trusted; for a plain server, for its folder. Why not, or ''
function Set-BoardLogin ($R, [string]$Rclone) {
    if (-not @(Get-KnownKeys $R).Count) { return "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($R.Name) first (or the window's Test button)." }
    $script:LoginThrows = $true
    try { Set-RcloneEnv $R $Rclone } catch { return $_.Exception.Message } finally { $script:LoginThrows = $false }
    if ($R.ToolsHost) { Set-LoginName 'board' }
    ''
}

# Stays connected until stopped. With $Guard (the window), everything goes through the files; else through the console.
function Connect-Server ($R, [bool]$Guard) {
    $rclone = Assert-Rclone
    $title = Get-Title $R; $d = Get-ConnectFolder $R; $out = Join-Path $d 'out'
    if (-not $Guard) { Remove-Folder $d }   # (the window has cleared it already, and may have left a message there by now)
    $null = [IO.Directory]::CreateDirectory($out)
    $state = @{ State = ''; Why = '' }
    $tell = {
        param($What, $Why = '')
        if ($state.State -eq $What -and $state.Why -eq $Why) { return }
        $state.State = $What; $state.Why = $Why
        Write-JsonFile (Join-Path $d 'state.json') ([ordered]@{ State = $What; Why = $Why })
        if ($What -eq 'on') { Write-Host "Connected to $title." } elseif ($Why) { Write-Host $Why }
    }
    & $tell 'connecting'
    $stop = $null
    if ($Guard) { $stop = [Console]::OpenStandardInput().ReadAsync((New-Object byte[] 1), 0, 1) }   # ends when the window goes away, however it goes
    $ended = { $stop -and $stop.IsCompleted }
    $typing = -not $Guard -and $R.ToolsHost -and (Test-CanAsk)
    try {
        $why = Set-BoardLogin $R $rclone
        if ($why) { & $tell 'refused' $why; return 1 }
        Write-Host "Connecting to $(Get-RemoteText $R)"
        if ($typing) { Write-Host 'Type a message and press Enter to leave it on the board; @DEVICE: text is for that device only. Stop: Ctrl+C.' }
        $old = $null; $devices = ''; $seen = @{}; $missed = 0
        $here = [DateTime]::MinValue
        while (-not (& $ended)) {
            $wait = $BoardLook
            if ($R.ToolsHost) {
                if (([DateTime]::UtcNow - $here).TotalSeconds -gt $BoardHereEvery) { Write-JsonFile (Join-Path $out 'me.json') ([ordered]@{ Computer = $BoardMe }); $here = [DateTime]::UtcNow }
                if ([IO.Directory]::GetFiles($out, '*.json').Count) {
                    $res = Invoke-Capture $rclone (@('move', $out, ':sftp:', '--include', '*.json', '--no-traverse') + $BoardQuick)
                    if ($res[0]) { $here = [DateTime]::MinValue } else { Start-Sleep -Seconds 1 }   # the host looks every second: what was sent is on the board then
                }
                $res = Invoke-Capture $rclone (@('cat', ':sftp:board.json') + $BoardQuick)
                $err = $res[2] -join "`n"; $text = $res[1] -join "`n"
                $board = $null; if (-not $res[0] -and $text) { try { $board = $text | ConvertFrom-Json } catch { $null = $_ } }
                if ($board) {
                    & $tell 'on'; $missed = 0
                    if ($text -cne $old) {
                        $old = $text
                        Write-JsonFile (Join-Path $d 'board.json') $board
                        if (-not $Guard) {
                            $now = @($board.Devices | Where-Object { $_.Now } | ForEach-Object { $_.Name }) -join ', '
                            if ($now -cne $devices) { $devices = $now; Write-Host "  Connected now: $now" }
                            foreach ($m in @(Get-SortedMessages $board.Messages)) {
                                if ($seen[$m.Id]) { continue }
                                $seen[$m.Id] = $true
                                Write-Host "  $([DateTimeOffset]::FromUnixTimeSeconds([long]$m.Time).ToLocalTime().ToString('dd MMM HH:mm'))  $(Get-Headline $m $board.You): $($m.Text)"
                            }
                        }
                    }
                } elseif (-not $res[0] -or $err -match $BoardNotYet) {
                    $wait = 1; $missed++   # the host makes the board as soon as it sees the login
                    if ($missed -eq 15) { & $tell 'lost' "$title has no message board: are its ROM tools up to date?" }
                }
            } else {   # another server: it can only be seen to be there
                $res = Invoke-Capture $rclone (@('lsf', (Get-RemotePath $R), '--max-depth', '1', '--dirs-only') + $BoardQuick)
                $err = $res[2] -join "`n"; $wait = 20
                if (-not $res[0] -or $err -match 'directory not found') { & $tell 'on' }
            }
            if ($res[0] -and $err -notmatch $BoardNotYet) {
                $hint = Get-Hint $err; if (-not $hint) { $hint = Get-LastError $res[2] }
                if ($err -match $Hints[0][0] -or $err -match $Hints[1][0]) { $why = Get-KickedText $R $rclone; & $tell 'refused' $(if ($why) { $why } else { $hint }); return 1 }   # (not again and again: the server counts wrong logins)
                & $tell 'lost' "$hint Trying again..."; $wait = 8
            }
            $end = [DateTime]::UtcNow.AddSeconds($wait)
            while ([DateTime]::UtcNow -lt $end -and -not (& $ended)) {
                Start-Sleep -Milliseconds 200
                if ($typing -and [Console]::KeyAvailable) {
                    $line = Read-Host '  Message'; $to = ''; $why = ''
                    if ($line -match '^\s*@([^:]+):(.*)$') { $line = $Matches[2]; $to, $why = Find-BoardOther (Read-JsonFile (Join-Path $d 'board.json')) $Matches[1] }
                    if ($why) { Write-Host $why -ForegroundColor Red } else { $null = Add-Message $out $line $to }
                }
                if ($state.State -eq 'on' -and [IO.Directory]::GetFiles($out, '*.json').Count) { break }
            }
        }
    } finally {
        if ($state.State -eq 'on' -and $R.ToolsHost) {
            Write-JsonFile (Join-Path $d 'bye.json') ([ordered]@{ Bye = 1 })
            $null = Invoke-Capture $rclone (@('copyto', (Join-Path $d 'bye.json'), ':sftp:bye.json') + $BoardQuick)
        }
        Clear-RcloneEnv
        if ($state.State -ne 'refused') { & $tell 'off'; Write-Host "Disconnected from $title." }
    }
    0
}

# One message, for everybody or for one device, without staying connected
function Send-Message ($R, [string]$Text, [string]$To = '') {
    if (-not $R.ToolsHost) { Write-Host "$(Get-Title $R) is not a ROM tools host, so it has no message board." -ForegroundColor Red; return 1 }
    $rclone = Assert-Rclone
    $d = (Get-ConnectFolder $R) + ' message'
    Remove-Folder $d
    if (-not (Get-CleanMessage $Text)) { Write-Host 'There is no message to leave.' -ForegroundColor Red; return 1 }
    try {
        $why = Set-BoardLogin $R $rclone
        if ($why) { Write-Host $why -ForegroundColor Red; return 1 }
        if ($To) {
            for ($i = 0; $i -lt 15; $i++) {   # (the host makes the board as soon as it sees the login)
                $res = Invoke-Capture $rclone (@('cat', ':sftp:board.json') + $BoardQuick)
                $board = $null; if (-not $res[0] -and $res[1]) { try { $board = ($res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } }
                if ($board -or ($res[0] -and ($res[2] -join "`n") -notmatch $BoardNotYet)) { break }
                Start-Sleep -Seconds 1
            }
            if (-not $board) { $hint = Get-Hint ($res[2] -join "`n"); Write-Warning "The message was not left: $(if ($hint) { $hint } else { Get-LastError $res[2] })"; return 1 }
            $To, $why = Find-BoardOther $board $To
            if ($why) { Write-Host $why -ForegroundColor Red; return 1 }
        }
        $null = Add-Message $d $Text $To
        Write-JsonFile (Join-Path $d 'me.json') ([ordered]@{ Computer = $BoardMe; Once = 1 })
        $res = Invoke-Capture $rclone (@('move', $d, ':sftp:', '--include', '*.json', '--no-traverse') + $BoardQuick)
    } finally { Clear-RcloneEnv; Remove-Folder $d }
    if ($res[0]) { $hint = Get-Hint ($res[2] -join "`n"); Write-Warning "The message was not left: $(if ($hint) { $hint } else { Get-LastError $res[2] })"; return 1 }
    Write-Host $(if ($To) { "Message left for $To on $(Get-Title $R)." } else { "Message left on the board of $(Get-Title $R)." })
    0
}
