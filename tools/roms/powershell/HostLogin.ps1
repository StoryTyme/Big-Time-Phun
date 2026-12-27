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
#   gate         where a device from outside your network shows it knows the internet password (HostGate.ps1 checks it). It gets
#                a secret for that connection only, which its other logins must carry: collection.<secret>, send.<secret>...
#   notice       only read: why a device that was let in before is turned away for the moment (Host-Collection.ps1 Kick)
# A device's key works on your own network; from outside it the internet password is needed too, unless you turned that off.
# The home password works only on your own network. With the host set to your own network only, nothing from outside it gets in.
# The Python version (host_login.py) is its twin.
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
function Get-TriesFile ([string]$Dir, [string]$Who) { if (-not $Who) { $Who = 'unknown' }; [IO.Path]::Combine($Dir, 'tries', (($Who -replace '[^0-9a-zA-Z.]', '_') + '.txt')) }

# Refuses a login without a key that is known here. An address outside your network that keeps trying is blocked until it has
# been quiet for a while: then nothing is looked at any more, and it is said once.
function Get-StrangerAnswer ([string]$Dir, [string]$Ip, [string]$Why) {
    $tries = Get-TriesFile $Dir "out-$Ip"; $was = Get-RecentTries $tries
    # only the last ones count, so the file stays small however often somebody tries
    $last = @(try { [IO.File]::ReadAllText($tries) -split '\s+' | Where-Object { $_ } | Select-Object -Last ($MaxTries * 2) } catch { $null = $_ })
    try { $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($tries)); [IO.File]::WriteAllText($tries, ((@($last) + "$(Get-UnixTime)") -join "`n") + "`n") } catch { $null = $_ }   # (another login of the same address writes it now)
    if ($was -ge $MaxTries) { return @{ Answer = $null; Quiet = $true; Who = 'too many refused logins from this address' } }
    @{ Answer = $null; Who = $Why + $(if ($was -eq $MaxTries - 1) { ". That was $MaxTries refused logins: this address is blocked until it stops trying for $TryMinutes minutes" }) }
}

# A small file the host may be saving right now; $null when it isn't there
function Read-HostFile ([string]$File) {
    for ($try = 0; $try -lt 10; $try++) {
        if (-not [IO.File]::Exists($File)) { return $null }
        try { return [IO.File]::ReadAllText($File) | ConvertFrom-Json } catch { [Threading.Thread]::Sleep(50) }
    }
}
# Until when a device the host disconnected is turned away, or 0
function Get-KickedUntil ([string]$Dir, [string]$Who) {
    $j = Read-HostFile ([IO.Path]::Combine($Dir, 'kicked.json')); if (-not $j) { return 0 }
    $until = $j.PSObject.Properties[$Who]; if ($until -and [double]$until.Value -gt (Get-UnixTime)) { [double]$until.Value } else { 0 }
}
# A device's folder: on the board, in the arrivals
function Get-SafeDevice ([string]$Who) { $n = ($Who -replace '[^\w .()-]', '_').Trim(' ', '.'); if ($n) { $n } else { 'device' } }
function Get-Sha256 ([string]$Text) { $h = [Security.Cryptography.SHA256]::Create(); try { -join ($h.ComputeHash($Utf8.GetBytes($Text)) | ForEach-Object { $_.ToString('x2') }) } finally { $h.Dispose() } }
function Get-DeviceId ([string]$Key) { (Get-Sha256 $Key).Substring(0, 32) }
# The device gave the internet password for this connection (HostGate.ps1 keeps the list, of hashes only)
function Test-Session ([string]$Dir, [string]$Key, [string]$Secret) {
    if (-not $Secret) { return $false }
    $j = Read-HostFile ([IO.Path]::Combine($Dir, 'sessions.json')); if (-not $j) { return $false }
    $mine = $j.PSObject.Properties[(Get-DeviceId $Key)]; if (-not $mine) { return $false }
    $h = Get-Sha256 $Secret; $good = $false   # (a hash of a long random secret: comparing it gives nothing away)
    foreach ($x in @($mine.Value)) { if ($x -and [string]$x.Hash -ceq $h -and (Get-UnixTime) -lt [double]$x.Until) { $good = $true } }
    $good
}
# Whether only your own network is let in. Until it is chosen: yes, unless the internet was set up already.
function Test-LocalOnly ($S) { if ($S.LocalOnly -is [bool]) { $S.LocalOnly } else { -not $S.OutsidePassword -and -not ($S.OutsideKeyOnly -is [bool] -and $S.OutsideKeyOnly) } }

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
    $user, $secret = ([string]$Q.user) -split '\.', 2   # (the secret is never written down)
    $ip = [string]$Q.client_ip; $atHome = Test-HomeAddress $ip @($run.Gateways)
    $pullOnly = [bool]$s.NoPushes; $keyOnly = $s.OutsideKeyOnly -is [bool] -and $s.OutsideKeyOnly
    $box = { param($Path, $Who) $null = [IO.Directory]::CreateDirectory($Path); @{ Who = $Who; Answer = [ordered]@{ type = 'local'; _root = $Path } } }
    if ((Test-LocalOnly $s) -and -not $atHome) { return Get-StrangerAnswer $Dir $ip 'an address outside your network, and this host is for your own network only' }   # (whatever it has to show)
    if ($user -ceq 'pair') { return Get-PairAnswer $Dir $Q $ip }
    $refuse = { param($Why) if ($atHome) { & $no $Why } else { Get-StrangerAnswer $Dir $ip $Why } }
    if ($user -cnotin 'collection', 'send', 'remove', 'board', 'gate', 'notice') { return & $refuse "no login named '$($user.Substring(0, [Math]::Min(40, $user.Length)))'" }
    if ($Q.public_key) {
        $dev = @($s.Devices | Where-Object { $_ -and $_.Key -ceq [string]$Q.public_key })[0]
        if (-not $dev) { return & $refuse 'an unknown key' }
        $who = [string]$dev.Name
        if ($dev.PullOnly) { $pullOnly = $true }
        $free = $atHome -or $keyOnly
        if ($user -ceq 'gate') { return & $box ([IO.Path]::Combine($Dir, 'gate', (Get-DeviceId $dev.Key), $(if ($free) { 'open' } else { 'ask' }))) $who }
        if (-not $free -and $user -cne 'notice' -and -not (Test-Session $Dir $dev.Key $secret)) {
            return & $no $(if ($s.OutsidePassword) { "$who is outside your network and did not give the internet password (its ROM tools need to be 1.21.0 or newer)" } else { "$who is outside your network, and no internet password is set here" })
        }
    } elseif ($user -ceq 'gate') { return & $no 'the gate needs a key' }
    else {
        if (-not $atHome) { return & $refuse 'a password from outside your network (a key is needed there)' }
        $tries = Get-TriesFile $Dir $ip
        if ((Get-RecentTries $tries) -ge $MaxTries) { return & $no 'too many wrong passwords; try again later' }
        if (-not (Test-HomePassword $s.HomePassword ([string]$Q.pass))) {
            Add-Try $tries
            return & $no 'a wrong password'
        }
        $who = "Home $ip"
    }
    $name = Get-SafeDevice $who
    if ($user -ceq 'notice') { return & $box ([IO.Path]::Combine($Dir, 'notice', $name)) $who }
    $until = Get-KickedUntil $Dir $who
    if ($until) { return & $no "$who was kicked, and can connect again at $([DateTimeOffset]::FromUnixTimeSeconds([long]$until).ToLocalTime().ToString('HH:mm'))" }
    $join = { param([string[]]$Paths) (@($Paths) | ForEach-Object { '"' + $_.Replace('\', '/').Replace('"', '""') + '"' }) -join ' ' }
    if ($user -ceq 'collection') {
        # two upstreams, both read only: a union needs two (the second holds just the note that says this is a ROM tools host)
        $up = & $join @("$($run.Collection):ro", "$([IO.Path]::Combine($Dir, $(if ($pullOnly) { 'about-pull-only' } else { 'about' }))):ro")
        return @{ Who = $who; Answer = [ordered]@{ type = 'union'; _root = ''; upstreams = $up; create_policy = 'ff'; action_policy = 'all'; search_policy = 'ff' } }
    }
    if ($user -cin 'send', 'remove' -and $pullOnly) { return & $no "$who may only copy from here ($(if ($s.NoPushes) { 'all pushes are refused' } else { 'it is set to pull only' }))" }
    if ($user -ceq 'remove' -and -not $s.DeletePassword) { return & $no 'deletes are off here (no delete password is set)' }
    if ($user -ceq 'send') {
        # its own arrivals folder, which its first game makes, with the note of what became of earlier ones (only read)
        $notes = [IO.Path]::Combine($Dir, 'arrivals-notes', $name); $null = [IO.Directory]::CreateDirectory($notes)
        return @{ Who = $who; Answer = [ordered]@{ type = 'union'; _root = ''; upstreams = (& $join @([IO.Path]::Combine([string]$run.Arrivals, $name), "${notes}:ro")); create_policy = 'ff'; action_policy = 'epall'; search_policy = 'ff' } }
    }
    if ($user -ceq 'board') {   # a connected device looks every few seconds: noted here, not in the list of logins
        $seen = [IO.Path]::Combine($Dir, 'seen'); $null = [IO.Directory]::CreateDirectory($seen)
        [IO.File]::WriteAllText([IO.Path]::Combine($seen, "$name.json"), (ConvertTo-Json -InputObject @{ Who = $who } -Compress), $Utf8)
    }
    & $box ([IO.Path]::Combine($Dir, $(if ($user -ceq 'board') { 'board' } else { 'requests' }), $name)) $who
}
if ($Define) { return }

$in = New-Object IO.StreamReader ([Console]::OpenStandardInput()), $Utf8
$q = $in.ReadToEnd() | ConvertFrom-Json
$r = Get-LoginAnswer $env:ROM_HOST_STATE $q
$u = (([string]$q.user) -split '\.')[0]   # (without a connection's secret)
$note = [ordered]@{ Time = (Get-UnixTime); Ip = [string]$q.client_ip; User = $u.Substring(0, [Math]::Min(40, $u.Length)); Ok = [bool]$r.Answer }
$note[$(if ($r.Answer) { 'Who' } else { 'Why' })] = [string]$r.Who
if (-not ($r.Answer -and $u -cin 'board', 'gate', 'notice') -and -not $r.Quiet) {   # (Quiet: blocked, and said already)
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
