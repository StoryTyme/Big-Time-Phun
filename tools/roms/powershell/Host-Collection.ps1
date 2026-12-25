#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Host your own collection for your own devices, over SFTP: this computer
    is the server, nothing to install or set up on it.

.DESCRIPTION
    Actions:

      Password    set the home password: devices on your own network can log
                  in with it (only a salted hash is kept). -Remove: no
                  password works any more, only the devices' keys
      AddKey NAME -Key KEY   let a device in with its SSH key, from anywhere:
                  KEY is its public key line, or its .pub file
      List        the devices with a key, and whether a home password is set
      Revoke NAME take a device's key away; a running host closes its
                  connections at once
      Start       start hosting, until you stop it (Ctrl+C). It is never
                  started by itself

    Devices see the collection read only. What they send waits in an arrivals
    folder, one per device, next to the collection: nobody can change,
    overwrite or delete a game on this computer. rclone does the serving
    (Sync-Remote.ps1 GetRclone). The settings are kept in the host folder in
    your own folder, shared with the Python version.
    For your own copies and your own devices only.

.PARAMETER Action
    Start, Password, AddKey, List or Revoke.

.PARAMETER Name
    The device (for AddKey and Revoke).

.PARAMETER Key
    AddKey: its public key line in quotes, or its .pub file.

.PARAMETER Port
    Start: the port to listen on (default 2022; remembered).

.PARAMETER Target
    Start: where the collection is (default: your chosen target).

.PARAMETER Remove
    Password: turn the home password off.

.PARAMETER StdinGuard
    Start: used by the window; hosting stops when the window goes away.

.EXAMPLE
    .\Host-Collection.ps1 Password
    Set the home password.

.EXAMPLE
    .\Host-Collection.ps1 AddKey Laptop -Key D:\laptop.pub
    Let your laptop in with its key.

.EXAMPLE
    .\Host-Collection.ps1 Start
    Host the collection until you press Ctrl+C.
#>
param(
    [Parameter(Position = 0, Mandatory = $true)][ValidateSet('Start', 'Password', 'AddKey', 'List', 'Revoke')][string]$Action,
    [Parameter(Position = 1)][string]$Name,
    [Parameter(Position = 2)][string]$Key,
    [int]$Port = 0, [string]$Target, [switch]$Remove, [switch]$StdinGuard
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\RemoteTools.ps1"

$HostDir = Join-Path $UserDir 'host'
$HostSettings = Join-Path $HostDir 'settings.json'
$RunFile = Join-Path $HostDir 'run.json'
$ServerKey = Join-Path $HostDir 'server_ed25519'
$LoginsFile = Join-Path $HostDir 'logins.txt'
$DefaultPort = 2022

function Stop-WithError ([string]$Text) { Write-Host $Text -ForegroundColor Red; exit 1 }

function Write-Json ([string]$Path, $Data) {
    $null = [IO.Directory]::CreateDirectory((Split-Path $Path -Parent))
    [IO.File]::WriteAllText("$Path.part", (ConvertTo-Json -InputObject $Data -Depth 5), $Utf8)
    if ([IO.File]::Exists($Path)) { [IO.File]::Replace("$Path.part", $Path, [NullString]::Value) } else { [IO.File]::Move("$Path.part", $Path) }
}

function Read-HostSettings {
    $s = $null
    if (Test-Path -LiteralPath $HostSettings) {
        try { $s = [IO.File]::ReadAllText($HostSettings) | ConvertFrom-Json } catch { Stop-WithError "$HostSettings could not be read; move it away to start over." }
    }
    [ordered]@{ Port = [int]$(if ($s.Port) { $s.Port } else { $DefaultPort }); HomePassword = $(if ($s.HomePassword) { $s.HomePassword } else { $null })
        Devices = [object[]]@($s.Devices | Where-Object { $_ }) }
}

# ------------------------------------------------------------------ who may log in
function Set-HomePassword {
    $new = $env:ROM_HOST_PASSWORD_NEW
    if (-not $new) {
        if (-not (Test-CanAsk)) { Stop-WithError 'Set the home password at a console (or give ROM_HOST_PASSWORD_NEW).' }
        $new = Read-Secret '  New home password (at least 8 characters)'
        if ((Read-Secret '  Again') -cne $new) { Stop-WithError 'The two did not match; nothing was changed.' }
    }
    if (-not $new -or $new.Length -lt 8) { Stop-WithError 'The home password needs at least 8 characters.' }
    $salt = New-Object byte[] 16
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($salt); $rng.Dispose()
    $s = Read-HostSettings
    $s.HomePassword = [ordered]@{ Algorithm = 'PBKDF2-SHA256'; Iterations = $PwIterations; Salt = [Convert]::ToBase64String($salt); Hash = [Convert]::ToBase64String((Get-Derived $new $salt $PwIterations)) }
    Write-Json $HostSettings $s
    Write-Host "Home password set (only a salted hash is kept, in $HostSettings). It works on your own network only."
}

# @(type, key) from a public key line or a .pub file
function Read-PublicKey ([string]$Text) {
    $Text = "$Text".Trim()
    if ($Text -and $Text.Length -lt 1000 -and $Text -notmatch '[<>|"*?]' -and (Test-Path -LiteralPath $Text -PathType Leaf)) {
        if ((Get-Item -LiteralPath $Text).Length -gt 20000) { $Text = '' } else { $Text = [IO.File]::ReadAllText([IO.Path]::GetFullPath((Resolve-Path -LiteralPath $Text).ProviderPath)) }
    }
    if ($Text -match 'PRIVATE KEY') { Stop-WithError 'That is a private key: it stays on the device. Give its .pub file.' }
    if ($Text -cmatch '\b(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521))\s+([A-Za-z0-9+/]+={0,2})') {
        $kind = $Matches[1]; $blob = $Matches[2]
        try {
            $b = [Convert]::FromBase64String($blob)
            if ($b.Length -gt 4 + $kind.Length -and [Text.Encoding]::ASCII.GetString($b, 4, $kind.Length) -ceq $kind) { return @($kind, $blob) }
        } catch { $null = $_ }
    }
    Stop-WithError 'That is not an SSH public key (a line that starts with ssh-ed25519, or a .pub file).'
}

function Add-HostDevice ([string]$N, [string]$K) {
    $N = ("$N" -replace '\s+', ' ').Trim()
    if ($N -notmatch '^\w[\w .()-]{0,39}$' -or $N -like 'home *') { Stop-WithError 'A device name has up to 40 letters, digits, spaces, dots, dashes or brackets (and does not start with "Home").' }
    $kind, $blob = Read-PublicKey $K
    $s = Read-HostSettings
    foreach ($d in $s.Devices) {
        if ($d.Name -ieq $N) { Stop-WithError "There is a device named $($d.Name) already; revoke it first, or pick another name." }
        if ($d.Key -ceq $blob) { Stop-WithError "That key is already let in, as $($d.Name)." }
    }
    $s.Devices = [object[]](@($s.Devices) + @([ordered]@{ Name = $N; Type = $kind; Key = $blob; Added = (Get-Date).ToString('yyyy-MM-dd') }))
    Write-Json $HostSettings $s
    Write-Host "$N can now log in with its key ($(Get-Fingerprint $blob))."
}

function Remove-HostDevice ([string]$N) {
    $s = Read-HostSettings
    $rest = @($s.Devices | Where-Object { $_.Name -ine $N })
    if ($rest.Count -eq @($s.Devices).Count) {
        $names = (@($s.Devices) | ForEach-Object { $_.Name }) -join ', '
        Stop-WithError "No device named '$N'. Devices: $(if ($names) { $names } else { 'none yet' })"
    }
    $s.Devices = [object[]]$rest
    Write-Json $HostSettings $s
    Write-Host "$N can no longer log in."
}

function Show-HostSettings {
    $s = Read-HostSettings
    Write-Host "Home password: $(if ($s.HomePassword) { 'set (your own network only)' } else { 'not set (.\Host-Collection.ps1 Password)' })"
    Write-Host $(if ($s.Devices.Count) { 'Devices with a key:' } else { 'Devices with a key: none yet (.\Host-Collection.ps1 AddKey NAME -Key KEY)' })
    foreach ($d in $s.Devices) { Write-Host "  $($d.Name)  $(Get-Fingerprint $d.Key)  added $($d.Added)" }
}

# ------------------------------------------------------------------ this computer
# The host's own key, made once: devices remember it, so it must stay the same
function Get-ServerKey {
    if (-not (Test-Path -LiteralPath $ServerKey) -or -not (Test-Path -LiteralPath "$ServerKey.pub")) {
        $exe = Get-SshTool 'ssh-keygen'
        if (-not $exe) { Stop-WithError "ssh-keygen (part of OpenSSH) is needed once, to make this host's key. Windows: Settings > System > Optional features > OpenSSH Client." }
        if (Test-Path -LiteralPath $ServerKey) { Stop-WithError "$ServerKey is there without its .pub file; move it away to make a new one." }
        $null = [IO.Directory]::CreateDirectory($HostDir)
        $res = Invoke-Capture $exe @('-q', '-t', 'ed25519', '-N', '', '-C', 'romtools host', '-f', $ServerKey)
        if ($res[0]) { Stop-WithError "ssh-keygen could not make the key: $(($res[2] + $res[1]) -join ' ')" }
    }
    @([IO.File]::ReadAllText("$ServerKey.pub") -split '\s+')[1]
}

function Get-NetworkInfo {
    $first = @(); $all = @(); $gates = @()
    try {   # nothing is sent: it only picks the address in use
        $sock = New-Object Net.Sockets.Socket 'InterNetwork', 'Dgram', 'Udp'
        try { $sock.Connect('192.0.2.1', 9); $first = @($sock.LocalEndPoint.Address.ToString()) } finally { $sock.Dispose() }
    } catch { $null = $_ }
    foreach ($n in [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($n.OperationalStatus -ne 'Up') { continue }
        $p = $n.GetIPProperties()
        $all += @($p.UnicastAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } | ForEach-Object { $_.Address.ToString() })
        $gates += @($p.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } | ForEach-Object { $_.Address.ToString() })
    }
    @{ Addresses = @(($first + $all) | Select-Object -Unique | Where-Object { $_ -match '^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)' })
        Gateways = @($gates | Select-Object -Unique | Where-Object { $_ -ne '0.0.0.0' }) }
}

# Next to the collection, on the same drive; inside it only when the collection is a whole drive
function Get-ArrivalsFolder ([string]$Root) {
    $parent = [IO.Path]::GetDirectoryName($Root)
    if (-not $parent) { Join-Path $Root '_arrivals' } else { Join-Path $parent ((Split-Path $Root -Leaf) + ' arrivals') }
}

function Test-PortBusy ([int]$P) { [bool]@([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object { $_.Port -eq $P }).Count }

# ------------------------------------------------------------------ hosting
# Ties the server program to this one, so it ends too however this one ends (a job object that is never closed by hand)
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RomHostJob {
    [StructLayout(LayoutKind.Sequential)] struct Basic { public long a, b; public uint LimitFlags; public UIntPtr c, d; public uint e; public UIntPtr f; public uint g, h; }
    [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic Basic; public ulong i1, i2, i3, i4, i5, i6; public UIntPtr m1, m2, m3, m4; }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateJobObject(IntPtr a, string name);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool SetInformationJobObject(IntPtr job, int kind, ref Extended info, int size);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    static IntPtr job = IntPtr.Zero;
    public static bool Tie(IntPtr process) {
        if (job == IntPtr.Zero) {
            IntPtr j = CreateJobObject(IntPtr.Zero, null);
            var x = new Extended(); x.Basic.LimitFlags = 0x2000;   // kill on job close
            if (j == IntPtr.Zero || !SetInformationJobObject(j, 9, ref x, Marshal.SizeOf(x))) return false;
            job = j;
        }
        return AssignProcessToJobObject(job, process);
    }
}
'@

$script:serveErrors = New-Object Collections.Generic.List[string]
function Start-Serving ([string]$Rclone, [int]$P) {
    # rclone splits --auth-proxy at every space, quotes or not, and folder names have spaces: so PowerShell is found on the
    # PATH, the login check in the current folder, and the host's folder is in the environment
    $psi = New-Object Diagnostics.ProcessStartInfo $Rclone
    $psi.Arguments = "serve sftp --addr $($env:ROM_HOST_BIND):$P --key `"$ServerKey`" --auth-proxy `"powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File HostLogin.ps1`" --dir-cache-time 15s --log-level INFO $NoConfig"
    $psi.WorkingDirectory = $PSScriptRoot
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $psi.RedirectStandardInput = $true; $psi.RedirectStandardError = $true; $psi.StandardErrorEncoding = $Utf8
    foreach ($k in @($psi.EnvironmentVariables.Keys | Where-Object { $_ -match '^(RCLONE_|ROM_SFTP_|ROM_HOST_|PSModulePath$)' })) { $psi.EnvironmentVariables.Remove($k) }
    $psi.EnvironmentVariables['PATH'] = "$env:SystemRoot\System32\WindowsPowerShell\v1.0;$env:PATH"
    $psi.EnvironmentVariables['ROM_HOST_STATE'] = $HostDir
    $proc = [Diagnostics.Process]::Start($psi)
    if (-not [RomHostJob]::Tie($proc.Handle)) { $proc.Kill(); Stop-WithError 'Windows would not tie the server program to this one, so it was not started.' }
    $proc.StandardInput.Close()
    $script:serveLine = $proc.StandardError.ReadLineAsync()
    $proc
}

# What rclone said since the last look
function Read-ServerLines ($Proc) {
    while ($script:serveLine -and $script:serveLine.IsCompleted) {
        $line = $script:serveLine.Result
        if ($null -eq $line) { $script:serveLine = $null; break }
        if ($line -match 'INFO  : (.*)\.[0-9a-z]{8}\.partial: Moved \(server-side\) to: ') { Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  Received $($Matches[1])" }
        elseif ($line -match 'CRITICAL|Fatal|failed to listen|bind:') { $script:serveErrors.Add(($line -replace '^\S+ \S+ ', '').Trim()) }
        $script:serveLine = $Proc.StandardError.ReadLineAsync()
    }
}

# What the login check wrote since the last look, as lines to show (the same login again within a minute is not repeated)
$script:loginsPos = 0L; $script:loginsSeen = @{}
function Show-NewLogins {
    if (-not [IO.File]::Exists($LoginsFile)) { return }
    try {
        $f = [IO.File]::Open($LoginsFile, 'Open', 'Read', 'ReadWrite')
        try {
            if ($f.Length -le $script:loginsPos) { return }
            [void]$f.Seek($script:loginsPos, 'Begin')
            $buf = New-Object byte[] ($f.Length - $script:loginsPos); $n = $f.Read($buf, 0, $buf.Length)
        } finally { $f.Dispose() }
    } catch [IO.IOException] { return }
    $end = [Array]::LastIndexOf($buf, [byte]10, $n - 1); if ($end -lt 0) { return }
    $script:loginsPos += $end + 1
    foreach ($line in ($Utf8.GetString($buf, 0, $end) -split "`n")) {
        try { $x = $line | ConvertFrom-Json } catch { continue }
        $what = if ($x.Ok) { "$($x.Who) connected ($(if ($x.User -eq 'collection') { 'reading' } else { 'sending' }))$(if ($x.Who -notlike 'Home *') { " from $($x.Ip)" })" } else { "Refused $($x.Ip): $($x.Why)" }
        if ([long]$x.Time - [long]$script:loginsSeen[$what] -ge 60) {
            $script:loginsSeen[$what] = [long]$x.Time
            Write-Host "  $([DateTimeOffset]::FromUnixTimeSeconds([long]$x.Time).ToLocalTime().ToString('HH:mm:ss'))  $what"
        }
    }
}

function Stop-Serving ($Proc) { if ($Proc -and -not $Proc.HasExited) { try { $Proc.Kill() } catch { $null = $_ }; [void]$Proc.WaitForExit(10000) } }

function Start-Hosting {
    $rclone = [IO.Path]::GetFullPath((Assert-Rclone))
    if (-not $CuratedRoot -or -not (Test-Path -LiteralPath $CuratedRoot -PathType Container)) { Stop-WithError 'No collection to host: choose your target first (the window, -Target or ROM_TARGET).' }
    $root = [IO.Path]::GetFullPath($CuratedRoot)
    $s = Read-HostSettings
    if (-not $s.HomePassword -and -not $s.Devices.Count) { Stop-WithError 'Nobody could log in yet: set a home password (.\Host-Collection.ps1 Password) or let a device in (.\Host-Collection.ps1 AddKey).' }
    $p = if ($Port) { $Port } else { $s.Port }
    if ($p -lt 1 -or $p -gt 65535) { Stop-WithError 'The port is a number from 1 to 65535.' }
    if (Test-PortBusy $p) { Stop-WithError "Port $p is already in use: is a host running already? Otherwise pick another with -Port." }
    if ($p -ne $s.Port) { $s.Port = $p; Write-Json $HostSettings $s }
    $keyBlob = Get-ServerKey
    $arrivals = Get-ArrivalsFolder $root
    $null = [IO.Directory]::CreateDirectory($arrivals)
    $net = Get-NetworkInfo
    Write-Json (Join-Path $HostDir 'about\_romtools-host.json') ([ordered]@{ Host = $env:COMPUTERNAME; Version = "$(Get-Content -LiteralPath (Join-Path $ToolsRoot 'VERSION') -TotalCount 1)".Trim() })
    if ([IO.File]::Exists($LoginsFile)) { $script:loginsPos = (New-Object IO.FileInfo $LoginsFile).Length }
    Write-Json $RunFile ([ordered]@{ Collection = $root; Arrivals = $arrivals; Gateways = [string[]]$net.Gateways; Port = $p })
    $guard = $null
    if ($StdinGuard) { $guard = [Console]::OpenStandardInput().ReadAsync((New-Object byte[] 1), 0, 1) }   # ends when the window goes away, however it goes
    $stamp = [IO.File]::GetLastWriteTimeUtc($HostSettings)
    $proc = $null; $code = 0
    try {
        $proc = Start-Serving $rclone $p
        for ($i = 0; $i -lt 100 -and -not $proc.HasExited -and -not (Test-PortBusy $p); $i++) { Start-Sleep -Milliseconds 100 }
        if ($proc.HasExited) {
            Start-Sleep -Milliseconds 200; Read-ServerLines $proc
            Write-Host "The host could not start: $(if ($script:serveErrors.Count) { $script:serveErrors[-1] } else { 'rclone stopped' })" -ForegroundColor Red
            return 1
        }
        Write-Host "Hosting $root"
        Write-Host "  Address: $(if ($net.Addresses.Count) { $net.Addresses -join ' or ' } else { $env:COMPUTERNAME }), port $p"
        Write-Host "  Fingerprint: $(Get-Fingerprint $keyBlob)"
        Write-Host "  Home password: $(if ($s.HomePassword) { 'on, for your own network only' } else { 'not set' }). Devices with a key: $($s.Devices.Count)."
        Write-Host "  What devices send waits in $arrivals"
        Write-Host "  Nobody can change or delete your games.$(if (-not $StdinGuard) { ' Stop: Ctrl+C.' })"
        $beat = [DateTime]::UtcNow
        while (-not $proc.HasExited -and -not ($guard -and $guard.IsCompleted)) {
            Start-Sleep -Milliseconds 400
            Read-ServerLines $proc
            Show-NewLogins
            if (([DateTime]::UtcNow - $beat).TotalSeconds -ge 10) { $beat = [DateTime]::UtcNow; try { [IO.File]::SetLastWriteTimeUtc($RunFile, $beat) } catch { $null = $_ } }
            if ([IO.File]::Exists($HostSettings)) {
                $now = [IO.File]::GetLastWriteTimeUtc($HostSettings)
                if ($now -ne $stamp) {
                    $stamp = $now
                    Write-Host '  Who may log in has changed: closing the open connections.'
                    Stop-Serving $proc
                    $proc = Start-Serving $rclone $p
                }
            }
        }
        if ($proc.HasExited -and -not ($guard -and $guard.IsCompleted)) {
            Read-ServerLines $proc
            Write-Warning "The host stopped by itself: $(if ($script:serveErrors.Count) { $script:serveErrors[-1] } else { 'no reason given' })"
            $code = 1
        }
    } finally {
        Remove-Item -LiteralPath $RunFile -Force -ErrorAction SilentlyContinue
        Stop-Serving $proc
        if ($proc) { Write-Host 'Hosting stopped.' }
    }
    $code
}

switch ($Action) {
    'Password' {
        if ($Remove) { $s = Read-HostSettings; $s.HomePassword = $null; Write-Json $HostSettings $s; Write-Host 'Home password removed: only devices with a key can log in now.' }
        else { Set-HomePassword }
        exit 0
    }
    'List' { Show-HostSettings; exit 0 }
    'Start' { if ($Target) { $null = Assert-Target $Target }; exit (Start-Hosting) }
}
if (-not $Name) { Stop-WithError "$Action needs the device's name." }
if ($Action -eq 'AddKey') { Add-HostDevice $Name $Key } else { Remove-HostDevice $Name }
exit 0
