#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Your own collection on your own server or handheld, over SFTP: save
    remotes, check them, and push the collection to them.

.DESCRIPTION
    Actions:

      GetRclone   download rclone (rclone.org, checked against its published
                  SHA-256 sums) into your own folder. An rclone already
                  installed (on the PATH) is used as well.
      Add NAME    save a remote: -HostName, -User, -Path (the folder there),
                  and how to log in: -Key FILE (an SSH key, recommended),
                  -Agent (the keys ssh-agent holds) or neither (a password,
                  asked for each run or read from ROM_SFTP_PASSWORD; never
                  saved). -AutoPush: offer to push to it after every
                  Update-Collection.ps1 run (it asks first). -Only: just these systems.
                  Adding a remote that exists changes it.
      List        the saved remotes
      Remove NAME forget one
      Test NAME   connect, show the server's key fingerprint and, once you
                  confirm it (or with -Trust), remember it: later connections
                  stop if the server's key ever changes
      Push NAME   send the collection's games the server doesn't have yet
                  into their system folders; the ones it has are listed as
                  "already on the server" and left as they are. A push never deletes or
                  overwrites anything there: removing games from the server is
                  done on the server itself. -Plan lists what it would send.
                  -Mirror (run by hand, never saved or automatic): afterwards
                  also delete there the games the collection no longer has, in
                  the systems pushed; it lists them and asks for your mirror
                  password first (or reads ROM_MIRROR_PASSWORD). On a ROM
                  tools host (another computer running Host-Collection.ps1
                  Start) the host's delete password is asked instead (or read
                  from ROM_DELETE_PASSWORD); the host checks it and moves the
                  games to its trash
      Missing NAME  the games that server doesn't have: what your collection
                  has and it lacks, and what its own missing-games lists say.
                  Written to a CSV file (server-missing in your own folder);
                  -Only as in Push
      Games NAME  every game on that server, with which you have and which your
                  own rules leave out, written to a CSV file (server-games in
                  your own folder)
      Pull NAME   fetch the games you don't have that this computer's rules
                  want, and add them as a build would. -Pick FILE: just those,
                  whatever the rules say. -Plan shows what would be fetched
      Connect NAME  stay connected without a push or pull: see your connected
                  devices and the message board of a ROM tools host
      Message NAME -Text "..."   leave one message on that board
      MakeKey     make an SSH key for your remotes (romtools_ed25519 in your
                  .ssh folder; an existing one is kept) and show how to add it
                  to your server as an authorized key
      Pair NAME   let this computer into a ROM tools host without copying keys
                  by hand: on the host press Pair a device (or:
                  Host-Collection.ps1 Pair) and type its one-time code here
                  (or ROM_PAIR_CODE). Sends your public key only; once it is
                  approved there, the remote logs in with your key, from
                  anywhere
      SendKey NAME  add your key to a remote you log into with a password
                  (its ~/.ssh/authorized_keys; the older copy is kept as
                  authorized_keys.romtools-bak), then switch the remote to the
                  key and test it. -Key FILE: another key than romtools_ed25519
      MirrorPassword  set or change the mirror password deletes need (only a
                  salted hash is kept, in mirror-password.json in your own
                  folder; changing it asks for the old one). It guards against
                  deleting by accident from this computer; the server doesn't
                  know it, so it doesn't protect the server

    The remotes are kept in remotes.json in your own folder, the servers' keys
    in known_hosts next to it (shared with the Python version). rclone does the
    copying; it runs on Windows, macOS and Linux, and any SFTP server works
    (a Linux box or NAS, a handheld running an SSH server, Windows' own
    OpenSSH server). These features are for your own copies only: your
    server, your handhelds, your other computers.

.PARAMETER Action
    GetRclone, Add, List, Remove, Test, Push, Missing, MakeKey, SendKey, Pair or
    MirrorPassword.

.PARAMETER Name
    The remote (for Add, Remove, Test and Push).

.PARAMETER Nickname
    Add: a name to show for it, such as "Living room NAS" ('' for none).
    The other actions take either name.

.PARAMETER HostName
    Add: the server or handheld (a name or address).

.PARAMETER Port
    Add: its SSH port (default 22).

.PARAMETER User
    Add: the user to log in as.

.PARAMETER Path
    Add: the folder there for the collection, e.g. /srv/roms or
    /mnt/SDCARD/Roms.

.PARAMETER Key
    Add: log in with this SSH private key file (recommended). SendKey: the key
    to send.

.PARAMETER Agent
    Add: log in with the keys ssh-agent holds.

.PARAMETER Password
    Add: log in with a password (asked for each run, or ROM_SFTP_PASSWORD_<NAME>
    or ROM_SFTP_PASSWORD; never saved).

.PARAMETER AutoPush
    Add: offer to push to it at the end of every Update-Collection.ps1 run (it
    asks first). -NoAutoPush stops that.

.PARAMETER Only
    Add: just these systems (saved; ALL for every system). Push: just these,
    this time.

.PARAMETER Mirror
    Push: afterwards also delete there what the collection no longer has (in
    the systems pushed); lists it and asks for your mirror password. Never
    saved, never automatic.

.PARAMETER ToolsHost
    Add: the server is a computer hosting with these tools
    (Host-Collection.ps1 Start); no -User or -Path needed, port 2022.

.PARAMETER Trust
    Test: trust the server's key without asking (check its fingerprint first).

.PARAMETER Plan
    Push: list what would be sent and what the server already has; send
    nothing.

.PARAMETER Pick
    Pull: just the games in this list (one a line: <system folder>/<file>),
    whatever the rules say; they go on your exceptions.

.PARAMETER NoArt
    Pull: no cover art.

.PARAMETER Text
    Message: what to say on the board of a ROM tools host.

.PARAMETER DropAll
    Games, Pull: this computer's rules, the same switches as
    Update-Collection.ps1.

.PARAMETER Target
    Where the collection is (default: your chosen target).

.EXAMPLE
    .\Sync-Remote.ps1 GetRclone
    Download rclone into your own folder.

.EXAMPLE
    .\Sync-Remote.ps1 Add nas -HostName 192.168.1.20 -User me -Path /srv/roms -Key $HOME\.ssh\id_ed25519 -AutoPush
    Save your NAS; Update-Collection.ps1 then offers to push to it after every run.

.EXAMPLE
    .\Sync-Remote.ps1 Test nas
    Log in and trust the server's key (shows its fingerprint first).

.EXAMPLE
    .\Sync-Remote.ps1 Push nas -Only NES,SNES -Plan
    What a push of NES and SNES would send.
#>
param(
    [Parameter(Position = 0, Mandatory = $true)][ValidateSet('GetRclone', 'Add', 'List', 'Remove', 'Test', 'Push', 'MakeKey', 'SendKey', 'Pair', 'MirrorPassword', 'Missing', 'Games', 'Pull', 'Connect', 'Message')][string]$Action,
    [Parameter(Position = 1)][string]$Name,
    [string]$Nickname, [string]$HostName, [int]$Port = 0, [string]$User, [string]$Path,
    [string]$Key, [switch]$Agent, [switch]$Password,
    [switch]$AutoPush, [switch]$NoAutoPush,
    [string[]]$Only = @(),
    [switch]$Mirror, [switch]$Trust, [switch]$Plan, [switch]$ToolsHost,
    [string]$Pick, [switch]$NoArt, [string]$Text, [switch]$StdinGuard,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile, [switch]$NoZip,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats, [string[]]$ExtraDat = @(), [string]$ExtraDatFile,
    [string]$Target
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\RemoteTools.ps1"
. "$PSScriptRoot\Steps.ps1"
. "$PSScriptRoot\Received.ps1"
. "$PSScriptRoot\Board.ps1"
. "$PSScriptRoot\PullGames.ps1"

$RemotesFile = Join-Path $UserDir 'remotes.json'
$KnownHosts = Join-Path $UserDir 'known_hosts'
$MirrorPwFile = Join-Path $UserDir 'mirror-password.json'
$RcloneSite = 'https://downloads.rclone.org/'
$Folders = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; ARCADE = 'Arcade' }

# ------------------------------------------------------------------ rclone
function Get-Rclone {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $arch = switch ($env:PROCESSOR_ARCHITECTURE) { 'AMD64' { 'amd64' } 'ARM64' { 'arm64' } default { $null } }
    if ($env:PROCESSOR_ARCHITEW6432 -eq 'AMD64') { $arch = 'amd64' }
    if (-not $arch) { Write-Host "No rclone build is picked for this processor ($env:PROCESSOR_ARCHITECTURE): install it from https://rclone.org/downloads/" -ForegroundColor Red; exit 1 }
    $old = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
    try {
        $version = (Invoke-WebRequest -UseBasicParsing "$($RcloneSite)version.txt" -UserAgent 'rom-tools/1.0').Content
        if ($version -is [byte[]]) { $version = [Text.Encoding]::ASCII.GetString($version) }
        $version = @("$version".Trim() -split '\s+')[-1]
        if ($version -notmatch '^v\d+\.\d+\.\d+$') { Write-Host "Unexpected rclone version text: $version" -ForegroundColor Red; exit 1 }
        $zipName = "rclone-$version-windows-$arch.zip"
        $sums = (Invoke-WebRequest -UseBasicParsing "$RcloneSite$version/SHA256SUMS" -UserAgent 'rom-tools/1.0').Content
        if ($sums -is [byte[]]) { $sums = [Text.Encoding]::UTF8.GetString($sums) }
        $want = $null
        foreach ($l in ("$sums" -split "`n")) { if ($l.Trim().EndsWith("  $zipName")) { $want = @($l.Trim() -split '\s+')[0].ToLower() } }
        if (-not $want) { Write-Host "$zipName is not in rclone's list of checksums; not downloaded." -ForegroundColor Red; exit 1 }
        $null = [IO.Directory]::CreateDirectory($BinDir)
        $tmp = Join-Path $BinDir "$zipName.part"
        Write-Host "Downloading rclone $version (windows, $arch) from rclone.org..."
        Invoke-WebRequest -UseBasicParsing "$RcloneSite$version/$zipName" -OutFile $tmp -UserAgent 'rom-tools/1.0'
    } finally { $ProgressPreference = $old }
    $got = (Get-FileHash -LiteralPath $tmp -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $want) {
        Remove-Item -LiteralPath $tmp -Force
        Write-Host "The download does not match rclone's published checksum (got $got, expected $want); deleted it." -ForegroundColor Red; exit 1
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $to = Join-Path $BinDir 'rclone.exe'
    $z = [IO.Compression.ZipFile]::OpenRead($tmp)
    try {
        $entry = @($z.Entries | Where-Object { $_.Name -eq 'rclone.exe' })[0]
        if (-not $entry) { Write-Host "No rclone.exe in $zipName." -ForegroundColor Red; exit 1 }
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, "$to.new", $true)
    } finally { $z.Dispose() }
    Move-Item -LiteralPath "$to.new" -Destination $to -Force
    Remove-Item -LiteralPath $tmp -Force
    $v = @(& $to version 2>$null)[0]
    Write-Host "rclone ready: $to ($(if ($v) { $v } else { $version }); checksum verified)" -ForegroundColor Green
}

# ------------------------------------------------------------------ saved remotes
function Read-Remotes {
    if (-not (Test-Path -LiteralPath $RemotesFile)) { return @() }
    try { $j = [IO.File]::ReadAllText($RemotesFile) | ConvertFrom-Json } catch { return @() }
    @($j.Remotes | Where-Object { $_ -and $_.Name })
}

function Write-Remotes ($Remotes) {
    $null = [IO.Directory]::CreateDirectory($UserDir)
    $list = @(foreach ($r in $Remotes) {
        [ordered]@{ Name = [string]$r.Name; Host = [string]$r.Host; Port = [int]$(if ($r.Port) { $r.Port } else { 22 }); User = [string]$r.User
            Key = [string]$r.Key; Agent = [bool]$r.Agent; Path = [string]$r.Path; AutoPush = [bool]$r.AutoPush
            Systems = [string[]]@($r.Systems | Where-Object { $_ }); ToolsHost = [bool]$r.ToolsHost; Nickname = [string]$r.Nickname } })
    $json = ConvertTo-Json -InputObject ([ordered]@{ Remotes = [object[]]$list }) -Depth 5
    [IO.File]::WriteAllText("$RemotesFile.part", $json, $Utf8)
    Move-Item -LiteralPath "$RemotesFile.part" -Destination $RemotesFile -Force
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

# A nickname to save (spaces tidied); stops when another remote goes by it
function Get-CleanNickname ([string]$Nick, [string]$N) {
    $Nick = ($Nick -replace '\s+', ' ').Trim()
    if ($Nick.Length -gt 60 -or $Nick -match '[\x00-\x1f]') { Write-Host 'A nickname has up to 60 characters.' -ForegroundColor Red; exit 1 }
    foreach ($r in @(Read-Remotes | Where-Object { $_.Name -ine $N })) {
        if ($Nick -and ($Nick -ieq $r.Name -or $Nick -ieq $r.Nickname)) { Write-Host "Another remote is called $Nick already ($(Get-RemoteText $r))." -ForegroundColor Red; exit 1 }
        if ($r.Nickname -and $N -ieq $r.Nickname) { Write-Host "Another remote has the nickname $N already ($(Get-RemoteText $r))." -ForegroundColor Red; exit 1 }
    }
    $Nick
}

function Get-LoginKind ($R) { if ($R.Key) { "key $($R.Key)" } elseif ($R.Agent) { 'ssh-agent' } else { 'password' } }

function Get-RemoteText ($R) {
    $systems = if (@($R.Systems).Count -and $R.Systems) { @($R.Systems) -join ', ' } else { 'all systems' }
    $p = if ($R.Port) { $R.Port } else { 22 }
    $called = if ($R.Nickname) { "$($R.Nickname) ($($R.Name))" } else { $R.Name }
    if ($R.ToolsHost) { return "$($called): ROM tools host $($R.Host):$p ($(Get-LoginKind $R); $systems$(if ($R.AutoPush) { '; auto-push' }))" }
    $where = if ($R.Path) { $R.Path } else { '.' }
    "$($called): $($R.User)@$($R.Host):$p $where ($(Get-LoginKind $R); $systems$(if ($R.AutoPush) { '; auto-push' }))"
}

# ------------------------------------------------------------------ an SSH key of your own
$KeyFile = Join-Path (Join-Path $HOME '.ssh') 'romtools_ed25519'
$KeyGuide = @'
An SSH key logs you in without typing a password, from anywhere.

1. Make a key on this computer (once): "Make a key for me" (Sync-Remote.ps1 MakeKey) makes {key}
   and {key}.pub. Or make one yourself: ssh-keygen -t ed25519
   The file without .pub is your private key: it stays on this computer, never give it to anyone.

2. Add the public key (the .pub file, one line) to the server, for the user you log in as:
   - Easiest, for a remote you can log into with its password: "Send my key to a server..."
     (Sync-Remote.ps1 SendKey NAME) adds it for you, then switches the remote to the key.
   - Linux, a NAS, macOS, or a handheld with SSH turned on (muOS, Knulli, ROCKNIX, Batocera...):
     from Windows (PowerShell):
       type "{key}.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
     from macOS or Linux:   ssh-copy-id -i ~/.ssh/romtools_ed25519.pub USER@SERVER
     or paste the line yourself at the end of ~/.ssh/authorized_keys on the server.
     A NAS may need its SSH service (and user home folders) turned on first, in its settings.
   - A Windows PC running OpenSSH Server: paste the line into C:\Users\USER\.ssh\authorized_keys.
     If that user is an administrator, Windows reads C:\ProgramData\ssh\administrators_authorized_keys
     instead; after pasting it there, run (as administrator):
       icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"

3. In the remote, log in with "SSH key file" and pick {key} (the file without .pub), then Test.
'@
function New-SshKey {
    if ((Test-Path -LiteralPath $KeyFile) -and (Test-Path -LiteralPath "$KeyFile.pub")) { Write-Host "Your key is already there: $KeyFile"; return }
    if (Test-Path -LiteralPath $KeyFile) { Write-Host "$KeyFile exists without its .pub file; not overwritten. Move it away, or pick it as your key." -ForegroundColor Red; exit 1 }
    $exe = Get-SshTool 'ssh-keygen'
    if (-not $exe) { Write-Host 'ssh-keygen (part of OpenSSH) is needed to make a key. Windows: Settings > System > Optional features > OpenSSH Client.' -ForegroundColor Red; exit 1 }
    $null = [IO.Directory]::CreateDirectory((Split-Path $KeyFile -Parent))
    $res = Invoke-Capture $exe @('-t', 'ed25519', '-f', $KeyFile, '-N', '', '-C', 'romtools')
    if ($res[0] -or -not (Test-Path -LiteralPath "$KeyFile.pub")) { Write-Host "ssh-keygen could not make the key: $(($res[2] + $res[1]) -join ' ')" -ForegroundColor Red; exit 1 }
    Write-Host "Made your key: $KeyFile"
}

function Get-LastError ($Lines) { $l = @($Lines | Where-Object { "$_".Trim() }); if ($l.Count) { $l[-1] } else { 'no message' } }

# Adds your public key to the authorized_keys of a remote you log into with a password, then moves the remote to the
# key and tests it. The server account is the one you already log into, so no other approval is needed.
function Send-SshKey ($R, [string]$KeyPath) {
    $rclone = Assert-Rclone
    if ($R.ToolsHost) { Write-Host "A ROM tools host lets keys in on its own side: pair with it instead (.\Sync-Remote.ps1 Pair $($R.Name))." -ForegroundColor Red; exit 1 }
    $key = if ($KeyPath) { [IO.Path]::GetFullPath($KeyPath) } else { $KeyFile }
    $pubText = if (Test-Path -LiteralPath "$key.pub") { ([IO.File]::ReadAllText("$key.pub")).Trim() } else { '' }
    $parts = @($pubText -split '\s+')
    if ($parts.Count -lt 2) { Write-Host "No public key at $key.pub: make one first (.\Sync-Remote.ps1 MakeKey)." -ForegroundColor Red; exit 1 }
    if ($R.Key -or $R.Agent) { Write-Host "$($R.Name) logs in with $(Get-LoginKind $R) already; SendKey is for remotes that use a password." -ForegroundColor Red; exit 1 }
    $label = "romtools: $($R.Name) from $(if ($env:COMPUTERNAME) { $env:COMPUTERNAME } else { 'this computer' }), $((Get-Date).ToString('yyyy-MM-dd'))" -replace '[\r\n]', ' '
    $line = "$($parts[0]) $($parts[1]) $label"
    Write-Host "Sending your key to $(Get-RemoteText $R)"
    Write-Host "  Key: $key ($(Get-Fingerprint $parts[1]))"
    if (-not @(Get-KnownKeys $R).Count) { Write-Host "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($R.Name) first (or the window's Test button)." -ForegroundColor Red; exit 1 }
    if (-not (Confirm-ServerKey $R $false)) { return 1 }
    try {
        Set-RcloneEnv $R $rclone
        $res = Invoke-Capture $rclone @('cat', ':sftp:.ssh/authorized_keys', $NoConfig)
        $old = ''
        if ($res[0]) {
            $text = ($res[2] -join "`n").ToLower()
            if ($text -notmatch "not found|does not exist|doesn't exist") {
                $hint = Get-Hint $text
                Write-Warning "Could not read .ssh/authorized_keys there: $(Get-LastError $res[2])$(if ($hint) { ' ' + $hint })"; return 1
            }
        } else { $old = ($res[1] -join "`n"); if ($old) { $old += "`n" } }
        $present = $false
        foreach ($l in ($old -split "`n")) { if (@($l.Trim() -split '\s+') -contains $parts[1]) { $present = $true } }
        if ($present) { Write-Host '  Your key is already in .ssh/authorized_keys there.' }
        else {
            if ($old.Trim()) {
                $w = Invoke-Capture $rclone @('rcat', ':sftp:.ssh/authorized_keys.romtools-bak', $NoConfig) $old
                if ($w[0]) { Write-Warning "Could not keep a copy of .ssh/authorized_keys there: $(Get-LastError $w[2])"; return 1 }
                Write-Host '  Kept the old file as .ssh/authorized_keys.romtools-bak'
            } else { $null = Invoke-Capture $rclone @('mkdir', ':sftp:.ssh', $NoConfig) }
            $w = Invoke-Capture $rclone @('rcat', ':sftp:.ssh/authorized_keys', $NoConfig) ($old + $line + "`n")
            if ($w[0]) { $hint = Get-Hint (($w[2] -join "`n").ToLower()); Write-Warning "Could not write .ssh/authorized_keys there: $(Get-LastError $w[2])$(if ($hint) { ' ' + $hint })"; return 1 }
            Write-Host "  Added to .ssh/authorized_keys there: $label"
        }
    } finally { Clear-RcloneEnv }
    $keyed = [pscustomobject]@{ Name = $R.Name; Host = $R.Host; Port = $R.Port; User = $R.User; Key = $key; Agent = $false; Path = $R.Path; AutoPush = $R.AutoPush; Systems = @($R.Systems); Nickname = $R.Nickname }
    Write-Host '  Logging in with the key...'
    try {
        Set-RcloneEnv $keyed $rclone
        $t = Invoke-Capture $rclone @('lsf', (Get-RemotePath $keyed), '--max-depth', '1', '--dirs-only', $NoConfig)
    } finally { Clear-RcloneEnv }
    if ($t[0] -and (($t[2] -join "`n").ToLower() -notmatch 'directory not found|file does not exist')) {
        Write-Warning ("The key was added, but logging in with it failed ($(Get-LastError $t[2])), so $(Get-Title $R) stays on its password. " +
            'The server may not read ~/.ssh/authorized_keys (a Windows administrator account uses C:\ProgramData\ssh\administrators_authorized_keys: see .\Sync-Remote.ps1 MakeKey), or it needs a moment to see the change.')
        return 1
    }
    Write-Remotes (@(Read-Remotes | Where-Object { $_.Name -ine $R.Name }) + @($keyed))
    Write-Host "  It works: $(Get-Title $R) now logs in with your key (no password needed any more)."
    0
}

# ------------------------------------------------------------------ the mirror password (for deletes)
function Get-MirrorPwRecord {
    if (-not (Test-Path -LiteralPath $MirrorPwFile)) { return $null }
    try { $a = [IO.File]::ReadAllText($MirrorPwFile) | ConvertFrom-Json } catch { return $null }
    if ($a.Hash -and $a.Salt) { $a } else { $null }
}

function Test-MirrorPassword ([string]$Pw) {
    $a = Get-MirrorPwRecord
    if (-not $a -or -not $Pw) { return $false }
    $it = if ($a.Iterations) { [int]$a.Iterations } else { $PwIterations }
    $got = Get-Derived $Pw ([Convert]::FromBase64String($a.Salt)) $it
    $want = [Convert]::FromBase64String($a.Hash)
    if ($got.Length -ne $want.Length) { return $false }
    $diff = 0; for ($i = 0; $i -lt $got.Length; $i++) { $diff = $diff -bor ($got[$i] -bxor $want[$i]) }
    $diff -eq 0
}

function Set-MirrorPassword {
    $old = $null
    if (Get-MirrorPwRecord) {
        $old = if ($env:ROM_MIRROR_PASSWORD) { $env:ROM_MIRROR_PASSWORD } elseif (Test-CanAsk) { Read-Secret '  current mirror password' } else { '' }
        if (-not (Test-MirrorPassword $old)) { Write-Host 'The old mirror password is not right; nothing was changed.' -ForegroundColor Red; exit 1 }
    }
    $new = $env:ROM_MIRROR_PASSWORD_NEW
    if (-not $new) {
        if (-not (Test-CanAsk)) { Write-Host 'Set the mirror password at a console (or give ROM_MIRROR_PASSWORD_NEW).' -ForegroundColor Red; exit 1 }
        $new = Read-Secret '  new mirror password'
        if ((Read-Secret '  again') -cne $new) { Write-Host 'The two did not match; nothing was changed.' -ForegroundColor Red; exit 1 }
    }
    if (-not $new -or $new.Length -lt 6) { Write-Host 'The mirror password needs at least 6 characters.' -ForegroundColor Red; exit 1 }
    $salt = New-Object byte[] 16
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($salt); $rng.Dispose()
    $hash = Get-Derived $new $salt $PwIterations
    $null = [IO.Directory]::CreateDirectory($UserDir)
    $json = ConvertTo-Json -InputObject ([ordered]@{ Algorithm = 'PBKDF2-SHA256'; Iterations = $PwIterations; Salt = [Convert]::ToBase64String($salt); Hash = [Convert]::ToBase64String($hash) })
    [IO.File]::WriteAllText("$MirrorPwFile.part", $json, $Utf8)
    Move-Item -LiteralPath "$MirrorPwFile.part" -Destination $MirrorPwFile -Force
    Write-Host "Mirror password $(if ($old) { 'changed' } else { 'set' }) (only a salted hash is kept, in $MirrorPwFile). Deletes (Push -Mirror) from this computer need it; the server does not know it."
}

# ------------------------------------------------------------------ the server's key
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
    $base = "$($R.Path)".TrimEnd('/')
    ':sftp:' + $(if ($base -and $Sub) { "$base/$Sub" } elseif ($base) { $base } else { $Sub })
}

$Hints = @(
    @('unable to authenticate|permission denied \(publickey|ssh: handshake failed: .*auth', 'The server refused the login: check the user name and the key or password.'),
    @('knownhosts: key mismatch|key is unknown', "The server's key is not the trusted one: run .\Sync-Remote.ps1 Test NAME."),
    @('connection refused|actively refused|no route to host|i/o timeout|no such host', 'Could not reach the server: is it on, and are the address and port right?'),
    @('permission denied', 'The server would not let this user write there: check the folder and its permissions.'))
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

function Get-SystemFolders ([string[]]$Systems) {
    $picked = if ($Systems.Count) { @($Systems | ForEach-Object { $_.ToUpper() }) } else { @($Folders.Keys) }
    $bad = @($picked | Where-Object { -not $Folders.Contains($_) })
    if ($bad.Count) { Write-Host "Unknown system(s): $($bad -join ', '). Use: $($Folders.Keys -join ' ')" -ForegroundColor Red; exit 1 }
    @(foreach ($s in $picked) { $d = Join-Path $CuratedRoot $Folders[$s]; if (Test-Path -LiteralPath $d -PathType Container) { , @($s, $d) } })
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

# What the server has in a system folder: @{path inside it = size}; $null when it could not be listed
function Get-ServerFiles ([string]$Rclone, $R, [string]$Folder) {
    $res = Invoke-Capture $Rclone @('lsf', (Get-RemotePath $R $Folder), '-R', '--files-only', '--format', 'sp', '--separator', '|', $NoConfig)
    if ($res[0]) {
        $text = ($res[2] -join "`n").ToLower()
        if ($text -match 'directory not found|file does not exist') { return @{} }
        $hint = Get-Hint $text
        Write-Warning "Could not list $Folder there: $(if ($res[2]) { $res[2][-1] })$(if ($hint) { ' ' + $hint })"
        return $null
    }
    $have = @{}
    foreach ($line in $res[1]) { $i = $line.IndexOf('|'); $rel = if ($i -gt 0) { $line.Substring($i + 1) } else { '' }
        if ($i -gt 0 -and $rel -notmatch '(^|/)_[^/]*\.csv$') { $n = 0; $have[$rel] = $(if ([long]::TryParse($line.Substring(0, $i), [ref]$n)) { $n } else { -1 }) } }
    $have
}

# ------------------------------------------------------------------ deletes on a ROM tools host
# Asks a ROM tools host to delete these files. The host itself checks its delete password and moves them to its trash; this
# computer can't delete anything there. $true when they are gone. (Set-RcloneEnv has set the login.)
function Remove-OnHost ([string]$Rclone, $R, [string[]]$Files) {
    $res = Invoke-Capture $Rclone @('cat', ':sftp:_romtools-host.json', $NoConfig)
    $note = $null; if (-not $res[0]) { try { $note = ($res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } }
    if (-not $note -or -not $note.Delete -or -not $note.Nonce) {
        Write-Warning "Nothing was deleted: $(if ($note) { 'deletes are off on that host. To allow them, set a delete password there (Host my collection, or .\Host-Collection.ps1 DeletePassword).' } else { 'the host could not be asked.' })"
        return $false
    }
    $pw = $env:ROM_DELETE_PASSWORD
    if (-not $pw -and (Test-CanAsk)) { $pw = Read-Secret "  Delete password of $(Get-Title $R), to delete these $($Files.Count) file(s) there" }
    if (-not $pw) { Write-Warning 'Nothing was deleted: no delete password was given.'; return $false }
    $id = [Guid]::NewGuid().ToString('N')
    $key = Get-Derived $pw ([Convert]::FromBase64String($note.Delete.Salt)) ([int]$note.Delete.Iterations)
    $q = [ordered]@{ Id = $id; Nonce = [string]$note.Nonce; Files = [string[]]$Files; Proof = (Get-DeleteProof $key $note.Nonce $id $Files) }
    $env:RCLONE_SFTP_USER = 'remove'
    $a = $null
    try {
        $tmp = [IO.Path]::GetTempFileName()
        try {
            [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $q -Depth 3), $Utf8)
            $res = Invoke-Capture $Rclone @('copyto', $tmp, ":sftp:$id.json", $NoConfig)
        } finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
        if ($res[0]) { Write-Warning "Nothing was deleted: the host did not take the request ($(Get-LastError $res[2]))."; return $false }
        $end = (Get-Date).AddSeconds(120 + $Files.Count / 50)
        while (-not $a -and (Get-Date) -lt $end) {
            $res = Invoke-Capture $Rclone @('cat', ":sftp:$id.answer.json", '--retries', '1', $NoConfig)
            if (-not $res[0]) { try { $a = ($res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } }
            if (-not $a) { Start-Sleep -Seconds 1 }
        }
    } finally { $env:RCLONE_SFTP_USER = $R.User }
    if (-not $a) { Write-Warning 'The host has not answered: look at its window to see what was deleted before trying again.'; return $false }
    if (-not $a.Ok) { Write-Warning "Nothing was deleted: the host says $(if ($a.Why) { $a.Why } else { 'no' })."; return $false }
    $failed = @($a.Failed | Where-Object { $_ })
    foreach ($x in $failed) { Write-Warning "Not deleted there: $($x.File) ($($x.Why))" }
    Write-Host "  $($a.Deleted) file(s) moved to the host's trash."
    -not $failed.Count
}

# ------------------------------------------------------------------ pairing with a ROM tools host
# Asks a ROM tools host to let this computer in with its key: a one-time code opens the request, a yes there grants it
function Invoke-Pair ($R, $Accept) {
    if (-not $R.ToolsHost) { Write-Host "$(Get-Title $R) is not a ROM tools host. For another server, send your key: .\Sync-Remote.ps1 SendKey $($R.Name)" -ForegroundColor Red; return 1 }
    $rclone = Assert-Rclone
    Write-Host "Pairing with $(Get-RemoteText $R)"
    if (-not (Confirm-ServerKey $R $Accept)) { return 1 }
    $key = if ($R.Key) { [string]$R.Key } else { $null = New-SshKey; $KeyFile }
    $parts = @(if (Test-Path -LiteralPath "$key.pub") { ([IO.File]::ReadAllText("$key.pub")).Trim() -split '\s+' })
    if ($parts.Count -lt 2) { Write-Host "No public key at $key.pub: make one first (.\Sync-Remote.ps1 MakeKey)." -ForegroundColor Red; return 1 }
    $code = $env:ROM_PAIR_CODE
    if (-not $code -and (Test-CanAsk)) { $code = Read-Host '  The code the host shows (Pair a device)' }
    $code = "$code".ToUpperInvariant() -creplace '[^A-Z0-9]', ''
    if (-not $code) { Write-Host 'No pairing code was given: press Pair a device on the host, and type its code here (or set ROM_PAIR_CODE).' -ForegroundColor Red; return 1 }
    $asker = $R.PSObject.Copy(); $asker.Key = ''; $asker.Agent = $false; $asker.User = 'pair'
    Set-RcloneEnv $asker $rclone $code
    $id = [Guid]::NewGuid().ToString('N'); $tmp = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject ([ordered]@{ Id = $id; Name = [Net.Dns]::GetHostName(); Computer = [Net.Dns]::GetHostName(); Key = "$($parts[0]) $($parts[1])" })), $Utf8)
        $res = Invoke-Capture $rclone @('copyto', $tmp, ":sftp:$id.json", '--retries', '1', $NoConfig)
    } finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
    if ($res[0]) {
        if ((($res[2] -join "`n").ToLower()) -match $Hints[0][0]) { Write-Warning 'The host did not take the code: it may be mistyped, used already or older than ten minutes. Press Pair a device there for a new one.' }
        else { Write-Warning "The host could not be asked ($(Get-LastError $res[2]))." }
        return 1
    }
    Write-Host "  Asked. Now approve it on the host. It should show this key fingerprint:`n    $(Get-Fingerprint $parts[1])"
    $end = (Get-Date).AddMinutes(10); $a = $null
    while (-not $a -and (Get-Date) -lt $end) {
        Start-Sleep -Seconds 2
        $res = Invoke-Capture $rclone @('cat', ":sftp:$id.answer.json", '--retries', '1', '--low-level-retries', '1', $NoConfig)
        if (-not $res[0]) { try { $a = ($res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } }
        elseif ((($res[2] -join "`n").ToLower()) -match $Hints[0][0]) { break }   # the code is over: closed there, or run out
    }
    if (-not $a) { Write-Warning 'Nobody approved it on the host in time; nothing was changed.'; return 1 }
    if (-not $a.Ok) { Write-Warning 'The host said no; nothing was changed.'; return 1 }
    $keyed = $R.PSObject.Copy(); $keyed.Key = $key; $keyed.Agent = $false
    Set-RcloneEnv $keyed $rclone
    for ($i = 0; $i -lt 10; $i++) {   # the host restarts its server to let the key in
        $res = Invoke-Capture $rclone @('lsf', ':sftp:', '--max-depth', '1', '--dirs-only', '--retries', '1', $NoConfig)
        if (-not $res[0]) { break }
        Start-Sleep -Seconds 1
    }
    if ($res[0]) { Write-Warning "It was approved, but logging in with the key failed ($(Get-LastError $res[2])). Edit the remote to use $key, and test it."; return 1 }
    Write-Remotes (@(Read-Remotes | Where-Object { $_.Name -ine $R.Name }) + @($keyed))
    Write-Host "  Paired: the host knows this computer as $($a.Name), and $(Get-Title $R) now logs in with your key (no password needed any more)."
    0
}

# ------------------------------------------------------------------ the missing games of a server
$MissingDir = Join-Path $UserDir 'server-missing'
function Get-MissingKind ([string]$N) { if ($N -match '\((Aftermarket|WonderWitch)\)') { 'Homebrew' } elseif ($N -match '\(Unl\)') { 'Unlicensed' } else { 'Licensed' } }

# @{folder = @{path inside it = size}} of these folders on the server, reports included, in one go; $null when it can't be listed
function Get-ServerListing ([string]$Rclone, $R, [string[]]$Names) {
    $a = @('lsf', (Get-RemotePath $R), '-R', '--files-only', '--format', 'sp', '--separator', '|', '--filter', '- /*/Cover Art/**')
    foreach ($n in $Names) { $a += '--filter', "+ /$n/**" }
    $res = Invoke-Capture $Rclone ($a + @('--filter', '- **', $NoConfig))
    if ($res[0]) {
        $text = ($res[2] -join "`n").ToLower()
        if ($text -match 'directory not found|file does not exist') { return @{} }
        $hint = Get-Hint $text
        Write-Warning "Could not list the server's games: $(Get-LastError $res[2])$(if ($hint) { ' ' + $hint })"
        return $null
    }
    $out = @{}
    foreach ($line in $res[1]) {
        $i = $line.IndexOf('|'); if ($i -lt 1) { continue }
        $path = $line.Substring($i + 1); $j = $path.IndexOf('/'); if ($j -lt 1) { continue }
        $d = $path.Substring(0, $j); if (-not $out.ContainsKey($d)) { $out[$d] = @{} }
        $n = 0L; $out[$d][$path.Substring($j + 1)] = $(if ([long]::TryParse($line.Substring(0, $i), [ref]$n)) { $n } else { -1 })
    }
    $out
}

# The games a server doesn't have: what your collection has and it lacks, and, when it holds missing-games lists of its own
# (another computer with these tools), what those say. Written to a CSV file, which the window shows.
function Get-ServerMissing ($R, [string[]]$Systems) {
    $rclone = Assert-Rclone
    $use = if ($Systems.Count) { $Systems } else { @($R.Systems | Where-Object { $_ }) }
    $picked = if ($use.Count) { @($use | ForEach-Object { $_.ToUpper() }) } else { @($Folders.Keys) }
    $bad = @($picked | Where-Object { -not $Folders.Contains($_) })
    if ($bad.Count) { Write-Host "Unknown system(s): $($bad -join ', '). Use: $($Folders.Keys -join ' ')" -ForegroundColor Red; exit 1 }
    if (-not @(Get-KnownKeys $R).Count) {
        Write-Host "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($R.Name) first (or the window's Test button)." -ForegroundColor Red; exit 1
    }
    Write-Host "Missing games of $(Get-RemoteText $R)"
    if (-not (Confirm-ServerKey $R $false)) { return 1 }
    $names = @($picked | ForEach-Object { $Folders[$_] } | Sort-Object)
    $rows = New-Object Collections.Generic.List[object]
    $add = { param($S, $G, $Rg, $T, $W, $N) $rows.Add([pscustomobject][ordered]@{ System = $S; Game = $G; Region = $Rg; Type = $T; Where = $W; Name = $N }) }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('romlists-' + [Guid]::NewGuid().ToString('N'))
    try {
        $null = [IO.Directory]::CreateDirectory($tmp)
        Set-RcloneEnv $R $rclone
        $there = Get-ServerListing $rclone $R $names
        if ($null -eq $there) { return 1 }
        $box = @{}
        if ($R.ToolsHost) {
            $env:RCLONE_SFTP_USER = 'send'
            try { $box = Get-ServerListing $rclone $R $names } finally { $env:RCLONE_SFTP_USER = $R.User }
            if ($null -eq $box) { $box = @{} }
        }
        $lists = @($names | Where-Object { $there.ContainsKey($_) -and $there[$_].ContainsKey('_missing games.csv') })
        if ($lists.Count) {
            $want = Join-Path $tmp 'want.txt'
            [IO.File]::WriteAllText($want, ((@(foreach ($l in $lists) { "$l/_missing games.csv"; if ($there[$l].ContainsKey('_missing games (skipped).csv')) { "$l/_missing games (skipped).csv" } }) -join "`n") + "`n"), $Utf8)
            $res = Invoke-Capture $rclone @('copy', (Get-RemotePath $R), (Join-Path $tmp 'got'), '--files-from-raw', $want, '--no-traverse', $NoConfig)
            if ($res[0]) { Write-Warning "Could not read the server's missing-games lists: $(Get-LastError $res[2])" }
        }
        foreach ($n in $names) {
            $have = if ($there.ContainsKey($n)) { $there[$n] } else { @{} }
            $sent = if ($box.ContainsKey($n)) { $box[$n] } else { @{} }
            $seen = @{}; $info = @{}; $ownWhere = @{}; $haveNames = @{}
            $mine = if ($CuratedRoot) { Join-Path $CuratedRoot $n } else { '' }
            if ($mine -and (Test-Path -LiteralPath $mine -PathType Container)) {
                $report = Join-Path $mine '_cleanup report.csv'
                if (Test-Path -LiteralPath $report) {
                    foreach ($x in (Import-AnyCsv $report).Rows) { if ($x.Output) { $info[[IO.Path]::GetFileName([string]$x.Output)] = @([string]$x.NoIntro, [string]$x.Region); if ($x.NoIntro) { $haveNames[[string]$x.NoIntro] = $true } } }
                }
                $own = Join-Path $mine '_missing games.csv'
                if (Test-Path -LiteralPath $own) { foreach ($x in (Import-AnyCsv $own).Rows) { if ($x.'No-Intro name') { $ownWhere[[string]$x.'No-Intro name'] = $(if ($x.Where) { [string]$x.Where } else { $WhereGet }) } } }
                $files = Get-LocalFiles $mine
                foreach ($rel in @($files.Keys | Sort-Object)) {
                    $parts = @($rel -split '/')
                    if ($have.ContainsKey($rel) -or $parts[0] -eq 'Cover Art') { continue }
                    $size = $files[$rel]; $game = [IO.Path]::GetFileNameWithoutExtension($parts[-1])
                    if ($parts[0] -eq 'Hacks' -and $parts.Count -gt 2) {   # a hack in a folder of its own is one game
                        $rel = $parts[0] + '/' + $parts[1]; $game = $parts[1]
                        if ($seen.ContainsKey($rel)) { continue }
                        $seen[$rel] = $true
                    }
                    $i = if ($info.ContainsKey($parts[-1])) { $info[$parts[-1]] } else { @('', '') }
                    if ($i[0]) { $seen[$i[0]] = $true }
                    & $add $n $game $i[1] $(if ($parts[0] -eq 'Hacks') { 'Hack' } else { Get-MissingKind $(if ($i[0]) { $i[0] } else { $parts[-1] }) }) $(if ($sent.ContainsKey($rel) -and $sent[$rel] -eq $size) { 'Sent, waiting there' } else { 'In your collection' }) $(if ($i[0]) { $i[0] } else { $rel })
                }
            }
            # its lists in full: what its own rules leave out is missing there all the same
            foreach ($got in '_missing games.csv', '_missing games (skipped).csv') {
                $got = [IO.Path]::Combine($tmp, 'got', $n, $got)
                if (-not (Test-Path -LiteralPath $got)) { continue }
                foreach ($x in (Import-AnyCsv $got).Rows) {
                    $k = [string]$x.'No-Intro name'
                    if (-not $k -or $seen.ContainsKey($k)) { continue }
                    $seen[$k] = $true
                    & $add $n $x.Game $x.Region $x.Type $(if ($haveNames.ContainsKey($k)) { 'In your collection' } elseif ($ownWhere.ContainsKey($k)) { $ownWhere[$k] } else { $WhereGet }) $k
                }
            }
        }
    } finally { Clear-RcloneEnv; Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    $null = [IO.Directory]::CreateDirectory($MissingDir)
    $out = Join-Path $MissingDir ((($R.Name -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.')) + '.csv')
    if ($rows.Count) { $rows | Export-Csv -LiteralPath "$out.part" -NoTypeInformation -Encoding UTF8 }
    else { [IO.File]::WriteAllText("$out.part", "`"System`",`"Game`",`"Region`",`"Type`",`"Where`",`"Name`"`r`n", (New-Object Text.UTF8Encoding $true)) }
    Move-Item -LiteralPath "$out.part" -Destination $out -Force
    Write-Host "  $($rows.Count) missing there, $(@($rows | Where-Object { $_.Where -eq 'In your collection' }).Count) of them in your collection."
    if (-not $lists.Count) { Write-Host '  Note: that server has no missing-games lists of its own, so this is what your collection has and it lacks.' }
    Write-Host "  List: $out"
    0
}

# What a ROM tools host did with the files this device sent it: @{path = {Size, Result, As, Why}}. (The login is 'send'.)
function Get-ArrivalsFate ([string]$Rclone) {
    $h = @{}
    $res = Invoke-Capture $Rclone @('cat', ':sftp:_romtools-arrivals.json', $NoConfig)
    if (-not $res[0]) { try { $x = ($res[1] -join "`n") | ConvertFrom-Json; foreach ($p in $x.PSObject.Properties) { $h[$p.Name] = $p.Value } } catch { $null = $_ } }
    $h
}

# What became of a file sent before, that isn't on the server under its own name: @('there', its name there), @('waiting', ''),
# @('rejected' or 'left out', why), or @('', '') when it is to be sent
function Get-FateThere ($Note, $Have, [string]$Name, [string]$Rel, [long]$Size) {
    $x = $Note["$Name/$Rel"]
    if (-not $x -or [long]$x.Size -ne $Size) { return , @('', '') }
    $as = [string]$x.As
    if ($x.Result -in 'Added', 'Have' -and (-not $as -or ($as.StartsWith("$Name/") -and $Have.ContainsKey($as.Substring($Name.Length + 1))))) { return , @('there', $(if ($as) { $as } else { "$Name/$Rel" })) }
    if ($x.Result -in 'Adding', 'Waiting') { return , @('waiting', '') }
    if ($x.Result -in 'Rejected', 'Left out') { return , @($x.Result.ToLower(), $(if ($x.Why) { [string]$x.Why } else { 'not a game' })) }
    , @('', '')
}

$ShowGot = 20   # "already on the server" names shown per system (the count is always given)

# Sends the games the server doesn't have; the ones it has are reported as already on the server. Never deletes or overwrites.
function Invoke-Push ($R, [string[]]$Systems, [bool]$PlanOnly, [bool]$DoMirror) {
    $rclone = Assert-Rclone
    if (-not $CuratedRoot -or -not (Test-Path -LiteralPath $CuratedRoot -PathType Container)) {
        Write-Host 'No collection to push: choose your target first (the window, -Target or ROM_TARGET).' -ForegroundColor Red; exit 1
    }
    $use = if ($Systems.Count) { $Systems } else { @($R.Systems | Where-Object { $_ }) }
    $folders = @(Get-SystemFolders $use)
    if (-not $folders.Count) { Write-Host "Nothing to push to $(Get-Title $R): none of those systems is built in $CuratedRoot."; return 0 }
    Write-Host "Push to $(Get-RemoteText $R)"
    Write-Host "  From $($CuratedRoot): $((@($folders | ForEach-Object { $_[0] })) -join ', ')"
    if (-not @(Get-KnownKeys $R).Count) {
        Write-Host "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($R.Name) first (or the window's Test button)." -ForegroundColor Red; exit 1
    }
    if (-not (Confirm-ServerKey $R $false)) { return 1 }   # stops if the server's key has changed
    # a ROM tools host: its 'collection' login only reads, 'send' (the same key or password) reaches this device's arrivals
    $asSender = { param([bool]$On) if ($R.ToolsHost) { $env:RCLONE_SFTP_USER = $(if ($On) { 'send' } else { $R.User }) } }
    $waiting = 0; $rejected = 0; $note = @{}; $hostNote = $null
    $send = New-Object Collections.Generic.List[string]
    $extra = New-Object Collections.Generic.List[string]
    $newCount = 0; $gotCount = 0; $failed = @(); $refused = $false
    try {
        Set-RcloneEnv $R $rclone
        if ($R.ToolsHost) {
            & $asSender $true; try { $note = Get-ArrivalsFate $rclone } finally { & $asSender $false }
            $res = Invoke-Capture $rclone @('cat', ':sftp:_romtools-host.json', $NoConfig)
            if (-not $res[0]) { try { $hostNote = ($res[1] -join "`n") | ConvertFrom-Json } catch { $null = $_ } }
        }
        foreach ($f in $folders) {
            $name = Split-Path $f[1] -Leaf
            $have = Get-ServerFiles $rclone $R $name
            if ($null -eq $have) { $failed += $f[0]; continue }
            $mine = Get-LocalFiles $f[1]
            $box = @{}
            if ($R.ToolsHost) { & $asSender $true; try { $box = Get-ServerFiles $rclone $R $name } finally { & $asSender $false } }
            if ($null -eq $box) { $failed += $f[0]; continue }
            $there = 0; $new = @(); $got = @(); $turned = @{}; $as = @{}
            foreach ($p in @($mine.Keys | Sort-Object)) {
                if ($have.ContainsKey($p)) { $got += $p; continue }
                $fate = Get-FateThere $note $have $name $p $mine[$p]
                if ($fate[0] -eq 'there') { $got += $p; $as[$p] = $fate[1] }
                elseif ($fate[0] -eq 'waiting') { $there++ }
                elseif ($fate[0]) { $turned[$p] = $fate[1] }
                elseif ($box.ContainsKey($p) -and $box[$p] -eq $mine[$p]) { $there++ }   # sent before; the host has yet to add them
                else { $new += $p }
            }
            if ($hostNote.OtherVersions) {   # a host that keeps other versions too: the same name there can be another version
                $look = @($got | Where-Object { $have.ContainsKey($_) -and $have[$_] -ge 0 -and $have[$_] -ne $mine[$_] -and $_ -notlike '*Cover Art/*' -and
                        -not ($box.ContainsKey($_) -and $box[$_] -eq $mine[$_]) -and -not ($note["$name/$_"] -and [long]$note["$name/$_"].Size -eq $mine[$_]) })
                $clash = @(Get-OtherVersions $rclone $R $f[0] $name $look)
                if ($clash.Count) { $new = @($new) + $clash; $got = @($got | Where-Object { $clash -notcontains $_ }) }
            }
            $waiting += $there
            if ($new.Count -and $R.ToolsHost) {   # told before sending, where this computer can tell
                $no = Get-Refusals $rclone $R $hostNote $f[0] $name @($new | Where-Object { $_ -notlike '*Cover Art/*' })
                foreach ($p in $no.Keys) { $turned[$p] = $no[$p] }
                $gone = @{}; foreach ($p in $turned.Keys) { $gone["$($p.Substring(0, [Math]::Max($p.LastIndexOf('/'), 0)))|$(Get-GameOf $p)"] = $true }
                $new = @($new | Where-Object { -not $turned.ContainsKey($_) -and -not ($_ -like '*Cover Art/*' -and $gone.ContainsKey("$($_.Substring(0, $_.LastIndexOf('Cover Art/')).TrimEnd('/'))|$(Get-GameOf $_)")) })
            }
            $newCount += $new.Count; $gotCount += $got.Count
            Write-Host "  $($f[0]): $($new.Count) new, $($got.Count) already on the server$(if ($there) { ", $there waiting there to be added" })"
            foreach ($p in @($got | Select-Object -First $ShowGot)) {
                $differs = $have.ContainsKey($p) -and $have[$p] -ge 0 -and $have[$p] -ne $mine[$p]
                Write-Host "    Already on the server: $p$(if ($as.ContainsKey($p)) { "  (as $($as[$p]))" } elseif ($differs) { '  (a different size there; left as it is)' })"
            }
            if ($got.Count -gt $ShowGot) { Write-Host "    ... and $($got.Count - $ShowGot) more already on the server" }
            foreach ($p in @($turned.Keys | Sort-Object)) { if ($p -notlike '*Cover Art/*') { $rejected++; Write-Host "    Rejected: $p ($($turned[$p]))" } }
            foreach ($p in $new) { $send.Add("$name/$p") }
            # (not games of ours under the host's own names)
            $only = @(foreach ($p in @($have.Keys | Sort-Object)) { if (-not $mine.ContainsKey($p) -and @($as.Values) -notcontains "$name/$p") { $p } })
            if ($DoMirror -and $only.Count -and $turned.Count) {
                $keep = @(Get-KeptThere $rclone $R $f[0] $name @($turned.Keys) $only)
                foreach ($p in $keep) { if ($p -notlike '*Cover Art/*') { Write-Host "    Mirror leaves it there: $p (your version of it was rejected)" } }
                $only = @($only | Where-Object { $keep -notcontains $_ })
            }
            if ($DoMirror -and $only.Count) {   # a picture goes only with its game
                $going = @{}; foreach ($p in $only) { $going[$p] = $true }
                $stays = @{}; foreach ($p in $have.Keys) { if ($p -notlike '*Cover Art/*' -and -not $going.ContainsKey($p)) { $stays["$($p.Substring(0, [Math]::Max($p.LastIndexOf('/'), 0)))|$(Get-GameOf $p)"] = $true } }
                $only = @($only | Where-Object { $_ -notlike '*Cover Art/*' -or -not $stays.ContainsKey("$($_.Substring(0, $_.LastIndexOf('Cover Art/')).TrimEnd('/'))|$(Get-GameOf $_)") })
            }
            foreach ($p in $only) { $extra.Add("$name/$p") }
        }
        if ($send.Count) {
            $list = [IO.Path]::GetTempFileName()
            [IO.File]::WriteAllText($list, ($send -join "`n") + "`n", $Utf8)
            try {
                # copy, never sync (to a ROM tools host this is only the device's own arrivals folder); --ignore-existing: a file the server got meanwhile is not overwritten either
                $a = @('copy', $CuratedRoot, (Get-RemotePath $R), '--files-from-raw', $list, '--no-traverse',
                    '--transfers', '4', '--checkers', '8', '--stats', '30s', '--stats-one-line', '--stats-log-level', 'NOTICE', '--log-level', 'INFO')
                if (-not $R.ToolsHost) { $a += '--ignore-existing' }
                if ($PlanOnly) { $a += '--dry-run' }
                & $asSender $true
                $res = Invoke-Rclone $rclone $a
            } finally { Remove-Item -LiteralPath $list -Force -ErrorAction SilentlyContinue }
            if ($res[0]) { Write-Warning "Push to $(Get-Title $R) failed (rclone exit code $($res[0])).$(if ($res[1]) { ' ' + $res[1] })"; return 1 }
        }
        if ($failed.Count) { Write-Warning "Push to $(Get-Title $R): could not check $($failed -join ', '); nothing was sent for them."; return 1 }
        if ($DoMirror -and $extra.Count) {
            Write-Host "  Mirror: $($extra.Count) file(s) there that the collection no longer has:"
            foreach ($p in $extra) { Write-Host "    $(if ($PlanOnly) { 'Would delete' } else { 'To delete' }): $p" }
            if (-not $PlanOnly) {
                $ok = $false
                if ($R.ToolsHost) { $env:RCLONE_SFTP_USER = $R.User; $refused = -not (Remove-OnHost $rclone $R $extra.ToArray()) }
                elseif (-not (Get-MirrorPwRecord)) {
                    $refused = $true
                    Write-Warning 'Nothing was deleted: deletes need a mirror password, and none is set yet (.\Sync-Remote.ps1 MirrorPassword, or the window''s "Mirror password..." button).'
                } else {
                    $pw = $env:ROM_MIRROR_PASSWORD
                    if (-not $pw -and (Test-CanAsk)) { $pw = Read-Secret "  Mirror password to delete these $($extra.Count) file(s) on $(Get-Title $R)" }
                    $ok = Test-MirrorPassword $pw
                    if (-not $ok) { $refused = $true; Write-Warning "Nothing was deleted: $(if ($pw) { 'the mirror password is not right.' } else { 'no mirror password was given.' })" }
                }
                if ($ok) {
                    $list = [IO.Path]::GetTempFileName()
                    [IO.File]::WriteAllText($list, ($extra -join "`n") + "`n", $Utf8)
                    try { $res = Invoke-Rclone $rclone @('delete', (Get-RemotePath $R), '--files-from-raw', $list, '--no-traverse', '--log-level', 'INFO') }
                    finally { Remove-Item -LiteralPath $list -Force -ErrorAction SilentlyContinue }
                    if ($res[0]) { Write-Warning "Mirror on $(Get-Title $R): deleting failed (rclone exit code $($res[0])).$(if ($res[1]) { ' ' + $res[1] })"; return 1 }
                    Write-Host "  Deleted $($extra.Count) file(s) there."
                }
            }
        } elseif ($DoMirror) { Write-Host '  Mirror: the server has nothing the collection lacks.' }
    } finally { Clear-RcloneEnv }
    Write-Host "Push to $(Get-Title $R) done: $newCount $(if ($PlanOnly) { 'would be sent' } else { 'sent' }), $gotCount already on the server$(if ($waiting) { ", $waiting waiting there to be added" })$(if ($rejected) { ", $rejected rejected" })$(if ($PlanOnly) { ' (plan only: nothing was sent).' } else { '.' })" -ForegroundColor Green
    if ($refused) { 1 } else { 0 }
}

function Test-Remote ($R, $Accept) {
    $rclone = Assert-Rclone
    Write-Host "Testing $(Get-RemoteText $R)"
    if (-not (Confirm-ServerKey $R $Accept)) { return 1 }
    $where = if ($R.Path) { $R.Path } else { '.' }
    try {
        Set-RcloneEnv $R $rclone
        $res = Invoke-Capture $rclone @('lsf', (Get-RemotePath $R), '--max-depth', '1', '--dirs-only', $NoConfig)
    } finally { Clear-RcloneEnv }
    $code = $res[0]; $out = $res[1]; $err = $res[2]
    if ($code) {
        $text = ($err -join "`n").ToLower()
        if ($text -match 'directory not found|file does not exist') { Write-Host "  Logged in; $where does not exist yet there: the first push makes it."; return 0 }
        $hint = Get-Hint $text
        Write-Warning "Could not log in or list $($where): $(if ($err) { $err[-1] })$(if ($hint) { ' ' + $hint })"
        return 1
    }
    $dirs = @($out | Where-Object { "$_".Trim() } | ForEach-Object { "$_".TrimEnd('/') })
    $list = if ($dirs.Count) { ': ' + (@($dirs | Select-Object -First 12) -join ', ') + $(if ($dirs.Count -gt 12) { ' ...' }) } else { '' }
    Write-Host "  Logged in; $where holds $($dirs.Count) folder(s)$list."
    0
}

# ------------------------------------------------------------------ the action
$OnlyList = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
switch ($Action) {
    'GetRclone' { Get-Rclone; exit 0 }
    'MirrorPassword' { Set-MirrorPassword; exit 0 }
    'MakeKey' {
        New-SshKey
        Write-Host "Its public key (the line to add on the server):`n  $(([IO.File]::ReadAllText("$KeyFile.pub")).Trim())`n"
        Write-Host ($KeyGuide -replace '\{key\}', $KeyFile.Replace('$', '$$'))
        exit 0
    }
    'List' {
        $rs = @(Read-Remotes)
        if ($rs.Count) { foreach ($r in $rs) { Write-Host (Get-RemoteText $r) } } else { Write-Host 'No remotes saved yet: .\Sync-Remote.ps1 Add NAME -HostName ... -User ... -Path ...' }
        $exe = Get-RcloneExe
        Write-Host "rclone: $(if ($exe) { $exe } else { 'not found (.\Sync-Remote.ps1 GetRclone)' })"
        exit 0
    }
}
if (-not $Name) { Write-Host "$Action needs the remote's name." -ForegroundColor Red; exit 1 }
if ($Action -eq 'Remove') {
    $r = Get-Remote $Name
    Write-Remotes @(Read-Remotes | Where-Object { $_.Name -ine $r.Name })
    Write-Host "Forgot $(Get-Title $r) (its server key stays in $KnownHosts)."
    exit 0
}
if ($Action -eq 'Add') {
    $old = @(Read-Remotes | Where-Object { $_.Name -ieq $Name })[0]
    $r = if ($old) { [ordered]@{ Name = $old.Name; Host = $old.Host; Port = $old.Port; User = $old.User; Key = $old.Key; Agent = $old.Agent; Path = $old.Path
            AutoPush = $old.AutoPush; Systems = @($old.Systems); ToolsHost = [bool]$old.ToolsHost; Nickname = [string]$old.Nickname } }
        else { [ordered]@{ Name = $Name; Host = ''; Port = 22; User = ''; Key = ''; Agent = $false; Path = ''; AutoPush = $false; Systems = @(); ToolsHost = $false; Nickname = '' } }
    if ($PSBoundParameters.ContainsKey('HostName')) { $r.Host = $HostName }
    if ($Port) { $r.Port = $Port }
    if ($PSBoundParameters.ContainsKey('User')) { $r.User = $User }
    if ($PSBoundParameters.ContainsKey('Path')) { $r.Path = $Path }
    if ($ToolsHost) {
        $r.Port = $(if ($Port) { $Port } elseif ($old -and $old.ToolsHost -and $old.Port) { $old.Port } else { 2022 })
        $r.ToolsHost = $true; $r.User = 'collection'; $r.Path = ''
    } elseif ($User) { $r.ToolsHost = $false }
    $r.Nickname = Get-CleanNickname $(if ($PSBoundParameters.ContainsKey('Nickname')) { $Nickname } else { $r.Nickname }) $Name
    if ($Key) { $r.Key = [IO.Path]::GetFullPath($Key); $r.Agent = $false }
    elseif ($Agent) { $r.Key = ''; $r.Agent = $true }
    elseif ($Password) { $r.Key = ''; $r.Agent = $false }
    if ($AutoPush -or $NoAutoPush) { $r.AutoPush = [bool]$AutoPush }
    if ($OnlyList.Count) {
        $r.Systems = if ($OnlyList.Count -eq 1 -and $OnlyList[0] -eq 'ALL') { @() } else { $OnlyList }
        $bad = @($r.Systems | Where-Object { -not $Folders.Contains($_) })
        if ($bad.Count) { Write-Host "Unknown system(s): $($bad -join ', '). Use: $($Folders.Keys -join ' ')" -ForegroundColor Red; exit 1 }
    }
    $missing = @(foreach ($k in 'Host', 'User') { if (-not $r[$k]) { if ($k -eq 'Host') { '-HostName' } else { '-User' } } })
    if ($missing.Count) { Write-Host "Add $Name needs $($missing -join ' and ')." -ForegroundColor Red; exit 1 }
    if ($r.Key -and -not (Test-Path -LiteralPath $r.Key -PathType Leaf)) { Write-Host "No key file at $($r.Key)." -ForegroundColor Red; exit 1 }
    Write-Remotes (@(Read-Remotes | Where-Object { $_.Name -ine $Name }) + @([pscustomobject]$r))
    Write-Host "$(if ($old) { 'Changed' } else { 'Saved' }) $(Get-RemoteText ([pscustomobject]$r))"
    if (-not @(Get-KnownKeys ([pscustomobject]$r)).Count) { Write-Host "Next: .\Sync-Remote.ps1 Test $($r.Name) (checks the login and asks you to trust the server's key)." }
    exit 0
}
if ($Target) { $null = Assert-Target $Target }
$r = Get-Remote $Name
if ($Action -eq 'Test') { exit (Test-Remote $r $(if ($Trust) { $true } else { $null })) }
if ($Action -eq 'Missing') { exit (Get-ServerMissing $r $OnlyList) }
if ($Action -eq 'Connect') { exit (Connect-Server $r ([bool]$StdinGuard)) }
if ($Action -eq 'Message') { exit (Send-Message $r $Text) }
if ($Action -in 'Games', 'Pull') {
    $null = Assert-Target
    Set-KeepOptions $PSBoundParameters; Set-DatOptions $PSBoundParameters
    $RegionOrder = Resolve-RegionOrder $PSBoundParameters
    if ($Action -eq 'Games') { exit (Get-ServerGames $r $OnlyList) }
    if (-not $Plan) { Enter-Collection }
    exit (Invoke-Pull $r $OnlyList ([bool]$Plan) $Pick @(Get-RuleSwitches $PSBoundParameters $RegionOrder))
}
if ($Action -eq 'Pair') { exit (Invoke-Pair $r $(if ($Trust) { $true } else { $null })) }
if ($Action -eq 'SendKey') { exit (Send-SshKey $r $Key) }
if ($Action -eq 'Push') {
    exit (Invoke-Push $r $OnlyList ([bool]$Plan) ([bool]$Mirror))
}
