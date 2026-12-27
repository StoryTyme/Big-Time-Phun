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
      DeletePassword  set the delete password: a device that gives it (Push
                  -Mirror) can have this computer delete games. This computer
                  checks it and moves the games to a trash folder next to the
                  collection, where they stay until you empty it. Without
                  one, deletes are off. -Remove: turn it off again
      AddKey NAME -Key KEY   let a device in with its SSH key, from anywhere:
                  KEY is its public key line, or its .pub file
      Pair        let a new device in without copying its key by hand, while
                  hosting is on: shows a one-time code for ten minutes; type
                  it on the device (Sync-Remote.ps1 Pair NAME). You then see
                  its name, address and key fingerprint, and approve it or
                  not (elsewhere: Approve [NAME], Deny)
      InternetPassword  set the internet password: devices outside your
                  network need it besides their key. -Required Off: their key
                  is enough. -Remove: forget it
      Internet    how to reach this host from the internet, with your
                  network's details. -Allow On: let devices in from the
                  internet too (Off, as it starts: only from your own
                  network). -Open On: the port is opened on your router by
                  itself while you host. -LookUp: also ask a website
                  (api.ipify.org) for your public address
      Service     what starts the host with this computer, without a window
                  or anyone logged in (Task Scheduler), ready to paste with
                  your paths filled in. It changes nothing itself
      List        the devices with a key, and whether a home password is set
      Revoke NAME take a device's key away; a running host closes its
                  connections at once
      Kick NAME   disconnect a device now, without taking its key away: it is
                  turned away for five minutes, and can then connect again by
                  itself (to keep it out: Revoke)
      PullOnly NAME  this device may only copy from here: its pushes and
                  deletes are refused. -Remove: let it push again
      Message -Text "..."   leave a message on the board all your connected
                  devices see (they: Sync-Remote.ps1 Connect); with -To DEVICE
                  only that one sees it
      Accept      what devices may send to your collection (what they copy
                  from it follows their own rules), each On or Off (shown when
                  nothing is given; a running host follows at once):
                  -Pushes         Off refuses every push: devices can then
                                  only copy from here
                  -AnyRegion      also regions that are not in the region order
                                  (off: they are rejected)
                  -OtherVersions  also a game the collection has in another
                                  version or region, kept beside it (off:
                                  rejected)
                  -MyRules        this computer's other rules (hacks,
                                  prototypes, genres...) apply too (off: only
                                  the two above count)
      Start       start hosting, until you stop it (Ctrl+C). It is never
                  started by itself

    Devices see the collection read only. A game they send is added when the
    collection is missing it, as Accept says; what is rejected is told to the
    device, with the reason.
    Nobody can change or overwrite a game on this computer, or delete one
    without the delete password. rclone does the serving (Sync-Remote.ps1 GetRclone). The settings are kept in the host folder in
    your own folder, shared with the Python version.
    For your own copies and your own devices only.

.PARAMETER Action
    Start, Password, DeletePassword, InternetPassword, Internet, Service,
    AddKey, Pair, Approve, Deny, List, Revoke, Kick, PullOnly, Message or
    Accept.

.PARAMETER Name
    The device (for AddKey, Revoke, Kick and PullOnly; Approve: another name
    than its own).

.PARAMETER Key
    AddKey: its public key line in quotes, or its .pub file.

.PARAMETER Port
    Start: the port to listen on (default 2022; remembered).

.PARAMETER Target
    Start, Service: where the collection is (default: your chosen target).

.PARAMETER Remove
    Password, DeletePassword, InternetPassword: forget it. PullOnly: let the
    device push again.

.PARAMETER Required
    InternetPassword: whether devices outside your network need it besides
    their key (default: On).

.PARAMETER Allow
    Internet: whether devices outside your network are let in at all. Off: your
    own network only.

.PARAMETER Open
    Internet: On opens the port on your router by itself while hosting (UPnP or
    NAT-PMP), and closes it afterwards.

.PARAMETER LookUp
    Internet: also ask a website (api.ipify.org) for your public address.

.PARAMETER Pushes
    Accept: Off refuses every push (default: On).

.PARAMETER AnyRegion
    Accept: On or Off; take games of regions that are not in the region order.

.PARAMETER OtherVersions
    Accept: On or Off; keep other versions of a game the collection has too.

.PARAMETER MyRules
    Accept: On or Off; apply this computer's other rules to what devices send.

.PARAMETER Text
    Message: what to say.

.PARAMETER To
    Message: only for this device of the board (default: all of them).

.PARAMETER NoArt
    Start: no cover art for the games devices send.

.PARAMETER DropAll
    Start: the rule and database switches of Update-Collection.ps1, for the
    missing-games lists, renewed when games are added, and for what devices send
    when Accept -MyRules is on.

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
    [Parameter(Position = 0, Mandatory = $true)][ValidateSet('Start', 'Password', 'DeletePassword', 'InternetPassword', 'Internet', 'Service', 'AddKey', 'Pair', 'Approve', 'Deny', 'List', 'Revoke', 'Kick', 'PullOnly', 'Message', 'Accept')][string]$Action,
    [Parameter(Position = 1)][string]$Name,
    [Parameter(Position = 2)][string]$Key,
    [int]$Port = 0, [string]$Target, [switch]$Remove, [switch]$StdinGuard, [string]$Text, [string]$To, [switch]$NoArt,
    [ValidateSet('On', 'Off')][string]$AnyRegion, [ValidateSet('On', 'Off')][string]$OtherVersions, [ValidateSet('On', 'Off')][string]$MyRules,
    [ValidateSet('On', 'Off')][string]$Pushes, [ValidateSet('On', 'Off')][string]$Required,
    [ValidateSet('On', 'Off')][string]$Allow, [ValidateSet('On', 'Off')][string]$Open, [switch]$LookUp,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile, [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats, [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\RemoteTools.ps1"
. "$PSScriptRoot\Steps.ps1"
. "$PSScriptRoot\Received.ps1"
. "$PSScriptRoot\Board.ps1"
. "$PSScriptRoot\HostLogin.ps1" -Define   # what counts as your own network

$HostDir = Join-Path $UserDir 'host'
$HostSettings = Join-Path $HostDir 'settings.json'
$RunFile = Join-Path $HostDir 'run.json'
$ServerKey = Join-Path $HostDir 'server_ed25519'
$LoginsFile = Join-Path $HostDir 'logins.txt'
$DefaultPort = 2022
$RequestsDir = Join-Path $HostDir 'requests'   # what devices ask to delete, a folder each
$PairFile = Join-Path $HostDir 'pairing.json'          # the one-time code (salted hash) and until when it works
$PairAsk = Join-Path $HostDir 'pairing-request.json'   # the device waiting for a yes or no
$PairBox = Join-Path $HostDir 'pairing'                # what new devices leave, a folder per address
$PairMinutes = 10
$PwNames = @{ HomePassword = 'home password'; DeletePassword = 'delete password'; OutsidePassword = 'internet password' }
$KickedFile = Join-Path $HostDir 'kicked.json'         # {device: until when it is turned away}
$NoticeDir = Join-Path $HostDir 'notice'               # what a device that is turned away can read: why, a folder each
$KickMinutes = 5
. "$PSScriptRoot\HostGate.ps1"
. "$PSScriptRoot\HostNet.ps1"

function Stop-WithError ([string]$Text) { Write-Host $Text -ForegroundColor Red; exit 1 }

function Write-Json ([string]$Path, $Data) {
    $null = [IO.Directory]::CreateDirectory((Split-Path $Path -Parent))
    [IO.File]::WriteAllText("$Path.part", (ConvertTo-Json -InputObject $Data -Depth 5), $Utf8)
    for ($try = 1; ; $try++) {   # (a device logging in right now may have it open for a moment)
        try { if ([IO.File]::Exists($Path)) { [IO.File]::Replace("$Path.part", $Path, [NullString]::Value) } else { [IO.File]::Move("$Path.part", $Path) }; return }
        catch { if ($try -ge 20) { throw }; Start-Sleep -Milliseconds 50 }
    }
}
# The text of a file, also when it is being replaced right now
function Read-Shared ([string]$Path) { for ($try = 1; ; $try++) { try { return [IO.File]::ReadAllText($Path) } catch { if ($try -ge 10) { throw }; Start-Sleep -Milliseconds 50 } } }

function Read-HostSettings {
    $s = $null
    if (Test-Path -LiteralPath $HostSettings) {
        try { $s = (Read-Shared $HostSettings) | ConvertFrom-Json } catch { Stop-WithError "$HostSettings could not be read; move it away to start over." }
    }
    [ordered]@{ Port = [int]$(if ($s.Port) { $s.Port } else { $DefaultPort }); HomePassword = $(if ($s.HomePassword) { $s.HomePassword } else { $null })
        DeletePassword = $(if ($s.DeletePassword) { $s.DeletePassword } else { $null })
        OutsidePassword = $(if ($s.OutsidePassword) { $s.OutsidePassword } else { $null }); OutsideKeyOnly = [bool]($s.OutsideKeyOnly -is [bool] -and $s.OutsideKeyOnly); OpenPort = [bool]($s.OpenPort -is [bool] -and $s.OpenPort)   # (anything unclear: the password is needed)
        LocalOnly = $(if ($s.LocalOnly -is [bool]) { $s.LocalOnly } else { $null })   # ($null: not chosen yet, see Test-LocalOnly)
        NoPushes = [bool]$s.NoPushes
        Devices = [object[]]@($s.Devices | Where-Object { $_ })
        Accept = [ordered]@{ AnyRegion = [bool]$s.Accept.AnyRegion; OtherVersions = [bool]$s.Accept.OtherVersions; MyRules = [bool]$s.Accept.MyRules } }
}
# Who gets in from outside your network, in words
function Get-OutsideText ($S) {
    if (Test-LocalOnly $S) { 'nobody gets in from the internet: this host is for your own network only' }
    elseif ($S.OutsideKeyOnly) { 'from the internet, a key is enough (the internet password is turned off)' }
    elseif ($S.OutsidePassword) { 'from the internet, a device needs its key and the internet password' }
    else { 'nobody gets in from the internet until an internet password is set' }
}
function Write-Sentence ([string]$T) { Write-Host "$($T.Substring(0, 1).ToUpper())$($T.Substring(1))." }

# Changes some of the settings, read just before
function Edit-HostSettings ([hashtable]$New) { $s = Read-HostSettings; foreach ($k in $New.Keys) { $s[$k] = $New[$k] }; Write-Json $HostSettings $s; $s }

# The port is opened on the router only when that lets in just your own devices
function Test-OpenPort ($S) { -not (Test-LocalOnly $S) -and ($S.OutsideKeyOnly -or [bool]$S.OutsidePassword) }
# Whether the host is for your own network only, or devices can also come in from the internet
function Set-LocalOnly ([bool]$On) { $s = Edit-HostSettings @{ LocalOnly = $On }; if ($On -and -not (Test-Hosting)) { Close-LeftPort $s.Port }; $s }
# Whether the host opens its port on the router while it runs
function Set-OpenPort ([bool]$On) {
    $s = Read-HostSettings
    if ($On -and (Test-LocalOnly $s)) { Stop-WithError 'This host is for your own network only. First let devices in from the internet (Host my collection, or .\Host-Collection.ps1 Internet -Allow On).' }
    if ($On -and -not (Test-OpenPort $s)) { Stop-WithError 'Set an internet password first (Host my collection, or .\Host-Collection.ps1 InternetPassword): without it nobody could get in anyway.' }
    $s = Edit-HostSettings @{ OpenPort = $On }
    if (-not $On -and -not (Test-Hosting)) { Close-LeftPort $s.Port }   # left open by a run that was cut off
    $s
}
function Get-InternetGuide ([string]$Public) { $s = Read-HostSettings; Get-NetGuide $s.Port $Public (Read-PortState) $(if (-not $s.OutsideKeyOnly) { 'It asks for the internet password.' }) }
# Whether one device may only copy from here: its pushes and deletes are refused, those of the others are not
function Set-PullOnly ([string]$N, [bool]$On) {
    $s = Read-HostSettings; $dev = @($s.Devices | Where-Object { $_.Name -ieq $N })[0]
    if (-not $dev) { Stop-WithError "No device named $N (.\Host-Collection.ps1 List)." }
    $dev | Add-Member -NotePropertyName PullOnly -NotePropertyValue $On -Force
    Write-Json $HostSettings $s
    [string]$dev.Name
}
# What is taken from devices, in words
function Get-AcceptText ($S, [string[]]$Regions = @()) {
    if ($S.NoPushes) { return 'nothing, all pushes are refused' }
    @($(if ($S.Accept.AnyRegion) { 'games of any region' } else { "only regions ticked here$(if ($Regions.Count) { " ($($Regions -join ', '))" })" })
        $(if ($S.Accept.OtherVersions) { 'other versions of a game are kept too' } else { 'one version of a game' })
        $(if ($S.Accept.MyRules) { 'your other rules apply' } else { 'your other rules do not count' })) -join ', '
}

# ------------------------------------------------------------------ who may log in
function Test-PwRecord ($Rec, [string]$Pw) { $Rec -and (Test-SameBytes (Get-Derived $Pw ([Convert]::FromBase64String($Rec.Salt)) ([int]$Rec.Iterations)) ([Convert]::FromBase64String($Rec.Hash))) }
function Test-SameBytes ([byte[]]$A, [byte[]]$B) { if ($A.Length -ne $B.Length) { return $false }; $d = 0; for ($i = 0; $i -lt $A.Length; $i++) { $d = $d -bor ($A[$i] -bxor $B[$i]) }; $d -eq 0 }

# Sets one of the passwords. The delete password must differ from the others: whoever can log in could delete otherwise.
function Set-HostPassword ([string]$Which) {
    $label = $PwNames[$Which]
    $var = @{ HomePassword = 'ROM_HOST_PASSWORD_NEW'; DeletePassword = 'ROM_HOST_DELETE_PASSWORD_NEW'; OutsidePassword = 'ROM_HOST_INTERNET_PASSWORD_NEW' }[$Which]
    $new = [Environment]::GetEnvironmentVariable($var)
    if (-not $new) {
        if (-not (Test-CanAsk)) { Stop-WithError "Set the $label at a console (or give $var)." }
        $new = Read-Secret "  New $label (at least 8 characters)"
        if ((Read-Secret '  Again') -cne $new) { Stop-WithError 'The two did not match; nothing was changed.' }
    }
    if (-not $new -or $new.Length -lt 8) { Stop-WithError "The $label needs at least 8 characters." }
    $s = Read-HostSettings
    foreach ($other in @(if ($Which -eq 'DeletePassword') { 'HomePassword', 'OutsidePassword' } else { 'DeletePassword' })) {
        if (Test-PwRecord $s[$other] $new) { Stop-WithError "The $($PwNames[$(if ($Which -eq 'DeletePassword') { $other } else { $Which })]) and the delete password must be different." }
    }
    $salt = New-Object byte[] 16
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($salt); $rng.Dispose()
    $s[$Which] = [ordered]@{ Algorithm = 'PBKDF2-SHA256'; Iterations = $PwIterations; Salt = [Convert]::ToBase64String($salt); Hash = [Convert]::ToBase64String((Get-Derived $new $salt $PwIterations)) }
    Write-Json $HostSettings $s
    if ($Which -eq 'HomePassword') { Write-Host "Home password set (only a salted hash is kept, in $HostSettings). It works on your own network only." }
    elseif ($Which -eq 'OutsidePassword') { Write-Host "Internet password set (only a salted hash is kept, in $HostSettings): $(Get-OutsideText $s)." }
    else { Write-Host "Delete password set (only a salted hash is kept, in $HostSettings). A device that gives it can have games moved to the trash here." }
}

# @(type, key) from a line that holds a public key; nothing when it doesn't
function Get-KeyParts ([string]$Text) {
    if ($Text -notmatch 'PRIVATE KEY' -and $Text -cmatch '\b(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521))\s+([A-Za-z0-9+/]+={0,2})') {
        $kind = $Matches[1]; $blob = $Matches[2]
        try {
            $b = [Convert]::FromBase64String($blob)
            if ($b.Length -gt 4 + $kind.Length -and [Text.Encoding]::ASCII.GetString($b, 4, $kind.Length) -ceq $kind) { return @($kind, $blob) }
        } catch { $null = $_ }
    }
}

# @(type, key) from a public key line or a .pub file
function Read-PublicKey ([string]$Text) {
    $Text = "$Text".Trim()
    if ($Text -and $Text.Length -lt 1000 -and $Text -notmatch '[<>|"*?]' -and (Test-Path -LiteralPath $Text -PathType Leaf)) {
        if ((Get-Item -LiteralPath $Text).Length -gt 20000) { $Text = '' } else { $Text = [IO.File]::ReadAllText([IO.Path]::GetFullPath((Resolve-Path -LiteralPath $Text).ProviderPath)) }
    }
    if ($Text -match 'PRIVATE KEY') { Stop-WithError 'That is a private key: it stays on the device. Give its .pub file.' }
    $parts = @(Get-KeyParts $Text); if ($parts.Count) { return $parts }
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

# ------------------------------------------------------------------ pairing: a one-time code, then your yes
function Read-Json ([string]$Path) { try { [IO.File]::ReadAllText($Path) | ConvertFrom-Json } catch { $null } }
function Get-UnixNow { [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
function Test-Hosting { [IO.File]::Exists($RunFile) -and ([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($RunFile)).TotalSeconds -le 60 }

function Close-Pairing {
    foreach ($f in $PairFile, $PairAsk, ([IO.Path]::Combine($HostDir, 'tries', 'pair.txt'))) { if ([IO.File]::Exists($f)) { [IO.File]::Delete($f) } }
    if ([IO.Directory]::Exists($PairBox)) { try { [IO.Directory]::Delete($PairBox, $true) } catch { $null = $_ } }
}

# Starts pairing: gives the one-time code to type on the device. Only its salted hash is kept.
function Open-Pairing {
    if (-not (Test-Hosting)) { Stop-WithError 'Start hosting first: the new device has to reach this computer.' }
    Close-Pairing
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $b = New-Object byte[] 8; $rng.GetBytes($b); $salt = New-Object byte[] 16; $rng.GetBytes($salt); $rng.Dispose()
    $code = -join ($b | ForEach-Object { 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'[$_ -band 31] })   # no 0/O or 1/I to mix up
    Write-Json $PairFile ([ordered]@{ Until = (Get-UnixNow) + $PairMinutes * 60; Iterations = $PwIterations; Salt = [Convert]::ToBase64String($salt); Hash = [Convert]::ToBase64String((Get-Derived $code $salt $PwIterations)) })
    $code.Substring(0, 4) + '-' + $code.Substring(4)
}

# Seconds the code still works; 0 when nobody is pairing (or the device has its answer)
function Get-PairLeft { $p = Read-Json $PairFile; if (-not $p -or $p.Done) { 0 } else { [Math]::Max(0, [long]$p.Until - (Get-UnixNow)) } }

# A device's own words made into a name that can be saved and shown
function Get-DeviceName ([string]$Text) {
    $n = (($Text -replace '[^\w .()-]', ' ') -replace '\s+', ' ').Trim(' .()-'.ToCharArray())
    if ($n.Length -gt 40) { $n = $n.Substring(0, 40).Trim() }
    if ($n -and $n -notlike 'home *') { $n } else { 'Device' }
}

# Run by the host: the first readable request becomes the one to answer
function Find-PairRequest ([string[]]$Gateways) {
    if (-not [IO.Directory]::Exists($PairBox) -or [IO.File]::Exists($PairAsk) -or -not (Get-PairLeft)) { return }
    $found = @(foreach ($box in [IO.Directory]::GetDirectories($PairBox)) {
            foreach ($f in @([IO.Directory]::GetFiles($box) | Select-Object -First 20)) {
                $i = New-Object IO.FileInfo $f
                if ($i.Name -cmatch '^[0-9a-f]{32}\.json$' -and $i.Length -le 20000) { $i }
            }
        })
    foreach ($i in @($found | Sort-Object LastWriteTimeUtc)) {
        $q = Read-Json $i.FullName; $id = $i.Name.Substring(0, 32)
        if ($q -isnot [Management.Automation.PSCustomObject] -or [string]$q.Id -cne $id) { continue }
        $k = @(Get-KeyParts (([string]$q.Key -split "[\r\n]")[0])); if (-not $k.Count) { continue }
        $ip = $i.Directory.Name.Replace('_', ':'); $home_ = Test-HomeAddress $ip $Gateways
        $ask = [ordered]@{ Id = $id; Box = $i.Directory.Name; Name = (Get-DeviceName $q.Name); Computer = (Get-DeviceName $q.Computer); Key = "$($k[0]) $($k[1])"
            Fingerprint = (Get-Fingerprint $k[1]); Ip = $ip; Home = [bool]$home_; Where = $(if ($home_) { 'your own network' } else { 'NOT your own network (the internet)' }) }
        Write-Json $PairAsk $ask
        Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  $($ask.Name) asks to be let in, from $ip ($($ask.Where)).`n    Its key: $($ask.Fingerprint)`n    Let it in or not: Pair a device, or .\Host-Collection.ps1 Approve / Deny."
        return
    }
}

# Your yes or no to the device that waits
function Send-PairAnswer ([bool]$Yes, [string]$As) {
    $ask = if (Get-PairLeft) { Read-Json $PairAsk } else { $null }
    if (-not $ask) { Stop-WithError 'No device is waiting to be let in.' }
    $blob = ([string]$ask.Key -split ' ')[1]
    $known = @((Read-HostSettings).Devices | Where-Object { $_.Key -ceq $blob })[0]
    if ($Yes -and -not $known) {
        Add-HostDevice $(if ($As) { $As } else { [string]$ask.Name }) ([string]$ask.Key)
        $known = @((Read-HostSettings).Devices | Where-Object { $_.Key -ceq $blob })[0]
    }
    Write-Json ([IO.Path]::Combine($PairBox, [string]$ask.Box, "$($ask.Id).answer.json")) ([ordered]@{ Id = [string]$ask.Id; Ok = $Yes; Name = $(if ($Yes) { [string]$known.Name } else { '' }) })
    # the code is used up: it only lets the device read its answer, for a minute
    $p = Read-Json $PairFile
    Write-Json $PairFile ([ordered]@{ Until = (Get-UnixNow) + 60; Iterations = [int]$p.Iterations; Salt = [string]$p.Salt; Hash = [string]$p.Hash; Done = $true })
    [IO.File]::Delete($PairAsk)
    if (-not $Yes) { Write-Host "$($ask.Name) was not let in." } else { Write-Host "Approved: $($known.Name)" }
}

function Invoke-Pairing {
    $code = Open-Pairing
    Write-Host "Pairing code: $code   (works once, for $PairMinutes minutes)"
    Write-Host 'On the new device: add this computer on the Servers tab, press Pair... and type the code (or: .\Sync-Remote.ps1 Pair NAME).'
    if (-not (Test-CanAsk)) { Write-Host 'When it asks: .\Host-Collection.ps1 Approve [NAME], or .\Host-Collection.ps1 Deny.'; return 0 }
    Write-Host 'Waiting for the device... (Ctrl+C stops pairing)'
    $over = $false
    try {
        while (Get-PairLeft) {
            $ask = Read-Json $PairAsk
            if (-not $ask) { Start-Sleep -Milliseconds 500; continue }
            Write-Host "`n$($ask.Name) (computer: $($ask.Computer)) asks to be let in.`n  From: $($ask.Ip), $($ask.Where)`n  Its key: $($ask.Fingerprint)"
            Write-Host '  The device shows the same fingerprint; if they differ, it is not your device.'
            $yes = (Read-Host '  Let it in? [y/N]').Trim() -match '^(y|yes)$'
            $as = if ($yes) { (Read-Host "  Name for it [$($ask.Name)]").Trim() } else { '' }
            Send-PairAnswer $yes $as; $over = $true
            return $(if ($yes) { 0 } else { 1 })
        }
        Write-Host 'No device asked in time. The code no longer works.'
    } finally { if (-not $over) { Close-Pairing } }
    1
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

# Disconnects a device now. Its key stays: after a few minutes it can connect again. Gives its name.
function Send-Away ([string]$N) {
    if (-not (Test-Hosting)) { Stop-WithError 'Hosting is off, so nobody is connected.' }
    $N = "$N".Trim()
    $who = [string]@((Read-HostSettings).Devices | Where-Object { $_.Name -ieq $N })[0].Name
    if (-not $who) {   # one with the home password: the board shows it as COMPUTER (address), or Home address
        $shown = @((Read-JsonFile (Join-Path (Join-Path $BoardBoxes $BoardHere) 'board.json')).Devices | Where-Object { $_ -and $_.Name -ieq $N }).Count
        if (-not $shown -or $N -notmatch '^(?:home |.*\()([0-9a-f.:%]+)\)?$') { Stop-WithError "No device named '$N' (.\Host-Collection.ps1 List)." }
        $who = "Home $($Matches[1].ToLower())"
    }
    $until = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000 + $(if ($env:ROM_HOST_KICK) { [double]::Parse($env:ROM_HOST_KICK, [Globalization.CultureInfo]::InvariantCulture) } else { $KickMinutes }) * 60
    Write-Json ([IO.Path]::Combine($NoticeDir, (Get-SafeDevice $who), 'why.json')) ([ordered]@{ Kicked = $until; Minutes = $KickMinutes })
    $all = [ordered]@{}; $old = Read-Json $KickedFile
    if ($old) { foreach ($x in $old.PSObject.Properties) { if ([double]$x.Value -gt (Get-UnixNow)) { $all[$x.Name] = $x.Value } } }
    $all[$who] = $until; Write-Json $KickedFile $all   # (the running host does the rest)
    $who
}

# What starts the host with this computer, ready to paste, with the paths filled in. It changes nothing itself.
function Get-ServiceText ([string]$Where) {
    $q = { param($X) "'" + $X.Replace("'", "''") + "'" }
    $Where = [IO.Path]::GetFullPath($Where)
    $run = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$(Join-Path $PSScriptRoot 'Host-Collection.ps1')`" Start -Target `"$Where`""
    @"
In PowerShell as administrator, paste:

`$a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $(& $q $run)
`$t = New-ScheduledTaskTrigger -AtStartup
`$p = New-ScheduledTaskPrincipal -UserId $(& $q "$env:USERDOMAIN\$env:USERNAME") -LogonType S4U
`$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit 0
Register-ScheduledTask -TaskName 'romtools host' -Action `$a -Trigger `$t -Principal `$p -Settings `$s

Start it now:   Start-ScheduledTask -TaskName 'romtools host'
Stop it:        Stop-ScheduledTask -TaskName 'romtools host'
Take it away:   Unregister-ScheduledTask -TaskName 'romtools host'

It runs without anyone logged in. The collection must be on a drive of this computer: a network drive is not there then.
Allow it through the firewall once (no question comes up without a window):
New-NetFirewallRule -DisplayName 'romtools host' -Direction Inbound -Protocol TCP -LocalPort $((Read-HostSettings).Port) -Action Allow$(if ($env:ROM_USER_DIR) { "`n`nROM_USER_DIR is set here: set it for the whole account too, or the task uses other settings." })
"@
}

function Show-HostSettings {
    $s = Read-HostSettings
    Write-Host "Home password: $(if ($s.HomePassword) { 'set (your own network only)' } else { 'not set (.\Host-Collection.ps1 Password)' })"
    Write-Host "Delete password: $(if ($s.DeletePassword) { 'set (deleted games go to the trash folder)' } else { 'not set: no device can delete (.\Host-Collection.ps1 DeletePassword)' })"
    Write-Host "Internet password: $(if ($s.OutsidePassword) { 'set' } else { 'not set' }): $(Get-OutsideText $s) (.\Host-Collection.ps1 InternetPassword)"
    Write-Host "Devices may send: $(Get-AcceptText $s) (.\Host-Collection.ps1 Accept)"
    Write-Host $(if ($s.Devices.Count) { 'Devices with a key:' } else { 'Devices with a key: none yet (.\Host-Collection.ps1 AddKey NAME -Key KEY)' })
    foreach ($d in $s.Devices) { Write-Host "  $($d.Name)  $(Get-Fingerprint $d.Key)  added $($d.Added)$(if ($d.PullOnly) { '  pull only' })" }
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

function Test-PortBusy ([int]$P) { [bool]@([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object { $_.Port -eq $P }).Count }

# ------------------------------------------------------------------ deletes a device asks for
# The note devices can read: this is a ROM tools host, and what a delete request must be signed with. The delete password
# itself is never sent: a request carries proof of it (an HMAC with its salted hash) over this start's nonce and the list.
$script:nonce = ''; $script:requestsSeen = @{}
function Write-About ($S, [switch]$SameNonce) {
    if (-not $SameNonce) { $script:nonce = Get-RandomText }
    foreach ($a in @(@{ Dir = 'about'; None = $S.NoPushes }, @{ Dir = 'about-pull-only'; None = $true })) {   # (the login check picks the one a device gets to see)
    $p = $(if (-not $a.None) { $S.DeletePassword })
    Write-Json (Join-Path $HostDir "$($a.Dir)\_romtools-host.json") ([ordered]@{ Host = $env:COMPUTERNAME; Version = "$(Get-Content -LiteralPath (Join-Path $ToolsRoot 'VERSION') -TotalCount 1)".Trim()
        Nonce = $script:nonce; Regions = [string[]]@(if (-not $S.Accept.AnyRegion) { $script:RegionOrder }); OtherVersions = $S.Accept.OtherVersions; NoPushes = $a.None; Delete = $(if ($p) { [ordered]@{ Salt = [string]$p.Salt; Iterations = [int]$p.Iterations } } else { $null }) })
    }
}

# Moves one game of the collection to the trash; gives why not, or $null. Only a file in a system folder: never a list or
# report of these tools, and never anything outside the collection.
function Move-ToTrash ([string]$Root, [string]$Trash, [string]$Rel) {
    $parts = @($Rel -split '/')
    $bad = @($parts | Where-Object { $_ -in '', '.', '..' -or $_ -match '[\\:*?"<>|\x00-\x1f]' -or $_ -match '[ .]$' }).Count
    if ($parts.Count -lt 2 -or $bad -or $parts[0].StartsWith('_') -or ($parts.Count -eq 2 -and $parts[1].StartsWith('_'))) { return 'not a game in a system folder' }
    $src = [IO.Path]::Combine($Root, ($parts -join '\'))
    if (-not [IO.File]::Exists($src)) { return 'not there' }
    $at = $Root
    foreach ($p in $parts) { $at = [IO.Path]::Combine($at, $p); if ((Get-Item -LiteralPath $at -Force).LinkType -in 'SymbolicLink', 'Junction') { return 'outside the collection' } }
    $dst = [IO.Path]::Combine($Trash, ($parts -join '\'))
    try { $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst)); [IO.File]::Move($src, $dst) }
    catch { return $(if ($_.Exception.InnerException) { $_.Exception.InnerException.Message } else { $_.Exception.Message }) }
    $null
}

# @{ Files = the files to delete } or @{ Why = why not }
function Test-DeleteRequest ([string]$Who, $Q, $S) {
    if (-not $S.DeletePassword) { return @{ Why = 'deletes are off here (no delete password is set)' } }
    $tries = [IO.Path]::Combine($HostDir, 'tries', (("delete-$Who" -replace '[^0-9a-zA-Z.]', '_') + '.txt'))
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); $recent = 0
    if ([IO.File]::Exists($tries)) { foreach ($x in ([IO.File]::ReadAllText($tries) -split '\s+')) { $n = 0L; if ([long]::TryParse($x, [ref]$n) -and $n -gt $now - 600) { $recent++ } } }
    if ($recent -ge 10) { return @{ Why = 'too many wrong delete passwords; try again later' } }
    $files = @($Q['Files'])
    if (-not $files.Count -or @($files | Where-Object { $_ -isnot [string] }).Count -or $script:requestsSeen.ContainsKey($Q['Id'])) { return @{ Why = 'the request could not be read' } }
    # not a wrong password: made for another start, or before a change of who may log in
    if ([string]$Q['Nonce'] -cne $script:nonce) { return @{ Why = 'the host has started again since; try again' } }
    $want = Get-DeleteProof ([Convert]::FromBase64String($S.DeletePassword.Hash)) $script:nonce $Q['Id'] $files
    if (-not (Test-SameBytes ($Utf8.GetBytes($want)) ($Utf8.GetBytes([string]$Q['Proof'])))) {
        $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($tries)); [IO.File]::AppendAllText($tries, "$now`n")
        return @{ Why = 'the delete password is not right' }
    }
    $script:requestsSeen[$Q['Id']] = $true
    @{ Files = $files }
}

function Invoke-DeleteRequest ([string]$Root, [string]$TrashRoot, [string]$Who, [string]$Path, [string]$Id) {
    $answer = [ordered]@{ Id = $Id; Ok = $false; Why = ''; Deleted = 0; Failed = @() }
    $time = (Get-Date).ToString('HH:mm:ss')
    $r = $null
    try {
        if ((New-Object IO.FileInfo $Path).Length -gt 50000000) { $r = @{ Why = 'the request is too long' } }
        else {
            Add-Type -AssemblyName System.Web.Extensions   # (ConvertFrom-Json stops at 2 MB)
            $js = New-Object Web.Script.Serialization.JavaScriptSerializer; $js.MaxJsonLength = [int]::MaxValue
            $q = $js.DeserializeObject([IO.File]::ReadAllText($Path))
            if ($q -isnot [Collections.IDictionary] -or $q['Id'] -cne $Id) { $r = @{ Why = 'the request could not be read' } } else { $r = Test-DeleteRequest $Who $q (Read-HostSettings) }
        }
    } catch { $r = @{ Why = 'the request could not be read' } }
    if ($r.Files) {
        $trash = Join-Path $TrashRoot ((Get-Date).ToString('yyyy-MM-dd HHmmss ') + $Who)
        Write-Host "  $time  $Who asked to delete $($r.Files.Count) file(s), with the delete password:"
        $failed = New-Object Collections.Generic.List[object]
        foreach ($rel in $r.Files) {
            $why = Move-ToTrash $Root $trash $rel
            if ($why) { $failed.Add([ordered]@{ File = $rel; Why = $why }); Write-Host "    Not deleted ($why): $rel" }
            else { $answer.Deleted++; Write-Host "    To the trash: $rel" }
        }
        $answer.Failed = [object[]]$failed.ToArray(); $answer.Ok = $true
        if ($answer.Deleted) { Write-Host "    They stay in $trash until you delete them there." }
    } else { $answer.Why = $r.Why; Write-Host "  $time  Refused $Who's delete: $($r.Why)" }
    try { [IO.File]::Delete($Path) } catch { return }   # still being written, or held: looked at again
    Write-Json ($Path.Substring(0, $Path.Length - 5) + '.answer.json') $answer
}

# Carries out the delete requests devices leave in their requests folder, once their proof of the delete password holds
function Invoke-DeleteRequests ([string]$Root, [string]$TrashRoot) {
    if (-not [IO.Directory]::Exists($RequestsDir)) { return }
    foreach ($box in [IO.Directory]::GetDirectories($RequestsDir)) {
        foreach ($f in @([IO.Directory]::GetFiles($box) | Sort-Object)) {
            $n = [IO.Path]::GetFileName($f)
            if ($n -like '*.answer.json') { if (([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($f)).TotalMinutes -gt 10) { [IO.File]::Delete($f) } }
            elseif ($n -cmatch '^[0-9a-f]{32}\.json$') { Invoke-DeleteRequest $Root $TrashRoot ([IO.Path]::GetFileName($box)) $f $n.Substring(0, 32) }
        }
    }
}

# ------------------------------------------------------------------ what devices send
$ArrivalsNote = '_romtools-arrivals.json'   # what became of the files a device sent, for its next push: kept with the host's settings, and shown to the device among its own files
$ArrivalsNotes = Join-Path $HostDir 'arrivals-notes'
$ArrivalsQuiet = $(if ($env:ROM_HOST_QUIET) { [double]$env:ROM_HOST_QUIET } else { 20 })   # seconds without a change before a device's games are added
$script:adding = $null; $script:arrivalsSeen = @{}; $script:arrivalsLooked = [DateTime]::MinValue; $script:arrivalsCleaned = [DateTime]::MinValue

function Read-ArrivalsNote ([string]$Who) {
    $h = [ordered]@{}; $x = Read-JsonFile ([IO.Path]::Combine($ArrivalsNotes, $Who, $ArrivalsNote))
    if ($x) { foreach ($p in $x.PSObject.Properties) { $h[$p.Name] = $p.Value } }
    $h
}
function Save-ArrivalsNote ([string]$Who, $Note) { Write-JsonFile ([IO.Path]::Combine($ArrivalsNotes, $Who, $ArrivalsNote)) $Note }
# Up to 1.28.0 the notes of this version were among the games
function Move-OldNotes ([string]$Arrivals) {
    if (-not [IO.Directory]::Exists($Arrivals)) { return }
    foreach ($d in [IO.Directory]::GetDirectories($Arrivals)) {
        $old = Join-Path $d $ArrivalsNote; $new = [IO.Path]::Combine($ArrivalsNotes, [IO.Path]::GetFileName($d), $ArrivalsNote)
        if (-not [IO.File]::Exists($old)) { continue }
        try { if ([IO.File]::Exists($new)) { [IO.File]::Delete($old) } else { $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($new)); [IO.File]::Move($old, $new) } } catch { $null = $_ }
    }
}
# Takes away the empty folders games leave behind, and the arrivals folder itself with the last of them: it is made when a device
# sends something. Only folders unchanged for so many seconds (a device may be about to put a game in a new one), and a folder
# that holds anything is never taken.
function Clear-Arrivals ([string]$Arrivals, [double]$Age) {
    if (-not [IO.Directory]::Exists($Arrivals)) { return }
    foreach ($d in @(@([IO.Directory]::GetDirectories($Arrivals, '*', 'AllDirectories')) + $Arrivals | Sort-Object { $_.Length } -Descending)) {
        try { if (-not $Age -or ([DateTime]::UtcNow - [IO.Directory]::GetLastWriteTimeUtc($d)).TotalSeconds -ge $Age) { [IO.Directory]::Delete($d, $false) } } catch { $null = $_ }
    }
}

# What is taken from now on. When that is not what it was, files rejected before may be sent again.
$script:how = $null
function Set-Taking ($S, [string[]]$Switches) {
    $script:how = $S.Accept
    $now = ConvertTo-Json -Compress -InputObject ([ordered]@{ Accept = $S.Accept; Regions = @($script:RegionOrder); Rules = @(if ($S.Accept.MyRules) { $Switches }) })
    $path = Join-Path $HostDir 'arrivals-rules.json'
    if ([IO.File]::Exists($path) -and [IO.File]::ReadAllText($path) -ceq $now) { return }
    foreach ($d in @(if ([IO.Directory]::Exists($ArrivalsNotes)) { [IO.Directory]::GetDirectories($ArrivalsNotes) })) {
        $who = [IO.Path]::GetFileName($d); $note = Read-ArrivalsNote $who; if (-not $note.Count) { continue }
        foreach ($k in @($note.Keys)) { if ($note[$k].Result -in 'Rejected', 'Left out') { $note.Remove($k) } }
        Save-ArrivalsNote $who $note
    }
    [IO.File]::WriteAllText($path, $now, $Utf8)
}

# Adds the games devices send to the collection, when it is missing them, as any build would (Add-Arrivals.ps1, in a process
# of its own). A device's games are first moved aside, so it can go on sending meanwhile.
function Update-Arrivals ([string]$Root, [string]$Arrivals, [string[]]$Switches) {
    if ($script:adding) { if ($script:adding.Proc -and -not $script:adding.Proc.HasExited) { return }; Complete-Adding $Arrivals; return }
    if (([DateTime]::UtcNow - $script:arrivalsLooked).TotalSeconds -lt 2) { return }
    $script:arrivalsLooked = [DateTime]::UtcNow
    if (-not [IO.Directory]::Exists($Arrivals)) { return }   # (made when a device sends something)
    $aside = Join-Path $Arrivals '.adding'
    if ([IO.Directory]::Exists($aside)) {   # moved aside before the host was stopped
        $first = @([IO.Directory]::GetDirectories($aside) | Sort-Object)[0]
        if ($first) { Start-Adding $Root $Arrivals ([IO.Path]::GetFileName($first)) $Switches; return }
    }
    foreach ($d in @([IO.Directory]::GetDirectories($Arrivals) | Sort-Object)) {
        $who = [IO.Path]::GetFileName($d)
        if ($who.StartsWith('.')) { continue }
        $files = Get-ReceivedFiles $d
        $half = [IO.Directory]::GetFiles($d, '*.partial', 'AllDirectories').Count -gt 0
        $note = Read-ArrivalsNote $who
        $hour = (Get-Date).ToString('yyyyMMddHH')   # (one that could not be added yet is tried again every hour)
        $new = @(foreach ($f in $files.Keys) {
            $n = $note[$f]
            if ($n -and [long]$n.Size -eq $files[$f] -and ($n.Result -eq 'Left out' -or ($n.Result -eq 'Waiting' -and (-not $n.Tried -or $n.Tried -eq $hour)))) { continue }
            $f
        })
        $state = (@($files.Keys | Sort-Object | ForEach-Object { "$_|$($files[$_])" }) -join '/') + $half
        if (-not $script:arrivalsSeen[$who] -or $script:arrivalsSeen[$who].State -cne $state) { $script:arrivalsSeen[$who] = @{ State = $state; Since = [DateTime]::UtcNow } }
        if (-not $new.Count -or $half -or ([DateTime]::UtcNow - $script:arrivalsSeen[$who].Since).TotalSeconds -lt $ArrivalsQuiet) { continue }
        foreach ($f in $new) { $note[$f] = [ordered]@{ Size = $files[$f]; Result = 'Adding'; As = ''; Why = '' } }
        Save-ArrivalsNote $who $note
        foreach ($f in $new) {
            $dst = [IO.Path]::Combine($aside, $who, $f.Replace('/', '\'))
            $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
            try { if ([IO.File]::Exists($dst)) { [IO.File]::Delete($dst) }; [IO.File]::Move([IO.Path]::Combine($d, $f.Replace('/', '\')), $dst) } catch { $null = $_ }   # (being written again: next time)
        }
        Start-Adding $Root $Arrivals $who $Switches
        return
    }
}

function Start-Adding ([string]$Root, [string]$Arrivals, [string]$Who, [string[]]$Switches) {
    $side = [IO.Path]::Combine($Arrivals, '.adding', $Who); $results = Join-Path $HostDir 'arrivals-result.json'
    if ([IO.File]::Exists($results)) { [IO.File]::Delete($results) }
    $files = Get-ReceivedFiles $side
    $games = @($files.Keys | Where-Object { $_ -notmatch '/cover art/' -and $_ -notmatch $SideFile }).Count
    if ($games) { Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  Adding what $($Who) sent: $games game file(s)..." }
    $script:adding = @{ Who = $Who; Side = $side; Results = $results; Files = $files; Proc = $null }
    if (-not $files.Count) { return }
    $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Add-Arrivals.ps1'), '-Box', $side, '-Results', $results, '-Target', $Root) + @(if (-not $script:how.MyRules) { '-Everything' }) + @(if (-not $script:how.AnyRegion) { '-OnlyRegions' }) +
        @(if ($script:how.OtherVersions) { '-OtherVersions' }) + $Switches
    $psi = New-Object Diagnostics.ProcessStartInfo $PS51, ((@($a | ForEach-Object { if ($_ -match '[\s"]' -or $_ -eq '') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } })) -join ' ')
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true; $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
    $psi.EnvironmentVariables['ROM_REWIND_TITLE'] = "Games sent by $Who"
    $proc = [Diagnostics.Process]::Start($psi)
    $proc.StandardInput.Close()
    $script:adding.Out = $proc.StandardOutput.ReadToEndAsync(); $script:adding.Err = $proc.StandardError.ReadToEndAsync()
    $script:adding.Proc = $proc
}

function Complete-Adding ([string]$Arrivals) {
    $x = $script:adding; $who = $x.Who; $box = Join-Path $Arrivals $who; $time = (Get-Date).ToString('HH:mm:ss')
    $rows = @()
    if ($x.Proc) {
        if ([IO.File]::Exists($x.Results)) { $rows = @(Read-JsonFile $x.Results | ForEach-Object { $_ } | Where-Object { $_ }) }
        else {
            $said = @("$($x.Out.Result)`n$($x.Err.Result)" -split "`r?`n" | Where-Object { $_.Trim() -and $_ -notlike 'The full log*' })
            Write-Host "  $time  Could not add what $($who) sent: $(if ($said.Count) { $said[-1].Trim() } else { "exit code $($x.Proc.ExitCode)" })"
            $rows = @(foreach ($f in $x.Files.Keys) { [pscustomobject]@{ File = $f; Size = $x.Files[$f]; Result = 'Waiting'; As = ''; Why = 'adding it failed' } })
        }
    }
    foreach ($f in @((Get-ReceivedFiles $x.Side).Keys)) {   # what was not added goes back where it was, unless a newer one was sent meanwhile
        $src = Join-Path $x.Side $f.Replace('/', '\'); $dst = Join-Path $box $f.Replace('/', '\')
        $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
        if ([IO.File]::Exists($dst)) { [IO.File]::Delete($src) } else { [IO.File]::Move($src, $dst) }
    }
    if ([IO.Directory]::Exists($x.Side)) { try { [IO.Directory]::Delete($x.Side, $true) } catch { $null = $_ } }
    $note = Read-ArrivalsNote $who
    foreach ($r in $rows) {
        $n = [ordered]@{ Size = [long]$r.Size; Result = [string]$r.Result; As = [string]$r.As; Why = [string]$r.Why }
        if ($r.Result -eq 'Waiting') { $n.Tried = (Get-Date).ToString('yyyyMMddHH') }
        $note[[string]$r.File] = $n
    }
    Save-ArrivalsNote $who $note
    $shown = @($rows | Where-Object { $_.File -notmatch '/cover art/' -and $_.File -notmatch $SideFile })
    foreach ($r in $shown) { if ($r.Result -eq 'Added') { Write-Host "    Added $($r.As)" } }
    foreach ($w in @('Rejected', 'Rejected'), @('Left out', 'Left in the arrivals folder'), @('Waiting', 'Waiting in the arrivals folder')) {
        foreach ($r in $shown) { if ($r.Result -eq $w[0]) { Write-Host "    $($w[1]) ($($r.Why)): $($r.File)" } }
    }
    if ($shown.Count) {
        $count = { param($W) @($shown | Where-Object { $W -contains $_.Result }).Count }
        $no = & $count 'Rejected'; $stay = & $count @('Left out', 'Waiting')
        Write-Host "  $time  From $($who): $(& $count 'Added') added, $(& $count 'Have') already in the collection$(if ($no) { ", $no rejected" })$(if ($stay) { ", $stay left there" })."
    }
    $script:adding = $null
}

# The host is ending: a game being added gets a moment to finish; the rest carries on at the next start
function Stop-Adding ([string]$Arrivals) {
    if (-not $script:adding) { return }
    if ($script:adding.Proc -and -not $script:adding.Proc.HasExited) {
        Write-Host '  Finishing the games being added...'
        if (-not $script:adding.Proc.WaitForExit(60000)) { try { $script:adding.Proc.Kill() } catch { $null = $_ }; return }
    }
    Complete-Adding $Arrivals
}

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
    $psi.Arguments = "serve sftp --addr $($env:ROM_HOST_BIND):$P --key `"$ServerKey`" --auth-proxy `"powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File HostLogin.ps1`" --dir-cache-time 2s --log-level INFO $NoConfig"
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
        if ($line -match 'INFO  : (.*)\.[0-9a-z]{8}\.partial: Moved \(server-side\) to: ') { if ($Matches[1] -cnotmatch '^([0-9a-f]{32}|me|bye)\.json$') { Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  Received $($Matches[1])" } }   # (a delete or pairing request is reported when it is dealt with)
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
        if ($x.Ok -and $x.User -ceq 'pair') { continue }   # the request itself is what gets shown
        $what = if ($x.Ok) { "$($x.Who) connected ($(if ($x.User -eq 'collection') { 'reading' } elseif ($x.User -eq 'send') { 'sending' } else { 'asking to delete' }))$(if ($x.Who -notlike 'Home *') { " from $($x.Ip)" })" } else { "Refused $($x.Ip): $($x.Why)" }
        if ([long]$x.Time - [long]$script:loginsSeen[$what] -ge 60) {
            $script:loginsSeen[$what] = [long]$x.Time
            Write-Host "  $([DateTimeOffset]::FromUnixTimeSeconds([long]$x.Time).ToLocalTime().ToString('HH:mm:ss'))  $what"
        }
    }
}

function Stop-Serving ($Proc) { if ($Proc -and -not $Proc.HasExited) { try { $Proc.Kill() } catch { $null = $_ }; [void]$Proc.WaitForExit(10000) } }

# Opens the port on the router, or closes it, as the settings say; gives what keeps it open
function Update-Router ($S, $Now, [int]$P) {
    $want = $S.OpenPort -and (Test-OpenPort $S)
    if ($want -and -not $Now) { return (New-Object RomPort $HostDir, $P).Start() }
    if (-not $want) { if ($Now) { $Now.Stop(); Show-PortNews $Now } else { Close-LeftPort $P }; return $null }
    $Now
}

function Start-Hosting {
    $rclone = [IO.Path]::GetFullPath((Assert-Rclone))
    if (-not $CuratedRoot -or -not (Test-Path -LiteralPath $CuratedRoot -PathType Container)) { Stop-WithError 'No collection to host: choose your target first (the window, -Target or ROM_TARGET).' }
    $root = [IO.Path]::GetFullPath($CuratedRoot)
    $s = Read-HostSettings
    $p = if ($Port) { $Port } else { $s.Port }
    if ($p -lt 1 -or $p -gt 65535) { Stop-WithError 'The port is a number from 1 to 65535.' }
    if (Test-PortBusy $p) { Stop-WithError "Port $p is already in use: is a host running already? Otherwise pick another with -Port." }
    if ($p -ne $s.Port -or -not [IO.File]::Exists($HostSettings)) {   # (the login check reads the settings, so they must be there)
        $s = Read-HostSettings; $s.Port = $p; Write-Json $HostSettings $s }   # (read again: something may have been set meanwhile)
    $keyBlob = Get-ServerKey
    $arrivals = Get-Beside $root 'arrivals'; $trashRoot = Get-Beside $root 'trash'
    $net = Get-NetworkInfo
    if ([IO.Directory]::Exists($RequestsDir)) { [IO.Directory]::Delete($RequestsDir, $true) }
    Close-Pairing
    Open-Board
    Write-About $s
    Reset-Gate $s $null
    Move-OldNotes $arrivals
    Set-Taking $s $switches
    if ([IO.File]::Exists($KickedFile)) { [IO.File]::Delete($KickedFile) }
    $kicks = @{}
    $tries = Join-Path $HostDir 'tries'   # (addresses that tried long ago)
    foreach ($f in @(if ([IO.Directory]::Exists($tries)) { [IO.Directory]::GetFiles($tries) })) { try { if (([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($f)).TotalDays -gt 1) { [IO.File]::Delete($f) } } catch { $null = $_ } }
    $opened = $null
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
        Write-Host "  From outside your network: $(Get-OutsideText $s)."
        if (-not $s.HomePassword -and -not $s.Devices.Count) { Write-Host '  Nobody can log in yet: pair a device, set a home password, or add a device with its key.' }
        if ($s.NoPushes) { Write-Host '  All pushes are refused: devices can copy games from here, and send or delete nothing.' }
        else { Write-Host "  Games devices send are added when the collection is missing them: $(Get-AcceptText $s $script:RegionOrder). They arrive in $arrivals" }
        Write-Host "  Nobody can change your games. $(if ($s.NoPushes) { 'Nobody can delete them.' } elseif ($s.DeletePassword) { "Deletes need the delete password, and go to $trashRoot" } else { 'Nobody can delete them (no delete password is set).' })"
        if (-not $StdinGuard) { Write-Host '  Stop: Ctrl+C.' }
        $opened = Update-Router $s $opened $p
        $beat = [DateTime]::UtcNow
        while (-not $proc.HasExited -and -not ($guard -and $guard.IsCompleted)) {
            Start-Sleep -Milliseconds 400
            Read-ServerLines $proc
            Show-NewLogins
            Invoke-DeleteRequests $root $trashRoot
            Invoke-Gate
            Show-PortNews $opened
            if (-not $s.NoPushes) { Update-Arrivals $root $arrivals $switches }   # (what came before pushes were refused waits)
            if (-not $script:adding -and ([DateTime]::UtcNow - $script:arrivalsCleaned).TotalSeconds -ge [Math]::Min(30, $ArrivalsQuiet)) {
                $script:arrivalsCleaned = [DateTime]::UtcNow
                Clear-Arrivals $arrivals $(if ($ArrivalsQuiet -ge 20) { [Math]::Max(60, $ArrivalsQuiet) } else { $ArrivalsQuiet * 2 })
            }
            Update-Board
            Find-PairRequest $net.Gateways
            if ([IO.File]::Exists($KickedFile)) {
                $j = Read-Json $KickedFile
                $out = @(if ($j) { $j.PSObject.Properties | Where-Object { $kicks[$_.Name] -ne $_.Value } })
                foreach ($x in $out) {
                    $kicks[$x.Name] = $x.Value
                    Write-Host "  $((Get-Date).ToString('HH:mm:ss'))  Kicked $($x.Name): disconnected, and turned away until $([DateTimeOffset]::FromUnixTimeSeconds([long]$x.Value).ToLocalTime().ToString('HH:mm')). The others connect again by themselves."
                    $d = $script:board.Devices[(Get-SafeDevice $x.Name)]; if ($d) { $d.Left = [DateTime]::UtcNow }
                }
                if ($out.Count) { Stop-Serving $proc; $proc = Start-Serving $rclone $p }   # (all connections go through one program: it starts again right away)
            }
            if (([DateTime]::UtcNow - $beat).TotalSeconds -ge 10) { $beat = [DateTime]::UtcNow; try { [IO.File]::SetLastWriteTimeUtc($RunFile, $beat) } catch { $null = $_ } }
            if ([IO.File]::Exists($HostSettings)) {
                $now = [IO.File]::GetLastWriteTimeUtc($HostSettings)
                if ($now -ne $stamp) {
                    $stamp = $now; $was = $s; $s = Read-HostSettings
                    $text = { param($X) ConvertTo-Json -InputObject $X -Depth 5 -Compress }
                    if ((& $text $s.Accept) -ne (& $text $was.Accept)) {
                        Write-Host "  Devices may now send: $(Get-AcceptText $s $script:RegionOrder)."
                        Set-Taking $s $switches
                        Write-About $s -SameNonce
                    }
                    $opened = Update-Router $s $opened $p
                    $logins = { param($X) & $text @($X.Port, $X.HomePassword, $X.DeletePassword, $X.OutsidePassword, $X.OutsideKeyOnly, $X.LocalOnly, $X.NoPushes, $X.Devices) }
                    if ((& $logins $s) -cne (& $logins $was)) {
                        if ($s.NoPushes -ne $was.NoPushes) { Write-Host $(if ($s.NoPushes) { '  All pushes are refused from now on.' } else { "  Devices may push again: $(Get-AcceptText $s $script:RegionOrder)." }) }
                        Write-Host '  Who may log in has changed: closing the open connections.'
                        Stop-Serving $proc
                        Write-About $s
                        Reset-Gate $s $was
                        if ((Get-OutsideText $s) -cne (Get-OutsideText $was)) { Write-Host "  From outside your network now: $(Get-OutsideText $s)." }
                        $proc = Start-Serving $rclone $p
                    }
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
        if ($opened) { $opened.Stop(); Show-PortNews $opened }
        if ([IO.File]::Exists($SessionsFile)) { try { [IO.File]::Delete($SessionsFile) } catch { $null = $_ } }
        Stop-Adding $arrivals
        if (-not $script:adding) { Clear-Arrivals $arrivals 0 }
        Close-Pairing
        if ($proc) { Write-Host 'Hosting stopped.' }
    }
    $code
}

switch ($Action) {
    'Password' {
        if ($Remove) { $s = Read-HostSettings; $s.HomePassword = $null; Write-Json $HostSettings $s; Write-Host 'Home password removed: only devices with a key can log in now.' }
        else { Set-HostPassword 'HomePassword' }
        exit 0
    }
    'DeletePassword' {
        if ($Remove) { $s = Read-HostSettings; $s.DeletePassword = $null; Write-Json $HostSettings $s; Write-Host 'Delete password removed: no device can have games deleted here now.' }
        else { Set-HostPassword 'DeletePassword' }
        exit 0
    }
    'InternetPassword' {
        if ($Required) { Write-Sentence (Get-OutsideText (Edit-HostSettings @{ OutsideKeyOnly = $Required -eq 'Off' })) }
        elseif ($Remove) { Write-Host "Internet password removed: $(Get-OutsideText (Edit-HostSettings @{ OutsidePassword = $null }))." }
        else { Set-HostPassword 'OutsidePassword' }
        exit 0
    }
    'Internet' {
        if ($Allow) { Write-Sentence (Get-OutsideText (Set-LocalOnly ($Allow -eq 'Off'))); if (-not $Open) { exit 0 } }
        if ($Open) {
            $s = Set-OpenPort ($Open -eq 'On')
            Write-Host "$(if ($s.OpenPort) { "The port opens on your router while you host$(if (-not (Test-Hosting)) { ', from the next start' })" } else { 'The port is not opened on your router any more' })."; exit 0
        }
        $public = ''
        if ($LookUp) { try { $public = Get-PublicAddress } catch { Write-Warning "Your public address could not be looked up ($($_.Exception.Message))." } }
        $s = Read-HostSettings; $st = Read-PortState
        Write-Sentence (Get-OutsideText $s)
        Write-Host "Opening the port by itself: $(if ($s.OpenPort) { 'on' } else { 'off (.\Host-Collection.ps1 Internet -Open On)' })$(if ($st.Open -and (Test-Hosting)) { "; open now, through $($st.How)" }).`n"
        Write-Host (Get-InternetGuide $public); exit 0
    }
    'Service' {
        if ($Target) { $null = Assert-Target $Target } elseif (-not $CuratedRoot) { $null = Assert-Target }
        Write-Host (Get-ServiceText $CuratedRoot); exit 0
    }
    'List' { Show-HostSettings; exit 0 }
    'Pair' { exit (Invoke-Pairing) }
    'Approve' { Send-PairAnswer $true $Name; exit 0 }
    'Deny' { Send-PairAnswer $false; exit 0 }
    'Accept' {
        if ($Pushes) { $null = Edit-HostSettings @{ NoPushes = $Pushes -eq 'Off' } }
        $s = Read-HostSettings; $set = $false
        foreach ($k in 'AnyRegion', 'OtherVersions', 'MyRules') { $v = [string]$PSBoundParameters[$k]; if ($v) { $s.Accept[$k] = $v -eq 'On'; $set = $true } }
        if ($set) { Write-Json $HostSettings $s }
        Write-Host "Devices may send: $(Get-AcceptText $s)."; exit 0
    }
    'Message' {
        if (-not (Test-Path -LiteralPath $RunFile) -or ([DateTime]::UtcNow - [IO.File]::GetLastWriteTimeUtc($RunFile)).TotalSeconds -gt 60) { Stop-WithError 'Hosting is off: start it first (.\Host-Collection.ps1 Start).' }
        if ($To) {
            $To, $why = Find-BoardOther (Read-JsonFile (Join-Path (Join-Path $BoardBoxes $BoardHere) 'board.json')) $To
            if ($why) { Stop-WithError $why }
        }
        if (-not (Add-Message (Join-Path $BoardBoxes $BoardHere) $Text $To)) { Stop-WithError 'There is no message to leave.' }
        Write-Host 'Message left on the board.'; exit 0
    }
    'Start' {
        if ($Target) { $null = Assert-Target $Target }
        Set-KeepOptions $PSBoundParameters; Set-DatOptions $PSBoundParameters
        $RegionOrder = Resolve-RegionOrder $PSBoundParameters
        $switches = @(Get-RuleSwitches $PSBoundParameters $RegionOrder) + @(if ($NoArt) { '-NoArt' })
        exit (Start-Hosting)
    }
}
if (-not $Name) { Stop-WithError "$Action needs the device's name." }
switch ($Action) {
    'AddKey' { Add-HostDevice $Name $Key }
    'Revoke' { Remove-HostDevice $Name }
    'Kick' { Write-Host "$(Send-Away $Name) is disconnected, and can connect again in $KickMinutes minutes. To keep it out: .\Host-Collection.ps1 Revoke." }
    'PullOnly' { $n = Set-PullOnly $Name (-not $Remove); Write-Host $(if ($Remove) { "$n may push again." } else { "$n is pull only: it can copy games from here, and send or delete nothing." }) }
}
exit 0
