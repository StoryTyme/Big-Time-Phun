#Requires -PSEdition Desktop
# Decides each login to your hosted collection: rclone serve sftp runs this file (--auth-proxy, set up by Host-Collection.ps1)
# with the login on its input, and serves what it answers. It stands alone (no RomDats.ps1), so a login takes a moment.
#   collection   your collection, read only (nothing can be added, changed or deleted through it)
#   send         the device's own arrivals folder: new games wait there until this computer adds them
#   board        the device's own folder of the message board: the host puts the board in it and picks up messages
#                (Board.ps1)
#   remove       the device's own requests folder: what it asks this computer to delete, checked against the delete password
#                by the host itself (Host-Collection.ps1); this login can't delete anything either
#   pair         with the one-time code the host shows for ten minutes (Pair a device): a folder where a new device leaves
#                its public key and a name. Nothing is let in by that: whoever sits at the host approves it, or not
# A device's key works on your own network; from outside it the internet password is needed too, which only the Python version
# (host_login.py) can ask for so far: this one lets nobody in from there, unless that was turned off. The home password works
# only on your own network.
param([switch]$Define)   # -Define: only the functions, for tests
$ErrorActionPreference = 'Stop'
$MaxTries = 10; $TryMinutes = 10   # wrong passwords from one address before it is refused for a while
$Stale = 60                        # seconds without a sign of life from the host before every login is refused
$Utf8 = New-Object Text.UTF8Encoding $false

# An address on your own network. Not the router's own: some routers put their address on what comes from the internet.
function Test-HomeAddress ([string]$Ip, [string[]]$Gateways) {
    $a = $null
    if (-not [Net.IPAddress]::TryParse(($Ip -split '%')[0], [ref]$a)) { return $false }
    if ($a.IsIPv4MappedToIPv6) { $a = $a.MapToIPv4() }
    if ($Gateways -contains $a.ToString()) { return $false }
    $b = $a.GetAddressBytes()
    if ($b.Length -eq 4) {
        return ($b[0] -eq 127 -or $b[0] -eq 10 -or ($b[0] -eq 172 -and $b[1] -ge 16 -and $b[1] -le 31) -or ($b[0] -eq 192 -and $b[1] -eq 168) -or ($b[0] -eq 169 -and $b[1] -eq 254))
    }
    [Net.IPAddress]::IsLoopback($a) -or ($b[0] -band 0xFE) -eq 0xFC -or ($b[0] -eq 0xFE -and ($b[1] -band 0xC0) -eq 0x80)
}

function Test-HomePassword ($Rec, [string]$Pw) {
    if (-not $Rec -or -not $Pw) { return $false }
    $kdf = New-Object Security.Cryptography.Rfc2898DeriveBytes ($Utf8.GetBytes($Pw)), ([Convert]::FromBase64String($Rec.Salt)), ([int]$Rec.Iterations), ([Security.Cryptography.HashAlgorithmName]::SHA256)
    try { $got = $kdf.GetBytes(32) } finally { $kdf.Dispose() }
    $want = [Convert]::FromBase64String($Rec.Hash)
    if ($got.Length -ne $want.Length) { return $false }
    $d = 0; for ($i = 0; $i -lt $got.Length; $i++) { $d = $d -bor ($got[$i] -bxor $want[$i]) }
    $d -eq 0
}

# Wrong tries of the last minutes kept in this file
function Get-RecentTries ([string]$File) {
    $recent = 0; $now = Get-UnixTime
    if ([IO.File]::Exists($File)) { foreach ($x in ([IO.File]::ReadAllText($File) -split '\s+')) { $n = 0L; if ([long]::TryParse($x, [ref]$n) -and $n -gt $now - $TryMinutes * 60) { $recent++ } } }
    $recent
}
function Add-Try ([string]$File) { $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($File)); [IO.File]::AppendAllText($File, "$(Get-UnixTime)`n") }

# A new device with the one-time code: its own folder, named after its address, which is all it can reach
function Get-PairAnswer ([string]$Dir, $Q, [string]$Ip) {
    $no = { param($Why) @{ Answer = $null; Who = $Why } }
    $p = $null; try { $p = [IO.File]::ReadAllText([IO.Path]::Combine($Dir, 'pairing.json')) | ConvertFrom-Json } catch { $null = $_ }
    if (-not $p -or (Get-UnixTime) -gt [long]$p.Until) { return & $no 'nobody is pairing a device here now (Pair a device, on the host)' }
    $tries = [IO.Path]::Combine($Dir, 'tries', 'pair.txt')   # all addresses together: a code is guessed at ten times at most
    if ((Get-RecentTries $tries) -ge $MaxTries) { return & $no 'too many wrong pairing codes; start pairing again on the host' }
    if ($Q.public_key -or -not (Test-HomePassword $p (([string]$Q.pass).ToUpperInvariant() -creplace '[^A-Z0-9]', ''))) { Add-Try $tries; return & $no 'a wrong pairing code' }
    $name = ($Ip -split '%')[0] -replace '[^0-9a-zA-Z.]', '_'; if (-not $name) { $name = 'unknown' }
    $box = [IO.Path]::Combine($Dir, 'pairing', $name)
    $null = [IO.Directory]::CreateDirectory($box)
    @{ Who = 'A new device'; Answer = [ordered]@{ type = 'local'; _root = $box } }
}

function Get-UnixTime { [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }

# @{ Answer = the folder to serve, as rclone's settings, or $null; Who = the device, or why not }
function Get-LoginAnswer ([string]$Dir, $Q) {
    $no = { param($Why) @{ Answer = $null; Who = $Why } }
    $runFile = [IO.Path]::Combine($Dir, 'run.json')
    try {
        if (-not [IO.File]::Exists($runFile) -or ([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($runFile)).TotalSeconds -gt $Stale) { return & $no 'the host is not running' }
        $run = [IO.File]::ReadAllText($runFile) | ConvertFrom-Json
        $s = $(for ($try = 1; ; $try++) {   # (it may be being saved right now)
            try { [IO.File]::ReadAllText([IO.Path]::Combine($Dir, 'settings.json')) | ConvertFrom-Json; break } catch { if ($try -ge 10) { throw }; [Threading.Thread]::Sleep(50) }
        })
    } catch { return & $no 'the host is not running' }
    $user = [string]$Q.user; $ip = [string]$Q.client_ip
    $pullOnly = [bool]$s.NoPushes   # (set in the Python version, for all devices or for one)
    # your own network only: until it is chosen (in the Python version), unless the internet was set up already
    $localOnly = $(if ($s.LocalOnly -is [bool]) { $s.LocalOnly } else { -not $s.OutsidePassword -and -not ($s.OutsideKeyOnly -is [bool] -and $s.OutsideKeyOnly) })
    if ($localOnly -and -not (Test-HomeAddress $ip @($run.Gateways))) { return & $no 'an address outside your network, and this host is for your own network only' }
    if ($user -ceq 'pair') { return Get-PairAnswer $Dir $Q $ip }
    if ($user -cnotin 'collection', 'send', 'remove', 'board') { return & $no "no login named '$($user.Substring(0, [Math]::Min(40, $user.Length)))'" }
    if ($Q.public_key) {
        $dev = @($s.Devices | Where-Object { $_ -and $_.Key -ceq [string]$Q.public_key })[0]
        if (-not $dev) { return & $no 'an unknown key' }
        $who = [string]$dev.Name
        if ($dev.PullOnly) { $pullOnly = $true }
        if ($s.OutsideKeyOnly -isnot [bool] -or -not $s.OutsideKeyOnly) {
            if (-not (Test-HomeAddress $ip @($run.Gateways))) { return & $no "$who is outside your network: the internet password is needed there, and only the Python version can ask for it (or: .\Host-Collection.ps1 InternetPassword -Required Off)" }
        }
    } else {
        if (-not (Test-HomeAddress $ip @($run.Gateways))) { return & $no 'a password from outside your network (a key is needed there)' }
        $tries = [IO.Path]::Combine($Dir, 'tries', (($ip -replace '[^0-9a-zA-Z.]', '_') + '.txt'))
        if ((Get-RecentTries $tries) -ge $MaxTries) { return & $no 'too many wrong passwords; try again later' }
        if (-not (Test-HomePassword $s.HomePassword ([string]$Q.pass))) {
            Add-Try $tries
            return & $no 'a wrong password'
        }
        $who = "Home $ip"
    }
    if ($user -ceq 'collection') {
        # two upstreams, both read only: a union needs two (the second holds just the note that says this is a ROM tools host)
        $up = (@([string]$run.Collection, [IO.Path]::Combine($Dir, $(if ($pullOnly) { 'about-pull-only' } else { 'about' }))) | ForEach-Object { '"' + $_.Replace('\', '/').Replace('"', '""') + ':ro"' }) -join ' '
        return @{ Who = $who; Answer = [ordered]@{ type = 'union'; _root = ''; upstreams = $up; create_policy = 'ff'; action_policy = 'all'; search_policy = 'ff' } }
    }
    if ($user -cin 'send', 'remove' -and $pullOnly) { return & $no "$who may only copy from here (pull only)" }
    if ($user -ceq 'remove' -and -not $s.DeletePassword) { return & $no 'deletes are off here (no delete password is set)' }
    $name = ($who -replace '[^\w .()-]', '_').Trim(' ', '.'); if (-not $name) { $name = 'device' }
    $box = [IO.Path]::Combine($(if ($user -ceq 'send') { [string]$run.Arrivals } else { [IO.Path]::Combine($Dir, $(if ($user -ceq 'board') { 'board' } else { 'requests' })) }), $name)
    $null = [IO.Directory]::CreateDirectory($box)
    if ($user -ceq 'board') {   # a connected device looks every few seconds: noted here, not in the list of logins
        $seen = [IO.Path]::Combine($Dir, 'seen'); $null = [IO.Directory]::CreateDirectory($seen)
        [IO.File]::WriteAllText([IO.Path]::Combine($seen, "$name.json"), (ConvertTo-Json -InputObject @{ Who = $who } -Compress), $Utf8)
    }
    @{ Who = $who; Answer = [ordered]@{ type = 'local'; _root = $box } }
}
if ($Define) { return }

$in = New-Object IO.StreamReader ([Console]::OpenStandardInput()), $Utf8
$q = $in.ReadToEnd() | ConvertFrom-Json
$r = Get-LoginAnswer $env:ROM_HOST_STATE $q
$u = [string]$q.user
$note = [ordered]@{ Time = (Get-UnixTime); Ip = [string]$q.client_ip; User = $u.Substring(0, [Math]::Min(40, $u.Length)); Ok = [bool]$r.Answer }
$note[$(if ($r.Answer) { 'Who' } else { 'Why' })] = [string]$r.Who
if (-not ($r.Answer -and $u -ceq 'board')) {
$line = $Utf8.GetBytes((ConvertTo-Json -InputObject $note -Compress) + "`n")
for ($i = 0; $i -lt 20; $i++) {   # two logins at the same moment take turns
    try { $f = [IO.File]::Open([IO.Path]::Combine($env:ROM_HOST_STATE, 'logins.txt'), 'Append', 'Write', 'Read'); try { $f.Write($line, 0, $line.Length) } finally { $f.Dispose() }; break }
    catch { Start-Sleep -Milliseconds 25 }
}
}
if (-not $r.Answer) { [Console]::Error.WriteLine([string]$r.Who); exit 1 }
$out = $Utf8.GetBytes((ConvertTo-Json -InputObject $r.Answer -Compress) + "`n")
$o = [Console]::OpenStandardOutput(); $o.Write($out, 0, $out.Length); $o.Flush()
exit 0
