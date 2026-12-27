#Requires -PSEdition Desktop
# Shared by Sync-Remote.ps1 and Host-Collection.ps1 (loaded after RomDats.ps1): finding rclone and the OpenSSH tools, running them,
# passwords and key fingerprints.
$BinDir = Join-Path $UserDir 'bin'
$PwIterations = 200000
$Utf8 = New-Object Text.UTF8Encoding $false
$NoConfig = '--config='   # in memory only: never your own rclone setup (Windows PowerShell drops an empty '' argument)

# Runs a program and returns @(exit code, its output lines, its error lines), without Windows PowerShell's error dressing
function Invoke-Capture ([string]$Exe, [string[]]$Arguments, [string]$InputText = $null) {
    $psi = New-Object Diagnostics.ProcessStartInfo $Exe, ((@($Arguments | ForEach-Object { if ($_ -match '[\s"]' -or $_ -eq '') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } })) -join ' ')
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    $psi.StandardOutputEncoding = $Utf8; $psi.StandardErrorEncoding = $Utf8   # rclone writes UTF-8 (names with accents)
    $psi.RedirectStandardInput = $null -ne $InputText
    $p = [Diagnostics.Process]::Start($psi)
    if ($null -ne $InputText) { $b = $Utf8.GetBytes($InputText); $p.StandardInput.BaseStream.Write($b, 0, $b.Length); $p.StandardInput.Close() }
    $errTask = $p.StandardError.ReadToEndAsync()
    $out = $p.StandardOutput.ReadToEnd(); $p.WaitForExit()
    $strip = { ($_ -replace '^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d [A-Z]+ *: *', '').Trim() }
    , @($p.ExitCode, @($out -split "`r?`n" | Where-Object { $_.Trim() }), @($errTask.Result -split "`r?`n" | ForEach-Object $strip | Where-Object { $_ }))
}

function Get-RcloneExe {
    foreach ($d in @($BinDir, (Join-Path $ToolsRoot 'bin'))) { $p = Join-Path $d 'rclone.exe'; if (Test-Path -LiteralPath $p -PathType Leaf) { return $p } }
    $c = Get-Command rclone -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    return $null
}

function Assert-Rclone {
    $p = Get-RcloneExe
    if (-not $p) {
        Write-Host "rclone is needed for remotes. Get it with: .\Sync-Remote.ps1 GetRclone (or the window's ""Get rclone"" button), or install it from https://rclone.org/downloads/" -ForegroundColor Red
        exit 1
    }
    $p
}

# Someone at a console to answer (not the window, a pipe or ROM_NO_PROMPT)
function Test-CanAsk { -not $env:ROM_NO_PROMPT -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected -and -not [Console]::IsOutputRedirected }

function Get-SshTool ([string]$Name) {
    $c = Get-Command $Name -ErrorAction SilentlyContinue; if ($c) { return $c.Source }
    $p = Join-Path $env:SystemRoot "System32\OpenSSH\$Name.exe"; if (Test-Path -LiteralPath $p) { return $p }
    $null
}

function Get-Derived ([string]$Pw, [byte[]]$Salt, [int]$Iterations) {
    $kdf = New-Object Security.Cryptography.Rfc2898DeriveBytes ([Text.Encoding]::UTF8.GetBytes($Pw)), $Salt, $Iterations, ([Security.Cryptography.HashAlgorithmName]::SHA256)
    try { $kdf.GetBytes(32) } finally { $kdf.Dispose() }
}

function Read-Secret ([string]$Prompt) {
    $s = Read-Host $Prompt -AsSecureString
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

# Proof of a host's delete password for one request: an HMAC with the password's salted hash, so the password is never sent
function Get-DeleteProof ([byte[]]$Key, [string]$Nonce, [string]$Id, [string[]]$Files) {
    $h = New-Object Security.Cryptography.HMACSHA256 (, $Key)
    try { [Convert]::ToBase64String($h.ComputeHash($Utf8.GetBytes((@($Nonce, $Id) + $Files) -join "`n"))) } finally { $h.Dispose() }
}

# What a device outside its host's network shows there: that it knows the internet password ('proof'), and the secret both work out
function Get-GateProof ([byte[]]$Key, [string]$What, [string]$Nonce, [string]$Id) {
    $h = New-Object Security.Cryptography.HMACSHA256 (, $Key)
    try { -join ($h.ComputeHash($Utf8.GetBytes((@('romtools gate', $What, $Nonce, $Id) -join "`n"))) | ForEach-Object { $_.ToString('x2') }) } finally { $h.Dispose() }
}

function Get-Fingerprint ([string]$Blob) {
    $sha = [Security.Cryptography.SHA256]::Create()
    'SHA256:' + [Convert]::ToBase64String($sha.ComputeHash([Convert]::FromBase64String($Blob))).TrimEnd('=')
}
