#Requires -PSEdition Desktop
# Your saved servers and logging in to one with rclone. Loaded by Sync-Remote.ps1 and Export-Roms.ps1 after RomDats.ps1 and
# RemoteTools.ps1; the Python version has all of it in remote.py.
$RemotesFile = Join-Path $UserDir 'remotes.json'
$KnownHosts = Join-Path $UserDir 'known_hosts'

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
function Get-RemotePassword ($R) {
    $envName = 'ROM_SFTP_PASSWORD_' + ($R.Name.ToUpper() -replace '[^A-Z0-9]', '_')
    $pw = [Environment]::GetEnvironmentVariable($envName); if (-not $pw) { $pw = $env:ROM_SFTP_PASSWORD }
    if (-not $pw -and (Test-CanAsk)) { $pw = Read-Secret "  password for $($R.User)@$($R.Host)" }
    if (-not $pw) {
        Write-Host ("$($R.Name) logs in with a password, and none was given: set $envName (or ROM_SFTP_PASSWORD) for this run, " +
            "or better, use an SSH key (.\Sync-Remote.ps1 Add $($R.Name) -Key FILE ...), which also lets pushes run unattended.") -ForegroundColor Red
        exit 1
    }
    $pw
}

# rclone's settings for this remote, as environment variables of this process, so no password is on a command line or in a file
function Set-RcloneEnv ($R, [string]$Rclone, [string]$Password) {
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
}

function Clear-RcloneEnv { foreach ($v in @(Get-ChildItem env: | Where-Object { $_.Name -like 'RCLONE_SFTP_*' })) { Remove-Item "env:$($v.Name)" } }

function Get-RemotePath ($R, [string]$Sub = '') {
    if ($R.Path -eq '/') { return ":sftp:/$Sub" }
    $base = "$($R.Path)".TrimEnd('/')
    ':sftp:' + $(if ($base -and $Sub) { "$base/$Sub" } elseif ($base) { $base } else { $Sub })
}

$Hints = @(
    @('unable to authenticate|permission denied \(publickey|ssh: handshake failed: .*auth', 'The server refused the login: check the user name and the key or password. (A ROM tools host outside your network may want its internet password, which only the Python version can give.)'),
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
