#Requires -PSEdition Desktop
# Your saved servers and logging in to one with rclone. Loaded by Sync-Remote.ps1 and Export-Roms.ps1 after RomDats.ps1 and
# RemoteTools.ps1; the Python version has all of it in remote.py.
$RemotesFile = Join-Path $UserDir 'remotes.json'
$KnownHosts = Join-Path $UserDir 'known_hosts'
. "$PSScriptRoot\HostLogin.ps1" -Define   # what counts as your own network

function Read-Remotes {
    if (-not (Test-Path -LiteralPath $RemotesFile)) { return @() }
    try { $j = [IO.File]::ReadAllText($RemotesFile) | ConvertFrom-Json } catch { return @() }
    @($j.Remotes | Where-Object { $_ -and $_.Name })
}

function Get-Remote ([string]$N) {
    $r = @(Read-Remotes | Where-Object { $_.Name -ieq $N })[0]
    if (-not $r -and $N) { $r = @(Read-Remotes | Where-Object { $_.Nickname -ieq $N })[0] }
    if (-not $r) {
        $names = (@(Read-Remotes) | ForEach-Object { $_.Name }) -join ', '
        Write-Host "No remote named '$N'. Saved: $(if ($names) { $names } else { 'none yet (.\Sync-Remote.ps1 Add)' })" -ForegroundColor Red; exit 1
    }
    $r
}

# What a remote is called on screen: its nickname, or its name
function Get-Title ($R) { if ($R.Nickname) { [string]$R.Nickname } else { [string]$R.Name } }

function Get-LastError ($Lines) { $l = @($Lines | Where-Object { "$_".Trim() }); if ($l.Count) { $l[-1] } else { 'no message' } }

function Get-HostToken ($R) { $p = if ($R.Port) { [int]$R.Port } else { 22 }; if ($p -eq 22) { $R.Host } else { "[$($R.Host)]:$p" } }

function Get-KnownKeys ($R) {
    $tok = Get-HostToken $R
    if (-not (Test-Path -LiteralPath $KnownHosts)) { return @() }
    @(foreach ($line in [IO.File]::ReadAllLines($KnownHosts)) {
        $p = @($line.Trim() -split '\s+')
        if ($p.Count -ge 3 -and (@($p[0] -split ',') -contains $tok)) { , @($p[1], $p[2]) } })
}

# Key exchanges every OpenSSH since 6.5 can do, and the kinds of server key to ask for, one at a time
$SafeKex = 'curve25519-sha256@libssh.org,ecdh-sha2-nistp256'
$KeyKinds = [ordered]@{ ed25519 = 'ssh-ed25519'; ecdsa = 'ecdsa-sha2-nistp256,ecdsa-sha2-nistp384,ecdsa-sha2-nistp521'; rsa = 'rsa-sha2-512,rsa-sha2-256' }

# The server's keys of these kinds, read with ssh itself: it notes them in a temporary file and stops before any login. For when
# ssh-keyscan can't: the one in Windows offers a key exchange it can't do (sntrup761), which newer servers pick.
function Get-KeysBySsh ($R, [string[]]$Kinds) {
    $exe = (Get-Command ssh -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (-not $exe) { $p = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'; if (Test-Path -LiteralPath $p) { $exe = $p } }
    if (-not $exe) { return }
    $port = if ($R.Port) { [int]$R.Port } else { 22 }
    foreach ($kind in $Kinds) {
        $kh = Join-Path ([IO.Path]::GetTempPath()) ('romkeys-' + [Guid]::NewGuid().ToString('N'))
        $list = @('-F', 'none', '-p', [string]$port)
        foreach ($o in @("KexAlgorithms=$SafeKex", "HostKeyAlgorithms=$($KeyKinds[$kind])", 'StrictHostKeyChecking=accept-new', "UserKnownHostsFile=`"$kh`"",
                'GlobalKnownHostsFile=NUL', 'HashKnownHosts=no', 'BatchMode=yes', 'PreferredAuthentications=none', 'ConnectTimeout=10')) { $list += '-o', $o }
        try {
            $null = Invoke-Capture $exe ($list + @('-l', $(if ($R.User) { $R.User } else { 'keycheck' }), $R.Host, 'exit')) ''
            if (Test-Path -LiteralPath $kh) {
                foreach ($line in [IO.File]::ReadAllLines($kh)) { $p = @($line.Trim() -split '\s+'); if ($p.Count -ge 3) { , @($p[1], $p[2]) } }
            }
        } finally { if (Test-Path -LiteralPath $kh) { Remove-Item -LiteralPath $kh -Force } }
    }
}

# With as few connections as possible, as servers block an address for a while after many short ones: only the kind
# of key remembered for this server, or, the first time, one kind and then the others.
function Get-ServerKeys ($R) {
    $exe = (Get-Command ssh-keyscan -ErrorAction SilentlyContinue).Source
    if (-not $exe) { $p = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh-keyscan.exe'; if (Test-Path -LiteralPath $p) { $exe = $p } }
    if (-not $exe) {
        Write-Host "ssh-keyscan (part of OpenSSH) is needed to check the server's key. Windows: Settings > System > Optional features > OpenSSH Client." -ForegroundColor Red; exit 1
    }
    $port = if ($R.Port) { [int]$R.Port } else { 22 }
    $scan = {
        param([string[]]$Kinds)
        $res = Invoke-Capture $exe @('-T', '10', '-t', ($Kinds -join ','), '-p', [string]$port, $R.Host)
        $err = @($res[2] | Where-Object { $_ -notmatch '^#' })
        @{ Keys = @(foreach ($line in $res[1]) { $p = @("$line".Trim() -split '\s+'); if ($p.Count -ge 3 -and -not "$line".StartsWith('#')) { , @($p[1], $p[2]) } })
            Answered = [bool]@((@($res[1]) + @($res[2])) -match 'SSH-').Count
            Why = $(if ($err.Count) { $err[-1] } else { 'no answer' }) }
    }
    $types = @(Get-KnownKeys $R | ForEach-Object { $_[0] })
    $known = @($KeyKinds.Keys | Where-Object { $k = $_; @($types | Where-Object { $_ -like "*$k*" }).Count } | Select-Object -First 1)
    $first = if ($known.Count) { $known } else { @('ed25519') }
    $others = @($KeyKinds.Keys | Where-Object { $first -notcontains $_ })
    $s = & $scan $first
    $keys = @($s.Keys)
    if ($keys.Count -and -not $known.Count) { $keys += @((& $scan $others).Keys) }
    elseif (-not $keys.Count -and $s.Answered) {
        $keys = @(Get-KeysBySsh $R $first)
        if (-not $known.Count -or -not $keys.Count) { $keys += @(Get-KeysBySsh $R $others) }
    }
    if (-not $keys.Count -and $s.Answered) {
        Write-Host "$($R.Host) port $port answered, but its key could not be read ($($s.Why)). Wait a minute and try again; if it stays, a newer OpenSSH client on this computer may help." -ForegroundColor Red; exit 1
    }
    if (-not $keys.Count) {
        Write-Host "Could not reach $($R.Host) port $port to read its key ($($s.Why)). Is the server on, and the address right? After several tries in a row a server can refuse for a minute; then wait and try again." -ForegroundColor Red; exit 1
    }
    $keys
}

function Test-SameKey ($A, $List) { foreach ($k in $List) { if ($k[0] -eq $A[0] -and $k[1] -eq $A[1]) { return $true } }; $false }

# Checks the server's key against the one remembered; the first time, shows it and remembers it once confirmed
# ($Accept $true; $null asks when there is someone to ask). Returns $true when the key is trusted.
function Confirm-ServerKey ($R, $Accept) {
    $scanned = @(Get-ServerKeys $R)
    $known = @(Get-KnownKeys $R)
    if ($known.Count) {
        foreach ($k in $scanned) { if (Test-SameKey $k $known) { Write-Host "  Server key: $(Get-Fingerprint $k[1]) (as remembered)"; return $true } }
        Write-Warning ("THE SERVER'S KEY HAS CHANGED for $($R.Host). It may have been reinstalled, or someone may be in between. " +
            "Remembered: $((@($known | ForEach-Object { Get-Fingerprint $_[1] })) -join ', '); now: $((@($scanned | ForEach-Object { Get-Fingerprint $_[1] })) -join ', '). " +
            "Nothing was sent. If you know why it changed, remove its line from $KnownHosts and test again.")
        return $false
    }
    Write-Host "  $($R.Host) has not been seen before. Its key fingerprints:"
    foreach ($k in $scanned) { Write-Host "    $($k[0])  $(Get-Fingerprint $k[1])" }
    Write-Host "  Compare them with the server's own (on the server: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub)."
    if ($null -eq $Accept -and (Test-CanAsk)) { $Accept = (Read-Host '  Trust this server? [y/N]').Trim() -match '^(y|yes)$' }
    if (-not $Accept) { Write-Host "  Not trusted; nothing was sent. To trust it: .\Sync-Remote.ps1 Test $($R.Name) -Trust"; return $false }
    $null = [IO.Directory]::CreateDirectory($UserDir)
    $lines = (@($scanned | ForEach-Object { "$(Get-HostToken $R) $($_[0]) $($_[1])" }) -join "`n") + "`n"
    [IO.File]::AppendAllText($KnownHosts, $lines, $Utf8)
    Write-Host '  Trusted and remembered.'
    $true
}

# ------------------------------------------------------------------ running rclone
# Stops with this message: the run, or (while $script:LoginThrows) only the login, for who wants to show it itself
$script:LoginThrows = $false
function Stop-Login ([string]$Text) { if ($script:LoginThrows) { throw $Text }; Write-Host $Text -ForegroundColor Red; exit 1 }
function Get-RemotePassword ($R) {
    $envName = 'ROM_SFTP_PASSWORD_' + ($R.Name.ToUpper() -replace '[^A-Z0-9]', '_')
    $pw = [Environment]::GetEnvironmentVariable($envName); if (-not $pw) { $pw = $env:ROM_SFTP_PASSWORD }
    if (-not $pw -and (Test-CanAsk)) { $pw = Read-Secret "  password for $($R.User)@$($R.Host)" }
    if (-not $pw) {
        Stop-Login ("$($R.Name) logs in with a password, and none was given: set $envName (or ROM_SFTP_PASSWORD) for this run, " +
            "or better, use an SSH key (.\Sync-Remote.ps1 Add $($R.Name) -Key FILE ...), which also lets pushes run unattended.")
    }
    $pw
}

# ---- a host outside your network: its key opens only the gate, until the internet password is given there
$script:Secrets = @{}   # remote -> the secret of this run's connection

# The host is not on this computer's own network (then it may want the internet password)
function Test-Outside ($R) {
    try { $all = @([Net.Dns]::GetHostAddresses([string]$R.Host)) } catch { return $false }   # (not found: the login itself will say so)
    -not @($all | Where-Object { Test-HomeAddress $_.ToString() @() }).Count
}
# A ROM tools host this computer has no key for
function Test-NeedsPairing ($R) { [bool]$R.ToolsHost -and -not $R.Key -and -not $R.Agent }
# The same login to a ROM tools host under another of its names (with the secret of this connection, when it has one)
function Set-LoginName ([string]$Name) { $env:RCLONE_SFTP_USER = @(@($Name) + @(([string]$env:RCLONE_SFTP_USER -split '\.') | Select-Object -Skip 1)) -join '.' }

$GateQuick = @('--retries', '1', '--low-level-retries', '1', '--contimeout', '15s', '--timeout', '30s')
function Invoke-GateRclone ([string]$Rclone, [string[]]$Arguments) { Invoke-Capture $Rclone (@($Arguments) + $GateQuick + $NoConfig) }
function Read-GateFile ($Res) { if (-not $Res[0]) { try { ($Res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } } }
# Puts a small request in the gate; $true when it arrived
function Send-GateFile ([string]$Rclone, [string]$Id, $Data) {
    $tmp = [IO.Path]::GetTempFileName()
    try { [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $Data -Compress), $Utf8); -not (Invoke-GateRclone $Rclone @('copyto', $tmp, ":sftp:$Id.json"))[0] }
    finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
}
function Get-InternetPassword ($R) {
    $name = 'ROM_INTERNET_PASSWORD_' + ($R.Name.ToUpper() -replace '[^A-Z0-9]', '_')
    $pw = [Environment]::GetEnvironmentVariable($name); if (-not $pw) { $pw = $env:ROM_INTERNET_PASSWORD }
    if (-not $pw -and (Test-CanAsk)) { $pw = Read-Secret "  Internet password of $(Get-Title $R)" }
    if (-not $pw) { Stop-Login "$(Get-Title $R) is outside your network and wants its internet password besides your key, and none was given: set $name (or ROM_INTERNET_PASSWORD) for this run. It is never saved." }
    $pw
}
# The secret for this connection, or '' when the host doesn't want the internet password here (or can't be asked: then the login
# after this says why). Stops when the password is missing or wrong. (The login is set already.)
function Get-GateSecret ($R, [string]$Rclone) {
    $title = Get-Title $R; $pw = ''; $unread = 0; $endAll = [DateTime]::UtcNow.AddSeconds(90); $was = $env:RCLONE_SFTP_USER
    $env:RCLONE_SFTP_USER = 'gate'
    try {
        # (each question counts for one answer: with several programs of this device connecting at once, the others ask again)
        while ([DateTime]::UtcNow -lt $endAll) {
            $res = Invoke-GateRclone $Rclone @('cat', ':sftp:gate.json'); $q = Read-GateFile $res
            if (-not $q) {
                $unread++
                if ($unread -gt 10 -or (($res[2] -join "`n").ToLower()) -match (@($Hints[0..2] | ForEach-Object { $_[0] }) -join '|')) { return '' }   # an older host, a key it doesn't know, or not reached
                Start-Sleep -Seconds 1; continue   # (just let in, or a new question is being put there: the host is getting ready)
            }
            if (-not $q.Need) { return '' }
            if (-not $q.Salt) { Stop-Login "$title lets nobody in from outside its network yet: set an internet password there first (Host my collection, or .\Host-Collection.ps1 InternetPassword)." }
            if (-not $pw) { $pw = Get-InternetPassword $R }
            $id = [Guid]::NewGuid().ToString('N'); $key = Get-Derived $pw ([Convert]::FromBase64String([string]$q.Salt)) ([int]$q.Iterations)
            if (-not (Send-GateFile $Rclone $id ([ordered]@{ Id = $id; Nonce = [string]$q.Nonce; Proof = (Get-GateProof $key 'proof' $q.Nonce $id) }))) { Stop-Login "The internet password could not be given to ${title}: the connection broke off. Try again." }
            $a = $null; $end = [DateTime]::UtcNow.AddSeconds(30)
            while (-not $a -and [DateTime]::UtcNow -lt $end) { Start-Sleep -Milliseconds 700; $a = Read-GateFile (Invoke-GateRclone $Rclone @('cat', ":sftp:$id.answer.json")) }
            if (-not $a) { break }
            if ($a.Ok) { return (Get-GateProof $key 'secret' $q.Nonce $id) }
            if (-not $a.Again) { Stop-Login "$title refused the login: $(if ($a.Why) { $a.Why } else { 'no reason given' })." }
            Start-Sleep -Milliseconds (Get-Random -Minimum 100 -Maximum 1500)
        }
        Stop-Login "$title did not answer about the internet password. Is it still hosting? Try again."
    } finally { $env:RCLONE_SFTP_USER = $was }
}
# Tells the hosts that this run is done: its secrets work no more. Gives back what it is given, for: exit (Close-Logins (...))
function Close-Logins ($Code) {
    foreach ($n in @($script:Secrets.Keys)) {
        $x = $script:Secrets[$n]; $script:Secrets.Remove($n)
        if (-not $x.Secret) { continue }
        try { Set-RcloneEnv $x.Remote $x.Rclone -NoGate; $env:RCLONE_SFTP_USER = 'gate'; $null = Send-GateFile $x.Rclone ([Guid]::NewGuid().ToString('N')) @{ End = $x.Secret } } catch { $null = $_ } finally { Clear-RcloneEnv }
    }
    $Code
}
# After a refused login: what to say when it was refused because the host disconnected this device (Kick), else ''. (The login is set.)
function Get-KickedText ($R, [string]$Rclone) {
    if (-not $R.ToolsHost) { return '' }
    $was = $env:RCLONE_SFTP_USER; $env:RCLONE_SFTP_USER = 'notice'
    try { $x = Read-GateFile (Invoke-GateRclone $Rclone @('cat', ':sftp:why.json')) } finally { $env:RCLONE_SFTP_USER = $was }
    $left = $(if ($x.Kicked) { [double]$x.Kicked - [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() } else { 0 })
    if ($left -gt 0) { "$(Get-Title $R) disconnected this computer. You can connect again in $([Math]::Max(1, [Math]::Round($left / 60))) minute(s)." } else { '' }
}

# rclone's settings for this remote, as environment variables of this process, so no password is on a command line or in a file.
# A ROM tools host outside your network is given its internet password first (the gate).
function Set-RcloneEnv ($R, [string]$Rclone, [string]$Password, [switch]$NoGate) {
    if ($R.User -cne 'pair' -and (Test-NeedsPairing $R) -and (Test-Outside $R)) {
        Stop-Login ("This computer is not paired with $(Get-Title $R) yet, and from outside its network a password alone doesn't get in. On the host: Start hosting, " +
            "Pair a device. Here: press Pair... and type the code it shows (or: .\Sync-Remote.ps1 Pair $($R.Name)).")
    }
    foreach ($v in @(Get-ChildItem env: | Where-Object { $_.Name -like 'RCLONE_*' })) { Remove-Item "env:$($v.Name)" }
    $env:RCLONE_SFTP_HOST = $R.Host; $env:RCLONE_SFTP_USER = $R.User
    $env:RCLONE_SFTP_PORT = [string]$(if ($R.Port) { [int]$R.Port } else { 22 })
    $env:RCLONE_SFTP_KNOWN_HOSTS_FILE = $KnownHosts
    $env:RCLONE_SFTP_DISABLE_HASHCHECK = 'true'   # no shell commands on the server (handhelds often have no md5sum): sizes and dates decide
    if ($R.Key) { $env:RCLONE_SFTP_KEY_FILE = $R.Key }
    elseif ($R.Agent) { $env:RCLONE_SFTP_KEY_USE_AGENT = 'true' }
    else {
        $pw = if ($Password) { $Password } else { Get-RemotePassword $R }
        $res = Invoke-Capture $Rclone @('obscure', '-', $NoConfig) $pw
        if ($res[0]) { Write-Host "rclone could not take the password: $($res[2] -join ' ')" -ForegroundColor Red; exit 1 }
        $env:RCLONE_SFTP_PASS = "$($res[1])".Trim()
    }
    if (-not $NoGate -and $R.ToolsHost -and ($R.Key -or $R.Agent) -and @(Get-KnownKeys $R).Count -and (Test-Outside $R)) {
        $n = [string]$R.Name
        if (-not $script:Secrets[$n]) { $script:Secrets[$n] = @{ Secret = [string](Get-GateSecret $R $Rclone); Remote = $R; Rclone = $Rclone } }
        if ($script:Secrets[$n].Secret) { $env:RCLONE_SFTP_USER = "$($R.User).$($script:Secrets[$n].Secret)" }
    }
}

function Clear-RcloneEnv { foreach ($v in @(Get-ChildItem env: | Where-Object { $_.Name -like 'RCLONE_SFTP_*' })) { Remove-Item "env:$($v.Name)" } }

function Get-RemotePath ($R, [string]$Sub = '') {
    if ($R.Path -eq '/') { return ":sftp:/$Sub" }
    $base = "$($R.Path)".TrimEnd('/')
    ':sftp:' + $(if ($base -and $Sub) { "$base/$Sub" } elseif ($base) { $base } else { $Sub })
}

$Hints = @(
    @('unable to authenticate|permission denied \(publickey|ssh: handshake failed: .*auth', 'The server refused the login: check the user name and the key or password.'),
    @('knownhosts: key mismatch|key is unknown', "The server's key is not the trusted one: run .\Sync-Remote.ps1 Test NAME."),
    @('connection refused|actively refused|no route to host|i/o timeout|no such host', 'Could not reach the server: is it on, and are the address and port right?'),
    @('permission denied', 'The server would not let this user write there: check the folder and its permissions. (A key sent as pull only never can: send it again for pull and push.)'))
function Get-Hint ([string]$Text) { foreach ($h in $Hints) { if ($Text -match $h[0]) { return $h[1] } }; $null }

# Runs rclone, its messages shown as they come; returns @(exit code, a hint for a known failure)
function Invoke-Rclone ([string]$Rclone, [string[]]$Arguments) {
    $tail = New-Object Collections.Generic.List[string]
    $psi = New-Object Diagnostics.ProcessStartInfo $Rclone, ((@(@($Arguments) + $NoConfig | ForEach-Object { if ($_ -match '[\s"]' -or $_ -eq '') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } })) -join ' ')
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $psi.RedirectStandardError = $true; $psi.StandardErrorEncoding = $Utf8   # rclone says everything there, in UTF-8 (names with accents)
    $proc = [Diagnostics.Process]::Start($psi)
    try {
        while ($null -ne ($raw = $proc.StandardError.ReadLine())) {
            $line = ($raw -replace '^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d (NOTICE|INFO) *: +', '').TrimEnd()
            if ($line -like '*directory modification time*') { continue }
            Write-Host "  $line"
            $tail.Add($line); if ($tail.Count -gt 60) { $tail.RemoveAt(0) }
        }
        $proc.WaitForExit(); $code = $proc.ExitCode
    } finally { if (-not $proc.HasExited) { $proc.Kill() } }   # Ctrl+C here stops rclone too
    $hint = if ($code) { Get-Hint (($tail -join "`n").ToLower()) } else { $null }
    , @($code, $hint)
}

# The files of a system folder, as paths inside it with / (not the reports these tools write: _*.csv)
function Get-LocalFiles ([string]$Dir) {
    $files = @{}
    $root = $Dir.TrimEnd('\') + '\'
    foreach ($f in @(Get-ChildItem -LiteralPath $Dir -File -Recurse -Force)) {
        $rel = $f.FullName.Substring($root.Length) -replace '\\', '/'
        if ($f.Name -like '*.part' -or $f.Name -like '_*.csv') { continue }
        $files[$rel] = $f.Length
    }
    $files
}

function Get-MissingKind ([string]$N) { if ($N -match '\((Aftermarket|WonderWitch)\)') { 'Homebrew' } elseif ($N -match '\(Unl\)') { 'Unlicensed' } else { 'Licensed' } }
