# Used by Cold-Storage.ps1 and the window: the words that help choose an archive type, and the zip archives themselves.
$ColdListName = 'cold storage - not in the collection.csv'   # the acquired files whose games aren't in the collection, as the last look found them
# our own measurements, shown to help choose (docs\building.md has the same table)
$ColdNote = @'
# In short
Zip is quicker, opens anywhere, and is easy to add to later. 7z is a bit smaller. If you plan to add to the same archive again and again, choose zip.

# How small they get, both at their highest setting (our own tests)
Games	Size	Zip	7z
45 N64 games, each there 2 to 4 times	2.1 GB	76%	32%
The same, identical files stored once	2.1 GB	29%	25%
N64, each game once	0.6 GB	65%	60%
Game Boy Advance	0.5 GB	51%	44%
SNES	0.2 GB	59%	53%
PlayStation discs	1.3 GB	69%	60%
The percentage is what is left: smaller is better.

# How long they take
Packing that N64 set, identical files once		3 s	45 s
Adding 50 MB to an archive of 2 GB		0.1 s	10 s

# Adding to a big archive
A zip gets the new games at its end; what is in it isn't touched. A 7z is written anew as a whole each time: for one of 400 GB, that is 400 GB read and written again, with 400 GB of free space needed meanwhile. That can take hours. For a big 7z, make a new archive beside it instead.

# Getting one game out
From a zip, right away. From a 7z, up to 4 GB may have to be unpacked first.
'@

# A zip here is only ever added to at its end: what is in it stays where it is, and its table of contents is saved first (.restore),
# so that a run stopped half way can be undone. .NET's own zip classes read a whole archive into memory to add to it, and don't
# test checksums, so this reads and writes the format itself. The files are the same as those of cold_storage.py.
if (-not ('ColdZip' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Win32.SafeHandles;

public class ColdFile { public string Name; public uint Crc; public long Size, Packed, At; public int Method, Flags; }
public class ColdTable { public List<ColdFile> Files = new List<ColdFile>(); public long Start; public byte[] Raw; public byte[] Comment; }
public class ColdJob {
    public uint[] Crcs; public List<string> Bad = new List<string>(); public string Problem; Task task;
    public ColdJob Run(Action a) { ColdZip.Done = 0; task = Task.Factory.StartNew(a, TaskCreationOptions.LongRunning); return this; }
    public bool Wait(int ms) {
        try { return task.Wait(ms); }
        catch (AggregateException e) { Problem = e.Flatten().InnerException.Message; return true; }
    }
}
public static class ColdZip {
    public static long Done;
    const long Big = 256L << 20, Max32 = 0xFFFFFFFFL;
    static readonly uint[][] T = Tables();
    static uint[][] Tables() {
        var t = new uint[8][]; for (int i = 0; i < 8; i++) t[i] = new uint[256];
        for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; t[0][i] = c; }
        for (int i = 0; i < 256; i++) for (int k = 1; k < 8; k++) t[k][i] = (t[k - 1][i] >> 8) ^ t[0][t[k - 1][i] & 0xFF];
        return t;
    }
    // crc: 0 to start with, or what it was so far
    public static uint Crc(uint crc, byte[] d, int off, int len) {
        uint c = ~crc; uint[] a = T[0], b = T[1], e = T[2], f = T[3], g = T[4], h = T[5], i = T[6], j = T[7]; int p = off, end = off + len;
        while (end - p >= 8) {
            uint x = c ^ BitConverter.ToUInt32(d, p), y = BitConverter.ToUInt32(d, p + 4);
            c = j[x & 0xFF] ^ i[(x >> 8) & 0xFF] ^ h[(x >> 16) & 0xFF] ^ g[x >> 24] ^ f[y & 0xFF] ^ e[(y >> 8) & 0xFF] ^ b[(y >> 16) & 0xFF] ^ a[y >> 24];
            p += 8;
        }
        while (p < end) c = a[(c ^ d[p++]) & 0xFF] ^ (c >> 8);
        return ~c;
    }
    static void Full(Stream s, byte[] b, int n) { int got = 0, r; while (got < n) { r = s.Read(b, got, n - got); if (r <= 0) throw new InvalidDataException("the file ends too early"); got += r; } }
    static ParallelOptions Few(int n) { return new ParallelOptions { MaxDegreeOfParallelism = Math.Max(1, Math.Min(n, Environment.ProcessorCount)) }; }

    public static ColdJob Sums(string[] files) {
        var j = new ColdJob { Crcs = new uint[files.Length] };
        return j.Run(() => Parallel.For(0, files.Length, Few(4), i => {
            var b = new byte[1 << 20]; uint c = 0; int n;
            using (var f = new FileStream(files[i], FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 4096, FileOptions.SequentialScan))
                while ((n = f.Read(b, 0, b.Length)) > 0) { c = Crc(c, b, 0, n); Interlocked.Add(ref Done, n); }
            j.Crcs[i] = c;
        }));
    }

    // ---- reading
    static bool Sig(byte[] b, int p, uint sig) { return p >= 0 && p + 4 <= b.Length && BitConverter.ToUInt32(b, p) == sig; }
    public static ColdTable Read(string path) { using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) return Read(f, path); }
    static ColdTable Read(Stream f, string path) {
        long size = f.Length; int tail = (int)Math.Min(size, 65557); var t = new byte[tail];
        f.Seek(size - tail, SeekOrigin.Begin); Full(f, t, tail);
        for (int e = tail - 22; e >= 0; e--) {
            if (!Sig(t, e, 0x06054B50) || e + 22 + BitConverter.ToUInt16(t, e + 20) != tail) continue;
            long end = size - tail + e, count = BitConverter.ToUInt16(t, e + 10), len = BitConverter.ToUInt32(t, e + 12), at = BitConverter.ToUInt32(t, e + 16), stop = end;
            if (e >= 20 && Sig(t, e - 20, 0x07064B50)) {   // more than 4 GB, or more than 65535 files
                long at64 = BitConverter.ToInt64(t, e - 12); var z = new byte[56];
                if (at64 < 0 || at64 + 56 > size) break;
                f.Seek(at64, SeekOrigin.Begin); Full(f, z, 56);
                if (!Sig(z, 0, 0x06064B50)) break;
                count = BitConverter.ToInt64(z, 32); len = BitConverter.ToInt64(z, 40); at = BitConverter.ToInt64(z, 48); stop = at64;
            }
            if (at < 0 || len < 0 || len > int.MaxValue || at + len != stop) break;   // (not where it says: cut off, or something else is in front of it)
            var r = new ColdTable { Start = at, Raw = new byte[len], Comment = new byte[tail - e - 22] };
            Array.Copy(t, e + 22, r.Comment, 0, r.Comment.Length);
            f.Seek(at, SeekOrigin.Begin); Full(f, r.Raw, (int)len);
            int p = 0; var b = r.Raw; var old = Encoding.GetEncoding(437);
            while (p < b.Length) {
                if (p + 46 > b.Length || !Sig(b, p, 0x02014B50)) throw new InvalidDataException(path + ": its table of contents is damaged");
                int nl = BitConverter.ToUInt16(b, p + 28), xl = BitConverter.ToUInt16(b, p + 30), cl = BitConverter.ToUInt16(b, p + 32);
                var c = new ColdFile { Flags = BitConverter.ToUInt16(b, p + 8), Method = BitConverter.ToUInt16(b, p + 10), Crc = BitConverter.ToUInt32(b, p + 16),
                    Packed = BitConverter.ToUInt32(b, p + 20), Size = BitConverter.ToUInt32(b, p + 24), At = BitConverter.ToUInt32(b, p + 42) };
                c.Name = ((c.Flags & 0x800) != 0 ? Encoding.UTF8 : old).GetString(b, p + 46, nl).Replace('\\', '/');
                for (int x = p + 46 + nl, xe = x + xl; x + 4 <= xe; x += 4 + BitConverter.ToUInt16(b, x + 2)) {
                    if (BitConverter.ToUInt16(b, x) != 1) continue;
                    int q = x + 4;
                    if (c.Size == Max32) { c.Size = BitConverter.ToInt64(b, q); q += 8; }
                    if (c.Packed == Max32) { c.Packed = BitConverter.ToInt64(b, q); q += 8; }
                    if (c.At == Max32) c.At = BitConverter.ToInt64(b, q);
                    break;
                }
                r.Files.Add(c); p += 46 + nl + xl + cl;
            }
            if (r.Files.Count != count) throw new InvalidDataException(path + ": its table of contents is damaged");
            return r;
        }
        throw new InvalidDataException(path + " can't be read as a zip archive");
    }

    class Part : Stream {   // a piece of a file
        readonly Stream s; long left; public Part(Stream s, long n) { this.s = s; left = n; }
        public override int Read(byte[] b, int o, int n) { if (left <= 0) return 0; int r = s.Read(b, o, (int)Math.Min(n, left)); left -= r; return r; }
        public override bool CanRead { get { return true; } } public override bool CanSeek { get { return false; } } public override bool CanWrite { get { return false; } }
        public override long Length { get { throw new NotSupportedException(); } } public override long Position { get { throw new NotSupportedException(); } set { throw new NotSupportedException(); } }
        public override void Flush() { } public override long Seek(long a, SeekOrigin b) { throw new NotSupportedException(); }
        public override void SetLength(long a) { throw new NotSupportedException(); } public override void Write(byte[] a, int b, int c) { throw new NotSupportedException(); }
    }
    static bool Same(string path, ColdFile c) {
        using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 1 << 16)) {
            var h = new byte[30]; f.Seek(c.At, SeekOrigin.Begin); Full(f, h, 30);
            if (!Sig(h, 0, 0x04034B50)) return false;
            f.Seek(BitConverter.ToUInt16(h, 26) + BitConverter.ToUInt16(h, 28), SeekOrigin.Current);
            Stream s = new Part(f, c.Packed);
            if (c.Method == 8) s = new DeflateStream(s, CompressionMode.Decompress); else if (c.Method != 0) throw new InvalidDataException("packed in a way this can't read (" + c.Method + ")");
            var b = new byte[1 << 20]; uint crc = 0; long size = 0; int n;
            while ((n = s.Read(b, 0, b.Length)) > 0) { crc = Crc(crc, b, 0, n); size += n; Interlocked.Add(ref Done, n); }
            return crc == c.Crc && size == c.Size;
        }
    }
    // Reads files back to their end, against their checksums: the names of those that are not right
    public static ColdJob Check(string path, ColdFile[] files) {
        var j = new ColdJob();
        return j.Run(() => Parallel.For(0, files.Length, Few(8), i => {
            bool ok; try { ok = Same(path, files[i]); } catch (InvalidDataException) { ok = false; } catch (IOException) { ok = false; }
            if (!ok) lock (j.Bad) j.Bad.Add(files[i].Name);
        }));
    }

    // ---- writing
    static void Dos(string file, out ushort time, out ushort date) {
        DateTime d = file == null ? DateTime.Now : File.GetLastWriteTime(file);
        if (d.Year < 1980) d = new DateTime(1980, 1, 1); if (d.Year > 2107) d = new DateTime(2107, 12, 31, 23, 59, 58);
        time = (ushort)(d.Hour << 11 | d.Minute << 5 | d.Second / 2); date = (ushort)((d.Year - 1980) << 9 | d.Month << 5 | d.Day);
    }
    class Head { public byte[] Name; public ushort Time, Date; public ColdFile F; public bool Wide; }
    static Head Make(string name, string file) {
        var h = new Head { Name = Encoding.UTF8.GetBytes(name), F = new ColdFile { Name = name } };
        if (h.Name.Length > 65535) throw new InvalidDataException(name + ": its name is too long for a zip");
        if (h.Name.Length != name.Length) h.F.Flags = 0x800;
        Dos(file, out h.Time, out h.Date); return h;
    }
    static byte[] Local(Head h) {
        var m = new MemoryStream(); var w = new BinaryWriter(m); var f = h.F;
        w.Write(0x04034B50u); w.Write((ushort)(h.Wide ? 45 : 20)); w.Write((ushort)f.Flags); w.Write((ushort)f.Method); w.Write(h.Time); w.Write(h.Date); w.Write(f.Crc);
        w.Write(h.Wide ? 0xFFFFFFFFu : (uint)f.Packed); w.Write(h.Wide ? 0xFFFFFFFFu : (uint)f.Size); w.Write((ushort)h.Name.Length); w.Write((ushort)(h.Wide ? 20 : 0)); w.Write(h.Name);
        if (h.Wide) { w.Write((ushort)1); w.Write((ushort)16); w.Write(f.Size); w.Write(f.Packed); }
        return m.ToArray();
    }
    static void Central(BinaryWriter w, Head h) {
        var f = h.F; bool a = f.Size >= Max32, b = f.Packed >= Max32, c = f.At >= Max32; int x = (a ? 8 : 0) + (b ? 8 : 0) + (c ? 8 : 0); ushort need = (ushort)(x > 0 || h.Wide ? 45 : 20);
        w.Write(0x02014B50u); w.Write(need); w.Write(need); w.Write((ushort)f.Flags); w.Write((ushort)f.Method); w.Write(h.Time); w.Write(h.Date); w.Write(f.Crc);
        w.Write(b ? 0xFFFFFFFFu : (uint)f.Packed); w.Write(a ? 0xFFFFFFFFu : (uint)f.Size); w.Write((ushort)h.Name.Length); w.Write((ushort)(x > 0 ? x + 4 : 0)); w.Write((ushort)0);
        w.Write((ushort)0); w.Write((ushort)0); w.Write(0x20u); w.Write(c ? 0xFFFFFFFFu : (uint)f.At); w.Write(h.Name);
        if (x > 0) { w.Write((ushort)1); w.Write((ushort)x); if (a) w.Write(f.Size); if (b) w.Write(f.Packed); if (c) w.Write(f.At); }
    }
    static byte[] Squeeze(byte[] d) {
        using (var m = new MemoryStream()) { using (var z = new DeflateStream(m, CompressionLevel.Optimal, true)) z.Write(d, 0, d.Length); return m.Length < d.Length ? m.ToArray() : null; }
    }
    class Counted : Stream {   // counts what is written
        readonly Stream s; public long N; public Counted(Stream s) { this.s = s; }
        public override void Write(byte[] b, int o, int n) { s.Write(b, o, n); N += n; }
        public override bool CanRead { get { return false; } } public override bool CanSeek { get { return false; } } public override bool CanWrite { get { return true; } }
        public override long Length { get { throw new NotSupportedException(); } } public override long Position { get { throw new NotSupportedException(); } set { throw new NotSupportedException(); } }
        public override void Flush() { s.Flush(); } public override long Seek(long a, SeekOrigin b) { throw new NotSupportedException(); }
        public override void SetLength(long a) { throw new NotSupportedException(); } public override int Read(byte[] a, int b, int c) { throw new NotSupportedException(); }
    }
    public static ColdJob Pack(string archive, string[] files, string[] names, bool[] plain, string[] noteNames, string[] notes) {
        return new ColdJob().Run(() => {
            bool old = File.Exists(archive); string target = old ? archive : archive + ".part"; bool ok = false;
            var table = new ColdTable { Raw = new byte[0], Comment = new byte[0] };
            if (old) { table = Read(archive); Save(archive, table.Start); }
            try {
                using (var f = new FileStream(target, old ? FileMode.Open : FileMode.Create, FileAccess.ReadWrite, FileShare.Read, 1 << 16)) {
                    f.Seek(table.Start, SeekOrigin.Begin);
                    var heads = new List<Head>(); int i = 0;
                    while (i < files.Length) {
                        if (new FileInfo(files[i]).Length > Big) { heads.Add(Stream1(f, files[i], names[i], plain[i])); i++; continue; }
                        int from = i, n = 0; long sum = 0;   // several at a time in memory, written in their order
                        for (; i < files.Length && n < 64; i++, n++) { long s = new FileInfo(files[i]).Length; if (s > Big || n > 0 && sum + s > 2 * Big) break; sum += s; }
                        var hs = new Head[n]; var ds = new byte[n][];
                        Parallel.For(0, n, Few(8), k => {
                            var h = Make(names[from + k], files[from + k]); var d = File.ReadAllBytes(files[from + k]);
                            h.F.Crc = Crc(0, d, 0, d.Length); h.F.Size = d.Length;
                            var z = plain[from + k] || d.Length == 0 ? null : Squeeze(d); h.F.Method = z == null ? 0 : 8; ds[k] = z ?? d; h.F.Packed = ds[k].Length; hs[k] = h;
                        });
                        for (int k = 0; k < n; k++) { Put(f, hs[k], ds[k]); heads.Add(hs[k]); ds[k] = null; Interlocked.Add(ref Done, hs[k].F.Size); }
                    }
                    for (int k = 0; k < notes.Length; k++) {
                        var h = Make(noteNames[k], null); var d = Encoding.UTF8.GetBytes(notes[k]); h.F.Crc = Crc(0, d, 0, d.Length); h.F.Size = h.F.Packed = d.Length;
                        Put(f, h, d); heads.Add(h);
                    }
                    long at = f.Position; f.Write(table.Raw, 0, table.Raw.Length);
                    var w = new BinaryWriter(f); foreach (var h in heads) Central(w, h);
                    w.Flush(); long len = f.Position - at, count = (long)table.Files.Count + heads.Count;
                    if (count >= 65535 || len >= Max32 || at >= Max32) {
                        long at64 = f.Position; w.Write(0x06064B50u); w.Write(44L); w.Write((ushort)45); w.Write((ushort)45); w.Write(0u); w.Write(0u); w.Write(count); w.Write(count); w.Write(len); w.Write(at);
                        w.Write(0x07064B50u); w.Write(0u); w.Write(at64); w.Write(1u);
                    }
                    ushort few = (ushort)Math.Min(count, 65535);
                    w.Write(0x06054B50u); w.Write((ushort)0); w.Write((ushort)0); w.Write(few); w.Write(few); w.Write((uint)Math.Min(len, Max32)); w.Write((uint)Math.Min(at, Max32));
                    w.Write((ushort)table.Comment.Length); w.Write(table.Comment); w.Flush();
                    f.SetLength(f.Position); f.Flush(true);
                }
                ok = true;
            } finally { if (!ok) { if (old) PutBack(archive); else if (File.Exists(target)) File.Delete(target); } }
            if (!old) File.Move(target, archive);
        });
    }
    static void Put(FileStream f, Head h, byte[] data) { h.F.At = f.Position; var l = Local(h); f.Write(l, 0, l.Length); f.Write(data, 0, data.Length); }
    static Head Stream1(FileStream f, string file, string name, bool plain) {   // a big file: straight into the zip
        var h = Make(name, file); h.Wide = true; h.F.Method = plain ? 0 : 8; h.F.At = f.Position;
        var l = Local(h); f.Write(l, 0, l.Length);
        var to = new Counted(f); var b = new byte[1 << 20]; int n;
        using (var src = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 4096, FileOptions.SequentialScan)) {
            Stream z = plain ? (Stream)to : new DeflateStream(to, CompressionLevel.Optimal, true);
            while ((n = src.Read(b, 0, b.Length)) > 0) { z.Write(b, 0, n); h.F.Crc = Crc(h.F.Crc, b, 0, n); h.F.Size += n; Interlocked.Add(ref Done, n); }
            if (!plain) z.Dispose();
        }
        h.F.Packed = to.N; long end = f.Position; f.Seek(h.F.At, SeekOrigin.Begin); l = Local(h); f.Write(l, 0, l.Length); f.Seek(end, SeekOrigin.Begin);
        return h;
    }

    // ---- undoing
    static void Save(string a, long at) {
        using (var f = new FileStream(a, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) using (var g = new FileStream(a + ".restore", FileMode.Create)) {
            g.Write(BitConverter.GetBytes(at), 0, 8); f.Seek(at, SeekOrigin.Begin); f.CopyTo(g); g.Flush(true);
        }
    }
    // A zip gets the table of contents it had before files were added: what was added is gone, the rest was never touched
    public static void PutBack(string a) {
        var b = File.ReadAllBytes(a + ".restore"); long at = b.Length > 8 ? BitConverter.ToInt64(b, 0) : -1;
        if (at < 0 || new FileInfo(a).Length < at) throw new InvalidDataException(a + " could not be put back as it was; " + a + ".restore is kept");
        using (var f = new FileStream(a, FileMode.Open, FileAccess.ReadWrite)) { f.Seek(at, SeekOrigin.Begin); f.Write(b, 8, b.Length - 8); f.SetLength(f.Position); f.Flush(true); }
        Read(a);
    }
    // True when a zip's table of contents names all it held before files were added. (A run stopped just after it stored a
    // game's own zip leaves a file that ends like a zip: that inner one's table is not the archive's.)
    public static bool Whole(string a) {
        try {
            var names = new HashSet<string>(); foreach (var c in Read(a).Files) names.Add(c.Name);
            var t = File.ReadAllBytes(a + ".restore"); int p = 8, n = 0;
            for (; Sig(t, p, 0x02014B50); n++) {
                int nl = BitConverter.ToUInt16(t, p + 28);
                if (!names.Contains(((BitConverter.ToUInt16(t, p + 8) & 0x800) != 0 ? Encoding.UTF8 : Encoding.GetEncoding(437)).GetString(t, p + 46, nl).Replace('\\', '/'))) return false;
                p += 46 + nl + BitConverter.ToUInt16(t, p + 30) + BitConverter.ToUInt16(t, p + 32);
            }
            return n > 0;
        } catch (InvalidDataException) { return false; } catch (IOException) { return false; }
    }

    // ---- a folder that leads to another one (removed again with Directory.Delete, which never touches what is in it)
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern SafeFileHandle CreateFile(string n, uint access, uint share, IntPtr sec, uint how, uint flags, IntPtr t);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool DeviceIoControl(SafeFileHandle h, uint code, byte[] b, int n, IntPtr o, int on, out int got, IntPtr ov);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateSymbolicLink(string link, string to, int flags);
    public static void Link(string link, string to) {
        to = to.Length > 3 ? to.TrimEnd('\\') : to;
        if (to.StartsWith("\\\\")) {   // (a network folder)
            if (!CreateSymbolicLink(link, to, 3)) throw new IOException("a 7z of a network folder needs Windows' Developer mode or an administrator; choose a zip instead");
            if (Directory.Exists(link)) return; throw new IOException(to + " could not be reached");
        }
        Directory.CreateDirectory(link);
        byte[] a = Encoding.Unicode.GetBytes("\\??\\" + to), s = Encoding.Unicode.GetBytes(to); var m = new MemoryStream(); var w = new BinaryWriter(m);
        w.Write(0xA0000003u); w.Write((ushort)(a.Length + s.Length + 12)); w.Write((ushort)0); w.Write((ushort)0); w.Write((ushort)a.Length); w.Write((ushort)(a.Length + 2)); w.Write((ushort)s.Length);
        w.Write(a); w.Write((ushort)0); w.Write(s); w.Write((ushort)0); var b = m.ToArray(); int got; bool ok; int err;
        using (var h = CreateFile(link, 0x40000000, 7, IntPtr.Zero, 3, 0x02200000, IntPtr.Zero)) { ok = !h.IsInvalid && DeviceIoControl(h, 0x900A4, b, b.Length, IntPtr.Zero, 0, out got, IntPtr.Zero); err = Marshal.GetLastWin32Error(); }
        if (!ok) { Directory.Delete(link); throw new IOException("no link to " + to + " could be made (error " + err + ")"); }
    }
}
'@
}
