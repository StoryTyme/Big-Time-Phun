#Requires -PSEdition Desktop
# What is on a device and in the collection's files, for Export-Roms.ps1: sizes a whole folder at a time, what each zip holds (looked
# at once, then remembered), and the exact copy (-Exact: takes games off the device that it no longer gets). Loaded by
# Export-Roms.ps1 after RomDats.ps1.
Add-Type -ReferencedAssemblies System.IO.Compression, System.IO.Compression.FileSystem, System.Web.Extensions, System.Core -TypeDefinition @'
using System; using System.Collections.Generic; using System.IO; using System.IO.Compression; using System.Linq;
using System.Text; using System.Text.RegularExpressions; using System.Threading.Tasks; using System.Web.Script.Serialization;
// The files of folders with their sizes, a whole folder at a time: asking about each file by itself takes minutes on a slow card.
public class FolderSizes {
    readonly Dictionary<string, Dictionary<string, long>> dirs = new Dictionary<string, Dictionary<string, long>>(StringComparer.OrdinalIgnoreCase);
    // a file's size (a folder's: 0), or -1 when it is not there
    public long Of(string path) {
        string d = Path.GetDirectoryName(path), n = Path.GetFileName(path); if (d == null) return -1;
        Dictionary<string, long> got;
        if (!dirs.TryGetValue(d, out got)) {
            got = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
            try { foreach (FileSystemInfo e in new DirectoryInfo(d).EnumerateFileSystemInfos()) { var f = e as FileInfo; got[e.Name] = f == null ? 0 : f.Length; } }
            catch (IOException) { } catch (UnauthorizedAccessException) { }
            dirs[d] = got;
        }
        long size; return got.TryGetValue(n, out size) ? size : -1;
    }
}
// The type of each ROM: a file's extension; for a zip, that of the ROM inside. What was found in a zip is remembered with its size and
// date ("rom types.json", shared with the Python version), so a later export opens only new and changed ones.
public class RomTypes {
    readonly string file; readonly Regex rom; Dictionary<string, object> folders; bool changed;
    readonly HashSet<string> seen = new HashSet<string>();
    public string Error = "";
    public RomTypes(string file, string romExt) { this.file = file; rom = new Regex(romExt, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant); }
    static JavaScriptSerializer Json() { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue }; }
    void Load() {
        if (folders != null) return;
        folders = new Dictionary<string, object>();
        try {
            var d = Json().DeserializeObject(File.ReadAllText(file, Encoding.UTF8)) as Dictionary<string, object>;
            if (d == null || Convert.ToInt32(d["Version"]) != 1) return;
            foreach (var kv in (Dictionary<string, object>)d["Folders"]) if (kv.Value is Dictionary<string, object>) folders[kv.Key] = kv.Value;
        } catch (Exception) { folders = new Dictionary<string, object>(); }
    }
    static string Key(string dir) { return Path.GetFullPath(dir).ToLowerInvariant(); }
    static long Date(FileInfo f) {   // (milliseconds, counted as Python counts them)
        long t = f.LastWriteTimeUtc.Ticks - 621355968000000000L; double s = (t / 10000000L) + 1e-9 * ((t % 10000000L) * 100L);
        return (long)(s * 1000);
    }
    string Known(FileInfo f) {
        object d, w; if (!folders.TryGetValue(Key(f.DirectoryName), out d) || !((Dictionary<string, object>)d).TryGetValue(f.Name, out w)) return null;
        var a = w as object[]; if (a == null || a.Length != 3 || !(a[2] is string)) return null;
        try { return Convert.ToInt64(a[0]) == f.Length && Convert.ToInt64(a[1]) == Date(f) ? (string)a[2] : null; } catch (Exception) { return null; }
    }
    static bool IsZip(FileInfo f) { return f.Extension.Equals(".zip", StringComparison.OrdinalIgnoreCase); }
    // null: it can't be read
    string Look(string path) {
        try {
            using (var z = ZipFile.OpenRead(path)) {
                var e = z.Entries.Where(x => x.Name != "" && rom.IsMatch(x.Name)).OrderByDescending(x => x.Length).FirstOrDefault();
                return e == null ? ".zip" : Path.GetExtension(e.Name).ToLowerInvariant();
            }
        } catch (Exception) { return null; }
    }
    // how many of these have to be opened
    public int ToOpen(FileInfo[] files) { Load(); return files.Count(f => IsZip(f) && Known(f) == null); }
    public Dictionary<string, string> Of(FileInfo[] files) {
        Load(); var res = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase); var ask = new List<FileInfo>();
        foreach (var f in files) {
            if (!IsZip(f)) { res[f.FullName] = f.Extension.ToLowerInvariant(); continue; }
            seen.Add(f.DirectoryName); string k = Known(f); if (k != null) res[f.FullName] = k; else ask.Add(f);
        }
        var got = new string[ask.Count];
        Parallel.For(0, ask.Count, new ParallelOptions { MaxDegreeOfParallelism = 8 }, i => { got[i] = Look(ask[i].FullName); });
        for (int i = 0; i < ask.Count; i++) {
            res[ask[i].FullName] = got[i] ?? ".zip"; if (got[i] == null) continue;
            string k = Key(ask[i].DirectoryName); if (!folders.ContainsKey(k)) folders[k] = new Dictionary<string, object>();
            ((Dictionary<string, object>)folders[k])[ask[i].Name] = new object[] { ask[i].Length, Date(ask[i]), got[i] }; changed = true;
        }
        return res;
    }
    // Keeps what was found; files that are gone from the folders looked at are forgotten.
    public bool Save() {
        if (!changed) return true;
        string part = file + "." + System.Diagnostics.Process.GetCurrentProcess().Id + ".part";
        try {
            foreach (string d in seen) {
                object was; if (!folders.TryGetValue(Key(d), out was) || !Directory.Exists(d)) continue;
                var here = new HashSet<string>(new DirectoryInfo(d).EnumerateFiles().Select(x => x.Name), StringComparer.OrdinalIgnoreCase);
                folders[Key(d)] = ((Dictionary<string, object>)was).Where(x => here.Contains(x.Key)).ToDictionary(x => x.Key, x => x.Value);
            }
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            var all = new Dictionary<string, object>(); all["Version"] = 1; all["Folders"] = folders;
            File.WriteAllText(part, Json().Serialize(all), new UTF8Encoding(false));
            if (File.Exists(file)) File.Replace(part, file, null); else File.Move(part, file);
            changed = false; return true;
        } catch (Exception e) { Error = e.Message; try { File.Delete(part); } catch (Exception) { } return false; }
    }
}
'@

# {a file's full name: its ROM's type} for these files ('.zip' when a zip holds no ROM or can't be read)
function Get-RomTypes ($Files, [string]$System) {
    [IO.FileInfo[]]$all = @($Files); $n = $ZipTypes.ToOpen($all)
    if ($n -gt 200) { Write-Host "  ${System}: looking inside $n files (once: what is in them is remembered)..." }
    , $ZipTypes.Of($all)
}

# The files in a zip (their names without folders, and sizes)
$InZip = @{}
function Get-InZip ([string]$Zip) {
    if (-not $InZip.ContainsKey($Zip)) {
        $z = [IO.Compression.ZipFile]::OpenRead($Zip)
        try { $InZip[$Zip] = @($z.Entries | Where-Object { $_.Name } | ForEach-Object { [pscustomobject]@{ Name = $_.Name; Size = $_.Length } }) } finally { $z.Dispose() }
    }
    $InZip[$Zip]
}

# ------------------------------------------------------------------ exact copy
# Files in a system's folder that are not games: BIOS files kept beside them (the Pocket's cores, arcade sets), never offered for removal
$BiosFile = 'bios|^(boot\d*|bw|color|exec|grom|ecs|ivoice|coleco|lynxboot|disksys|firmware|syscard\d*|sl\d+|scph\d+|32x_[gms]_.*|neogeo|pgm|cps\d?|kernal|basic|chargen)\.'

# A file's size on the device, as it was before this copy; $null: not there
function Get-SizeBefore ([string]$Path) {
    if ($Srv) { return Get-SizeThere $Path }
    $n = $Sizes.Of($Path); if ($n -ge 0) { $n }
}
# A path on the device, as a path in it (with /)
function Get-Inside ([string]$Path) { if ($Srv) { Get-ServerRel $Srv $Path } else { $Path.Substring($Destination.TrimEnd('\').Length + 1).Replace('\', '/') } }

# The files on the device a game is made of, and whether they are copies of the collection's: @{ Paths; Same }
function Get-DeviceFiles ($Job) {
    if ($Job.Kind -eq 'copy') {
        $size = Get-SizeBefore $Job.To
        if ($null -eq $size) { return @{ Paths = @(); Same = $false } }
        return @{ Paths = @($Job.To); Same = $size -eq $Sizes.Of($Job.From) }
    }
    if ($Job.Kind -eq 'unzip') {
        $dir = Split-Path $Job.To -Parent; $stem = Split-Path $Job.To -Leaf
        $got = @(Get-NamesThere $dir | Where-Object { $_ -match $RomExt -and [IO.Path]::GetFileNameWithoutExtension($_) -eq $stem } | ForEach-Object { Join-Path $dir $_ })
        $rom = $null
        if ($Job.From -match '\.zip$') { try { $rom = @(Get-InZip $Job.From | Where-Object { $_.Name -match $RomExt } | Sort-Object Size -Descending)[0].Size } catch { $rom = $null } } else { $rom = $Sizes.Of($Job.From) }
        # (converted for a core: without its copier header)
        return @{ Paths = $got; Same = ($got.Count -eq 1 -and $null -ne $rom -and (Get-SizeBefore $got[0]) -in $rom, ($rom - 512)) }
    }
    $inside = @(Get-InZip $Job.From); $want = [ordered]@{}   # path -> its size, $null: can't be told
    if ($Job.Mode -eq 'chd') {   # (made there, so its size says nothing; the name has the game, region and disc)
        foreach ($x in $inside) { if ($x.Name -match '\.(cue|gdi)$') { $want[(Join-Path $Job.Out ([IO.Path]::GetFileNameWithoutExtension($x.Name) + '.chd'))] = $null } }
        $want[$Job.To] = $null
    }
    elseif ($Job.Mode -eq 'iso') { $want[$Job.To] = @($inside | Where-Object { $_.Name -eq (Split-Path $Job.To -Leaf) } | ForEach-Object { $_.Size })[0] }
    elseif ($Job.Mode -eq 'discs') {   # the Pocket: a folder for each disc
        foreach ($cue in $inside) { if ($cue.Name -match '\.cue$') { foreach ($x in $inside) { $want[(Join-Path (Join-Path $Job.Out ([IO.Path]::GetFileNameWithoutExtension($cue.Name))) $x.Name)] = $x.Size } } }
    }
    else { foreach ($x in $inside) { $want[(Join-Path (Split-Path $Job.To -Parent) $x.Name)] = $x.Size } }
    $got = @(); $same = $true
    foreach ($p in $want.Keys) {
        $size = Get-SizeBefore $p; if ($null -eq $size) { continue }
        $got += $p; if ($null -ne $want[$p] -and $want[$p] -ne $size) { $same = $false }
    }
    @{ Paths = $got; Same = [bool]$got.Count -and $same }
}

# The files a .cue or .gdi names that are beside it
function Get-TrackNames ([string]$Path) {
    if (-not [IO.File]::Exists($Path) -or (New-Object IO.FileInfo $Path).Length -gt 1MB) { return }
    $text = [IO.File]::ReadAllText($Path, (New-Object Text.UTF8Encoding $false))
    $rx = if ($Path -match '\.cue$') { '(?im)^[ \t]*FILE[ \t]+(?:"([^"\r\n]+)"|(\S+))' } else { '(?m)^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"\r\n]+)"|(\S+))' }
    $names = @([regex]::Matches($text, $rx) | ForEach-Object { if ($_.Groups[1].Success) { $_.Groups[1].Value } else { $_.Groups[2].Value } } | Select-Object -Unique)
    $names | Where-Object { $_ -notmatch '[\\/]' -and $_ -notin '.', '..' }
}
function Get-ParentOf ([string]$Rel) { $i = $Rel.LastIndexOf('/'); if ($i -ge 0) { $Rel.Substring(0, $i) } else { '' } }

# Deletes these games (rows of the games list) from the device: @{ Count: system -> how many; Gone: the paths gone, as they were in it }
function Remove-DeviceGames ($Rows) {
    $count = @{}; $gone = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase); $folders = @{}; $real = @{}
    if ($Srv) {
        Read-ExportServer $Srv @($Rows | ForEach-Object { $_.There -split '\|' } | ForEach-Object { Get-ParentOf $_ })
        foreach ($p in $Srv.Have.Keys) { $real[$p] = $p }
    }
    $wanted = @(foreach ($r in $Rows) {
        $paths = @($r.There -split '\|')
        if ($r.Status -eq 'Only on the device') {
            foreach ($p in @($paths | Where-Object { $_ -match '\.(cue|gdi)$' })) {
                $full = Join-Path $Destination $p.Replace('/', '\')
                if ($Srv) { Get-ServerFile $Srv $full }
                $paths += @(Get-TrackNames $full | ForEach-Object { (Get-ParentOf $p) + '/' + $_ })
                if ($Srv -and [IO.File]::Exists($full)) { [IO.File]::Delete($full) }   # (only fetched to look at)
            }
        }
        @{ Row = $r; Paths = @($paths | Select-Object -Unique | Where-Object { @($_ -split '/') -notcontains '..' }) }
    })
    if ($Srv) {
        $files = @($wanted | ForEach-Object { $_.Paths } | ForEach-Object { if ($real.ContainsKey($_)) { $real[$_] } else { $_ } })
        $list = [IO.Path]::GetTempFileName()
        try {
            [IO.File]::WriteAllText($list, ($files -join "`n") + "`n", $Utf8)
            $res = Invoke-Rclone $Srv.Rclone @('delete', (Get-RemotePath $Srv.R), '--files-from-raw', $list)
            if ($res[0]) { Write-Warning "Some games could not be removed from $($Srv.Label).$(if ($res[1]) { ' ' + $res[1] })" }
        } finally { Remove-Item -LiteralPath $list -Force -ErrorAction SilentlyContinue }
        Read-ExportServer $Srv @($files | ForEach-Object { Get-ParentOf $_ })
    }
    foreach ($w in $wanted) {
        $fine = $true
        foreach ($p in $w.Paths) {
            $bad = $false
            if ($Srv) { $bad = $Srv.Have.ContainsKey($p) }
            else {
                $full = Join-Path $Destination $p.Replace('/', '\')
                try { if ([IO.File]::Exists($full)) { [IO.File]::SetAttributes($full, 'Normal'); [IO.File]::Delete($full) } } catch { $bad = $true; Write-Warning "${full}: $($_.Exception.InnerException.Message)" }
            }
            if ($bad) { $fine = $false } else { [void]$gone.Add($p); $folders[(Get-ParentOf $(if ($real.ContainsKey($p)) { $real[$p] } else { $p }))] = $w.Row.Base }
        }
        if ($fine) { $count[$w.Row.System]++ } else { Write-Warning "$($w.Row.System): $($w.Row.Game) could not be removed" }
    }
    # a disc game's own folder goes when nothing is left in it; a system's folder stays
    foreach ($d in @($folders.Keys | Sort-Object Length -Descending)) {
        $base = $folders[$d] + '/'
        while ($d.StartsWith($base, [StringComparison]::OrdinalIgnoreCase)) {
            if ($Srv) { if ((Invoke-Capture $Srv.Rclone (@('rmdir', (Get-RemotePath $Srv.R $d)) + $NoConfig))[0]) { break } }
            else { try { [IO.Directory]::Delete((Join-Path $Destination $d.Replace('/', '\'))) } catch { break } }   # (only an empty one)
            $d = Get-ParentOf $d
        }
    }
    @{ Count = $count; Gone = $gone }
}

# -Exact, -RemoveList: takes the games off the device that it doesn't get any more, once somebody agreed to the list. $Listed: every
# row of the games list, just made. Returns the paths removed.
function Invoke-ExactCopy ($Listed) {
    $can = @($Listed | Where-Object { $_.There -and -not $_.Ticked }); $none = New-Object 'System.Collections.Generic.HashSet[string]'
    if ($RemoveList) {   # (chosen in the window; only what is still exactly as it was shown there)
        $asked = @{}; foreach ($x in ([IO.File]::ReadAllText($RemoveList) | ConvertFrom-Json)) { $asked[(@($x) -join "`t")] = $true }
        $rows = @($can | Where-Object { $asked.ContainsKey((@($_.System, $_.File, $_.There) -join "`t")) })
        if ($rows.Count -lt $asked.Count) { Write-Warning "$($asked.Count - $rows.Count) of the $($asked.Count) games to remove have changed since they were listed, so they stay" }
    } else {
        # a copy of one of the collection's games that the device doesn't get any more
        $rows = @($can | Where-Object { $_.Status -eq 'On the device' -and $_.Same }); $other = @($can | Where-Object { $_.Status -eq 'On the device' -and -not $_.Same }).Count
        foreach ($r in $rows) { Write-Host "  - $($r.System): $($r.Game) ($($r.Why))" }
        if ($other) { Write-Host "  $other more are not the same as the copy in your collection, so they stay. The window can remove them: On this device..., then Remove games..." }
        if (-not $rows.Count) { Write-Host '  None: nothing to remove.'; return , $none }
        $size = 0L; foreach ($r in $rows) { $size += [long]$r.Size }
        $many = "$($rows.Count) game$(if ($rows.Count -ne 1) { 's' }) ($('{0:N2}' -f ($size / 1GB)) GB)"
        if ($Plan) { Write-Host "  $many would be removed from the device. They stay in your collection."; return , $none }
        if (-not $Yes) {
            if (-not (Test-CanAsk)) { Write-Warning "$many on the device no longer go there. Nothing was removed, as nobody could be asked: add -Yes, or use Export now in the window."; return , $none }
            if ("$(Read-Host "  Remove $many from the device? They stay in your collection. [y/N]")".Trim() -notlike 'y*') { Write-Host '  Nothing removed.'; return , $none }
        }
    }
    if (-not $rows.Count) { return , $none }
    $res = Remove-DeviceGames $rows
    Write-Host ("  Removed from the device: $([int]($res.Count.Values | Measure-Object -Sum).Sum) games" + $(if ($res.Count.Count) { " ($(@($res.Count.Keys | Sort-Object | ForEach-Object { "$_ $($res.Count[$_])" }) -join ', '))" }))
    , $res.Gone
}
