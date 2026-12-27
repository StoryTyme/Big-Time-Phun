# Disc images: older ones turned into .cue/.bin, .cdi checked, PlayStation .pbp files read. The Python version (disc_images.py) is its
# twin. Loaded by Clean-Discs.ps1, and by the scripts that ask whether a .pbp is a PlayStation game.
if (-not ('DiscImage' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
public class DiscTrack { public int Number; public bool Audio; public int Size; public long Pregap; public long Start; public long Sectors; public string File; public Func<Stream> Open; }
// .nrg (Nero), .mds + .mdf (Alcohol 120%), .ccd + .img (CloneCD) and .pbp (PlayStation discs packed for the PSP) to a .cue with one .bin per track: the same as disc_images.py
public static class DiscImage {
    public static string Log;
    const int Chunk = 1 << 22;
    static ulong Be64(byte[] b, int o) { ulong v = 0; for (int i = 0; i < 8; i++) v = (v << 8) | b[o + i]; return v; }
    static uint Be32(byte[] b, int o) { return ((uint)b[o] << 24) | ((uint)b[o + 1] << 16) | ((uint)b[o + 2] << 8) | b[o + 3]; }
    static int ReadFull(Stream s, byte[] buf, int count) { int got = 0, n; while (got < count && (n = s.Read(buf, got, count - got)) > 0) got += n; return got; }
    static string Msf(long s) { return string.Format("{0:D2}:{1:D2}:{2:D2}", s / 4500, s / 75 % 60, s % 75); }

    public static string[] Companions(string path) {
        string ext = Path.GetExtension(path).ToLowerInvariant(), b = path.Substring(0, path.Length - Path.GetExtension(path).Length);
        string[] want = ext == ".mds" ? new[] { ".mdf" } : ext == ".ccd" ? new[] { ".img", ".sub" } : new string[0];
        var outp = new List<string>();
        foreach (var e in want) { if (File.Exists(b + e)) outp.Add(b + e); else if (File.Exists(b + e.ToUpperInvariant())) outp.Add(b + e.ToUpperInvariant()); }
        return outp.ToArray();
    }

    // .cdi (DiscJuggler) of a Dreamcast game: checked, never converted (the same as disc_images.py)
    public class CdiTrack { public int Session; public int Size; public long Pregap; public long Sectors; public long Start; }
    static readonly byte[] CdiMark = { 0, 0, 1, 0, 0, 0, 255, 255, 255, 255, 0, 0, 1, 0, 0, 0, 255, 255, 255, 255 };
    static uint Le32(byte[] b, int o) { if (o < 0 || o + 4 > b.Length) throw new IndexOutOfRangeException(); return BitConverter.ToUInt32(b, o); }
    static int Le16(byte[] b, int o) { if (o < 0 || o + 2 > b.Length) throw new IndexOutOfRangeException(); return BitConverter.ToUInt16(b, o); }

    public static List<CdiTrack> CdiTracks(string path) {
        var tracks = new List<CdiTrack>();
        using (var f = File.OpenRead(path)) {
            long size = f.Length;
            if (size < 16) throw new IOException("the track list is missing");
            var tail = new byte[8]; f.Seek(-8, SeekOrigin.End); ReadFull(f, tail, 8);
            uint version = Le32(tail, 0); long where = Le32(tail, 4);
            if (version != 0x80000004 && version != 0x80000005 && version != 0x80000006) throw new IOException("the track list at its end is missing");
            long at = version == 0x80000006 ? size - where : where;   // (3.5 counts from the end)
            if (at <= 0 || at >= size - 8) throw new IOException("the track list is not where it should be");
            f.Seek(at, SeekOrigin.Begin);
            var d = new byte[(int)Math.Min(1 << 20, size - at)]; ReadFull(f, d, d.Length);
            long start = 0; int p = 2;
            try {
                int sessions = Le16(d, 0);
                for (int session = 1; session <= sessions; session++) {
                    int count = Le16(d, p); p += 2;
                    for (int n = 0; n < count; n++) {
                        p += Le32(d, p) != 0 ? 12 : 4;
                        for (int i = 0; i < 20; i++) if (d[p + i] != CdiMark[i]) throw new IOException("the track list is damaged");
                        p += 24; p += 1 + d[p] + 19;
                        p += Le32(d, p) == 0x80000000 ? 12 : 4; p += 2;
                        long pregap = Le32(d, p), length = Le32(d, p + 4);
                        p += 8 + 6 + 4 + 12 + 4;   // (6 unknown, the mode, 12 unknown, the disc address)
                        long total = Le32(d, p); p += 4 + 16;
                        uint kind = Le32(d, p); p += 4 + 29;
                        if (version != 0x80000004) { p += 5; p += 4 + (Le32(d, p) == 0xFFFFFFFF ? 78 : 0); }
                        if (kind > 4) throw new IOException("the track list is damaged");
                        int bytes = new[] { 2048, 2336, 2352, 2368, 2448 }[kind];
                        long sectors = Math.Max(total, pregap + length);
                        tracks.Add(new CdiTrack { Session = session, Size = bytes, Pregap = pregap, Sectors = sectors, Start = start });
                        start += sectors * bytes;
                    }
                    p += version == 0x80000004 ? 12 : 13;
                }
            } catch (IndexOutOfRangeException) { throw new IOException("the track list is damaged"); }
            if (tracks.Count == 0) throw new IOException("no tracks in it");
            if (start > at) throw new IOException("it is cut short (tracks are missing)");
        }
        return tracks;
    }

    // Why a .cdi can't be used as a Dreamcast game, or "" when it is a whole Dreamcast disc
    public static string CdiProblem(string path) {
        List<CdiTrack> tracks;
        try { tracks = CdiTracks(path); } catch (IOException e) { return "not a whole .cdi: " + e.Message; }
        using (var f = File.OpenRead(path)) {
            for (int i = tracks.Count - 1; i >= 0; i--) {   // (the game is in the last session)
                f.Seek(tracks[i].Start + tracks[i].Pregap * tracks[i].Size, SeekOrigin.Begin);
                var b = new byte[64]; int n = ReadFull(f, b, 64);
                if (Encoding.ASCII.GetString(b, 0, n).Contains("SEGA SEGAKATANA")) return "";
            }
        }
        return "not a Dreamcast disc";
    }

    public static List<DiscTrack> Nrg(string path) {
        var chunks = new Dictionary<string, List<byte[]>>();
        bool v2; long off;
        using (var f = File.OpenRead(path)) {
            long size = f.Length; var tail = new byte[12];
            f.Seek(-12, SeekOrigin.End); ReadFull(f, tail, 12);
            if (Encoding.ASCII.GetString(tail, 0, 4) == "NER5") { v2 = true; off = (long)Be64(tail, 4); }
            else if (Encoding.ASCII.GetString(tail, 4, 4) == "NERO") { v2 = false; off = Be32(tail, 8); }
            else throw new IOException("not a Nero image (no NERO/NER5 footer)");
            if (off <= 0 || off >= size) throw new IOException("damaged Nero image (bad footer)");
            f.Seek(off, SeekOrigin.Begin);
            var head = new byte[8];
            while (f.Position < size) {
                if (ReadFull(f, head, 8) < 8) break;
                string id = Encoding.ASCII.GetString(head, 0, 4); int ln = (int)Be32(head, 4);
                var data = new byte[ln]; ReadFull(f, data, ln);
                if (!chunks.ContainsKey(id)) chunks[id] = new List<byte[]>();
                chunks[id].Add(data);
                if (id == "END!") break;
            }
        }
        if (chunks.ContainsKey("SINF") && chunks["SINF"].Count > 1) throw new IOException("a multi-session Nero image (not a game disc)");
        var tracks = new List<DiscTrack>();
        int q = v2 ? 8 : 4;
        string daoId = v2 ? "DAOX" : "DAOI";
        if (chunks.ContainsKey(daoId)) {
            byte[] d = chunks[daoId][0];
            int entry = 12 + 2 + 1 + 3 + 3 * q;
            var ctl = new Dictionary<int, int>();
            byte[] cue = chunks.ContainsKey("CUEX") ? chunks["CUEX"][0] : chunks.ContainsKey("CUES") ? chunks["CUES"][0] : new byte[0];
            for (int i = 0; i + 7 < cue.Length; i += 8) {
                int tno = v2 ? cue[i + 1] : (cue[i + 1] >> 4) * 10 + (cue[i + 1] & 15);
                if (tno > 0 && tno < 100) ctl[tno] = cue[i];
            }
            int first = d[20];
            for (int i = 0; i < (d.Length - 22) / entry; i++) {
                int r = 22 + entry * i;
                int ss = (d[r + 12] << 8) | d[r + 13], mode = d[r + 14];
                long i0 = v2 ? (long)Be64(d, r + 18) : Be32(d, r + 18), i1 = v2 ? (long)Be64(d, r + 26) : Be32(d, r + 22), end = v2 ? (long)Be64(d, r + 34) : Be32(d, r + 26);
                int num = first + i;
                bool audio;
                if (Array.IndexOf(new[] { 0x00, 0x02, 0x03, 0x05, 0x06, 0x07, 0x0F, 0x10, 0x11 }, mode) >= 0) audio = mode == 0x07 || mode == 0x10;
                else audio = ctl.ContainsKey(num) && (ctl[num] & 0x40) == 0;
                tracks.Add(new DiscTrack { Number = num, Audio = audio, Size = ss, Pregap = (i1 - i0) / ss, Start = i0, Sectors = (end - i0) / ss, File = path });
            }
        } else {
            string etnId = v2 ? "ETN2" : "ETNF";
            if (!chunks.ContainsKey(etnId)) throw new IOException("a Nero image without a track list this tool reads");
            byte[] d = chunks[etnId][0];
            int entry = 2 * q + 12;
            for (int i = 0; i < d.Length / entry; i++) {
                int r = entry * i;
                long start = v2 ? (long)Be64(d, r) : Be32(d, r), ln = v2 ? (long)Be64(d, r + 8) : Be32(d, r + 4);
                int mode = (int)Be32(d, r + 2 * q);
                int ss = mode == 0 ? 2048 : mode == 3 ? 2336 : (mode == 6 || mode == 7) ? 2352 : (mode == 16 || mode == 17) ? 2448 : 0;
                if (ss == 0) throw new IOException("a Nero track mode this tool does not know (" + mode + ")");
                tracks.Add(new DiscTrack { Number = i + 1, Audio = mode == 7 || mode == 16, Size = ss, Pregap = 0, Start = start, Sectors = ln / ss, File = path });
            }
        }
        foreach (var t in tracks) if (t.Size != 2048 && t.Size != 2336 && t.Size != 2352 && t.Size != 2448) throw new IOException("track " + t.Number + ": " + t.Size + "-byte sectors are not supported");
        if (tracks.Count > 0 && tracks[0].Pregap > 0) { var t = tracks[0]; t.Start += t.Pregap * t.Size; t.Sectors -= t.Pregap; t.Pregap = 0; }
        return tracks;
    }

    public static List<DiscTrack> Mds(string path) {
        byte[] d = File.ReadAllBytes(path);
        if (d.Length < 16 || Encoding.ASCII.GetString(d, 0, 16) != "MEDIA DESCRIPTOR") throw new IOException("not an Alcohol 120% descriptor (.mds)");
        int sessions = BitConverter.ToUInt16(d, 0x14); int off = (int)BitConverter.ToUInt32(d, 0x50);
        if (sessions != 1) throw new IOException("a multi-session Alcohol image (not a game disc)");
        string[] mdf = Companions(path);
        if (mdf.Length == 0) throw new IOException(Path.GetFileName(path) + ": its .mdf is missing");
        int blocks = d[off + 10]; int toff = (int)BitConverter.ToUInt32(d, off + 20);
        var tracks = new List<DiscTrack>();
        for (int i = 0; i < blocks; i++) {
            int b = toff + 80 * i;
            int mode = d[b], point = d[b + 4];
            if (point == 0 || point >= 0xA0) continue;
            int extra = (int)BitConverter.ToUInt32(d, b + 12); int ss = BitConverter.ToUInt16(d, b + 16);
            long startOff = (long)BitConverter.ToUInt64(d, b + 40);
            long pregap = extra != 0 ? BitConverter.ToUInt32(d, extra) : 0;
            tracks.Add(new DiscTrack { Number = point, Audio = (mode & 0x0F) == 9, Size = ss, Pregap = pregap, Start = startOff, Sectors = 0, File = mdf[0] });
        }
        tracks.Sort((x, y) => x.Number.CompareTo(y.Number));
        for (int n = 0; n < tracks.Count; n++) {
            var t = tracks[n];
            if (n > 0 && t.Pregap > 0) t.Start -= t.Pregap * t.Size;
            else if (n == 0) t.Pregap = 0;
        }
        long total = new FileInfo(mdf[0]).Length;
        for (int n = 0; n < tracks.Count; n++) {
            long nxt = n + 1 < tracks.Count ? tracks[n + 1].Start : total;
            tracks[n].Sectors = (nxt - tracks[n].Start) / tracks[n].Size;
        }
        return tracks;
    }

    public static List<DiscTrack> Ccd(string path) {
        string text = File.ReadAllText(path, Encoding.GetEncoding(28591));
        string img = null;
        foreach (var c in Companions(path)) if (c.ToLowerInvariant().EndsWith(".img")) { img = c; break; }
        if (img == null) throw new IOException(Path.GetFileName(path) + ": its .img is missing");
        var found = new List<long[]>();
        var opts = RegexOptions.Multiline | RegexOptions.Singleline | RegexOptions.IgnoreCase;
        foreach (Match m in Regex.Matches(text, @"^\[TRACK\s+(\d+)\]\s*$(.*?)(?=^\[|\z)", opts)) {
            string body = m.Groups[2].Value;
            var mm = Regex.Match(body, @"^MODE\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase);
            int mode = mm.Success ? int.Parse(mm.Groups[1].Value) : 0;
            var i0 = Regex.Match(body, @"^INDEX\s+0\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase);
            long i1 = long.Parse(Regex.Match(body, @"^INDEX\s+1\s*=\s*(\d+)", RegexOptions.Multiline | RegexOptions.IgnoreCase).Groups[1].Value);
            found.Add(new[] { long.Parse(m.Groups[1].Value), mode == 0 ? 1 : 0, i0.Success ? long.Parse(i0.Groups[1].Value) : i1, i1 });
        }
        if (found.Count == 0) throw new IOException("no tracks in the .ccd");
        long sectors = new FileInfo(img).Length / 2352;
        var tracks = new List<DiscTrack>();
        for (int n = 0; n < found.Count; n++) {
            long begin = n == 0 ? found[n][3] : found[n][2];
            long end = n + 1 < found.Count ? found[n + 1][2] : sectors;
            tracks.Add(new DiscTrack { Number = (int)found[n][0], Audio = found[n][1] == 1, Size = 2352, Pregap = found[n][3] - begin, Start = begin * 2352, Sectors = end - begin, File = img });
        }
        return tracks;
    }

    // ------------------------------------------------------------------ .pbp: PlayStation discs packed for the PSP
    // A .pbp is a header with the places of eight parts; PARAM.SFO (the title) is the first, DATA.PSAR the last. For a
    // PlayStation game that one starts with PSISOIMG0000 (one disc) or PSTITLEIMG000000 (several: their places at 0x200).
    // Of each disc: its ID at 0x400, its track list at 0x800, separately stored music at 0xC00, the places of its pieces
    // (16 raw sectors each, deflated or as they are) at 0x4000, the pieces from 0x100000.
    const int PbpPiece = 16 * 2352;
    const string PbpEncrypted = "bought from Sony's store: it is encrypted for one console";
    const string PbpAudio = "its CD music is stored apart, in Sony's own compressed format, so the disc's tracks can't be made again";
    const string PbpPacked = "packed in Sony's own format (only .pbp files packed the usual way are read)";
    public class PbpHead { public string Title = ""; public long[] Discs; }

    static string SfoTitle(byte[] d) {
        try {
            if (d.Length < 20 || d[0] != 0 || Encoding.ASCII.GetString(d, 1, 3) != "PSF") return "";
            int keys = (int)Le32(d, 8), data = (int)Le32(d, 12), n = (int)Math.Min(Le32(d, 16), 64);
            for (int i = 0; i < n; i++) {
                int r = 20 + 16 * i, k = keys + Le16(d, r), kind = Le16(d, r + 2), size = (int)Le32(d, r + 4), at = data + (int)Le32(d, r + 12);
                int e = Array.IndexOf(d, (byte)0, k);
                if ((kind != 0x0204 && kind != 0x0004) || e < 0 || Encoding.ASCII.GetString(d, k, e - k) != "TITLE" || at < 0 || at >= d.Length) continue;
                return Encoding.UTF8.GetString(d, at, Math.Min(size, d.Length - at)).Split('\0')[0].Trim();
            }
        } catch (IndexOutOfRangeException) { } catch (ArgumentException) { }
        return "";
    }

    // What a .pbp says about itself, from an open file or a stream that only reads forward. IOException says why it is not a
    // PlayStation game this tool reads.
    public static PbpHead PbpInfo(Stream f) {
        long at = 0;
        Func<int, byte[]> take = n => {
            var b = new byte[n]; if (ReadFull(f, b, n) < n) throw new IOException("damaged .pbp (it ends early)");
            at += n; return b;
        };
        Action<long> skipTo = where => { while (at < where) take((int)Math.Min(1 << 20, where - at)); };
        var head = take(40);
        if (head[0] != 0 || Encoding.ASCII.GetString(head, 1, 3) != "PBP") throw new IOException("not a .pbp");
        long p0 = Le32(head, 8), p1 = Le32(head, 12), psar = Le32(head, 36);
        if (!(40 <= p0 && p0 <= p1 && p1 <= psar)) throw new IOException("damaged .pbp (bad header)");
        skipTo(p0);
        var info = new PbpHead { Title = SfoTitle(take((int)Math.Min(p1 - p0, 1 << 16))) };
        skipTo(psar);
        byte[] magic = new byte[0x400];
        if (ReadFull(f, magic, 0x400) < 0x400) throw new IOException("a PSP program, not a PlayStation game");
        at += 0x400;
        var discs = new List<long> { 0 };
        if (Encoding.ASCII.GetString(magic, 0, 16) == "PSTITLEIMG000000") {
            discs.Clear();
            for (int i = 0; i < 5; i++) { long x = Le32(magic, 0x200 + 4 * i); if (x != 0) discs.Add(x); }
            if (discs.Count == 0) throw new IOException(PbpEncrypted);
            skipTo(psar + discs[0]); magic = take(0x400);
        }
        if (Encoding.ASCII.GetString(magic, 0, 12) != "PSISOIMG0000") throw new IOException("a PSP program, not a PlayStation game");
        var first = take(16);
        if (first[0] == 0 && Encoding.ASCII.GetString(first, 1, 3) == "PGD") throw new IOException(PbpEncrypted);
        for (int i = 0; i < discs.Count; i++) discs[i] += psar;
        info.Discs = discs.ToArray();
        return info;
    }
    public static PbpHead PbpFile(string path) { using (var f = File.OpenRead(path)) return PbpInfo(f); }

    // Why a .pbp can't be used as a PlayStation game, or ""
    public static string PbpProblem(string path) {
        try {
            int n = PbpFile(path).Discs.Length;
            for (int disc = 1; disc <= n; disc++) Pbp(path, disc);
        } catch (IOException e) { return e.Message; } catch (UnauthorizedAccessException e) { return "unreadable: " + e.Message; }
        return "";
    }

    // One disc of a .pbp, read as if it were its .bin
    class PbpDisc : Stream {
        readonly FileStream f; readonly long at; public readonly byte[] Head; readonly List<uint[]> pieces = new List<uint[]>();
        long pos; int last = -1; byte[] piece;
        public PbpDisc(string path, int disc) {
            f = File.OpenRead(path);
            try {
                var starts = PbpInfo(f).Discs;
                if (disc < 1 || disc > starts.Length) throw new IOException("no disc " + disc + " in it");
                at = starts[disc - 1]; f.Seek(at, SeekOrigin.Begin);
                Head = new byte[0x4000]; ReadFull(f, Head, Head.Length);
                var table = new byte[0x100000 - 0x4000]; int got = ReadFull(f, table, table.Length);
                if (Head[0x400] == 0 && Encoding.ASCII.GetString(Head, 0x401, 3) == "PGD") throw new IOException(PbpEncrypted);
                for (int i = 0; i + 31 < got; i += 32) {
                    uint where = Le32(table, i), size = (uint)Le16(table, i + 4);
                    if (size == 0) break;
                    if (size > PbpPiece) throw new IOException("damaged .pbp (bad list of pieces)");
                    pieces.Add(new[] { where, size });
                }
                if (pieces.Count == 0) throw new IOException("damaged .pbp (no list of pieces)");
            } catch { f.Dispose(); throw; }
        }
        public int Count { get { return pieces.Count; } }
        public byte[] Piece(int n) {
            if (last != n) {
                long where = pieces[n][0]; int size = (int)pieces[n][1];
                f.Seek(at + 0x100000 + where, SeekOrigin.Begin);
                var b = new byte[size]; if (ReadFull(f, b, size) < size) throw new IOException("the .pbp ends early");
                if (size < PbpPiece) {
                    var o = new byte[PbpPiece]; int got;
                    try { using (var z = new System.IO.Compression.DeflateStream(new MemoryStream(b), System.IO.Compression.CompressionMode.Decompress)) got = ReadFull(z, o, PbpPiece); }
                    catch (InvalidDataException) { throw new IOException(n == 0 ? PbpPacked : "damaged .pbp (a piece can't be unpacked)"); }
                    if (got < PbpPiece) {
                        if (n < pieces.Count - 1) throw new IOException(n == 0 ? PbpPacked : "damaged .pbp (a piece is too short)");
                        Array.Resize(ref o, got);
                    }
                    b = o;
                }
                last = n; piece = b;
            }
            return piece;
        }
        public override int Read(byte[] buffer, int offset, int count) {
            if (count <= 0 || pos / PbpPiece >= pieces.Count) return 0;
            var b = Piece((int)(pos / PbpPiece)); int skip = (int)(pos % PbpPiece), n = Math.Min(count, b.Length - skip);
            if (n <= 0) return 0;
            Array.Copy(b, skip, buffer, offset, n); pos += n; return n;
        }
        public override long Seek(long offset, SeekOrigin origin) { pos = offset; return pos; }   // (from the start only)
        protected override void Dispose(bool disposing) { if (disposing) f.Dispose(); base.Dispose(disposing); }
        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return (long)pieces.Count * PbpPiece; } }
        public override long Position { get { return pos; } set { pos = value; } }
        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int offset, int count) { throw new NotSupportedException(); }
    }
    static long PbpMsf(byte[] b, int o) { return Bcd(b[o]) * 4500 + Bcd(b[o + 1]) * 75 + Bcd(b[o + 2]); }
    static int Bcd(byte x) { return (x >> 4) * 10 + (x & 15); }

    public static List<DiscTrack> Pbp(string path, int disc) {
        using (var d = new PbpDisc(path, disc)) {
            d.Piece(0);   // (says it when its packing is not one this tool reads)
            var toc = new Dictionary<int, int>(); var h = d.Head;
            for (int i = 0x800; i < 0x800 + 1020; i += 10) {
                bool any = false; for (int j = 0; j < 10; j++) any |= h[i + j] != 0;
                if (!any) break;
                if (!toc.ContainsKey(h[i + 2])) toc[h[i + 2]] = i;
            }
            var numbers = new List<int>();
            foreach (int x in toc.Keys) if (x >= 1 && x <= 0x99) numbers.Add(Bcd((byte)x));
            numbers.Sort();
            bool whole = numbers.Count > 0; for (int i = 0; i < numbers.Count; i++) whole &= numbers[i] == i + 1;
            if (!whole) numbers = new List<int> { 1 };   // (no track list: one data track)
            Func<int, int> entry = n => toc[n / 10 * 16 + n % 10];
            long lead = toc.ContainsKey(1) ? PbpMsf(h, entry(1) + 7) : 150; if (lead != 0) lead = 150;
            Func<int, bool> audio = n => n > 1 && (h[entry(n)] & 0x40) == 0;
            var starts = new List<long> { 0 };
            for (int i = 1; i < numbers.Count; i++) starts.Add(PbpMsf(h, entry(numbers[i]) + 7) - lead);
            long stored = (long)(d.Count - 1) * 16 + d.Piece(d.Count - 1).Length / 2352;
            if ((Le32(h, 0xC00) != 0 && numbers.Count > 1) || starts[starts.Count - 1] >= stored) throw new IOException(PbpAudio);
            for (int i = 1; i < starts.Count; i++) if (starts[i] <= starts[i - 1]) throw new IOException("damaged .pbp (bad track list)");
            // Where the disc ends: the track list's end, when it fits the last piece (some programs leave it wrong)
            long end = toc.ContainsKey(0xA2) ? PbpMsf(h, toc[0xA2] + 7) - lead : 0;
            if (!(stored - 16 < end && end <= stored)) end = stored;
            Func<long, int, byte[]> sector = (n, size) => { var b = new byte[size]; d.Seek(n * 2352, SeekOrigin.Begin); int got = ReadFull(d, b, size); if (got < size) Array.Resize(ref b, got); return b; };
            if (!audio(numbers[numbers.Count - 1]))   // the filling up of the last piece: a data track's sectors are never empty
                while (end > stored - 16 && end > 1 && Array.TrueForAll(sector(end - 1, 2352), x => x == 0)) end--;
            var tracks = new List<DiscTrack>();
            for (int i = 0; i < numbers.Count; i++) {
                int n = numbers[i]; long gap = 0;
                if (i > 0) {
                    // The list has no pregaps: 2 seconds, unless the data track before it shows where it ends
                    gap = Math.Min(150, starts[i] - starts[i - 1] - 1);
                    if (audio(n) && !audio(numbers[i - 1]))
                        for (int back = 1; back < Math.Min(600, starts[i] - starts[i - 1]); back++) {
                            var s = sector(starts[i] - back, 12);
                            bool sync = s.Length == 12 && s[0] == 0 && s[11] == 0; for (int j = 1; sync && j < 11; j++) sync = s[j] == 255;
                            if (sync) { gap = back - 1; break; }
                        }
                }
                tracks.Add(new DiscTrack { Number = n, Audio = audio(n), Size = 2352, Pregap = gap, Start = (starts[i] - gap) * 2352, File = path, Open = () => new PbpDisc(path, disc) });
            }
            for (int i = 0; i < tracks.Count; i++) tracks[i].Sectors = ((i + 1 < tracks.Count ? tracks[i + 1].Start : end * 2352) - tracks[i].Start) / 2352;
            return tracks;
        }
    }

    static Stream OpenTrack(DiscTrack t) { return t.Open != null ? t.Open() : File.OpenRead(t.File); }

    // "crc:size" of each track as Convert writes it, to find the disc in Redump
    public static string[] Checksums(string path, int disc) {
        var outp = new List<string>(); var buf = new byte[2352 * 1600];
        foreach (var t in Tracks(path, disc)) {
            uint c = 0xFFFFFFFF; long left = t.Sectors * t.Size;
            using (var f = OpenTrack(t)) {
                f.Seek(t.Start, SeekOrigin.Begin);
                while (left > 0) {
                    int got = ReadFull(f, buf, (int)Math.Min(left, buf.Length));
                    if (got == 0) throw new IOException(Path.GetFileName(path) + " ends early (track " + t.Number + ")");
                    c = CrcOf(c, buf, got); left -= got;
                }
            }
            outp.Add((c ^ 0xFFFFFFFF).ToString("x8") + ":" + t.Sectors * t.Size);
        }
        return outp.ToArray();
    }
    static uint[] crcTable;
    static uint CrcOf(uint c, byte[] b, int n) {
        if (crcTable == null) {
            var t = new uint[8 * 256];
            for (uint i = 0; i < 256; i++) { uint x = i; for (int k = 0; k < 8; k++) x = (x & 1) != 0 ? (x >> 1) ^ 0xEDB88320 : x >> 1; t[i] = x; }
            for (int i = 0; i < 256; i++) for (int k = 1; k < 8; k++) t[k * 256 + i] = (t[(k - 1) * 256 + i] >> 8) ^ t[t[(k - 1) * 256 + i] & 255];
            crcTable = t;
        }
        var q = crcTable; int p = 0;
        for (; p + 8 <= n; p += 8) {
            uint a = c ^ (uint)(b[p] | b[p + 1] << 8 | b[p + 2] << 16 | b[p + 3] << 24);
            c = q[1792 + (a & 255)] ^ q[1536 + (a >> 8 & 255)] ^ q[1280 + (a >> 16 & 255)] ^ q[1024 + (a >> 24)] ^ q[768 + b[p + 4]] ^ q[512 + b[p + 5]] ^ q[256 + b[p + 6]] ^ q[b[p + 7]];
        }
        for (; p < n; p++) c = (c >> 8) ^ q[(c ^ b[p]) & 255];
        return c;
    }

    public static List<DiscTrack> Tracks(string path, int disc) {
        switch (Path.GetExtension(path).ToLowerInvariant()) {
            case ".nrg": return Nrg(path);
            case ".mds": return Mds(path);
            case ".ccd": return Ccd(path);
            case ".pbp": return Pbp(path, disc);
        }
        throw new IOException("not a disc image this tool converts");
    }

    static long Rough(byte[] b, int len) {
        long sum = 1; int prev = 0; bool have = false;
        for (int i = 0; i + 1 < len; i += 4) {
            int v = (short)(b[i] | (b[i + 1] << 8));
            if (have) sum += Math.Abs(v - prev);
            prev = v; have = true;
        }
        return sum;
    }

    static bool Swapped(DiscTrack t) {
        byte[] b;
        using (var f = OpenTrack(t)) {
            f.Seek(t.Start + (long)t.Size * Math.Min(t.Sectors / 2, 3000), SeekOrigin.Begin);
            var raw = new byte[t.Size * 100]; int got = ReadFull(f, raw, raw.Length);
            if (t.Size == 2448) {
                var ms = new MemoryStream();
                for (int i = 0; i < got; i += 2448) ms.Write(raw, i, Math.Min(2352, got - i));
                b = ms.ToArray();
            } else { b = new byte[got]; Array.Copy(raw, b, got); }
        }
        int len = b.Length / 4 * 4;
        if (len < 4000) return false;
        var sw = new byte[len];
        for (int i = 0; i + 1 < len; i += 2) { sw[i] = b[i + 1]; sw[i + 1] = b[i]; }
        return Rough(sw, len) * 2 < Rough(b, len);
    }

    public static string Convert(string path, string dest, string bas, int disc) {
        Log = null;
        var tracks = Tracks(path, disc);
        if (tracks.Count == 0) throw new IOException("no tracks found");
        bool? swap = null;
        var lines = new List<string>();
        foreach (var t in tracks) {
            string name = tracks.Count == 1 ? bas + ".bin" : string.Format("{0} (Track {1:D2}).bin", bas, t.Number);
            var head = new byte[16]; int hn;
            using (var f = OpenTrack(t)) { f.Seek(t.Start + t.Pregap * t.Size, SeekOrigin.Begin); hn = ReadFull(f, head, 16); }
            string mode; int keep;
            if (t.Audio) { mode = "AUDIO"; keep = 2352; }
            else {
                keep = (t.Size == 2352 || t.Size == 2448) ? 2352 : t.Size;
                mode = keep == 2048 ? "MODE1/2048" : keep == 2336 ? "MODE2/2336" : (hn > 15 && head[15] == 2 ? "MODE2/2352" : "MODE1/2352");
            }
            if (t.Audio && swap == null) { swap = Swapped(t); if (swap == true) Log = Path.GetFileName(path) + ": CD audio is byte-swapped; putting it right"; }
            string outp = Path.Combine(dest, name);
            using (var src = OpenTrack(t))
            using (var dst = new FileStream(outp + ".part", FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20)) {
                src.Seek(t.Start, SeekOrigin.Begin);
                long left = t.Sectors * t.Size;
                int per = Math.Max(1, Chunk / t.Size);
                var buf = new byte[per * t.Size];
                var outBuf = new byte[per * t.Size];
                while (left > 0) {
                    int want = (int)Math.Min(left, (long)per * t.Size);
                    int got = ReadFull(src, buf, want);
                    if (got == 0) throw new IOException(Path.GetFileName(t.File) + " ends early (track " + t.Number + ")");
                    left -= got;
                    byte[] w = buf; int wn = got;
                    if (t.Size != keep) {
                        wn = 0;
                        for (int i = 0; i < got; i += t.Size) { int c = Math.Min(keep, got - i); Array.Copy(buf, i, outBuf, wn, c); wn += c; }
                        w = outBuf;
                    }
                    if (t.Audio && swap == true) { for (int i = 0; i + 1 < wn; i += 2) { byte x = w[i]; w[i] = w[i + 1]; w[i + 1] = x; } }
                    dst.Write(w, 0, wn);
                }
            }
            if (File.Exists(outp)) File.Delete(outp);
            File.Move(outp + ".part", outp);
            lines.Add("FILE \"" + name + "\" BINARY");
            lines.Add(string.Format("  TRACK {0:D2} {1}", t.Number, mode));
            if (t.Pregap > 0) lines.Add("    INDEX 00 00:00:00");
            lines.Add("    INDEX 01 " + Msf(t.Pregap));
        }
        string cueName = bas + ".cue";
        File.WriteAllText(Path.Combine(dest, cueName), string.Join("\r\n", lines) + "\r\n", new UTF8Encoding(false));
        return cueName;
    }
}
'@
}

# True for a .pbp that holds a PlayStation game (the PSP's own programs are .pbp files too)
function Test-Ps1Pbp ([string]$Path) {
    try { $null = [DiscImage]::PbpFile($Path); return $true }
    catch { return $_.Exception.GetBaseException().Message.StartsWith('bought') }   # (the step that adds games says why it can't be used)
}
# Why the first .pbp in an archive (its files: Name) is not a PlayStation game this tool reads, or '' (its start is read, no more)
function Get-PackedPbpProblem ([string]$Path, [string]$Name) {
    try {
        if ($Path -match '\.zip$') {
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $z = [IO.Compression.ZipFile]::OpenRead($Path)
            try {
                $e = @($z.Entries | Where-Object { $_.FullName.Replace('\', '/') -eq $Name.Replace('\', '/') })[0]
                if ($e) { $s = $e.Open(); try { $null = [DiscImage]::PbpInfo($s) } finally { $s.Dispose() } }
            } finally { $z.Dispose() }
        } else {
            $psi = New-Object Diagnostics.ProcessStartInfo $SevenZip, "x `"$Path`" -so -bso0 -bsp0 -- `"$Name`""
            $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true; $psi.RedirectStandardOutput = $true
            $p = [Diagnostics.Process]::Start($psi)
            try { $null = [DiscImage]::PbpInfo($p.StandardOutput.BaseStream) } finally { try { if (-not $p.HasExited) { $p.Kill() } } catch { }; $p.Dispose() }
        }
    } catch { $x = $_.Exception.GetBaseException(); if ($x.GetType() -eq [IO.IOException]) { return $x.Message } }
    return ''
}
