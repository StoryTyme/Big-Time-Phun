# Shared by Add-Arrivals.ps1, Host-Collection.ps1, Sync-Remote.ps1 and Board.ps1: games received from another of your devices.
$SideFile = '(?i)\.(m3u|txt|nfo|png|jpe?g|csv|json)$'   # goes with a game, but isn't one

# The whole files in a received folder (not half-sent ones or notes): its path inside, with / -> its size
function Get-ReceivedFiles ([string]$Dir) {
    $h = New-Object 'System.Collections.Generic.Dictionary[string,long]' ([StringComparer]::Ordinal)
    if ([IO.Directory]::Exists($Dir)) {
        $root = [IO.Path]::GetFullPath($Dir).TrimEnd('\')
        foreach ($p in [IO.Directory]::GetFiles($root, '*', 'AllDirectories')) {
            $rel = $p.Substring($root.Length + 1).Replace('\', '/')
            if ($rel -match '\.(partial|part)$' -or $rel.StartsWith('_romtools-')) { continue }
            try { $h[$rel] = (New-Object IO.FileInfo $p).Length } catch { $null = $_ }   # (gone again)
        }
    }
    , $h
}

# A file's game: its name without folder, extension and disc number
function Get-GameOf ([string]$Rel) { ([IO.Path]::GetFileNameWithoutExtension(@($Rel -split '/')[-1]) -replace '\s*\(Disc \d+[^)]*\)', '').ToLower() }

# Folders with nothing in them any more (the folder itself stays)
function Remove-EmptyFolders ([string]$Dir) {
    if (-not [IO.Directory]::Exists($Dir)) { return }
    foreach ($d in @([IO.Directory]::GetDirectories($Dir, '*', 'AllDirectories') | Sort-Object Length -Descending)) {
        try { if (-not [IO.Directory]::GetFileSystemEntries($d).Count) { [IO.Directory]::Delete($d) } } catch { $null = $_ }
    }
}

# JSON put in place whole (a list stays a list, also with one entry or none)
function Write-JsonFile ([string]$Path, $Data) {
    $null = [IO.Directory]::CreateDirectory((Split-Path $Path -Parent))
    [IO.File]::WriteAllText("$Path.part", (ConvertTo-Json -InputObject $Data -Depth 6), (New-Object Text.UTF8Encoding $false))
    for ($i = 0; ; $i++) {   # (it may be being read just now)
        try { if ([IO.File]::Exists($Path)) { [IO.File]::Replace("$Path.part", $Path, [NullString]::Value) } else { [IO.File]::Move("$Path.part", $Path) }; return }
        catch { if ($i -ge 19) { throw }; Start-Sleep -Milliseconds 50 }
    }
}
function Read-JsonFile ([string]$Path) { try { if ([IO.File]::Exists($Path)) { [IO.File]::ReadAllText($Path) | ConvertFrom-Json } } catch { $null } }
