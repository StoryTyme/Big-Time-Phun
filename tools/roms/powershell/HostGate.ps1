# Devices outside your network: the internet password. Loaded by Host-Collection.ps1 after RemoteTools.ps1 and HostLogin.ps1; its
# twin is the Gate class of the Python version (host.py). A device's key opens only its gate folder; what it leaves there proves
# the password without sending it. Both sides then work out the same secret, which that connection's logins carry.
$GateDir = Join-Path $HostDir 'gate'                    # a folder per device: open (no password needed) or ask
$SessionsFile = Join-Path $HostDir 'sessions.json'      # {device id: [{Hash, Until}]}: of the secrets, hashes only
$SessionHours = 24
$script:gate = @{ Nonces = @{}; Sessions = @{}; Names = @{}; S = $null }

function Get-RandomText ([int]$Bytes = 24) { $b = New-Object byte[] $Bytes; $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); try { $rng.GetBytes($b) } finally { $rng.Dispose() }; [Convert]::ToBase64String($b) }

function Save-Sessions {
    $g = $script:gate; $now = Get-UnixNow; $out = [ordered]@{}
    foreach ($i in @($g.Sessions.Keys)) { $g.Sessions[$i] = @($g.Sessions[$i] | Where-Object { $_.Until -gt $now }); $out[$i] = [object[]]$g.Sessions[$i] }
    Write-Json $SessionsFile $out
}

# A new question for this device: each answer counts once
function Set-GateQuestion ([string]$Id) {
    $g = $script:gate; $p = $g.S.OutsidePassword
    $g.Nonces[$Id] = Get-RandomText
    $q = [ordered]@{ Need = $true; Nonce = $g.Nonces[$Id] }
    if ($p) { $q.Salt = [string]$p.Salt; $q.Iterations = [int]$p.Iterations }
    Write-Json ([IO.Path]::Combine($GateDir, $Id, 'ask', 'gate.json')) $q
}

# At the start, and when the devices or the password change. Only the devices that are still let in keep their connections.
function Reset-Gate ($S, $Was) {
    $g = $script:gate
    if (-not $Was) { $g.Nonces = @{}; $g.Sessions = @{}; if ([IO.Directory]::Exists($GateDir)) { [IO.Directory]::Delete($GateDir, $true) } }
    $ids = @{}; foreach ($d in @($S.Devices)) { $ids[(Get-DeviceId $d.Key)] = [string]$d.Name }
    $same = $Was -and [string]$Was.OutsidePassword.Hash -ceq [string]$S.OutsidePassword.Hash
    foreach ($i in @($g.Sessions.Keys)) { if (-not $same -or -not $ids.ContainsKey($i)) { $g.Sessions.Remove($i) } }
    $g.Names = $ids; $g.S = $S
    foreach ($i in @($g.Nonces.Keys)) {
        if (-not $ids.ContainsKey($i)) { try { [IO.Directory]::Delete((Join-Path $GateDir $i), $true) } catch { $null = $_ }; $g.Nonces.Remove($i) }
    }
    foreach ($i in $ids.Keys) { Write-Json ([IO.Path]::Combine($GateDir, $i, 'open', 'gate.json')) ([ordered]@{ Need = $false }); Set-GateQuestion $i }
    Save-Sessions
}

function Invoke-Gate {
    foreach ($i in @($script:gate.Nonces.Keys)) {
        $box = [IO.Path]::Combine($GateDir, $i, 'ask')
        if (-not [IO.Directory]::Exists($box)) { continue }
        foreach ($f in @([IO.Directory]::GetFiles($box) | Sort-Object)) {
            $n = [IO.Path]::GetFileName($f)
            try {
                if ($n -like '*.answer.json') { if (([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($f)).TotalSeconds -gt 120) { [IO.File]::Delete($f) } }
                elseif ($n -cmatch '^[0-9a-f]{32}\.json$') { Invoke-GateRequest $i $f $n.Substring(0, 32) }
            } catch [IO.IOException], [UnauthorizedAccessException] { $null = $_ }   # still being written, or held: looked at again
        }
    }
}

function Invoke-GateRequest ([string]$Id, [string]$Path, [string]$Rid) {
    $g = $script:gate; $q = $null; $time = (Get-Date).ToString('HH:mm:ss'); $who = $g.Names[$Id]
    if ((New-Object IO.FileInfo $Path).Length -lt 10000) { $text = [IO.File]::ReadAllText($Path); try { $q = $text | ConvertFrom-Json } catch { $null = $_ } }
    [IO.File]::Delete($Path)
    if ($q.End) {   # the device is done: its secret works no more
        $h = Get-Sha256 ([string]$q.End)
        $g.Sessions[$Id] = @($g.Sessions[$Id] | Where-Object { $_ -and $_.Hash -cne $h }); Save-Sessions
        return
    }
    $tries = Get-TriesFile $HostDir "gate-$Id"; $p = $g.S.OutsidePassword
    $a = [ordered]@{ Id = $Rid; Ok = $false; Again = $false; Why = '' }
    if (-not $p) { $a.Why = 'no internet password is set on the host' }
    elseif ((Get-RecentTries $tries) -ge $MaxTries) { $a.Why = "too many wrong internet passwords; try again in $TryMinutes minutes" }
    elseif ([string]$q.Nonce -cne $g.Nonces[$Id]) { $a.Again = $true; $a.Why = 'the host asks again' }   # not a wrong password: another program of this device answered first
    else {
        $key = [Convert]::FromBase64String([string]$p.Hash); $nonce = $g.Nonces[$Id]
        if (Test-SameBytes ($Utf8.GetBytes((Get-GateProof $key 'proof' $nonce $Rid))) ($Utf8.GetBytes([string]$q.Proof))) {
            $a.Ok = $true
            $g.Sessions[$Id] = @(@($g.Sessions[$Id] | Where-Object { $_ }) + @{ Hash = (Get-Sha256 (Get-GateProof $key 'secret' $nonce $Rid)); Until = (Get-UnixNow) + $SessionHours * 3600 })
            Save-Sessions
            Write-Host "  $time  $who gave the internet password"
        } else {
            Add-Try $tries
            $a.Why = 'the internet password is not right'
            Write-Host "  $time  Refused ${who}: a wrong internet password"
        }
        Set-GateQuestion $Id
    }
    Write-Json ($Path.Substring(0, $Path.Length - 5) + '.answer.json') $a
}
