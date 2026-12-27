# Rewind for the PowerShell version: takes back what a run did to the collection, and puts it back again. The same records as
# the Python version's rewind.py (which explains them), so either can take back what the other did. Loaded by RomDats.ps1 for the
# scripts that change the collection, and by Rewind-Collection.ps1 and the window.
$RewindDefault = '10%'
$RewindSpaceFile = Join-Path $UserDir 'rewind.json'
if (-not ('RomRewind' -as [type])) {
    Add-Type -ReferencedAssemblies System.Web.Extensions, System.Core -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;

public class RewindRow { public string Rel; public long Size; public long Time; public string Where = ""; }
public class RewindPoint {
    public string Dir = "", Id = "", Title = "", Group = "", State = "", Root = "", Computer = "", Next = "";
    public double Started, Ended, Turned; public int Pid, Turns; public bool Pinned;
    public List<RewindRow> New = new List<RewindRow>(), Gone = new List<RewindRow>();
    public List<string[]> Left = new List<string[]>();
    public Dictionary<string, long[]> Before;
}

public static class RomRewind {
    public const int Days = 30;
    const long Small = 64L * 1024 * 1024;
    static readonly UTF8Encoding Utf = new UTF8Encoding(false);
    static readonly long Epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc).Ticks;
    static readonly StringComparer NoCase = StringComparer.OrdinalIgnoreCase;
    static readonly object Gate = new object();
    static readonly Dictionary<string, double> Room = new Dictionary<string, double>();
    static bool said;
    public static string[] Folders = new string[0];
    public static string Space = "10%";
    public static List<string> Warnings = new List<string>();   // shown by the script
    public static double Now() { return (DateTime.UtcNow.Ticks - Epoch) / 1e7; }

    // -------------------------------------------------------------- where things are, and how much room they may take
    public static string Full(string root) { root = Path.GetFullPath(root); return Path.GetPathRoot(root).Length == root.Length ? root : root.TrimEnd('\\', '/'); }
    public static string Home(string root) {
        root = Full(root); string parent = Path.GetDirectoryName(root);
        return string.IsNullOrEmpty(parent) || Path.GetFileName(root) == "" ? Path.Combine(root, "_rewind") : Path.Combine(parent, Path.GetFileName(root) + " rewind");
    }
    static string Back(string s) { return s.Replace('/', '\\'); }
    static string Slash(string s) { return s.Replace('\\', '/'); }
    public static string At(string root, string rel) { return Path.Combine(root, Back(rel)); }
    public static string Abs(string root, string where) { return Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Home(root)), Back(where))); }
    static string[] Parts(string p) { return Path.GetFullPath(p).TrimEnd('\\').Split('\\'); }
    static string Where(string root, string path) {
        string[] a = Parts(Path.GetDirectoryName(Home(root))), b = Parts(path); int n = 0;
        while (n < a.Length && n < b.Length && NoCase.Equals(a[n], b[n])) n++;
        return string.Join("/", Enumerable.Repeat("..", a.Length - n).Concat(b.Skip(n)));
    }
    public static long Used(string folder, bool top) {
        long n = 0; var stack = new Stack<string>(); if (Directory.Exists(folder)) stack.Push(folder);
        while (stack.Count > 0) {
            try { foreach (var i in new DirectoryInfo(stack.Pop()).EnumerateFileSystemInfos()) { var f = i as FileInfo; if (f != null) n += f.Length; else stack.Push(i.FullName); } }
            catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
        return n;
    }
    public static string SpaceText(string v) {   // "10%", "50 GB"; null when it is neither
        var m = Regex.Match(v ?? "", @"^\s*(\d+(?:[.,]\d+)?)\s*(%|GB|TB|)\s*$", RegexOptions.IgnoreCase);
        if (!m.Success) return null;
        double n = double.Parse(m.Groups[1].Value.Replace(',', '.'), CultureInfo.InvariantCulture); string unit = m.Groups[2].Value;
        if (unit == "%" && n > 90) return null;
        return n.ToString("0.############", CultureInfo.InvariantCulture) + (unit == "%" ? "%" : " " + (unit == "" ? "GB" : unit.ToUpperInvariant()));
    }
    public static long Limit(string root, long used) {
        string v = SpaceText(Space) ?? "10%";
        double n = double.Parse(v.TrimEnd('%').Split(' ')[0], CultureInfo.InvariantCulture);
        if (!v.EndsWith("%")) return (long)(n * (v.EndsWith("TB") ? 1099511627776.0 : 1073741824.0));
        string d = Full(root); while (!Directory.Exists(d) && !string.IsNullOrEmpty(Path.GetDirectoryName(d))) d = Path.GetDirectoryName(d);
        ulong free, total, all; if (!GetDiskFreeSpaceEx(d, out free, out total, out all)) return 0;
        return (long)((free + (double)used) * n / 100);
    }
    [System.Runtime.InteropServices.DllImport("kernel32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
    static extern bool GetDiskFreeSpaceEx(string dir, out ulong free, out ulong total, out ulong all);

    // -------------------------------------------------------------- the files of the collection
    static long Ns(DateTime utc) { return (utc.Ticks - Epoch) * 100; }   // as Python keeps it
    public static Dictionary<string, long[]> Listing(string root) {
        var o = new Dictionary<string, long[]>(); var stack = new Stack<string>();
        foreach (var f in Folders.Distinct()) if (Directory.Exists(Path.Combine(root, f))) stack.Push(f);
        while (stack.Count > 0) {
            string d = stack.Pop();
            try {
                foreach (var i in new DirectoryInfo(At(root, d)).EnumerateFileSystemInfos()) {
                    var f = i as FileInfo;
                    if (f == null) { if ((i.Attributes & FileAttributes.ReparsePoint) == 0) stack.Push(d + "/" + i.Name); }
                    else if (!i.Name.EndsWith(".part", StringComparison.Ordinal) && !i.Name.EndsWith(".tmp", StringComparison.Ordinal)) o[d + "/" + i.Name] = new long[] { f.Length, Ns(f.LastWriteTimeUtc) };
                }
            } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
        return o;
    }
    public static bool IsList(string rel) { string n = rel.Substring(rel.LastIndexOf('/') + 1).ToLowerInvariant(); return n.StartsWith("_", StringComparison.Ordinal) || n.EndsWith(".m3u", StringComparison.Ordinal); }
    static string Key(string rel, long[] st) {
        using (var h = SHA1.Create()) return BitConverter.ToString(h.ComputeHash(Utf.GetBytes(rel.ToLowerInvariant() + "|" + st[0] + "|" + st[1]))).Replace("-", "").ToLowerInvariant().Substring(0, 24);
    }
    static long[] Stat(string path) { var f = new FileInfo(path); return f.Exists ? new long[] { f.Length, Ns(f.LastWriteTimeUtc) } : null; }
    static bool Same(long[] a, long s, long t) { return a != null && a[0] == s && a[1] == t; }
    static bool SameBytes(string a, string b) { return File.ReadAllBytes(a).SequenceEqual(File.ReadAllBytes(b)); }
    static void Put(string from, string to) {   // in place of what is there, all at once
        if (File.Exists(to)) { File.SetAttributes(to, FileAttributes.Normal); File.Replace(from, to, null); } else File.Move(from, to);
    }
    static void DeleteTree(string d) { try { if (Directory.Exists(d)) { foreach (var f in Directory.GetFiles(d, "*", SearchOption.AllDirectories)) File.SetAttributes(f, FileAttributes.Normal); Directory.Delete(d, true); } } catch (IOException) { } catch (UnauthorizedAccessException) { } }

    // -------------------------------------------------------------- the runs recorded
    static JavaScriptSerializer Json() { return new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 100 }; }
    static object[] Out(RewindRow r, bool gone) {
        if (gone) return new object[] { r.Rel, r.Size, r.Time, r.Where };
        return r.Where == "" ? new object[] { r.Rel, r.Size, r.Time } : new object[] { r.Rel, r.Size, r.Time, r.Where };
    }
    static void Write(RewindPoint p) {
        var o = new Dictionary<string, object> { { "Version", 1 }, { "Id", p.Id }, { "Title", p.Title }, { "Group", p.Group }, { "Started", p.Started }, { "Ended", p.Ended }, { "State", p.State }, { "Root", p.Root },
            { "Computer", p.Computer }, { "Pid", p.Pid }, { "Pinned", p.Pinned }, { "New", p.New.Select(r => Out(r, false)).ToArray() }, { "Gone", p.Gone.Select(r => Out(r, true)).ToArray() }, { "Left", p.Left }, { "Turns", p.Turns } };
        if (p.Next != "") o["Next"] = p.Next;
        if (p.Turned > 0) o["Turned"] = p.Turned;
        string path = Path.Combine(p.Dir, "point.json"); File.WriteAllText(path + ".part", Json().Serialize(o), Utf);
        for (int n = 0; ; n++) { try { Put(path + ".part", path); return; } catch (Exception e) { if (n == 19 || !(e is IOException || e is UnauthorizedAccessException)) throw; Thread.Sleep(100); } }
    }
    static string Str(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? Convert.ToString(v, CultureInfo.InvariantCulture) : ""; }
    static double Num(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) && v != null ? Convert.ToDouble(v, CultureInfo.InvariantCulture) : 0; }
    static List<RewindRow> Rows(Dictionary<string, object> d, string k) {
        var l = new List<RewindRow>(); object v; if (!d.TryGetValue(k, out v) || v == null) return l;
        foreach (System.Collections.IList r in (System.Collections.IEnumerable)v) l.Add(new RewindRow { Rel = (string)r[0], Size = Convert.ToInt64(r[1]), Time = Convert.ToInt64(r[2]), Where = r.Count > 3 ? (string)r[3] ?? "" : "" });
        return l;
    }
    public static List<RewindPoint> Points(string root) {
        var o = new List<RewindPoint>(); string h = Home(root); if (!Directory.Exists(h)) return o;
        foreach (var d in Directory.GetDirectories(h)) {
            try {
                string text; using (var f = new FileStream(Path.Combine(d, "point.json"), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var r = new StreamReader(f, Utf)) text = r.ReadToEnd();
                var j = Json().Deserialize<Dictionary<string, object>>(text);
                var p = new RewindPoint { Dir = d, Id = (string)j["Id"], Title = Str(j, "Title"), Group = Str(j, "Group"), State = Str(j, "State"), Root = Str(j, "Root"), Computer = Str(j, "Computer"), Next = Str(j, "Next"),
                    Started = Num(j, "Started"), Ended = Num(j, "Ended"), Turned = Num(j, "Turned"), Pid = (int)Num(j, "Pid"), Turns = (int)Num(j, "Turns"), Pinned = Str(j, "Pinned") == "True", New = Rows(j, "New"), Gone = Rows(j, "Gone") };
                object left; if (j.TryGetValue("Left", out left) && left != null) foreach (System.Collections.IList x in (System.Collections.IEnumerable)left) p.Left.Add(new[] { (string)x[0], (string)x[1] });
                o.Add(p);
            } catch (Exception e) { if (!(e is IOException || e is UnauthorizedAccessException || e is ArgumentException || e is InvalidOperationException || e is KeyNotFoundException || e is InvalidCastException || e is FormatException)) throw; }
        }
        return o.OrderBy(p => p.Started).ThenBy(p => p.Id, StringComparer.Ordinal).ToList();
    }
    public static bool GoingOn(RewindPoint p) {
        if (p.State != "running") return false;
        if (NoCase.Equals(p.Computer, System.Net.Dns.GetHostName())) { try { using (var x = System.Diagnostics.Process.GetProcessById(p.Pid)) return !x.HasExited; } catch (ArgumentException) { return false; } catch (System.ComponentModel.Win32Exception) { return true; } }
        return File.Exists(Path.Combine(p.Root, "_collection in use.lock"));
    }
    public static long Held(RewindPoint p) { return p.Gone.Where(g => g.Where.Contains("/" + p.Id + "/")).Sum(g => g.Size); }
    public static RewindRow[] Lost(RewindPoint p) { return p.Gone.Where(g => g.Where == "").ToArray(); }
    static bool Game(string rel) { return !IsList(rel) && !rel.Contains("/Cover Art/"); }
    public static int Games(List<RewindRow> l) { return l.Count(r => Game(r.Rel)); }
    public static string Summary(RewindPoint p) {
        int ren = p.Gone.Count(g => Game(g.Rel) && g.Where.StartsWith(">", StringComparison.Ordinal)), gone = Games(p.Gone) - ren, n = Games(p.New) - ren; var parts = new List<string>();
        if (n != 0) parts.Add(n.ToString("N0", CultureInfo.InvariantCulture) + " added"); if (gone != 0) parts.Add(gone.ToString("N0", CultureInfo.InvariantCulture) + " taken out"); if (ren != 0) parts.Add(ren.ToString("N0", CultureInfo.InvariantCulture) + " renamed");
        return parts.Count > 0 ? string.Join(", ", parts) : "reports, lists and cover art only";
    }

    // -------------------------------------------------------------- recording a run
    public static RewindPoint Begin(string root, string title, string group, bool pinned) {
        root = Full(root); string h = Home(root);
        foreach (var o in Points(root)) { if (o.State == "running") Finish(root, o); else if (o.State == "turning") Turn(root, o); }
        double now = Now(); var before = Listing(root); long used = Tidy(root, before, false);
        string name = DateTime.Now.ToString("yyyy-MM-dd HHmmss", CultureInfo.InvariantCulture), id = name; for (int n = 2; Directory.Exists(Path.Combine(h, id)); n++) id = name + " " + n;
        var p = new RewindPoint { Id = id, Title = title, Group = group ?? "", Started = now, State = "running", Root = root, Computer = System.Net.Dns.GetHostName(), Pid = System.Diagnostics.Process.GetCurrentProcess().Id, Pinned = pinned, Dir = Path.Combine(h, id) };
        Directory.CreateDirectory(p.Dir); Directory.CreateDirectory(Path.Combine(h, "files"));
        foreach (var e in before) if (IsList(e.Key) && e.Value[0] <= Small) {
            string to = Path.Combine(h, "files", Key(e.Key, e.Value));
            if (!File.Exists(to)) { File.Copy(At(root, e.Key), to + ".part", true); File.Move(to + ".part", to); }
        }
        using (var f = File.Create(Path.Combine(p.Dir, "before.gz"))) using (var z = new GZipStream(f, CompressionLevel.Fastest)) using (var w = new StreamWriter(z, Utf)) { w.NewLine = "\n"; foreach (var e in before) w.WriteLine(e.Value[0] + "\t" + e.Value[1] + "\t" + e.Key); }
        File.WriteAllText(Path.Combine(p.Dir, "room.txt"), (pinned ? -1 : Math.Max(0, Limit(root, used) - used)).ToString(CultureInfo.InvariantCulture));
        Write(p); p.Before = before;
        Environment.SetEnvironmentVariable("ROM_REWIND", p.Dir); Environment.SetEnvironmentVariable("ROM_REWIND_ROOT", root);
        return p;
    }
    public static long Tidy(string root, Dictionary<string, long[]> there, bool all) {
        string h = Home(root); double now = Now(); var l = Points(root);
        foreach (var p in l.ToArray()) if (all || p.State == "undone" || now - (p.Ended > 0 ? p.Ended : p.Started) > Days * 86400.0) { DeleteTree(p.Dir); l.Remove(p); }
        if (!Directory.Exists(h)) return 0;
        var known = new HashSet<string>(l.Select(p => Path.GetFileName(p.Dir)), NoCase); there = there ?? Listing(root);
        foreach (var d in Directory.GetDirectories(h)) if (!NoCase.Equals(Path.GetFileName(d), "files") && !known.Contains(Path.GetFileName(d))) DeleteTree(d);
        long used = Used(h, true), top = Limit(root, used);
        while (used > top && l.Count > 0 && !l[0].Pinned) { used -= Used(l[0].Dir, true); DeleteTree(l[0].Dir); l.RemoveAt(0); }
        var keep = new HashSet<string>(l.SelectMany(p => p.Gone).Where(g => g.Where.Contains("/files/")).Select(g => g.Where.Substring(g.Where.LastIndexOf('/') + 1)).Concat(there.Where(e => IsList(e.Key)).Select(e => Key(e.Key, e.Value))), NoCase);
        string files = Path.Combine(h, "files");
        if (Directory.Exists(files)) foreach (var f in Directory.GetFiles(files)) if (all || !keep.Contains(Path.GetFileName(f))) { try { File.SetAttributes(f, FileAttributes.Normal); File.Delete(f); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
        Rmdir(files); Rmdir(h);
        return Used(h, true);
    }
    static bool Rmdir(string d) { try { if (!Directory.Exists(d) || Directory.EnumerateFileSystemEntries(d).Any()) return false; Directory.Delete(d); return true; } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
    static void Note(string point, string rel, string where) { File.AppendAllText(Path.Combine(point, "moved-" + System.Diagnostics.Process.GetCurrentProcess().Id + ".txt"), rel + "\t" + where + "\n", Utf); }
    static bool Under(string path, string root) { return Path.GetFullPath(path).StartsWith(Full(root).TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase); }
    static string Rel(string path, string root) { return Slash(Path.GetFullPath(path).Substring(Full(root).TrimEnd('\\').Length + 1)); }
    static void Kill(string path) { File.SetAttributes(path, FileAttributes.Normal); File.Delete(path); }

    // A file of the collection is about to be moved out of it, to a place where it stays (the replaced folder)
    public static void Moved(string src, string dst) {
        string point = Environment.GetEnvironmentVariable("ROM_REWIND"), root = Environment.GetEnvironmentVariable("ROM_REWIND_ROOT");
        if (!string.IsNullOrEmpty(point) && Under(src, root)) lock (Gate) Note(point, Rel(src, root), Where(root, dst));
    }
    // Instead of deleting a file of the collection: moved aside while the run is recorded and there is room
    public static void Remove(string path) {
        string point = Environment.GetEnvironmentVariable("ROM_REWIND"), root = Environment.GetEnvironmentVariable("ROM_REWIND_ROOT");
        if (string.IsNullOrEmpty(point) || string.IsNullOrEmpty(root) || !Under(path, root) || !File.Exists(path)) { Kill(path); return; }
        string rel = Rel(path, root), dst = Path.Combine(point, "aside0", Back(rel)); long size = new FileInfo(path).Length; bool fits;
        lock (Gate) {
            if (!Room.ContainsKey(point)) {
                long n = 0; try { n = long.Parse(File.ReadAllText(Path.Combine(point, "room.txt")).Trim(), CultureInfo.InvariantCulture); } catch (IOException) { } catch (FormatException) { }
                Room[point] = n < 0 ? double.PositiveInfinity : n - Used(Path.Combine(point, "aside0"), true);
            }
            if (File.Exists(dst)) { Kill(path); return; }
            fits = size <= Room[point] || IsList(rel);
            if (fits) { Room[point] -= size; Note(point, rel, Where(root, dst)); }
            else if (!said) { said = true; Warnings.Add("Rewind has no room left for everything this run deletes (the limit is " + Space + "): what does not fit is really deleted."); }
        }
        if (!fits) { Kill(path); return; }
        try { Directory.CreateDirectory(Path.GetDirectoryName(dst)); File.Move(path, dst); } catch (IOException) { Kill(path); }
    }
    public static void RemoveTree(string folder) { foreach (var f in Directory.GetFiles(folder, "*", SearchOption.AllDirectories)) Remove(f); Directory.Delete(folder, true); }

    // Compares what is there now with what was there before the run. A run that changed nothing leaves no record (null).
    public static RewindPoint Finish(string root, RewindPoint p) {
        root = Full(root); string d = p.Dir;
        Environment.SetEnvironmentVariable("ROM_REWIND", null); Environment.SetEnvironmentVariable("ROM_REWIND_ROOT", null);
        var before = p.Before;
        if (before == null) {
            before = new Dictionary<string, long[]>();
            try {
                using (var f = File.OpenRead(Path.Combine(d, "before.gz"))) using (var z = new GZipStream(f, CompressionMode.Decompress)) using (var r = new StreamReader(z, Utf)) {
                    string line; while ((line = r.ReadLine()) != null) { var x = line.Split(new[] { '\t' }, 3); before[x[2]] = new[] { long.Parse(x[0], CultureInfo.InvariantCulture), long.Parse(x[1], CultureInfo.InvariantCulture) }; }
                }
            } catch (Exception e) { if (!(e is IOException || e is InvalidDataException || e is FormatException || e is IndexOutOfRangeException)) throw; DeleteTree(d); return null; }
        }
        var now = Listing(root); var places = new Dictionary<string, string>();
        foreach (var f in Directory.GetFiles(d, "moved-*").OrderBy(x => x, StringComparer.Ordinal)) foreach (var line in File.ReadAllText(f, Utf).Split('\n')) {
            int i = line.IndexOf('\t'); if (i < 0 || i == line.Length - 1) continue; string rel = line.Substring(0, i), where = line.Substring(i + 1), old;
            if (!places.TryGetValue(rel, out old) || !File.Exists(Abs(root, old))) places[rel] = where;
        }
        var added = new List<RewindRow>(); long[] st;
        foreach (var e in now) if (!before.TryGetValue(e.Key, out st) || !Same(st, e.Value[0], e.Value[1])) added.Add(new RewindRow { Rel = e.Key, Size = e.Value[0], Time = e.Value[1] });
        var byStat = added.GroupBy(r => r.Size + "|" + r.Time).ToDictionary(g => g.Key, g => g.ToArray());
        var gone = new List<RewindRow>();
        foreach (var e in before) {
            if (now.TryGetValue(e.Key, out st) && Same(st, e.Value[0], e.Value[1])) continue;
            string where; if (!places.TryGetValue(e.Key, out where)) where = "";
            if (where == "" || !Same(Stat(Abs(root, where)), e.Value[0], e.Value[1])) {
                where = ""; string copy = Path.Combine(Home(root), "files", Key(e.Key, e.Value)); RewindRow[] same;
                if (IsList(e.Key) && File.Exists(copy)) where = Where(root, copy);
                else if (e.Value[0] > 0 && byStat.TryGetValue(e.Value[0] + "|" + e.Value[1], out same) && same.Length == 1) where = ">" + same[0].Rel;
            }
            gone.Add(new RewindRow { Rel = e.Key, Size = e.Value[0], Time = e.Value[1], Where = where });
        }
        foreach (var g in gone.Where(x => x.Where.Contains("/files/")).ToArray()) {   // a list written again as it was
            var x = added.FirstOrDefault(r => r.Rel == g.Rel);
            if (x != null && x.Size == g.Size && SameBytes(Abs(root, g.Where), At(root, g.Rel))) { gone.Remove(g); added.Remove(x); }
        }
        var wanted = new HashSet<string>(gone.Select(g => g.Where), NoCase); string aside = Path.Combine(d, "aside0");
        if (Directory.Exists(aside)) foreach (var f in Directory.GetFiles(aside, "*", SearchOption.AllDirectories)) if (!wanted.Contains(Where(root, f))) Kill(f);   // made and deleted again within the run
        p.Before = null;
        if (added.Count == 0 && gone.Count == 0) {
            DeleteTree(d); string h = Home(root);
            if (Directory.Exists(h) && Directory.EnumerateFileSystemEntries(h).All(x => Path.GetFileName(x) == "files") && Points(root).Count == 0) DeleteTree(h);
            return null;
        }
        p.State = "done"; if (p.Ended <= 0) p.Ended = Now(); p.New = added; p.Gone = gone; Write(p);
        foreach (var f in Directory.GetFiles(d)) { string n = Path.GetFileName(f); if (n == "before.gz" || n == "room.txt" || n.StartsWith("moved-", StringComparison.Ordinal)) File.Delete(f); }
        return p;
    }

    // -------------------------------------------------------------- taking a run back (and putting it back again)
    static void Leave(List<string[]> l, string rel, string why) { l.Add(new[] { rel, why }); }
    // For the tests: stops at the n-th change on disk
    public static int StopAt = 0; static void Step() { if (StopAt > 0 && --StopAt == 0) throw new OperationCanceledException("stopped for a test"); }
    public static RewindPoint Turn(string root, RewindPoint p) {
        root = Full(root);
        if (p.State != "turning") { p.Next = p.State == "done" ? "undone" : "done"; p.State = "turning"; p.Turns++; p.Left = new List<string[]>(); Step(); Write(p); }
        string side = Path.Combine(p.Dir, "aside" + p.Turns);
        var renames = new Dictionary<string, RewindRow>(); foreach (var g in p.Gone) if (g.Where.StartsWith(">", StringComparison.Ordinal)) renames[g.Where.Substring(1)] = g;
        var added = new List<RewindRow>(); var gone = new List<RewindRow>(); var left = new List<string[]>(); var touched = new HashSet<string>();
        foreach (var r in p.New) {
            string path = At(root, r.Rel), to = r.Where != "" ? Abs(root, r.Where) : Path.Combine(side, Back(r.Rel));
            if (r.Where != "" && File.Exists(to) && !Same(Stat(to), r.Size, r.Time)) to = Path.Combine(side, Back(r.Rel));
            var have = Stat(path); RewindRow ren;
            if (renames.TryGetValue(r.Rel, out ren)) {
                string old = At(root, ren.Rel);
                if (Same(Stat(old), r.Size, r.Time) && have == null) { }   // (done before it was cut short)
                else if (!Same(have, r.Size, r.Time) || File.Exists(old) && !NoCase.Equals(ren.Rel, r.Rel)) { Leave(left, r.Rel, "changed or moved since"); continue; }
                else { Directory.CreateDirectory(Path.GetDirectoryName(old)); Step(); File.Move(path, old); }
                touched.Add(Slash(Path.GetDirectoryName(Back(r.Rel)))); added.Add(new RewindRow { Rel = ren.Rel, Size = r.Size, Time = r.Time }); gone.Add(new RewindRow { Rel = r.Rel, Size = r.Size, Time = r.Time, Where = ">" + ren.Rel });
                continue;
            }
            if (!Same(Stat(to), r.Size, r.Time)) {
                if (have == null) { Leave(left, r.Rel, "not there any more"); continue; }
                if (!Same(have, r.Size, r.Time)) { Leave(left, r.Rel, "changed since"); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(to)); Step(); File.Move(path, to);
            }
            touched.Add(Slash(Path.GetDirectoryName(Back(r.Rel)))); gone.Add(new RewindRow { Rel = r.Rel, Size = r.Size, Time = r.Time, Where = Where(root, to) });
        }
        foreach (var g in p.Gone) {
            if (g.Where.StartsWith(">", StringComparison.Ordinal)) continue;
            if (g.Where == "") { Leave(left, g.Rel, "it was not kept (no room), so it cannot be put back"); continue; }
            string path = At(root, g.Rel), src = Abs(root, g.Where); bool shared = g.Where.Contains("/files/");
            if (shared || File.Exists(src) || !Same(Stat(path), g.Size, g.Time)) {   // (else done before it was cut short)
                if (File.Exists(path) && !(shared && Same(Stat(path), g.Size, g.Time))) { Leave(left, g.Rel, "another file has that name now"); continue; }
                if (!File.Exists(src)) { Leave(left, g.Rel, "its copy is not there any more"); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(path)); Step();
                if (shared) { File.Copy(src, path + ".part", true); Step(); Put(path + ".part", path); } else File.Move(src, path);
            }
            var s = Stat(path) ?? new[] { g.Size, g.Time };
            added.Add(new RewindRow { Rel = g.Rel, Size = s[0], Time = s[1], Where = shared || g.Where.Contains("/" + p.Id + "/") ? "" : g.Where });
        }
        foreach (var t in touched.OrderByDescending(x => x.Length)) for (string d = t; !string.IsNullOrEmpty(d) && Rmdir(At(root, d)); d = Slash(Path.GetDirectoryName(Back(d)))) { }
        Step(); p.State = p.Next; p.Next = ""; p.New = added; p.Gone = gone; p.Left = left; p.Turned = Now(); Write(p);
        foreach (var d in Directory.GetDirectories(p.Dir, "aside*")) if (!NoCase.Equals(d, side)) { foreach (var x in Directory.GetDirectories(d, "*", SearchOption.AllDirectories).OrderByDescending(x => x.Length)) Rmdir(x); Rmdir(d); }
        return p;
    }
    public static RewindPoint[] ToUndo(IList<RewindPoint> l, string id) {
        var done = l.Where(p => p.State == "done" || p.State == "running").ToList(); int i = done.FindIndex(p => p.Id == id); if (i < 0) return new RewindPoint[0];
        while (i > 0 && done[i].Group != "" && done[i - 1].Group == done[i].Group) i--;
        return done.Skip(i).Reverse().ToArray();
    }
    public static RewindPoint[] ToRedo(IList<RewindPoint> l) {
        var off = l.Where(p => p.State == "undone").ToList(); if (off.Count == 0) return new RewindPoint[0]; int n = 1;
        while (n < off.Count && off[0].Group != "" && off[n].Group == off[0].Group) n++;
        return off.Take(n).ToArray();
    }
    public static string SizeText(double n) {
        var c = CultureInfo.InvariantCulture;
        return n >= 1073741824 ? (n / 1073741824).ToString("N1", c) + " GB" : n >= 1048576 / 10.0 ? (n / 1048576).ToString("N1", c) + " MB" : (n / 1024).ToString("N0", c) + " KB";
    }
}
'@
}
[RomRewind]::Folders = 'NES', 'SNES', 'Game Boy', 'Game Boy Color', 'Game Boy Advance', 'Mega Drive', 'Nintendo 64', 'TurboGrafx-16', 'WonderSwan Color', 'Nintendo DS', 'Nintendo 3DS', 'Atari Lynx',
    'Atari 2600', 'Atari 5200', 'Game Gear', 'Master System', 'SG-1000', 'Atari 7800', 'ColecoVision', 'Intellivision', 'Vectrex', 'Channel F', 'Pokemon Mini', 'Commodore 64', 'Virtual Boy', 'Neo Geo Pocket',
    'PlayStation', 'PlayStation 2', 'PlayStation Portable', 'Saturn', 'Dreamcast', 'TurboGrafx-CD', 'Sega CD', 'Arcade'

function Read-RewindSpace {
    if ($env:ROM_REWIND_SPACE) { return $env:ROM_REWIND_SPACE }
    try { $v = [string]([IO.File]::ReadAllText($RewindSpaceFile) | ConvertFrom-Json).Space; if ($v) { return $v } } catch { }
    return $RewindDefault
}
function Save-RewindSpace ([string]$Value) {
    $v = [RomRewind]::SpaceText($Value)
    if (-not $v) { throw 'Use a share of the free space, such as 10% (90% at most), or a size, such as 50 GB.' }
    $null = [IO.Directory]::CreateDirectory($UserDir)
    [IO.File]::WriteAllText($RewindSpaceFile, "{`"Space`": `"$v`"}", (New-Object Text.UTF8Encoding $false))
    [RomRewind]::Space = Read-RewindSpace
    return $v
}
[RomRewind]::Space = Read-RewindSpace

# For the scripts: a file of the collection is deleted
function Remove-CollectionFile ([string]$Path) {
    [RomRewind]::Remove($Path)
    foreach ($w in [RomRewind]::Warnings.ToArray()) { Write-Warning $w }; [RomRewind]::Warnings.Clear()
}
function Get-RewindTitle ([string]$Script, $Bound) {
    if ($env:ROM_REWIND_TITLE) { return $env:ROM_REWIND_TITLE }
    $only = @(@($Bound['Only']) -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
    $what = if (-not $only.Count) { '' } elseif ($only.Count -le 6) { ": $($only -join ', ')" } else { ": $($only.Count) systems" }
    switch ($Script) {
        'Update-Collection' { return $(if ($Bound['FromDevice']) { 'Games added from a device' } elseif ($Bound['AddAcquired']) { 'Acquired games added' } else { 'Run' }) + $what }
        'Clean-Arcade' { return 'Build: ARCADE' }
    }
    $names = @{ 'Clean-Roms' = 'Build'; 'Clean-Discs' = 'Build'; 'Find-MissingGames' = 'Missing games'; 'Get-FreeHomebrew' = 'Free homebrew'; 'Import-Links' = 'Imported links'
        'Add-RomHacks' = 'Hacks added'; 'Add-Arrivals' = 'Games added'; 'Remove-Collection' = 'Wipe'; 'Get-CoverArt' = 'Cover art' }
    return $(if ($names[$Script]) { $names[$Script] } else { $Script }) + $what
}
function Start-RewindPoint ([string]$Root, [string]$Title, [switch]$Pinned) {
    if (-not $Root -or $env:ROM_REWIND) { return }
    $Root = [IO.Path]::GetFullPath($Root); if ([IO.Path]::GetPathRoot($Root).TrimEnd('\') -eq $Root.TrimEnd('\')) { return }
    try {
        $global:RomRewindPoint = [RomRewind]::Begin($Root, $Title, $env:ROM_REWIND_GROUP, [bool]$Pinned)
        # the end of the script, in whatever way it ends (else the next run writes down what this one changed)
        $global:RomRewindEnd = ${function:Complete-RewindPoint}
        $null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -SupportEvent -Action { & $global:RomRewindEnd }
    }
    catch { Write-Warning "Rewind: this run is not recorded, so it cannot be taken back ($($_.Exception.GetBaseException().Message))" }
}
# The run is over: what it changed is written down, so it can be taken back
function Complete-RewindPoint {
    $p = $global:RomRewindPoint; $global:RomRewindPoint = $null
    if (-not $p) { return }
    try {
        $p = [RomRewind]::Finish($p.Root, $p)
        if ($p) { $n = [RomRewind]::Lost($p).Count; Write-Host "Rewind: this run can be taken back ($([RomRewind]::Summary($p))).$(if ($n) { " $($n.ToString('N0')) deleted file(s) did not fit and can't be." })" }
    } catch { Write-Warning "Rewind: what this run changed could not be written down ($($_.Exception.Message))" }
}
