# A copy of these tools that carries its settings along (a drive with the tools, the settings and the collection). portable.txt in tools\roms
# turns it on (RomDats.ps1 reads it). Loaded by Start-RomGui.ps1; the Python version (portable.py) is its twin.
$PortableMark = Join-Path $ToolsRoot 'portable.txt'
$PortableNote = "Kid-Boffo's ROM Utilities keep your settings in this folder while this file is here. Delete it to go back to the settings of each computer.`r`n"
# what is yours, of all that is in the user folder; the rest is made again (logs, reports, the workspace, connections)
$PortableFiles = @($PersonalFiles) + @('device games.csv', 'extra-dats.txt', 'remotes.json', 'known_hosts', 'mirror-password.json', 'rewind.json') +
    @('settings.json', 'server_ed25519', 'server_ed25519.pub', 'messages.json', 'logins.txt', 'arrivals-rules.json' | ForEach-Object { "host\$_" }) | Select-Object -Unique
$PortableFolders = @('bin', 'server-games', 'server-missing', 'host\arrivals-notes')

function Test-PortableOn { Test-Path -LiteralPath $script:PortableMark }

# Why this copy can't carry its settings, or ''
function Get-PortableProblem {
    if ($env:ROM_USER_DIR -and $env:ROM_USER_DIR.Trim()) { return 'ROM_USER_DIR says where your settings are kept.' }
    $probe = Join-Path $ToolsRoot ".write-$PID"
    try { [IO.File]::WriteAllText($probe, ''); [IO.File]::Delete($probe) }
    catch { return "This folder can't be written to: $ToolsRoot ($($_.Exception.GetBaseException().Message))." }
    return ''
}

# Copies a file; one that is there already and differs is kept as <name>.old
function Copy-Yours ([string]$Src, [string]$Dst) {
    if ([IO.File]::Exists($Dst)) {
        if (Test-SameBytes $Src $Dst) { return }
        Move-Item -LiteralPath $Dst -Destination "$Dst.old" -Force -ErrorAction Stop
    }
    $null = [IO.Directory]::CreateDirectory((Split-Path $Dst -Parent))
    Copy-Item -LiteralPath $Src -Destination "$Dst.part" -Force -ErrorAction Stop
    Move-Item -LiteralPath "$Dst.part" -Destination $Dst -Force -ErrorAction Stop
}

# Copies what is yours from one user folder to another. Returns how many files.
function Copy-PersonalData ([string]$From, [string]$To) {
    $n = 0
    foreach ($rel in $script:PortableFiles) {
        if ([IO.File]::Exists((Join-Path $From $rel))) { Copy-Yours (Join-Path $From $rel) (Join-Path $To $rel); $n++ }
    }
    foreach ($d in $script:PortableFolders) {
        $dir = Join-Path $From $d
        if (-not [IO.Directory]::Exists($dir)) { continue }
        foreach ($f in [IO.Directory]::GetFiles($dir, '*', 'AllDirectories')) { Copy-Yours $f (Join-Path $To $f.Substring($From.TrimEnd('\').Length + 1)); $n++ }
    }
    return $n
}

# What this computer remembers for its user and is of use on another: rating keys, and files on this drive
function Get-PortableRemembered {
    $out = [ordered]@{}
    foreach ($name in 'IGDB_CLIENT_ID', 'IGDB_CLIENT_SECRET', 'RAWG_API_KEY', 'ROM_DAT_PATH', 'ROM_EXTRA_DATS', 'ROM_KEEP_TITLES') {
        $v = Get-Remembered $name
        if (-not $v) { continue }
        if ($name -notlike 'ROM_*' -or ([IO.Path]::GetPathRoot($v) -eq [IO.Path]::GetPathRoot($ToolsRoot) -and (Test-Path -LiteralPath $v))) { $out[$name] = $v }
    }
    return $out
}

# From now on (the next start), the settings are read and kept in tools\roms. The computer keeps its own copy.
function Enable-Portable {
    $keep = Get-PortableRemembered
    $n = Copy-PersonalData $UserDir $ToolsRoot
    if ($keep.Count) { [IO.File]::WriteAllText((Join-Path $ToolsRoot 'settings.json'), ($keep | ConvertTo-Json)) }
    [IO.File]::WriteAllText($script:PortableMark, $script:PortableNote)
    return $n
}

# From now on, the settings of this computer. It gets those of this copy when it has none.
function Disable-Portable {
    $n = if ([IO.File]::Exists((Join-Path $ComputerDir 'gui-settings.json'))) { 0 } else { Copy-PersonalData $ToolsRoot $ComputerDir }
    [IO.File]::Delete($script:PortableMark)
    foreach ($rel in $PersonalFiles) {   # (else the next start would take them for those of an old version, and move them)
        $p = Join-Path $ToolsRoot $rel
        if ([IO.File]::Exists($p)) { Move-Item -LiteralPath $p -Destination "$p.portable.old" -Force -ErrorAction Stop }
    }
    return $n
}
