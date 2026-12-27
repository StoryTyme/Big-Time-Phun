#Requires -PSEdition Desktop
# Which of your servers can be used now: does it answer, is it outside your network, is it paired. Loaded by RemoteLogin.ps1
# and by the window. The Python version has it in everywhere.py, gems.py and remote.py.
. "$PSScriptRoot\HostLogin.ps1" -Define   # what counts as your own network

# Is this server outside your own network? One whose name can't be found is not: the login itself will say so
function Test-OutsideList ($Found) { -not @($Found | Where-Object { Test-HomeAddress $_.ToString() @() }).Count }
function Test-Outside ($R) {
    try { $all = @([Net.Dns]::GetHostAddresses([string]$R.Host)) } catch { return $false }
    Test-OutsideList $all
}
# A ROM tools host this computer has no key for
function Test-NeedsPairing ($R) { [bool]$R.ToolsHost -and -not $R.Key -and -not $R.Agent }

# Why a server can't be used yet, or ''. $Known: its key is trusted
function Get-NotReady ($R, [bool]$Known, [bool]$Outside) {
    if ((Test-NeedsPairing $R) -and (-not $Known -or $Outside)) { return 'not paired yet' }
    if ($Known) { '' } else { 'not tested yet' }
}

# Looks at several servers at the same time: Start-Look, then Test-LookDone until it is $true (it never waits). Each one then has
# Answers and Outside. Nothing is logged in to: an SSH server only says hello.
function Start-Look ($Remotes, [switch]$OnlyWhere) {
    foreach ($r in @($Remotes | Where-Object { $_ })) {
        $l = @{ Remote = $r; Name = [string]$r.Name; Answers = $(if ($OnlyWhere) { $false } else { $null }); Outside = $null; Client = $null; Hello = $null; Bytes = (New-Object byte[] 255)
            Until = [DateTime]::UtcNow.AddSeconds(5); Names = [Net.Dns]::GetHostAddressesAsync([string]$r.Host); Todo = $null }
        $l
    }
}
function Test-LookDone ($Look) {
    $done = $true
    foreach ($l in @($Look | Where-Object { $_ })) {
        $late = [DateTime]::UtcNow -gt $l.Until
        if ($null -eq $l.Outside) {
            if ($l.Names.IsCompleted) {
                $all = @(if (-not $l.Names.IsFaulted) { $l.Names.Result })
                $l.Outside = $all.Count -and (Test-OutsideList $all); $l.Todo = New-Object Collections.Queue (, $all); $l.Until = [DateTime]::UtcNow.AddSeconds(4)
            } elseif ($late) { $l.Outside = $false; $l.Todo = New-Object Collections.Queue }
        }
        if ($null -eq $l.Answers -and $null -ne $l.Todo) {
            $failed = $null
            if (-not $l.Client) {
                if (-not $l.Todo.Count) { $l.Answers = $false; continue }
                $a = $l.Todo.Dequeue(); $l.Client = New-Object Net.Sockets.TcpClient $a.AddressFamily; $l.Hello = $null
                $l.Until = [DateTime]::UtcNow.AddSeconds(4)
                try { $l.Wait = $l.Client.ConnectAsync($a, $(if ($l.Remote.Port) { [int]$l.Remote.Port } else { 22 })) } catch { $failed = $true }
            } elseif ($l.Hello) {
                if ($l.Hello.IsCompleted) {
                    if (-not $l.Hello.IsFaulted -and [Text.Encoding]::ASCII.GetString($l.Bytes, 0, $l.Hello.Result) -match 'SSH-') { $l.Answers = $true; $l.Client.Close() } else { $failed = $true }
                } elseif ([DateTime]::UtcNow -gt $l.Until) { $failed = $true }
            } elseif ($l.Wait.IsCompleted) {
                if ($l.Wait.IsFaulted) { $failed = $true } else { try { $l.Hello = $l.Client.GetStream().ReadAsync($l.Bytes, 0, 255) } catch { $failed = $true } }
            } elseif ([DateTime]::UtcNow -gt $l.Until) { $failed = $true }
            if ($failed) { $l.Client.Close(); $l.Client = $null }   # (its next address, if it has one)
        }
        if ($null -eq $l.Answers -or $null -eq $l.Outside) { $done = $false }
    }
    $done
}
