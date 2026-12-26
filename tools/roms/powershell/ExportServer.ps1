#Requires -PSEdition Desktop
# Exporting to a handheld or computer over Wi-Fi: a destination written server:NAME (or server:NAME/folder), NAME being one of
# your saved servers (Sync-Remote.ps1 Add). The files are made here, in a temporary folder, and sent over SFTP with rclone, a few
# GB at a time; every file gets its own name only once it is whole. Nothing there is ever deleted. Loaded by Export-Roms.ps1
# after RomDats.ps1, RemoteTools.ps1 and RemoteLogin.ps1; the Python version (export_server.py) is its twin.
$SendBatch = 2GB

function Open-ExportServer ([string]$Dest) {
    $rest = $Dest.Substring(7).Replace('\', '/'); $i = $rest.IndexOf('/')
    $r = Get-Remote $(if ($i -ge 0) { $rest.Substring(0, $i) } else { $rest }).Trim()
    if ($r.ToolsHost) { throw "$(Get-Title $r) is a ROM tools host, not a device: send games to it with Sync-Remote.ps1 Push (the Servers tab)." }
    $sub = @($(if ($i -ge 0) { $rest.Substring($i) }) -split '/' | Where-Object { $_ }) -join '/'
    if (@($sub -split '/') -contains '..') { throw "${Dest}: .. is not allowed in the folder" }
    $base = "$($r.Path)".Trim(); $r = $r.PSObject.Copy()
    $r.Path = $(if ($base -and $sub) { $base.TrimEnd('/') + '/' + $sub } elseif ($base) { $base } else { $sub })   # (blank: where the login starts)
    $rclone = Assert-Rclone
    if (-not @(Get-KnownKeys $r).Count) { throw "The server's key is not trusted yet: run .\Sync-Remote.ps1 Test $($r.Name) first (or the Test button on the Servers tab)." }
    $label = "$(Get-Title $r) ($($r.Host):$(if ($r.Path) { $r.Path } else { '~' }))"
    if (-not (Confirm-ServerKey $r $false)) { throw "${label}: not connected." }
    Set-RcloneEnv $r $rclone; $env:RCLONE_SFTP_SET_MODTIME = 'false'
    $stage = Join-Path (Get-Item -LiteralPath ([IO.Path]::GetTempPath())).FullName ('romtools-send-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($stage)
    @{ R = $r; Path = $r.Path; Label = $label; Rclone = $rclone; Stage = $stage; Have = @{}; Waiting = 0L; Sent = 0 }
}
function Close-ExportServer ($S) { Clear-RcloneEnv; Remove-Item -LiteralPath $S.Stage -Recurse -Force -ErrorAction SilentlyContinue }
# A path in the stage, as the server has it
function Get-ServerRel ($S, [string]$Path) { $Path.Substring($S.Stage.Length).Trim('\').Replace('\', '/') }

# Reads what is there: in these folders (/-separated), or with $null everywhere, five folders deep
function Read-ExportServer ($S, $Folders) {
    $a = @('lsf', (Get-RemotePath $S.R), '-R', '--files-only', '--format', 'sp', '--separator', "`t"); $filters = $null
    try {
        if ($null -eq $Folders) { $a += @('--max-depth', '5') }
        else {
            $filters = [IO.Path]::GetTempFileName()
            $lines = @($Folders | Sort-Object -Unique | ForEach-Object { '+ /' + ($_.Trim('/') -replace '([*?\[\]{}\\])', '\$1') + '/**' }) + '- *'
            [IO.File]::WriteAllText($filters, ($lines -join "`n") + "`n", $Utf8)
            $a += @('--filter-from', $filters)
        }
        $res = Invoke-Capture $S.Rclone ($a + $NoConfig)
    } finally { if ($filters) { Remove-Item -LiteralPath $filters -Force -ErrorAction SilentlyContinue } }
    if ($res[0]) {
        $text = ($res[2] -join "`n").ToLower()
        $hint = if ($text.Contains('directory not found')) { 'That folder is not there. Check the folder of this server (Servers tab, Edit).' } else { Get-Hint $text }
        throw "Could not read $($S.Label): $(if ($hint) { $hint } else { Get-LastError $res[2] })"
    }
    $S.Have = @{}
    foreach ($line in $res[1]) {
        $i = $line.IndexOf("`t"); if ($i -lt 0) { continue }
        $n = 0L; $S.Have[$line.Substring($i + 1)] = $(if ([long]::TryParse($line.Substring(0, $i), [ref]$n)) { $n } else { -1L })
    }
}
# The folders and (empty) files there, as a local folder, for finding out how they are laid out
function New-ServerSkeleton ($S) {
    $d = Join-Path (Split-Path $S.Stage -Parent) ('romtools-look-' + [Guid]::NewGuid().ToString('N')); $null = [IO.Directory]::CreateDirectory($d)
    Read-ExportServer $S $null
    foreach ($p in $S.Have.Keys) {
        $q = $d + '\' + (@($p -split '/' | ForEach-Object { $_ -replace '[<>:"\\|?*\x00-\x1f]', '_' }) -join '\')
        try { $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($q)); [IO.File]::WriteAllText($q, '') } catch { $null = $_ }
    }
    $d
}
# A file from there into the stage, when it has one (a playlist to add to)
function Get-ServerFile ($S, [string]$Path) {
    $rel = Get-ServerRel $S $Path
    if (-not $S.Have.ContainsKey($rel)) { return }
    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    $res = Invoke-Capture $S.Rclone @('copyto', (Get-RemotePath $S.R $rel), $Path, $NoConfig)
    if ($res[0]) { throw "Could not read $rel from $($S.Label): $(Get-LastError $res[2])" }
}
# The free space there, or $null when the server doesn't tell
function Get-ServerFree ($S) {
    $res = Invoke-Capture $S.Rclone @('about', (Get-RemotePath $S.R), '--json', $NoConfig)
    if ($res[0]) { return $null }
    try { $f = (($res[1] -join "`n") | ConvertFrom-Json).free; if ($null -ne $f) { [long]$f } } catch { $null }
}
# Sends what is in the stage, once enough waits there (or at the end), and empties it
function Send-ExportFiles ($S, [switch]$Last) {
    if (-not $Last -and $S.Waiting -lt $SendBatch) { return }
    $files = @(Get-ChildItem -LiteralPath $S.Stage -Recurse -File -Force | Where-Object { $_.Extension -ne '.part' })
    $S.Waiting = [long]($files | Measure-Object Length -Sum).Sum
    if (-not $files.Count -or (-not $Last -and $S.Waiting -lt $SendBatch)) { return }
    Write-Host ('  Sending {0} files ({1:N2} GB) to {2}...' -f $files.Count, ($S.Waiting / 1GB), (Get-Title $S.R))
    foreach ($try in 1, 2) {
        $res = Invoke-Rclone $S.Rclone @('copy', $S.Stage, (Get-RemotePath $S.R), '--ignore-times', '--exclude', '*.part', '--transfers', '2', '--stats', '20s', '--stats-one-line', '--stats-log-level', 'NOTICE')
        if (-not $res[0]) { break }
        if ($try -eq 1) { Write-Warning 'The connection failed; trying once more' }
    }
    if ($res[0]) { throw "Sending to $($S.Label) failed.$(if ($res[1]) { ' ' + $res[1] }) What arrived whole is kept: export again to carry on from there." }
    foreach ($f in $files) { $S.Have[(Get-ServerRel $S $f.FullName)] = $f.Length; Remove-Item -LiteralPath $f.FullName -Force }
    $S.Sent += $files.Count; $S.Waiting = 0L
}
