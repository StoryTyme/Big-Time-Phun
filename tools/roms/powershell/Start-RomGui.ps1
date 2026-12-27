#Requires -PSEdition Desktop

<#
.SYNOPSIS
    A window for the ROM tools: pick the folders to scan, the target for the
    finished collection, every rule and step with check boxes, then Plan or Run.

.DESCRIPTION
    The window shows the picture in tools\roms\assets\kc_1.jpg (any image of
    that name works; the window takes its shape) with the menu beside it.

    To open it without a terminal: double-click Start-RomGui.cmd, or run this
    script once with -CreateShortcut for a desktop shortcut.

    A front end for Update-Collection.ps1 (and Remove-Collection.ps1 for
    wiping). Everything it does can also be done by running the scripts
    yourself; the Log tab shows the exact command it runs.

    Collection tab
      Sources to scan   Folders of games of any systems, in any layout. They
                        are sorted into <first folder>\_rom-workspace (hard
                        links to your files, no extra space) and remembered as
                        sources (Sort-Sources.ps1).
      Target            Where the finished collection goes. If it already holds
                        a collection made by these scripts it is added to;
                        otherwise a new one is built there.
      What a run does   Build, homebrew, cover art, missing lists.
      Systems           Which systems to do.
    Rules tab           Every -Drop switch and your -KeepTitle exceptions,
                        as check boxes.
    Regions tab         Tick the regions you want and order them: the first is
                        preferred, and left out of names (-RegionOrder).
    Add games tab       What each system is missing, your acquired-games
                        folder, and ROM hacks.
    Devices tab         Copies the collection to a handheld's card or an
                        emulator's folder, now or at the end of every run.
    Top games tab       A separate collection of the best-rated games.
    Servers tab         Your own servers, and hosting for your own devices.
    Settings tab        Temporary folder, game sets folder, zipping, game
                        databases, updates.
    Log tab             The output of the run.

    Plan     Dry run: shows what would happen, changes nothing.
    Run      Does it. First asks whether to check for updates (git pull in the
             folder you opened the tools from); if that fails, the log says why
             and the run carries on.
    Stop     Stops the run.
    Wipe     Removes the collection in the target, only what these scripts
             made (Remove-Collection.ps1), after showing what would go and
             asking you.

    Your choices are saved in tools\roms\gui-settings.json for next time.

.PARAMETER CreateShortcut
    Put a shortcut to the window on your desktop (with Kid's face as its
    icon, assets\kc_1.ico, made from the poster if missing), then exit.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1
    Open the window. (Or double-click Start-RomGui.cmd.)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1 -CreateShortcut
    Add a desktop shortcut that opens the window.
#>
param([switch]$CreateShortcut)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
. "$PSScriptRoot\ExportRules.ps1"
. "$PSScriptRoot\Received.ps1"
. "$PSScriptRoot\Board.ps1"
. "$PSScriptRoot\KeyNote.ps1"
. "$PSScriptRoot\Portable.ps1"
. "$PSScriptRoot\Reach.ps1"
. "$PSScriptRoot\RewindWindow.ps1"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
# Opened from the shortcut or Start-RomGui.cmd there is no console: show a problem in a box
if (-not $CreateShortcut -and -not $env:ROMGUI_SNAPSHOT) {
    trap { [void][Windows.Forms.MessageBox]::Show("The window could not open:`n`n$($_.Exception.Message)`n`n(at line $($_.InvocationInfo.ScriptLineNumber) of Start-RomGui.ps1)", "Kid-Boffo's ROM Utilities", 'OK', 'Error'); exit 1 }
}

# -CreateShortcut: the icon (Kid's face from the poster) and a desktop shortcut
if ($CreateShortcut) {
    $ico = Join-Path $ToolsRoot 'assets\kc_1.ico'
    if (-not (Test-Path -LiteralPath $ico)) {
        $img = [Drawing.Image]::FromFile((Join-Path $ToolsRoot 'assets\kc_1.jpg'))
        $face = New-Object Drawing.Rectangle(285, 505, 210, 210)   # Kid, in the 793x1200 poster
        $pngs = foreach ($size in 256, 48, 32, 16) {
            $b = New-Object Drawing.Bitmap($size, $size); $g = [Drawing.Graphics]::FromImage($b)
            $g.InterpolationMode = 'HighQualityBicubic'; $g.PixelOffsetMode = 'HighQuality'
            $g.DrawImage($img, (New-Object Drawing.Rectangle(0, 0, $size, $size)), $face, 'Pixel'); $g.Dispose()
            $ms = New-Object IO.MemoryStream; $b.Save($ms, [Drawing.Imaging.ImageFormat]::Png); $b.Dispose()
            ,@($size, $ms.ToArray())
        }
        $img.Dispose()
        # an .ico file: a header, one entry per size, then the PNG pictures
        $fs = [IO.File]::Create($ico); $w = New-Object IO.BinaryWriter($fs)
        $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$pngs.Count)
        $offset = 6 + 16 * $pngs.Count
        foreach ($p in $pngs) {
            $dim = if ($p[0] -ge 256) { 0 } else { $p[0] }
            $w.Write([byte]$dim); $w.Write([byte]$dim); $w.Write([byte]0); $w.Write([byte]0)
            $w.Write([uint16]1); $w.Write([uint16]32); $w.Write([uint32]$p[1].Length); $w.Write([uint32]$offset)
            $offset += $p[1].Length
        }
        foreach ($p in $pngs) { $w.Write([byte[]]$p[1]) }
        $w.Close()
    }
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "Kid-Boffo's ROM Utilities.lnk"
    $sc = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    # (conhost --headless: a console that never gets a window; powershell.exe alone shows one for a moment)
    $sc.TargetPath = "$env:SystemRoot\System32\conhost.exe"
    $sc.Arguments = "--headless `"$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe`" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`""
    $sc.WorkingDirectory = $PSScriptRoot; $sc.IconLocation = "$ico,0"
    $sc.Description = "Kid-Boffo's ROM Utilities: build and update your ROM collection"
    $sc.Save()
    Write-Host "Shortcut added: $lnk" -ForegroundColor Green
    exit 0
}

if (-not ('RomGuiRunner' -as [type])) {
    Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing, System.Core -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Collections.Concurrent;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Net;
using System.Net.Sockets;
using System.Threading.Tasks;
using System.Windows.Forms;
public class RomGuiRunner {
    public Process P;
    public bool Guard;   // the program stops by itself when this window goes away, or when End is called (Host-Collection.ps1 -StdinGuard)
    public ConcurrentQueue<string> Lines = new ConcurrentQueue<string>();
    public void Start(string exe, string args) {
        P = new Process();
        P.StartInfo = new ProcessStartInfo(exe, args);
        P.StartInfo.UseShellExecute = false;
        P.StartInfo.RedirectStandardOutput = true;
        P.StartInfo.RedirectStandardError = true;
        P.StartInfo.RedirectStandardInput = Guard;
        P.StartInfo.CreateNoWindow = true;
        P.OutputDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue(e.Data); };
        P.ErrorDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue(e.Data); };
        P.Start();
        P.BeginOutputReadLine();
        P.BeginErrorReadLine();
    }
    public bool Running { get { return P != null && !P.HasExited; } }
    public int ExitCode { get { return (P != null && P.HasExited) ? P.ExitCode : -1; } }
    public void End(int wait) {   // lets a guarded program stop in its own time; ends it when it does not
        if (!Running) return;
        try { P.StandardInput.Close(); } catch (Exception) { }
        if (!P.WaitForExit(wait)) Kill();
    }
    [System.Runtime.InteropServices.DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode, EntryPoint = "SendMessageW")] static extern IntPtr SendText(IntPtr h, int m, IntPtr w, string l);
    public static void Hint(IntPtr h, string text) { SendText(h, 0x1501, (IntPtr)1, text); }   // the grey text of an empty box
    public static int TopLine(IntPtr h) { return (int)SendMessage(h, 0xCE, IntPtr.Zero, IntPtr.Zero); }   // the first line a text box shows
    public static void ScrollLines(IntPtr h, int n) { SendMessage(h, 0xB6, IntPtr.Zero, (IntPtr)n); }
    public static void Redraw(IntPtr h, bool on) { SendMessage(h, 0x0B, (IntPtr)(on ? 1 : 0), IntPtr.Zero); }
    public void EndLater(int wait) { System.Threading.Tasks.Task.Run(() => End(wait)); }   // the same, without waiting for it here
    public void Kill() {
        if (!Running) return;
        Process k = Process.Start(new ProcessStartInfo("taskkill", "/T /F /PID " + P.Id) { CreateNoWindow = true, UseShellExecute = false });
        k.WaitForExit();
    }
}
// The gems: green and full when online, red and hollow when offline, grey when not known (the twins of gems.py)
public static class RomGem {
    static readonly string[][] Colors = { new[] { "#727b9e", "#2a3150", "#3a4368", "#222842" }, new[] { "#e0605a", "#3a2430", "#5a2f3a", "#2c1c28" }, new[] { "#1f9d57", "#3ccf7a", "#b4f7cf", "#239a58" } };
    public static void Draw(Graphics g, int x, int y, int state) {   // 1 online, 0 offline, -1 not known
        string[] c = Colors[state + 1];
        SmoothingMode was = g.SmoothingMode; g.SmoothingMode = SmoothingMode.AntiAlias;
        Fill(g, c[1], x, y, 3, 0, 9, 0, 12, 4, 6, 10, 0, 4); Fill(g, c[2], x, y, 3, 0, 9, 0, 12, 4, 0, 4); Fill(g, c[3], x, y, 8, 4, 12, 4, 6, 10);
        using (Pen p = new Pen(ColorTranslator.FromHtml(c[0]))) g.DrawPolygon(p, Points(x, y, 3, 0, 9, 0, 12, 4, 6, 10, 0, 4));
        g.SmoothingMode = was;
    }
    static Point[] Points(int x, int y, params int[] a) { Point[] p = new Point[a.Length / 2]; for (int i = 0; i < p.Length; i++) p[i] = new Point(x + a[2 * i], y + a[2 * i + 1]); return p; }
    static void Fill(Graphics g, string color, int x, int y, params int[] a) { using (SolidBrush b = new SolidBrush(ColorTranslator.FromHtml(color))) g.FillPolygon(b, Points(x, y, a)); }
}
// A list with a gem before each line
public class RomGemList : ListBox {
    int[] gems = new int[0];
    public Color Picked = Color.FromArgb(58, 66, 98), Faint = Color.FromArgb(160, 168, 195);
    public bool FaintOffline;   // names of what is not online in grey
    public bool[] Heads = new bool[0]; public Color HeadColor;   // lines in a colour of their own
    public RomGemList() { DrawMode = DrawMode.OwnerDrawFixed; ItemHeight = 17; IntegralHeight = false; HorizontalScrollbar = true; }
    public int[] Gems { get { return gems; } set {
        int w = 0; foreach (object o in Items) w = Math.Max(w, TextRenderer.MeasureText(o.ToString(), Font).Width + 22);
        bool wider = w != HorizontalExtent; if (wider) HorizontalExtent = w;
        if (wider || !System.Linq.Enumerable.SequenceEqual(gems, value)) { gems = value; Invalidate(); }
    } }
    protected override void OnDrawItem(DrawItemEventArgs e) {
        if (e.Index < 0 || e.Index >= Items.Count) return;
        int s = e.Index < gems.Length ? gems[e.Index] : -1;
        using (SolidBrush b = new SolidBrush((e.State & DrawItemState.Selected) != 0 ? Picked : BackColor)) e.Graphics.FillRectangle(b, e.Bounds);
        RomGem.Draw(e.Graphics, e.Bounds.X + 4, e.Bounds.Y + (e.Bounds.Height - 11) / 2, s);
        TextRenderer.DrawText(e.Graphics, Items[e.Index].ToString(), Font, new Point(e.Bounds.X + 20, e.Bounds.Y + 1), e.Index < Heads.Length && Heads[e.Index] ? HeadColor : FaintOffline && s != 1 ? Faint : ForeColor, TextFormatFlags.NoPrefix);
    }
}
// Names with their gems in a row (two rows at most), or a line of text when there are none
public class RomGemStrip : Control {
    string[] names = new string[0]; int[] gems = new int[0]; string text = "";
    public Color Faint = Color.FromArgb(160, 168, 195);
    public RomGemStrip() { DoubleBuffered = true; }
    public int Count { get { return names.Length; } }
    public string Said { get { return names.Length == 0 ? text : string.Join(", ", System.Linq.Enumerable.Select(names, (n, i) => n + "=" + gems[i])); } }
    public void Show(string[] n, int[] g, string t) {
        string was = Said; names = n; gems = g; text = t; Cursor = n.Length > 0 ? Cursors.Hand : Cursors.Default;
        if (Said != was) Invalidate();
    }
    protected override void OnPaint(PaintEventArgs e) {
        TextFormatFlags f = TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding;
        if (names.Length == 0) { TextRenderer.DrawText(e.Graphics, text, Font, new Rectangle(3, 0, Width - 6, Height), Faint, f | TextFormatFlags.WordBreak); return; }
        int row = Font.Height + 1, x = 3, y = 0;
        for (int i = 0; i < names.Length; i++) {
            int left = names.Length - i; string n = names[i].Length <= 28 ? names[i] : names[i].Substring(0, 27) + "\u2026";
            int wide = 17 + TextRenderer.MeasureText(e.Graphics, n, Font, Size.Empty, f).Width + 14; bool last = y + 2 * row > Height;
            if (x > 3 && x + wide + (last && left > 1 ? 60 : 0) > Width) {
                if (last) { TextRenderer.DrawText(e.Graphics, "+" + left + " more", Font, new Point(x, y), Faint, f); return; }
                x = 3; y += row;
            }
            RomGem.Draw(e.Graphics, x, y + (row - 11) / 2, gems[i]);
            TextRenderer.DrawText(e.Graphics, n, Font, new Point(x + 17, y), gems[i] == 1 ? ForeColor : Faint, f); x += wide;
        }
    }
}
// A small turning arc: there while something works
public class RomSpinner : Control {
    readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 60 }; int angle = 270;
    public RomSpinner() { DoubleBuffered = true; Size = new Size(14, 14); base.Visible = false; timer.Tick += (s, e) => { angle = (angle + 24) % 360; Invalidate(); }; }
    public bool On { get { return timer.Enabled; } set { if (value == timer.Enabled) return; timer.Enabled = value; Visible = value; if (value) BringToFront(); } }
    protected override void OnPaint(PaintEventArgs e) {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias; Rectangle r = new Rectangle(2, 2, 9, 9);
        using (Pen a = new Pen(Color.FromArgb(58, 66, 98), 2), b = new Pen(Color.FromArgb(214, 178, 106), 2)) { e.Graphics.DrawEllipse(a, r); e.Graphics.DrawArc(b, r, angle, 100); }
    }
    protected override void Dispose(bool d) { if (d) timer.Dispose(); base.Dispose(d); }
}
// Which servers answer, looked at in the background and remembered. Nothing is logged in to: a server only says hello
public static class RomWatch {
    static readonly ConcurrentDictionary<string, int> States = new ConcurrentDictionary<string, int>();
    public static readonly ConcurrentDictionary<string, DateTime> Asked = new ConcurrentDictionary<string, DateTime>();
    public static int State(string host, int port) { int s; return States.TryGetValue(host + ":" + port, out s) ? s : -1; }
    public static void Look(string host, int port, int every) {   // every: seconds; one asked lately is not asked again
        string k = host + ":" + port; DateTime at;
        if (Asked.TryGetValue(k, out at) && (DateTime.UtcNow - at).TotalSeconds < every) return;
        Asked[k] = DateTime.UtcNow;
        Task.Run(() => { States[k] = Answers(host, port, 4000) ? 1 : 0; });
    }
    public static bool Answers(string host, int port, int wait) {
        try {
            foreach (IPAddress a in Dns.GetHostAddresses(host)) {
                try {
                    using (TcpClient c = new TcpClient(a.AddressFamily)) {
                        IAsyncResult r = c.BeginConnect(a, port, null, null);
                        if (!r.AsyncWaitHandle.WaitOne(wait)) continue;
                        c.EndConnect(r); c.ReceiveTimeout = wait;
                        byte[] b = new byte[255]; int n = c.GetStream().Read(b, 0, 255);
                        if (System.Text.Encoding.ASCII.GetString(b, 0, n).Contains("SSH-")) return true;
                    }
                } catch (Exception) { }
            }
        } catch (Exception) { }
        return false;
    }
}
'@
}

$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$SettingsPath = Get-UserFile 'gui-settings.json'
$CoverPath = Join-Path $ToolsRoot 'assets\kc_1.jpg'
# The version of these tools, in tools/roms/VERSION (the Python tools read the same file)
function Get-VersionFile {
    $f = Join-Path $ToolsRoot 'VERSION'
    if (Test-Path -LiteralPath $f) { $v = @(Get-Content -LiteralPath $f -TotalCount 1); if ($v -and $v[0].Trim()) { return $v[0].Trim() } }
    return '0.0.0'
}
$script:ToolsVer = Get-VersionFile
$ReleasesUrl = 'https://github.com/StoryTyme/Big-Time-Phun/releases'
$ReleasesApi = 'https://api.github.com/repos/StoryTyme/Big-Time-Phun/releases?per_page=30'
$SystemList = [ordered]@{ NES = 'NES / Famicom'; SNES = 'Super Nintendo'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Genesis / Mega Drive / 32X'
    N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan (Color)'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; A5200 = 'Atari 5200'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'
    A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; VECTREX = 'Vectrex'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'
    C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket (Color)'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; SCD = 'Sega CD / Mega-CD'
    ARCADE = 'Arcade (FBNeo / MAME)' }
# shorter names for the Collection tab's four columns of systems
$SystemShort = @{ MD = 'Genesis / MD / 32X'; NGP = 'Neo Geo Pocket'; PSP = 'PSP'; ARCADE = 'Arcade'; WSC = 'WonderSwan'; GBA = 'GB Advance'; SCD = 'Sega CD' }
$SystemFolders = @{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; A5200 = 'Atari 5200'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; VECTREX = 'Vectrex'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; SCD = 'Sega CD'; ARCADE = 'Arcade' }
$CategorySwitches = [ordered]@{
    DropBoard = 'Board, card and casino games'; DropPuzzle = 'Puzzle games'; DropQuiz = 'Quiz and trivia games'
    DropRacing = 'Racing games (kart and combat racers stay)'; DropEducational = 'Learning games'
    DropSports = 'Sports games (arcade and character sports stay)'; DropHardware = 'Games that need extra hardware (light gun, Power Pad, R.O.B., mic...)'
    DropMultiPacks = 'Multi-game carts: when you have each game, and bootleg N-in-1s'
}
$OtherSwitches = [ordered]@{
    DropHacks = 'Fan hacks'; DropTranslations = 'Fan translations (keep the original game)'; DropPrototypes = 'Prototypes, betas, preproduction discs'
    DropUnlicensed = 'Unlicensed games'; DropHomebrew = 'Homebrew (also skips homebrew downloads)'
}

# ------------------------------------------------------------------ settings
$settings = @{}
if (Test-Path -LiteralPath $SettingsPath) {
    try { $o = Get-Content -LiteralPath $SettingsPath -Raw | ConvertFrom-Json; foreach ($p in $o.PSObject.Properties) { $settings[$p.Name] = $p.Value } } catch { }
}
foreach ($k in $PathSettings) {   # (on a drive that has another letter here)
    if ($settings[$k] -is [string]) { if ($settings[$k]) { $settings[$k] = @($settings[$k].Split(';') | ForEach-Object { $_.Trim() } | Where-Object { $_ } | ForEach-Object { Find-Again $_ }) -join '; ' } }
    elseif ($settings[$k]) { $settings[$k] = @($settings[$k] | Where-Object { $_ -is [string] } | ForEach-Object { Find-Again $_ }) }
}
function Get-Setting ([string]$Name, $Default) { if ($settings.ContainsKey($Name) -and $null -ne $settings[$Name]) { return $settings[$Name] } else { return $Default } }

# ------------------------------------------------------------------ colours (to match the poster)
$Theme = @{
    Back    = [Drawing.Color]::FromArgb(14, 17, 30)     # night sky
    Surface = [Drawing.Color]::FromArgb(22, 27, 45)
    Input   = [Drawing.Color]::FromArgb(30, 37, 60)
    Border  = [Drawing.Color]::FromArgb(58, 66, 98)
    Text    = [Drawing.Color]::FromArgb(232, 234, 242)
    Muted   = [Drawing.Color]::FromArgb(160, 168, 195)
    Gold    = [Drawing.Color]::FromArgb(214, 178, 106)  # the poster's frame
    Blue    = [Drawing.Color]::FromArgb(84, 180, 255)   # the title
    Info    = [Drawing.Color]::FromArgb(120, 196, 255)
    Good    = [Drawing.Color]::FromArgb(140, 220, 150)
    Danger  = [Drawing.Color]::FromArgb(255, 120, 110)
    Direct  = [Drawing.Color]::FromArgb(205, 160, 255)  # a direct message
}

# ------------------------------------------------------------------ window
$font = New-Object Drawing.Font('Segoe UI', 9)
$form = New-Object Windows.Forms.Form
$form.Text = "Kid-Boffo's ROM Utilities $script:ToolsVer"
$IconPath = Join-Path $ToolsRoot 'assets\kc_1.ico'   # made by -CreateShortcut
if (Test-Path -LiteralPath $IconPath) { $form.Icon = New-Object Drawing.Icon($IconPath) }
$form.Font = $font
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
# the picture keeps its own shape at the window's height; the menu sits beside it
$cover = if (Test-Path -LiteralPath $CoverPath) { [Drawing.Image]::FromFile($CoverPath) } else { $null }
$picWidth = if ($cover) { [int][Math]::Round(600 * $cover.Width / $cover.Height) } else { 396 }
# the picture you picked for the window (not in git); it keeps Kid's poster space, so the menu never moves
$CustomPicturePath = Get-UserFile 'custom-picture.png'
$script:customPicture = [bool](Get-Setting 'CustomPicture' $false)
$form.ClientSize = New-Object Drawing.Size(($picWidth + 574), 600)
$form.BackColor = [Drawing.Color]::FromArgb(24, 24, 32)
$tips = New-Object Windows.Forms.ToolTip
$tips.AutoPopDelay = 15000

# the cover, with the menu attached to its side
$pic = New-Object Windows.Forms.PictureBox
$pic.Location = New-Object Drawing.Point(0, 0)
$pic.Size = New-Object Drawing.Size($picWidth, 600)
$pic.SizeMode = 'Zoom'
$pic.BackColor = [Drawing.Color]::Black
$form.Controls.Add($pic)
# A picture read into memory, so its file is never locked; $null if it can't be read
function Read-Picture ([string]$Path) {
    try { $ms = New-Object IO.MemoryStream(, [IO.File]::ReadAllBytes($Path)); return [Drawing.Image]::FromStream($ms) } catch { return $null }
}
function Show-Picture {
    $img = $null
    if ($script:customPicture -and (Test-Path -LiteralPath $CustomPicturePath)) { $img = Read-Picture $CustomPicturePath }
    $old = $pic.Image
    $pic.Image = if ($img) { $img } else { $cover }
    if ($old -and $old -ne $cover -and $old -ne $pic.Image) { $old.Dispose() }
}
# Copies the picture to custom-picture.png (as PNG, no bigger than 2000 x 1200); $false if it can't be read
function Save-CustomPicture ([string]$Source) {
    $tmp = "$CustomPicturePath.new"
    try {
        $img = Read-Picture $Source
        if (-not $img) { return $false }
        $k = [Math]::Min(1.0, [Math]::Min(1200.0 / $img.Height, 2000.0 / $img.Width))
        $w = [Math]::Max(1, [int]($img.Width * $k)); $h = [Math]::Max(1, [int]($img.Height * $k))
        $bmp = New-Object Drawing.Bitmap($w, $h)
        $g = [Drawing.Graphics]::FromImage($bmp); $g.InterpolationMode = 'HighQualityBicubic'; $g.DrawImage($img, 0, 0, $w, $h); $g.Dispose()
        $bmp.Save($tmp, [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose(); $img.Dispose()
        Move-Item -LiteralPath $tmp -Destination $CustomPicturePath -Force
        return $true
    } catch {
        Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
        return $false
    }
}
Show-Picture

$panel = New-Object Windows.Forms.Panel
$panel.Location = New-Object Drawing.Point($picWidth, 0)
$panel.Size = New-Object Drawing.Size(574, 600)
$panel.BackColor = [Drawing.SystemColors]::Control
$form.Controls.Add($panel)

$title = New-Object Windows.Forms.Label
$title.Text = 'Kid-Boffo''s ROM Utilities'
$title.Font = New-Object Drawing.Font('Segoe UI', 13.5, [Drawing.FontStyle]::Bold)
$title.Location = New-Object Drawing.Point(12, 8); $title.AutoSize = $true
$panel.Controls.Add($title)

$tabs = New-Object Windows.Forms.TabControl
# inside a frame that clips the control's light border
$tabHost = New-Object Windows.Forms.Panel; $tabHost.Location = New-Object Drawing.Point(10, 78); $tabHost.Size = New-Object Drawing.Size(554, 438)
$tabs.Location = New-Object Drawing.Point(-4, -5); $tabs.Size = New-Object Drawing.Size(562, 448)
$tabs.Appearance = 'FlatButtons'; $tabs.ItemSize = New-Object Drawing.Size(0, 1); $tabs.SizeMode = 'Fixed'
$tabHost.Controls.Add($tabs); $panel.Controls.Add($tabHost)
function New-Tab ([string]$Text) { $t = New-Object Windows.Forms.TabPage; $t.Text = $Text; $t.Padding = New-Object Windows.Forms.Padding(8); $tabs.TabPages.Add($t); return $t }
function Add-Label ($Parent, [string]$Text, [int]$X, [int]$Y, [int]$W = 520, [switch]$Bold) {
    $l = New-Object Windows.Forms.Label; $l.Text = $Text; $l.Location = New-Object Drawing.Point($X, $Y); $l.Size = New-Object Drawing.Size($W, 18)
    if ($Bold) { $l.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold) }
    $Parent.Controls.Add($l); return $l
}
function Add-Button ($Parent, [string]$Text, [int]$X, [int]$Y, [int]$W = 90, [int]$H = 26) {
    $b = New-Object Windows.Forms.Button; $b.Text = $Text; $b.Location = New-Object Drawing.Point($X, $Y); $b.Size = New-Object Drawing.Size($W, $H); $Parent.Controls.Add($b); return $b
}
function Add-Check ($Parent, [string]$Text, [int]$X, [int]$Y, [bool]$Checked, [string]$Tip, [int]$W = 250) {
    $c = New-Object Windows.Forms.CheckBox; $c.Text = $Text; $c.Location = New-Object Drawing.Point($X, $Y); $c.Size = New-Object Drawing.Size($W, 22); $c.Checked = $Checked
    if ($Tip) { $tips.SetToolTip($c, $Tip) }
    $Parent.Controls.Add($c); return $c
}
function Select-Folder ([string]$Description, [string]$Start) {
    $d = New-Object Windows.Forms.FolderBrowserDialog; $d.Description = $Description; $d.ShowNewFolderButton = $true
    if ($Start -and (Test-Path -LiteralPath $Start)) { $d.SelectedPath = $Start }
    if ($d.ShowDialog($form) -eq 'OK') { return $d.SelectedPath } else { return $null }
}

# Makes a window whose parts have fixed places resizable (the twin of winfit.py). Nothing gets smaller than it was made. When
# the window grows, its tallest list or text box takes the height and what is below it moves down; in each row the widest
# box or text takes the width and what is right of it moves along.
function Enable-Resize ($F) {
    $edge = 40; $width = $F.ClientSize.Width; $height = $F.ClientSize.Height
    $parts = @(foreach ($c in $F.Controls) {
        $kind = $(if ($c -is [Windows.Forms.TextBox] -and -not $c.Multiline) { 'entry' } elseif ($c -is [Windows.Forms.TextBoxBase] -or $c -is [Windows.Forms.ListBox] -or $c -is [Windows.Forms.ListView] -or $c -is [Windows.Forms.DataGridView] -or $c -is [Windows.Forms.Panel]) { 'text' }
            elseif ($c -is [Windows.Forms.Label]) { 'label' } else { 'other' })
        [pscustomobject]@{ C = $c; Kind = $kind; X = $c.Left; Y = $c.Top; R = $c.Right; B = $c.Bottom; W = $c.Width; H = $c.Height }
    })
    $grow = @($parts | Where-Object { $_.Kind -eq 'text' -and $_.H -ge 80 } | Sort-Object H -Descending)[0]
    $low = ($parts | Measure-Object B -Maximum).Maximum
    $set = @(foreach ($p in $parts) {
        $down = $(if ($grow) { if ($p -eq $grow) { 'Top, Bottom' } elseif ($p.Y -ge $grow.B - 3) { 'Bottom' } else { 'Top' } }
            elseif ($p.Kind -eq 'other' -and $p.B -ge $low - 4 -and $low -gt $height - $edge -and $p.Y -gt 0) { 'Bottom' } else { 'Top' })   # (no list: the buttons at the bottom stay there)
        $row = @($parts | Where-Object { ([Math]::Min($p.B, $_.B) - [Math]::Max($p.Y, $_.Y)) -gt [Math]::Min($p.H, $_.H) / 2 } | Sort-Object X)
        $across = 'Left'
        if ($row.Count -and $row[-1].R -ge $width - $edge) {
            $can = @($row | Where-Object { $_.Kind -eq 'text' -or ($_.Kind -eq 'entry' -and $_.W -ge 100) })
            if (-not $can.Count) { $can = @($row | Where-Object { $_.Kind -eq 'label' -and $_.W -gt 200 }) }
            if ($can.Count) {
                $o = @($can | Sort-Object W -Descending)[0]
                $across = $(if ($p -eq $o) { 'Left, Right' } elseif ($p.X -ge $o.R - 2) { 'Right' } else { 'Left' })
            } elseif ($row[0].X -gt $width / 3) { $across = 'Right' }
            else {   # buttons at both ends: they part at the widest gap
                $gap = 20; $at = 0; for ($i = 1; $i -lt $row.Count; $i++) { $g = $row[$i].X - $row[$i - 1].R; if ($g -gt $gap) { $gap = $g; $at = $row[$i].X } }
                if ($at -and $p.X -ge $at) { $across = 'Right' }
            }
        }
        "$across, $down"
    })
    $F.FormBorderStyle = 'Sizable'; $F.MaximizeBox = $true; $F.ClientSize = New-Object Drawing.Size($width, $height); $F.MinimumSize = $F.Size
    for ($i = 0; $i -lt $parts.Count; $i++) { $parts[$i].C.Anchor = $set[$i] }
}

# ---- Collection tab
$pgColl = New-Tab 'Collection'
Add-Label $pgColl 'Sources to scan' 8 2 110 -Bold | Out-Null
Add-Label $pgColl 'Any systems, any layout. Grey: folders in your sources file.' 122 2 420 | Out-Null
# (its lines are drawn here: white for yours, grey for the sources file's, red for what isn't there)
$lstSrc = New-Object Windows.Forms.ListBox; $lstSrc.Location = New-Object Drawing.Point(8, 22); $lstSrc.Size = New-Object Drawing.Size(420, 88); $lstSrc.IntegralHeight = $false
$lstSrc.HorizontalScrollbar = $true; $lstSrc.DrawMode = 'OwnerDrawFixed'; $lstSrc.ItemHeight = 16
$script:sources = New-Object Collections.Generic.List[string]; $script:srcRows = @()
foreach ($s in @(Get-Setting 'Sources' @())) { if ($s) { $script:sources.Add([string]$s) } }
$pgColl.Controls.Add($lstSrc)
$lstSrc.Add_DrawItem({
    if ($_.Index -lt 0 -or $_.Index -ge $script:srcRows.Count) { return }
    $r = $script:srcRows[$_.Index]
    $brush = New-Object Drawing.SolidBrush($(if ($_.State -band [Windows.Forms.DrawItemState]::Selected) { $Theme.Border } else { $Theme.Input })); $_.Graphics.FillRectangle($brush, $_.Bounds); $brush.Dispose()
    [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $r.Text, $this.Font, (New-Object Drawing.Point($_.Bounds.X, $_.Bounds.Y)), $(if (-not $r.There) { $Theme.Danger } elseif ($r.System) { $Theme.Muted } else { $Theme.Text }), [Windows.Forms.TextFormatFlags]::NoPrefix)
})
# The folders to scan, then those in the sources file
function Update-Sources {
    $at = $lstSrc.SelectedIndex; $wide = 0
    $script:srcRows = @(foreach ($e in @($script:sources | ForEach-Object { [pscustomobject]@{ System = ''; Where = $_ } }) + @(Get-SourceList)) {
        $there = $e.Where.StartsWith('\\') -or (Test-Path -LiteralPath $e.Where)   # (a network folder can take long to answer)
        [pscustomobject]@{ System = $e.System; Where = $e.Where; There = $there; Text = "$(if ($e.System) { "$($e.System): " })$($e.Where)$(if (-not $there) { '   (not there now)' })" }
    })
    $lstSrc.BeginUpdate(); $lstSrc.Items.Clear()
    foreach ($r in $script:srcRows) { [void]$lstSrc.Items.Add($r.Text); $wide = [Math]::Max($wide, [Windows.Forms.TextRenderer]::MeasureText($r.Text, $lstSrc.Font).Width) }
    $lstSrc.HorizontalExtent = $wide; $lstSrc.EndUpdate()
    if ($at -ge 0 -and $at -lt $lstSrc.Items.Count) { $lstSrc.SelectedIndex = $at }
}
$btnAddSrc = Add-Button $pgColl 'Add folder...' 436 22 106 19
$btnDelSrc = Add-Button $pgColl 'Remove' 436 45 106 19
$btnSrcFile = Add-Button $pgColl 'Sources file...' 436 68 106 19
$btnReconnect = Add-Button $pgColl 'Reconnect' 436 91 106 19
$tips.SetToolTip($btnReconnect, "A folder sorted before, now somewhere else (another drive) or with a fresh copy of these tools?`nRecords its _rom-workspace again in seconds, without sorting it again (Sort-Sources.ps1 -Reconnect).`nUses the folder picked in the list, else asks for one.")
$tips.SetToolTip($lstSrc, "White: folders you add here. The first one gets a _rom-workspace folder with links to the sorted games.`nGrey: folders in your sources file, used by every run (red: not there now).`nAlso read: the known sets in your game sets folder (Settings tab) and your acquired folders (Add games tab).")

Add-Label $pgColl 'Target (the finished collection)' 8 115 -Bold | Out-Null
$txtTarget = New-Object Windows.Forms.TextBox; $txtTarget.Location = New-Object Drawing.Point(8, 134); $txtTarget.Size = New-Object Drawing.Size(420, 23)
$txtTarget.Text = Get-Setting 'Target' $CuratedRoot   # no default drive: empty until chosen
$pgColl.Controls.Add($txtTarget)
$btnTarget = Add-Button $pgColl 'Browse...' 436 132 106
$lblTarget = Add-Label $pgColl '' 8 159
$lblTarget.Size = New-Object Drawing.Size(534, 32)

Add-Label $pgColl 'What a run does' 8 191 200 -Bold | Out-Null
$btnRewind = Add-Button $pgColl "$([char]0x23EA) Rewind..." 436 190 106 19
$tips.SetToolTip($btnRewind, "A bad pull or a bad build? Take it back: the games it added go, the ones it deleted or`nreplaced return, and so do the reports and lists. Every run is recorded by itself.")
$script:oddBoxes += New-OddBox $pgColl 406 189
$savedSteps = @(Get-Setting 'Steps' @('Build', 'Homebrew', 'Art', 'Missing'))
$chkBuild = Add-Check $pgColl 'Build systems, add new games' 8 210 ($savedSteps -contains 'Build') 'Builds the systems not built yet and adds new games to the others (Clean-Roms / Clean-Discs).' 260
$chkHomebrew = Add-Check $pgColl 'Download free homebrew' 270 210 ($savedSteps -contains 'Homebrew') 'Games their authors share for free, from Homebrew Hub (GB, GBC, GBA, NES).' 272
$chkArt = Add-Check $pgColl 'Get cover art' 8 229 ($savedSteps -contains 'Art') 'Untick if your front end shows no box art, or to save space: none is downloaded, or copied to devices.' 260
$chkMissing = Add-Check $pgColl 'List missing games, add those marked X' 270 229 ($savedSteps -contains 'Missing') "Writes each system's missing-games list, and adds the games you marked (Find-MissingGames)." 272
foreach ($c in $chkBuild, $chkHomebrew, $chkArt, $chkMissing) { $c.Height = 19 }
Add-Label $pgColl 'Systems' 8 253 200 -Bold | Out-Null
# (four columns, as many rows as they need)
$pnlSys = New-Object Windows.Forms.Panel; $pnlSys.Location = New-Object Drawing.Point(8, 275); $pnlSys.Size = New-Object Drawing.Size(534, 160); $pnlSys.BorderStyle = 'FixedSingle'
$savedSys = @(Get-Setting 'Systems' @($SystemList.Keys)); $sysChecks = [ordered]@{}; $sysRows = [Math]::Ceiling($SystemList.Count / 4); $sysStep = [Math]::Min(19, [Math]::Floor(157 / $sysRows)); $i = 0
foreach ($k in $SystemList.Keys) {
    $sysChecks[$k] = Add-Check $pnlSys $(if ($SystemShort[$k]) { $SystemShort[$k] } else { $SystemList[$k] }) (4 + 132 * [Math]::Floor($i / $sysRows)) (1 + $sysStep * ($i % $sysRows)) ($savedSys -contains $k) $null 131
    $sysChecks[$k].Height = $sysStep - 1; $i++
}
$pgColl.Controls.Add($pnlSys)
$btnAll = Add-Button $pgColl 'All' 396 252 70 20
$btnNone = Add-Button $pgColl 'None' 472 252 70 20

# ---- Rules tab
$pgRules = New-Tab 'Rules'
Add-Label $pgRules 'Leave out these kinds of games (nothing is left out unless ticked)' 8 8 -Bold | Out-Null
$chkAll = Add-Check $pgRules 'All categories' 8 30 $false 'Ticks every category below, as -DropAll. Use the same choice on every run.' 300
$catChecks = [ordered]@{}; $y = 56
$savedSw = @(Get-Setting 'Switches' @('DropBoard', 'DropPuzzle', 'DropQuiz', 'DropRacing', 'DropEducational', 'DropSports', 'DropHardware', 'DropMultiPacks'))
foreach ($k in $CategorySwitches.Keys) { $catChecks[$k] = Add-Check $pgRules $CategorySwitches[$k] 24 $y ($savedSw -contains $k) "On the command line: -$k" 500; $y += 20 }
Add-Label $pgRules 'Also leave out' 8 ($y + 4) -Bold | Out-Null; $y += 26
$otherChecks = [ordered]@{}
foreach ($k in $OtherSwitches.Keys) { $otherChecks[$k] = Add-Check $pgRules $OtherSwitches[$k] 24 $y ($savedSw -contains $k) "On the command line: -$k" 500; $y += 20 }
# off unless ticked: deletes files from the collection
$chkDeleteLeftOut = Add-Check $pgRules 'Also delete left-out games already in the target (removes files)' 8 ($y + 6) ($savedSw -contains 'DeleteLeftOut') ("When these rules now leave out a game that is already in your collection (or a better`nversion is found), a run deletes it there (-DeleteLeftOut). Unticked, games already there are never deleted.`nRewind keeps what a run deletes, up to the space you give it.") 374
$script:oddBoxes += New-OddBox $pgRules 384 ($y + 8); $y += 40
Add-Label $pgRules 'Always keep these games (comma-separated; added to your exceptions file):' 8 $y | Out-Null
$txtKeep = New-Object Windows.Forms.TextBox; $txtKeep.Location = New-Object Drawing.Point(8, ($y + 20)); $txtKeep.Size = New-Object Drawing.Size(300, 23); $pgRules.Controls.Add($txtKeep)
$tips.SetToolTip($txtKeep, '-KeepTitle: whole words, case ignored. "Tetris" also keeps Tetris 2.')
$btnPickSkipped = Add-Button $pgRules 'Skipped games...' 314 ($y + 18) 116
$tips.SetToolTip($btnPickSkipped, 'See the games left out for their kind, search them, and tick the ones to keep after all (your exceptions).')
$btnKeepFile = Add-Button $pgRules 'Open file' 436 ($y + 18)
$tips.SetToolTip($btnKeepFile, "Open your exceptions file ($KeepTitleFile)")
$syncing = $false
$chkAll.Checked = @($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0
$chkAll.Add_CheckedChanged({ if ($script:syncing) { return }; $script:syncing = $true; foreach ($c in $catChecks.Values) { $c.Checked = $chkAll.Checked }; $script:syncing = $false })
foreach ($c in $catChecks.Values) { $c.Add_CheckedChanged({ if ($script:syncing) { return }; $script:syncing = $true; $chkAll.Checked = @($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0; $script:syncing = $false }) }

# ---- Regions tab
$pgRegions = New-Tab 'Regions'
Add-Label $pgRegions 'Which release to keep when a game has several' 8 8 -Bold | Out-Null
$l = Add-Label $pgRegions 'Tick the regions you want, best first (Up/Down to reorder). They move to the top. The first one is preferred and is not written in game names.' 8 26; $l.Size = New-Object Drawing.Size(520, 34)
$lstReg = New-Object Windows.Forms.CheckedListBox; $lstReg.Location = New-Object Drawing.Point(8, 62); $lstReg.Size = New-Object Drawing.Size(300, 350); $lstReg.CheckOnClick = $true
$savedOrder = @(Get-Setting 'RegionOrder' @('USA', 'Japan', 'Europe'))
foreach ($r in $savedOrder) { if ($KnownRegions -contains $r) { $i = $lstReg.Items.Add($r); $lstReg.SetItemChecked($i, $true) } }
foreach ($r in $KnownRegions) { if ($savedOrder -notcontains $r) { [void]$lstReg.Items.Add($r) } }
$pgRegions.Controls.Add($lstReg)
$btnUp = Add-Button $pgRegions 'Up' 318 62; $btnDown = Add-Button $pgRegions 'Down' 318 94; $btnRegReset = Add-Button $pgRegions 'Default' 318 140
Add-Label $pgRegions 'USA includes World and Canada; Europe (PAL) includes the European countries, but not Russia.' 318 180 220 | Out-Null
$pgRegions.Controls[$pgRegions.Controls.Count - 1].Size = New-Object Drawing.Size(220, 60)
$l = Add-Label $pgRegions 'Ticking says which release you prefer: a game that came out only elsewhere is still kept, unless you tick the box below the list.' 318 250 220; $l.Size = New-Object Drawing.Size(220, 80)
$chkOnlyRegions = Add-Check $pgRegions "Leave out games from regions I didn't tick" 8 416 ($savedSw -contains 'OnlyRegions') ("Unticked, a game that came out in none of your regions is still kept.`nYour exceptions, hacks and translations into English stay. " +
    "On the command line: -OnlyRegions.`nFor one device only: Systems and rules... on the Devices tab.") 400

# ---- Add games tab: the games you are missing, and the ones you got
$pgMiss = New-Tab 'Add games'
Add-Label $pgMiss 'Games your collection is missing' 8 8 -Bold | Out-Null
# one row per system; DataGridView, so the colours can be the window's own
$gridProgress = New-Object Windows.Forms.DataGridView
$gridProgress.Location = New-Object Drawing.Point(8, 30); $gridProgress.Size = New-Object Drawing.Size(534, 154)
$gridProgress.ReadOnly = $true; $gridProgress.AllowUserToAddRows = $false; $gridProgress.AllowUserToDeleteRows = $false; $gridProgress.AllowUserToResizeRows = $false
$gridProgress.AllowUserToResizeColumns = $false; $gridProgress.AllowUserToOrderColumns = $false; $gridProgress.RowHeadersVisible = $false; $gridProgress.MultiSelect = $false
$gridProgress.SelectionMode = 'FullRowSelect'; $gridProgress.BorderStyle = 'FixedSingle'; $gridProgress.CellBorderStyle = 'None'; $gridProgress.EnableHeadersVisualStyles = $false
$gridProgress.ColumnHeadersBorderStyle = 'None'; $gridProgress.ColumnHeadersHeightSizeMode = 'DisableResizing'; $gridProgress.ColumnHeadersHeight = 24
$gridProgress.RowTemplate.Height = 20; $gridProgress.ScrollBars = 'Vertical'; $gridProgress.TabStop = $false
$gridProgress.BackgroundColor = $Theme.Input; $gridProgress.GridColor = $Theme.Border
$gridProgress.DefaultCellStyle.BackColor = $Theme.Input; $gridProgress.DefaultCellStyle.ForeColor = $Theme.Text
$gridProgress.DefaultCellStyle.SelectionBackColor = $Theme.Input; $gridProgress.DefaultCellStyle.SelectionForeColor = $Theme.Text
$gridProgress.AlternatingRowsDefaultCellStyle.BackColor = $Theme.Surface; $gridProgress.AlternatingRowsDefaultCellStyle.SelectionBackColor = $Theme.Surface
$gridProgress.ColumnHeadersDefaultCellStyle.BackColor = $Theme.Surface; $gridProgress.ColumnHeadersDefaultCellStyle.ForeColor = $Theme.Gold
$gridProgress.ColumnHeadersDefaultCellStyle.SelectionBackColor = $Theme.Surface
$gridProgress.ColumnHeadersDefaultCellStyle.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold)
foreach ($c in @(@('System', 132, 'MiddleLeft'), @('Have', 54, 'MiddleRight'), @('Missing', 60, 'MiddleRight'), @('Gained', 58, 'MiddleRight'),
                 @('First list', 84, 'MiddleCenter'), @('Got', 44, 'MiddleRight'), @('Marked X', 80, 'MiddleRight'))) {
    $col = New-Object Windows.Forms.DataGridViewTextBoxColumn; $col.HeaderText = $c[0]; $col.Width = $c[1]; $col.SortMode = 'NotSortable'
    $col.DefaultCellStyle.Alignment = $c[2]; $col.HeaderCell.Style.Alignment = $c[2]; [void]$gridProgress.Columns.Add($col)
}
$gridProgress.Add_SelectionChanged({ $this.ClearSelection() })
$pgMiss.Controls.Add($gridProgress)
$lblProgress = Add-Label $pgMiss '' 8 188 534; $lblProgress.Height = 34
$btnPickMissing = Add-Button $pgMiss 'Choose games to add...' 8 226 170 28; $btnPickMissing.Tag = 'primary'
$tips.SetToolTip($btnPickMissing, 'See a system''s missing games, search them, and tick the ones to add from your acquired folders (the X in its list).')
$btnOpenLists = Add-Button $pgMiss 'Open a list as a file...' 186 226 160 28
Add-Label $pgMiss 'Add games you got' 8 270 -Bold | Out-Null
$l = Add-Label $pgMiss ('Put them in this folder (or several: separate with ;), in any subfolders and under any names: each game''s system ' +
    'is worked out from the file. Your full sets are not rescanned.') 8 290 534; $l.Height = 34
$txtAcq = New-Object Windows.Forms.TextBox; $txtAcq.Location = New-Object Drawing.Point(8, 330); $txtAcq.Size = New-Object Drawing.Size(340, 23); $txtAcq.Text = Get-Setting 'Acquired' ($AcquiredRoots -join '; '); $pgMiss.Controls.Add($txtAcq)
$btnAcq = Add-Button $pgMiss 'Add folder...' 354 328
$btnAcqOpen = Add-Button $pgMiss 'Open' 450 328 92
$chkSearchAll = Add-Check $pgMiss 'Also search the full sets: for games marked X, and to tag missing games they hold (slow)' 8 360 ([bool](Get-Setting 'SearchAll' $false)) 'Reads every source again, like a full run, to find the games you marked X in a missing list, and tags the missing games your sets hold "In your sets".' 534
$chkSwapBetter = Add-Check $pgMiss 'Swap in better versions of games you have (the old files move to a "replaced" folder)' 8 384 ([bool](Get-Setting 'SwapBetter' $true)) 'An acquired game that is a better version of one you have (one the game database knows, a region you prefer, a newer revision) takes its place. The old file is not deleted: it goes to a folder next to your collection, named "<collection> replaced".' 534
$btnAddAcq = Add-Button $pgMiss 'Add acquired games now' 8 416 170 30
$tips.SetToolTip($btnAddAcq, 'Only this: add what is in the folder and what you marked X, then update the missing lists and their cover art. No build, homebrew or export.')
$btnAddHacks = Add-Button $pgMiss 'Add ROM hacks...' 186 416 160 30
$btnCold = Add-Button $pgMiss 'Archive to cold storage...' 354 416 188 30
$tips.SetToolTip($btnCold, 'Pack the games you acquired into a zip or 7z once they are in your collection, check every file in it, then delete the unpacked originals.')
$tips.SetToolTip($btnAddHacks, 'Patch your own copies of games with ROM hacks (IPS, UPS, BPS) and add them to their systems, named after the hack.')
$hacksFrom = [string](Get-Setting 'HacksFrom' '')
$tips.SetToolTip($btnOpenLists, 'Open a system''s "_missing games.csv" (put an X in "Manually Acquired" for games you got).')

# One line per system: from "_missing games history.csv", "_acquired games.csv" and the list's X marks
function Update-MissingProgress {
    $t = $txtTarget.Text.Trim()
    $rows = New-Object System.Collections.Generic.List[object]; $notes = New-Object System.Collections.Generic.List[string]
    $inv = [Globalization.CultureInfo]::InvariantCulture
    $any = $false
    if ($t -and (Test-Path -LiteralPath $t)) {
        foreach ($d in @(Get-ChildItem -LiteralPath $t -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName '_cleanup report.csv') } | Sort-Object Name)) {
            $any = $true
            $hp = Join-Path $d.FullName '_missing games history.csv'
            if (-not (Test-Path -LiteralPath $hp)) {
                $has = Test-Path -LiteralPath (Join-Path $d.FullName '_missing games.csv')
                $rows.Add(@($d.Name, '-', '-', '-', $(if ($has) { 'next run' } else { 'no list yet' }), '-', '-'))
                if (-not $notes.Contains($(if ($has) { 'next run' } else { 'no list' }))) { $notes.Add($(if ($has) { 'next run' } else { 'no list' })) }
                continue
            }
            try {
                $h = @(Import-Csv -LiteralPath $hp); $first = $h[0]; $last = $h[-1]
                $gain = [int]$last.Have - [int]$first.Have
                $ap = Join-Path $d.FullName '_acquired games.csv'; $acq = if (Test-Path -LiteralPath $ap) { @(Import-Csv -LiteralPath $ap).Count } else { 0 }
                $mk = if ("$($last.Marked)") { "$($last.Marked)" } else { '0' }
                $rows.Add(@($d.Name, ([int]$last.Have).ToString('N0', $inv), ([int]$last.Missing).ToString('N0', $inv), ($(if ($gain -gt 0) { '+' } else { '' }) + $gain.ToString('N0', $inv)),
                            $first.Date.Substring(0, 10), $acq.ToString('N0', $inv), $mk))
            } catch { $rows.Add(@($d.Name, '-', '-', '-', 'unreadable', '-', '-')); $notes.Add("$($d.Name): could not read its history ($($_.Exception.Message))") }
        }
    }
    $gridProgress.Rows.Clear()
    foreach ($r in $rows) {
        $i = $gridProgress.Rows.Add([object[]]$r)
        if ($r[1] -eq '-') { $gridProgress.Rows[$i].DefaultCellStyle.ForeColor = $Theme.Muted }
    }
    $gridProgress.ClearSelection()
    if (-not $any) { $lblProgress.Text = 'No collection in the target yet.' }
    else {
        $text = 'Gained: since the first list. Got: added from your acquired folders. Marked X: ticked, still to add.'
        if ($notes.Contains('no list')) { $text += ' No list yet: run with List missing games ticked.' }
        if ($notes.Contains('next run')) { $text += ' Next run: tracked from the next run with List missing games ticked.' }
        foreach ($n in @($notes | Where-Object { $_.Contains(':') } | Sort-Object)) { $text += " $n." }
        $lblProgress.Text = $text
    }
}

# ---- Devices tab
$pgDev = New-Tab 'Devices'
Add-Label $pgDev 'Copy your collection to a device' 8 8 -Bold | Out-Null
$l = Add-Label $pgDev ("Puts the games of your target on a handheld's card, or where an emulator looks for them, in the folders it expects. " +
    'Nothing on the device is deleted unless you choose to.') 8 28 534; $l.Height = 34
# a saved device fills in the rows below, and has its own game picks
$NotSaved = '(not saved)'
Add-Label $pgDev 'Saved device:' 8 76 110 | Out-Null
$cmbSaved = New-Object Windows.Forms.ComboBox; $cmbSaved.DropDownStyle = 'DropDownList'
$cmbSaved.Location = New-Object Drawing.Point(122, 73); $cmbSaved.Size = New-Object Drawing.Size(216, 23); $pgDev.Controls.Add($cmbSaved)
$tips.SetToolTip($cmbSaved, 'Picking one fills in the rows below. Each saved device has its own game picks.')
$btnSaveDev = Add-Button $pgDev 'Save as...' 344 72 94
$tips.SetToolTip($btnSaveDev, 'Saves the rows below as a device, under a name.')
$btnDelDev = Add-Button $pgDev 'Delete' 444 72 98
Add-Label $pgDev 'Kind of device:' 8 110 110 | Out-Null
$cmbDevice = New-Object Windows.Forms.ComboBox; $cmbDevice.DropDownStyle = 'DropDownList'
$cmbDevice.Location = New-Object Drawing.Point(122, 107); $cmbDevice.Size = New-Object Drawing.Size(216, 23); $pgDev.Controls.Add($cmbDevice)
$ExportProfilesFile = Get-UserFile 'export-profiles.json'
# The device list: the built-in layouts, Generic, and your saved Generic profiles
function Update-Devices {
    $keep = if ($cmbDevice.SelectedItem) { "$($cmbDevice.SelectedItem)" } else { Get-Setting 'Device' 'Onion' }
    $names = @('Onion', 'Pocket', 'MustardOS', 'BananaOS', 'AmberELEC', 'Knulli', 'RetroArch', 'RetroPie', 'Batocera', 'Generic')
    if (Test-Path -LiteralPath $ExportProfilesFile) {
        try { $names += @((Get-Content -LiteralPath $ExportProfilesFile -Raw -Encoding UTF8 | ConvertFrom-Json).Profiles | ForEach-Object { "Generic: $($_.Name)" }) } catch { }
    }
    $cmbDevice.Items.Clear(); [void]$cmbDevice.Items.AddRange([object[]]$names)
    $cmbDevice.SelectedItem = if ($names -contains $keep) { $keep } elseif ($keep -like 'Generic*') { 'Generic' } else { 'Onion' }
}
Update-Devices
$tips.SetToolTip($cmbDevice, "Onion: a Miyoo handheld with OnionOS. Pocket: Analogue Pocket. RetroArch, RetroPie, Batocera.`nMustardOS: a handheld with muOS; pick the card itself, not its ROMS folder.`nBananaOS: the card itself (BANANA), not its roms folder. AmberELEC: the STORAGE card, which holds the system folders.`nKnulli: the SHARE drive (or the second card), not its roms folder.`nGeneric: any other card or front end; it fits the folders already there and shows you the plan first.")
Add-Label $pgDev 'Card or folder:' 8 144 110 | Out-Null
$txtExport = New-Object Windows.Forms.TextBox; $txtExport.Location = New-Object Drawing.Point(122, 141); $txtExport.Size = New-Object Drawing.Size(216, 23); $txtExport.Text = Get-Setting 'ExportTo' ''; $pgDev.Controls.Add($txtExport)
$btnExport = Add-Button $pgDev 'Browse...' 344 140 94
$btnExportWifi = Add-Button $pgDev 'Over Wi-Fi...' 444 140 98
$tips.SetToolTip($btnExportWifi, 'Copies to one of your saved servers over SFTP: a handheld with SSH on (OnionOS), a phone, another computer.')
Add-Label $pgDev 'Leave out:' 8 178 110 | Out-Null
$chkNoHacks = Add-Check $pgDev 'Hacks' 122 175 ([bool](Get-Setting 'NoHacks' $false)) 'Leaves out the Hacks folders (-NoHacks).' 90
$chkNoDevArt = Add-Check $pgDev 'Cover art' 218 175 ([bool](Get-Setting 'NoDeviceArt' $false)) 'Copies no cover art to this device; it is still fetched for the collection.' 120
$chkDontAsk = Add-Check $pgDev 'Generic: go ahead without showing the plan first' 122 200 ([bool](Get-Setting 'GenericNoPrompt' $false)) 'Generic exports use the best guess (or the profile saved for that place) without showing the plan first.' 400
$btnPickExport = Add-Button $pgDev 'Pick games...' 122 236 88
$tips.SetToolTip($btnPickExport, 'Tick the games of each system that go on it. Your collection is not changed.')
$btnDevTop = Add-Button $pgDev 'Top games...' 216 236 84
$tips.SetToolTip($btnDevTop, "Only the best-rated games, for the systems you choose: every cartridge game and the best 50 of each`ndisc system, for example. They are added to what is on the device already.")
$btnDevRules = Add-Button $pgDev 'Systems and rules...' 306 236 124
$tips.SetToolTip($btnDevRules, "Which systems this device gets, kinds of games it does not, and how many of the best-rated ones.`nYour collection is not changed.")
$btnDevList = Add-Button $pgDev 'On this device...' 436 236 106
$tips.SetToolTip($btnDevList, "What is on it, what is not copied yet, and what was left out and why.`nTick a left-out game to make it an exception of this device. Nothing is copied yet.")
$script:devChoice = @{ Systems = @(Get-Setting 'DeviceSystems' @() | Where-Object { $_ }); LeaveOut = @(Get-Setting 'DeviceLeaveOut' @() | Where-Object { $_ }); Top = New-Top ([int](Get-Setting 'DeviceTop' 0)) (Get-Setting 'DeviceTopBy' $null) }
$lblDevRules = Add-Label $pgDev '' 122 268 420; $lblDevRules.Height = 34
$btnExportPlan = Add-Button $pgDev 'Plan export' 122 312 136 34; $tips.SetToolTip($btnExportPlan, 'Only shows what would be copied.')
$btnExportNow = Add-Button $pgDev 'Export now' 264 312 136 34; $btnExportNow.Tag = 'primary'; $btnExportNow.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold)
$tips.SetToolTip($btnExportNow, 'Copies what the device does not have yet: its own systems (Systems and rules...), else those ticked on the Collection tab.')
$btnExportOpen = Add-Button $pgDev 'Open folder' 406 312 136 34
$chkExport = Add-Check $pgDev 'Also copy to this device at the end of every run' 122 360 ([bool](Get-Setting 'Export' $false)) 'Export-Roms.ps1, after the other steps of a run.' 400
$chkExact = Add-Check $pgDev 'Exact copy: Export now first offers to remove games it no longer gets' 122 384 ([bool](Get-Setting 'Exact' $false)) "Shows the games on the device that you have since unticked or left out, before copying.`nYou tick what to remove; your collection keeps them. Runs never remove anything." 420
$btnFromDevice = Add-Button $pgDev 'Add games from this device...' 122 422 216 30
$tips.SetToolTip($btnFromDevice, "The other way round: adds the games on the card that your collection doesn't have, by your rules.`nThe card is only read. Shows what is there and asks first.")
$btnDevMissing = Add-Button $pgDev 'Missing games...' 344 422 198 30
$MineTip = 'The games your own collection (this computer) is missing, by system. Tick the ones to add.'
$tips.SetToolTip($btnDevMissing, $MineTip)

# ---- saved devices (tools\roms\devices.json, shared with the Python version)
# The saved device picked on the Devices tab, or $null
function Get-DeviceProfileName { if ($cmbSaved.SelectedIndex -gt 0) { return [string]$cmbSaved.SelectedItem } return $null }
function Update-SavedDevices ([string]$Select) {
    $keep = if ($PSBoundParameters.ContainsKey('Select')) { $Select } elseif ($cmbSaved.SelectedItem) { [string]$cmbSaved.SelectedItem } else { Get-Setting 'DeviceProfile' '' }
    $names = @($NotSaved) + @(Read-Devices | ForEach-Object { [string]$_.Name })
    $script:fillingSaved = $true
    $cmbSaved.Items.Clear(); [void]$cmbSaved.Items.AddRange([object[]]$names)
    $i = [Array]::FindIndex([string[]]$names, [Predicate[string]] { param($n) $n -eq $keep })
    $cmbSaved.SelectedIndex = [Math]::Max(0, $i)
    $script:fillingSaved = $false
}
# The rows of the Devices tab, as a saved device named $Name
function Get-DeviceFields ([string]$Name) {
    $dev = "$($cmbDevice.SelectedItem)"
    return @{ Name = $Name; Device = $(if ($dev -like 'Generic*') { 'Generic' } else { $dev }); Layout = $(if ($dev -like 'Generic: *') { $dev.Substring(9) } else { '' })
              Destination = $txtExport.Text.Trim(); RetroArchPath = ''; NoHacks = $chkNoHacks.Checked; NoArt = $chkNoDevArt.Checked
              Systems = @($script:devChoice.Systems); LeaveOut = @($script:devChoice.LeaveOut); Top = $script:devChoice.Top.Base; TopBy = $script:devChoice.Top.By; Exact = $chkExact.Checked }
}
# a system's names in an export, where they are not its own (Export-Roms.ps1, $Layout)
$ExportNames = @{ MD = @('MD', '32X'); PCE = @('PCE', 'SGX'); ARCADE = @('FBNEO', 'MAME') }
function Get-ExportNames ([string]$Sys) { if ($ExportNames.ContainsKey($Sys)) { $ExportNames[$Sys] } else { $Sys } }
# the kinds of games a device can be spared (ExportRules.ps1, $DeviceKinds): name, tooltip
$DevKinds = [ordered]@{ board = @('Board, card, casino', ''); puzzle = @('Puzzle games', ''); quiz = @('Quiz and trivia', ''); racing = @('Racing games', 'Kart and combat racers stay.')
    educational = @('Learning games', ''); sports = @('Sports games', 'Arcade and character sports stay.'); hardware = @('Needs extra hardware', 'Light gun, Power Pad, R.O.B., microphone...')
    multipacks = @('Multi-game carts', 'When you have each game, and bootleg N-in-1s.'); translations = @('Fan translations', ''); prototypes = @('Prototypes and betas', '')
    unlicensed = @('Unlicensed games', ''); homebrew = @('Homebrew', '')
    regions = @('Other regions', 'Games released in none of the regions ticked on the Regions tab.') }
# What the device gets, in words under its buttons
function Show-DeviceChoices {
    $c = $script:devChoice; $n = @($SystemList.Keys | Where-Object { $k = $_; @(Get-ExportNames $k | Where-Object { $c.Systems -contains $_ }).Count }).Count
    $lblDevRules.Text = "$(if ($c.Systems.Count) { "$n system$(if ($n -ne 1) { 's' })" } else { 'The systems ticked on the Collection tab' }), " +
        "$(Get-TopWords $c.Top)$(if ($c.LeaveOut.Count) { "; without $(@($c.LeaveOut | ForEach-Object { $DevKinds[$_][0].ToLower() }) -join ', ')" })."
}
Show-DeviceChoices
# The saved device picked keeps what its rows say now
function Save-DeviceChanges {
    $name = Get-DeviceProfileName; $old = if ($name) { Get-Device $name }
    if (-not $old) { return }
    $fields = Get-DeviceFields $name; $fields.RetroArchPath = [string]$old.RetroArchPath
    if ($fields.Device -eq 'Generic' -and -not $fields.Layout) { $fields.Layout = [string]$old.Layout }
    if (@($fields.Keys | Where-Object { $_ -notin 'Top', 'TopBy' -and "$($fields[$_])" -ne "$($old.$_)" }).Count -or [bool]$old.Exact -ne $fields.Exact -or (Get-TopText $script:devChoice.Top) -ne (Get-TopText (New-Top $old.Top $old.TopBy))) { [void](Save-Device $fields) }
}
# Systems and rules...: what this device gets of the collection
# (a picture of a window, for checking how it looks)
function Save-FormPicture ($F, [string]$To) {
    $F.Show(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
    $bmp = New-Object Drawing.Bitmap($F.Width, $F.Height); $F.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $F.Width, $F.Height))); $bmp.Save($To); $F.Close(); $F.Dispose()
}
function Show-DeviceRules ([string]$Snapshot) {
    $c = $script:devChoice; $name = Get-DeviceProfileName
    $names = @($SystemList.Keys); $rows = [int][Math]::Ceiling($names.Count / 3); $y = 60 + 22 * $rows + 8   # (three columns fit; $y: below them)
    $f = New-Object Windows.Forms.Form; $f.Text = "Top games, systems and rules$(if ($name) { ": $name" })"; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'; $f.ClientSize = New-Object Drawing.Size(708, ($y + 250)); $f.BackColor = $Theme.Surface
    $null = Add-Label $f 'What this device gets. Your collection is not changed, and games already on the device stay there.' 16 12 640
    $null = Add-Label $f 'Systems, and how many of their top games each gives (empty: every game)' 16 36 480 -Bold
    $u = @{ Systems = [ordered]@{}; Kinds = [ordered]@{}; Best = [ordered]@{}; Num = $null }
    $box = { param($Text, $X, $Y) $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point($X, $Y); $t.Width = 44; $t.MaxLength = 5; $t.TextAlign = 'Right'; $t.Text = $Text; $f.Controls.Add($t); $t }
    for ($i = 0; $i -lt $names.Count; $i++) {
        $s = $names[$i]; $x = 226 * [Math]::Floor($i / $rows); $at = 60 + 22 * ($i % $rows)
        $on = -not $c.Systems.Count -or @(Get-ExportNames $s | Where-Object { $c.Systems -contains $_ }).Count -gt 0; $n = Get-TopOf $c.Top $s
        $u.Systems[$s] = Add-Check $f $SystemList[$s] (16 + $x) $at $on '' 172; $u.Best[$s] = & $box $(if ($n) { "$n" } else { '' }) (190 + $x) $at
    }
    $f.Tag = $u
    $all = Add-Button $f 'All' 506 32 88 24; $all.Add_Click({ foreach ($x in $this.FindForm().Tag.Systems.Values) { $x.Checked = $true } })
    $none = Add-Button $f 'None' 600 32 88 24; $none.Add_Click({ foreach ($x in $this.FindForm().Tag.Systems.Values) { $x.Checked = $false } })
    $null = Add-Label $f 'Only the top' 16 ($y + 4) 82
    $n = @(@($DiscNames) + $names | ForEach-Object { Get-TopOf $c.Top $_ } | Where-Object { $_ })[0]; $u.Num = & $box $(if ($n) { "$n" } else { '50' }) 100 $y
    $null = Add-Label $f 'of:' 150 ($y + 4) 22
    $b = Add-Button $f 'Disc systems' 176 $y 100 24; $b.Add_Click({ $t = $this.FindForm().Tag; foreach ($s in $t.Best.Keys) { if ($DiscNames -contains $s) { $t.Best[$s].Text = $t.Num.Text.Trim() } } })
    $b = Add-Button $f 'Cartridge systems' 282 $y 130 24; $b.Add_Click({ $t = $this.FindForm().Tag; foreach ($s in $t.Best.Keys) { if ($DiscNames -notcontains $s -and $s -ne 'ARCADE') { $t.Best[$s].Text = $t.Num.Text.Trim() } } })
    $b = Add-Button $f 'Every system' 418 $y 100 24; $b.Add_Click({ $t = $this.FindForm().Tag; foreach ($x in $t.Best.Values) { $x.Text = $t.Num.Text.Trim() } })
    $b = Add-Button $f 'Every game' 588 $y 100 24; $b.Add_Click({ foreach ($x in $this.FindForm().Tag.Best.Values) { $x.Text = '' } })
    $null = Add-Label $f 'Uses the ratings of the Top games tab (internet). Hacks and unrated games stay off systems with a number.' 16 ($y + 32) 672
    $null = Add-Label $f 'Leave out these kinds of games' 16 ($y + 58) 400 -Bold
    $i = 0; foreach ($k in $DevKinds.Keys) { $u.Kinds[$k] = Add-Check $f $DevKinds[$k][0] (16 + 226 * [Math]::Floor($i / 5)) ($y + 80 + 20 * ($i % 5)) ($c.LeaveOut -contains $k) $DevKinds[$k][1] 188; $i++ }
    $null = Add-Label $f 'Games on your exceptions list (Rules tab) always go along.' 16 ($y + 184) 568
    $ok = Add-Button $f 'OK' 506 ($y + 206) 88 30; $ok.Tag = 'primary'; $f.AcceptButton = $ok
    $ok.Add_Click({
        $w = $this.FindForm(); $say = ''
        if (-not @($w.Tag.Systems.Values | Where-Object { $_.Checked }).Count) { $say = 'Tick at least one system.' }
        else { $bad = @($w.Tag.Best.Keys | Where-Object { $w.Tag.Best[$_].Text.Trim() -notmatch '^\d*$' })[0]; if ($bad) { $say = "$($SystemList[$bad]): give the number of games as a number, or leave it empty for every game." } }
        if ($say) { [void][Windows.Forms.MessageBox]::Show($say, 'Systems and rules'); return }
        $w.DialogResult = 'OK'
    })
    $no = Add-Button $f 'Cancel' 600 ($y + 206) 88 30; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    Set-Dark $f
    if ($Snapshot) { Save-FormPicture $f $Snapshot; return }
    $r = $f.ShowDialog($form)
    if ($r -eq 'OK') {
        $some = @($names | Where-Object { $u.Systems[$_].Checked }); $nums = [ordered]@{}; foreach ($s in $names) { $nums[$s] = [int]('0' + $u.Best[$s].Text.Trim()) }
        $same = @($some | ForEach-Object { $nums[$_] } | Select-Object -Unique)
        $script:devChoice = @{ Systems = @(if ($some.Count -lt $names.Count) { $some | ForEach-Object { Get-ExportNames $_ } }); LeaveOut = @($u.Kinds.Keys | Where-Object { $u.Kinds[$_].Checked })
            Top = $(if ($same.Count -eq 1) { New-Top $same[0] } else { New-Top 0 $nums }) }
        Show-DeviceChoices; Save-DeviceChanges; Save-Settings
    }
    $f.Dispose()
}
$btnDevTop.Add_Click({ Show-DeviceRules })
$btnDevRules.Add_Click({ Show-DeviceRules })
# Over Wi-Fi...: one of the saved servers as the place to copy to
function Show-ExportServer {
    $f = New-Object Windows.Forms.Form; $f.Text = 'Copy over Wi-Fi'; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'; $f.ClientSize = New-Object Drawing.Size(520, 330); $f.BackColor = $Theme.Surface
    $l = Add-Label $f 'Copies the games over SFTP to a device on your network, in the folders it expects. Nothing there is deleted unless you choose to.' 16 12 488; $l.Height = 34
    $null = Add-Label $f 'Your servers' 16 52 -Bold
    $lst = New-Object Windows.Forms.ListBox; $lst.Location = New-Object Drawing.Point(16, 72); $lst.Size = New-Object Drawing.Size(488, 90); $lst.IntegralHeight = $false; $f.Controls.Add($lst)
    $found = @(Read-RemoteList | Where-Object { -not $_.ToolsHost })
    foreach ($r in $found) { [void]$lst.Items.Add("$(Get-RemoteTitle $r): $($r.User)@$($r.Host), folder $(if ($r.Path) { $r.Path } else { '(where the login starts)' })") }
    $now = $txtExport.Text.Trim().Replace('\', '/'); $name, $sub = if ($now -like 'server:*') { $now.Substring(7).Split([char[]]'/', 2) } else { '', '' }
    if ($found.Count) { $lst.SelectedIndex = [Math]::Max(0, [Array]::FindIndex([object[]]$found, [Predicate[object]] { param($r) $r.Name -eq $name })) }
    $null = Add-Label $f "Folder in it (blank: the server's own folder):" 16 172 300
    $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point(16, 192); $t.Size = New-Object Drawing.Size(488, 23); $t.Text = "$sub"; $f.Controls.Add($t)
    $l = Add-Label $f ('Not in the list? Add the device on the Servers tab and press Test. A handheld with OnionOS: turn on SSH there (Apps, Tweaks, Network), ' +
        'user and password onion, folder usually /mnt/SDCARD.') 16 226 488; $l.Height = 50
    $go = Add-Button $f 'Servers tab' 16 284 110 30; $go.DialogResult = 'Retry'
    $ok = Add-Button $f 'OK' 320 284 88 30; $ok.Tag = 'primary'; $f.AcceptButton = $ok; $f.Tag = $lst
    $ok.Add_Click({
        $w = $this.FindForm()
        if ($w.Tag.SelectedIndex -lt 0) { [void][Windows.Forms.MessageBox]::Show('Pick a server first. Add one on the Servers tab.', 'Copy over Wi-Fi'); return }
        $w.DialogResult = 'OK'
    })
    $no = Add-Button $f 'Cancel' 416 284 88 30; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    Set-Dark $f
    $r = $f.ShowDialog($form); $i = $lst.SelectedIndex; $s = $t.Text.Trim().Replace('\', '/').Trim('/'); $f.Dispose()
    if ($r -eq 'Retry') { $tabs.SelectedTab = $pgServers }
    elseif ($r -eq 'OK') { $txtExport.Text = "server:$($found[$i].Name)$(if ($s) { "/$s" })" }
}
$btnExportWifi.Add_Click({ Show-ExportServer })
# The settings (password) an export over Wi-Fi needs, none for a folder; $null when the password was not given
function Get-ExportEnv {
    $d = $txtExport.Text.Trim(); if ($d -notlike 'server:*') { return @{} }
    $n = $d.Substring(7).Replace('\', '/').Split('/')[0].Trim(); $all = @(Read-RemoteList)
    $r = @(@($all | Where-Object { $_.Name -eq $n }) + @($all | Where-Object { $_.Nickname -and $_.Nickname -eq $n }))[0]
    if (-not $r) { throw "There is no saved server named '$n'. Pick one with Over Wi-Fi... (Devices tab)." }
    Get-RemoteEnv @($r)
}
$script:destEnv = @{}
# A small box asking for one line of text; $null when cancelled
function Read-TextBox ([string]$Title, [string]$Prompt, [string]$Default, [switch]$AllowEmpty, [switch]$Secret, [string]$OkText) {
    $f = New-Object Windows.Forms.Form; $f.Text = $Title; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(440, 150); $f.BackColor = $Theme.Surface
    $l = Add-Label $f $Prompt 16 12 408; $l.Size = New-Object Drawing.Size(408, 54)
    $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point(16, 74); $t.Size = New-Object Drawing.Size(408, 23); $t.Text = $Default; $f.Controls.Add($t)
    $t.UseSystemPasswordChar = [bool]$Secret
    $ok = Add-Button $f $(if ($OkText) { $OkText } elseif ($Secret) { 'OK' } else { 'Save' }) 236 110 90 28; $ok.Tag = 'primary'; $ok.DialogResult = 'OK'; $f.AcceptButton = $ok
    $no = Add-Button $f 'Cancel' 334 110 90 28; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    Set-Dark $f
    $r = $f.ShowDialog($form); $v = $t.Text.Trim(); $f.Dispose()
    if ($r -ne 'OK' -or (-not $v -and -not $AllowEmpty)) { return $null }
    return $v
}

# ---- Top games tab (experimental): a separate collection of the best-rated games, by Get-TopGames.ps1
$pgTop = New-Tab 'Top games'
$lblTopHead = Add-Label $pgTop 'Top games  (EXPERIMENTAL, needs internet)' 8 8 -Bold
$l = Add-Label $pgTop ("Builds a separate collection of only the best-rated games of each system ticked on the Collection tab, from your sets. " +
    "Use it ONLY on a folder you don't mind having cleared completely and built again: never your main collection, a micro SD card you use, " +
    "or a collection you've put work into. Every build deletes what the last one wrote.") 8 30 530; $l.Height = 64
Add-Label $pgTop 'Folder for the top games' 8 100 -Bold | Out-Null
$txtTop = New-Object Windows.Forms.TextBox; $txtTop.Location = New-Object Drawing.Point(8, 120); $txtTop.Size = New-Object Drawing.Size(420, 23); $txtTop.Text = Get-Setting 'TopTarget' ''; $pgTop.Controls.Add($txtTop)
$btnTopBrowse = Add-Button $pgTop 'Browse...' 436 118 106
$lblTopTarget = Add-Label $pgTop '' 8 148 530; $lblTopTarget.Height = 34
Add-Label $pgTop 'How many games of each system' 8 184 -Bold | Out-Null
Add-Label $pgTop 'The top' 8 208 48 | Out-Null
$txtTopN = New-Object Windows.Forms.TextBox; $txtTopN.Location = New-Object Drawing.Point(58, 205); $txtTopN.Width = 56; $txtTopN.MaxLength = 5; $txtTopN.Text = "$([Math]::Max(1, [int](Get-Setting 'TopSize' 50)))"; $pgTop.Controls.Add($txtTopN)
$lblTopBy = Add-Label $pgTop '' 122 208 414
$script:topBy = [ordered]@{}; $savedBy = Get-Setting 'TopSizeBy' $null   # a system's own number
if ($savedBy) { foreach ($p in $savedBy.PSObject.Properties) { if ($SystemList.Contains($p.Name) -and "$($p.Value)" -match '^[1-9]\d*$') { $script:topBy[$p.Name] = [int]$p.Value } } }
# how many rated games each system has: a short hint here, the table in the "Per system..." window
$btnTopKnown = Add-Button $pgTop 'Per system...' 8 234 120
$tips.SetToolTip($btnTopKnown, 'A number of games for each system, next to how many rated games it has.')
$lblTopKnown = Add-Label $pgTop '' 136 236 400; $lblTopKnown.Height = 34
$chkTopRules = Add-Check $pgTop 'Apply my rules (Rules tab: categories, multi-packs, exceptions); off: the ratings alone decide' 8 288 ([bool](Get-Setting 'TopRules' $true)) 'Off: -IgnoreRules. The best-rated games are kept whatever their kind (sports, puzzle...).' 530
$chkTopHacks = Add-Check $pgTop 'Include hacks (rated under their own name)' 8 310 ([bool](Get-Setting 'TopHacks' $false)) '-IncludeHacks' 270
# what is left out: chosen in the "Leave out..." window, summed up here
$savedLeave = Get-Setting 'TopLeaveOut' $null
$script:topLeft = @{ Kinds = @(if ($null -eq $savedLeave) { 'education', 'casino' } else { "$savedLeave" -split ',' | Where-Object { @('education', 'casino', 'quiz', 'board') -contains $_ } })
                     Homebrew = [bool](Get-Setting 'TopHomebrew' $false); Unlicensed = [bool](Get-Setting 'TopUnlicensed' $false)
                     Fill = [bool](Get-Setting 'TopFill' $false); MinVotes = "$(Get-Setting 'TopMinVotes' '')" }
$btnTopLeft = Add-Button $pgTop 'Leave out...' 436 308 106
$tips.SetToolTip($btnTopLeft, 'Kinds of games never ranked (educational, casino...), homebrew, unlicensed games, the vote minimum, and the quality cut.')
$lblTopLeft = Add-Label $pgTop '' 8 334 420; $lblTopLeft.Height = 34
$lblTopKeys = Add-Label $pgTop '' 8 374 420; $lblTopKeys.Height = 20
$btnTopKeys = Add-Button $pgTop 'Rating keys...' 436 370 106
$tips.SetToolTip($btnTopKeys, 'How to get the optional IGDB, RAWG and RetroAchievements keys (free), and where to put them.')
$btnTopPlan = Add-Button $pgTop 'Plan top games' 8 400 130 30
$tips.SetToolTip($btnTopPlan, 'The rankings, and what would be kept: nothing is written in the folder.')
$btnTopRun = Add-Button $pgTop 'Build top games' 146 400 140 30; $btnTopRun.Tag = 'primary'
$btnTopOpen = Add-Button $pgTop 'Open folder' 294 400 110 30

# How many games of each system (a box without a number in it counts as 50)
function Get-TopNumbers { New-Top $(if ($txtTopN.Text.Trim() -match '^\d*[1-9]\d*$') { [int]$txtTopN.Text.Trim() } else { 50 }) $script:topBy }
function Get-SavedKey ([string]$Name) { $v = [Environment]::GetEnvironmentVariable($Name); if (-not $v) { $v = Get-Remembered $Name }; "$v".Trim() }
function Test-UnderFolder ([string]$Path, [string]$Root) {
    if (-not $Path -or -not $Root) { return $false }
    try { $p = [IO.Path]::GetFullPath($Path).TrimEnd('\', '/'); $r = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/') } catch { return $false }
    return ($p -ieq $r -or $p.StartsWith($r + '\', [StringComparison]::OrdinalIgnoreCase))
}
# Why the folder can't hold the top games, or ''
function Get-TopProblem ([string]$T) {
    if (-not $T) { return 'Choose a new or empty folder for the top games (Browse...).' }
    try { $root = Test-DriveRoot $T } catch { return "This is not a folder path: $T" }
    if ($root) { return "A whole drive can't be used: choose a new folder on it, such as $(Join-Path ($T.TrimEnd('\', '/') + '\') 'Top games')." }
    $main = $txtTarget.Text.Trim()
    if ($main -and -not (Test-DriveRoot $main) -and ((Test-UnderFolder $T $main) -or (Test-UnderFolder $main $T))) {
        return 'This is (or is inside, or holds) your main collection (Collection tab). The top games need a folder of their own.'
    }
    if ((Test-Path -LiteralPath $T -PathType Container) -and @(Get-ChildItem -LiteralPath $T -Force | Select-Object -First 1).Count -and
        -not (Test-Path -LiteralPath (Join-Path $T '_top games collection.txt'))) {
        return 'This folder is not empty and was not made by top games: choose a new or empty one (it is cleared on every build).'
    }
    return ''
}
function Update-TopInfo {
    $t = $txtTop.Text.Trim()
    $why = Get-TopProblem $t
    if ($why) { $lblTopTarget.Text = $why; $lblTopTarget.ForeColor = $Theme.Danger }
    else {
        $made = Test-Path -LiteralPath (Join-Path $t '_top games collection.txt')
        $where = try { " On $(Get-DriveText $t)." } catch { '' }
        $lblTopTarget.Text = $(if ($made) { 'Made by top games before: the next build clears it first.' } else { 'New or empty: the top games will be built here.' }) + $where
        $lblTopTarget.ForeColor = if ($made) { $Theme.Info } else { $Theme.Good }
    }
    if (-not $script:Busy) { foreach ($b in $btnTopPlan, $btnTopRun) { Set-ButtonOn $b (-not $why) } }
    # counting takes a few seconds once per ratings download: only when the tab is shown
    $counts = try { Get-TopRatedCounts -IncludeHacks:$chkTopHacks.Checked -CachedOnly } catch { $null }
    if ($counts -is [bool] -and $tabs.SelectedTab -eq $pgTop) {
        $lblTopKnown.Text = 'Counting the rated games of each system (once per ratings download)...'; $lblTopKnown.Refresh()
        $form.Cursor = 'WaitCursor'
        try { $counts = Get-TopRatedCounts -IncludeHacks:$chkTopHacks.Checked } catch { $counts = $null } finally { $form.Cursor = 'Default' }
    }
    $tops = Get-TopNumbers; $by = $tops.By; $few = @()
    $lblTopBy.Text = 'games of each system' + $(if ($by.Count -gt 3) { ", except $($by.Count) systems with their own number." } elseif ($by.Count) { ", except $(@($by.Keys | ForEach-Object { "$($by[$_]) of $_" }) -join ', ')." } else { '.' })
    $script:topCounts = if ($counts -is [bool]) { $null } else { $counts }
    if ($counts -is [bool]) { $lblTopKnown.Text = 'Your own number for each system, next to how many rated games it has.' }
    elseif ($null -eq $counts) { $lblTopKnown.Text = 'How many rated games each system has shows after the first plan or build (the ratings download is about 110 MB).' }
    else {
        $few = @(Get-SelectedSystems | Where-Object { $c = (Get-TopKnownRow $_)[3]; $null -ne $c -and $c -lt (Get-TopOf $tops $_) })
        $lblTopKnown.Text = if ($few.Count) { "Some systems have fewer games that can be kept than you ask for: $($few -join ', ')." } else { 'Your own number for each system, next to how many rated games it has.' }
    }
    $lblTopKnown.ForeColor = $Theme.Muted
    $lblTopKeys.Text = 'Ratings: LaunchBox.  IGDB: ' + $(if ((Get-SavedKey 'IGDB_CLIENT_ID') -and (Get-SavedKey 'IGDB_CLIENT_SECRET')) { 'key set' } else { 'no key' }) +
                       '.  RAWG: ' + $(if (Get-SavedKey 'RAWG_API_KEY') { 'key set' } else { 'no key' }) +
                       '.  RetroAch.: ' + $(if (Get-SavedKey 'RA_API_KEY') { 'key set' } else { 'no key' }) + '.'
    $lblTopLeft.Text = Get-TopLeftText; $lblTopLeft.ForeColor = $Theme.Muted
}
# The Leave out... choices in a sentence
function Get-TopLeftText {
    $s = $script:topLeft
    $names = [ordered]@{ education = 'educational'; casino = 'casino'; quiz = 'quiz'; board = 'board' }
    $kinds = @($names.Keys | Where-Object { $s.Kinds -contains $_ } | ForEach-Object { $names[$_] })
    $parts = New-Object System.Collections.Generic.List[string]; $parts.Add('packs')
    if ($kinds.Count) { $parts.Add(($kinds -join ', ') + ' games') }
    if ($s.Homebrew) { $parts.Add('homebrew') }
    if ($s.Unlicensed) { $parts.Add('unlicensed games') }
    $mv = $s.MinVotes.Trim()
    if ($mv -ne '0') { $parts.Add('games with too few votes' + $(if ($mv) { " (under $mv)" } else { '' })) }
    $head = if ($parts.Count -gt 1) { ($parts[0..($parts.Count - 2)] -join ', ') + ' and ' + $parts[$parts.Count - 1] } else { $parts[0] }
    'Left out: ' + $head + '. ' + $(if ($s.Fill) { 'Fills up to the top N.' } else { "And each system's bottom-rated third." })
}
# What top games leaves out: kinds of games (by LaunchBox's genres), homebrew, unlicensed games, games with too few
# votes, and each system's bottom-rated third
function Show-TopLeft ([string]$Snapshot) {
    $lf = New-Object Windows.Forms.Form
    $lf.Text = 'Top games: what is left out'; $lf.Font = $font; $lf.Icon = $form.Icon; $lf.ShowInTaskbar = $false
    $lf.StartPosition = 'CenterParent'; $lf.Add_Load({ Enable-Resize $this }); $lf.MinimizeBox = $false
    $lf.ClientSize = New-Object Drawing.Size(560, 460); $lf.BackColor = $Theme.Surface; $lf.KeyPreview = $true
    $script:ly = 12
    $text = {
        param([string]$s, [bool]$bold = $false, $fg = $Theme.Text)
        $lb = New-Object Windows.Forms.Label; $lb.Text = $s; $lb.ForeColor = $fg; $lb.Location = New-Object Drawing.Point(16, $script:ly)
        $lb.MaximumSize = New-Object Drawing.Size(528, 0); $lb.AutoSize = $true
        if ($bold) { $lb.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $lb.ForeColor = $Theme.Gold }
        $lf.Controls.Add($lb); $script:ly += $lb.PreferredHeight + 4
    }
    $box = { param([string]$label, [bool]$on) $c = Add-Check $lf $label 16 $script:ly $on '' 528; $script:ly += 24; $c }
    $s = $script:topLeft
    & $text 'Packs and compilations are never ranked: their games are, on their own.' $false $Theme.Muted
    & $text "Kinds of games (by the LaunchBox Games Database's genres)" $true
    $kinds = [ordered]@{}
    foreach ($row in @(@('education', 'Educational games (learning, typing, drawing...)'), @('casino', 'Casino games (pachinko, slots, poker, blackjack...)'),
                       @('quiz', 'Quiz and trivia games'), @('board', 'Board games (chess, mahjong, shogi, Monopoly...)'))) {
        $kinds[$row[0]] = & $box $row[1] ($s.Kinds -contains $row[0])
    }
    & $text 'Made outside the usual way' $true
    $homebrew = & $box 'Homebrew (made by fans or small makers, often long after the system)' $s.Homebrew
    $unl = & $box 'Unlicensed games (bootlegs, unofficial carts, arcade bootlegs)' $s.Unlicensed
    & $text 'Too few votes' $true
    & $text 'A game rated by only a few people is not ranked. Empty: the bar is set per system (about 20 votes on big systems, 3 on small ones like the WonderSwan; 30 on the C64, or 20 for games IGDB knows). 0: no minimum.' $false $Theme.Muted
    $lb = New-Object Windows.Forms.Label; $lb.Text = 'Minimum votes'; $lb.ForeColor = $Theme.Text; $lb.Location = New-Object Drawing.Point(16, ($script:ly + 3)); $lb.Size = New-Object Drawing.Size(120, 18); $lf.Controls.Add($lb)
    $mv = New-Object Windows.Forms.TextBox; $mv.Location = New-Object Drawing.Point(140, $script:ly); $mv.Size = New-Object Drawing.Size(80, 23); $mv.Text = $s.MinVotes
    $mv.BackColor = $Theme.Input; $mv.ForeColor = $Theme.Text; $mv.BorderStyle = 'FixedSingle'; $lf.Controls.Add($mv); $script:ly += 32
    & $text 'Quality cut' $true
    $fill = & $box "Fill up to the top N with each system's bottom-rated third too" $s.Fill
    & $text 'Off: the bottom-rated third of each system is left out (that is where the shovelware is), so a system can get fewer.' $false $Theme.Muted
    $btnOk = New-Object Windows.Forms.Button; $btnOk.Text = 'OK'; $btnOk.Tag = 'primary'; $btnOk.Location = New-Object Drawing.Point(360, ($script:ly + 8)); $btnOk.Size = New-Object Drawing.Size(90, 28)
    $btnCancel = New-Object Windows.Forms.Button; $btnCancel.Text = 'Cancel'; $btnCancel.Location = New-Object Drawing.Point(456, ($script:ly + 8)); $btnCancel.Size = New-Object Drawing.Size(90, 28)
    $lf.Controls.Add($btnOk); $lf.Controls.Add($btnCancel)
    $lf.ClientSize = New-Object Drawing.Size(560, ($script:ly + 48))
    Set-Dark $lf
    $script:topLeftForm = @{ Form = $lf; Kinds = $kinds; Homebrew = $homebrew; Unlicensed = $unl; Fill = $fill; MinVotes = $mv }
    $btnOk.Add_Click({
        $f = $script:topLeftForm
        $m = $f.MinVotes.Text.Trim()
        if ($m -and $m -notmatch '^\d+$') { [void][Windows.Forms.MessageBox]::Show($f.Form, 'Minimum votes: a number (0 or more), or empty for the per-system bar.', 'Top games'); return }
        $script:topLeft = @{ Kinds = @($f.Kinds.Keys | Where-Object { $f.Kinds[$_].Checked }); Homebrew = $f.Homebrew.Checked; Unlicensed = $f.Unlicensed.Checked
                             Fill = $f.Fill.Checked; MinVotes = $m }
        $f.Form.Close(); Update-TopInfo
    })
    $btnCancel.Add_Click({ $script:topLeftForm.Form.Close() })
    $lf.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $script:topLeftForm.Form.Close() } })
    if ($Snapshot) {
        $lf.Show(); $lf.TopMost = $true; $lf.ActiveControl = $btnCancel
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($lf.Width, $lf.Height); $lf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $lf.Width, $lf.Height))); $bmp.Save($Snapshot)
        $lf.Close(); $lf.Dispose(); return
    }
    [void]$lf.ShowDialog($form)
    $lf.Dispose()
}
function Get-TopRanksDir { Join-Path $(if ($txtWork.Text.Trim()) { $txtWork.Text.Trim() } else { $WorkRoot }) 'top-games\ranks' }
# @(rated games, ranked by the last plan or build, above the quality cut there, how many can be kept) for a
# system; the last plan's numbers are $null when it didn't do that system
function Get-TopKnownRow ([string]$Sys) {
    $rated = if ($script:topCounts) { [int]$script:topCounts[$Sys] } else { 0 }
    $ranked = $null; $above = $null
    $f = Join-Path (Get-TopRanksDir) "$Sys.tsv"
    if (Test-Path -LiteralPath $f) {
        $max = 0
        foreach ($line in [IO.File]::ReadAllLines($f, [Text.Encoding]::UTF8)) {
            $p = $line.Split("`t")
            if (($p[0] -eq 'K' -or $p[0] -eq 'S') -and $p.Count -gt 2 -and $p[2] -match '^\d+$') { if ([int]$p[2] -gt $max) { $max = [int]$p[2] } }
            elseif ($p[0] -eq 'L' -and $p.Count -gt 1 -and $p[1] -match '^\d+$') { $above = [int]$p[1] }
        }
        $ranked = $max; if ($null -eq $above) { $above = $ranked }
    }
    return @($rated, $ranked, $above, $above)
}
# A table of each system's rated games (LaunchBox) and, from the last plan or build, how many were ranked and how many
# can be kept (above the quality cut: not in the bottom third): to choose how many games to ask for
function Show-TopKnown ([string]$Snapshot) {
    $tops = Get-TopNumbers; $picked = @(Get-SelectedSystems); $nums = [ordered]@{}; $can = @{}; $says = @{}; $inv = [Globalization.CultureInfo]::InvariantCulture
    $kf = New-Object Windows.Forms.Form
    $kf.Text = 'Top games: how many of each system'; $kf.Font = $font; $kf.Icon = $form.Icon; $kf.ShowInTaskbar = $false
    $kf.StartPosition = 'CenterParent'; $kf.Add_Load({ Enable-Resize $this }); $kf.MinimizeBox = $false
    $kf.BackColor = $Theme.Surface; $kf.KeyPreview = $true
    $note = { param([string]$s, [int]$y) $lb = New-Object Windows.Forms.Label; $lb.Text = $s; $lb.ForeColor = $Theme.Muted; $lb.Location = New-Object Drawing.Point(16, $y)
              $lb.MaximumSize = New-Object Drawing.Size(670, 0); $lb.AutoSize = $true; $kf.Controls.Add($lb); $lb }
    $top = & $note 'Type how many games you want of each system. A system with fewer gives all it can. Systems not ticked on the Collection tab are greyed.' 12
    $y = 12 + $top.PreferredHeight + 8
    $cols = @(@('System', 16, 220, 'Left'), @('Rated games', 236, 100, 'Right'), @('Ranked', 336, 80, 'Right'), @('Can be kept', 416, 90, 'Right'), @('Keep the top', 506, 96, 'Right'), @('', 602, 84, 'Right'))
    $cell = {
        param([string]$s, $c, [int]$y, $fg, $bg, [bool]$bold = $false)
        $lb = New-Object Windows.Forms.Label; $lb.Text = $s; $lb.ForeColor = $fg; $lb.BackColor = $bg; $lb.AutoSize = $false
        $lb.Location = New-Object Drawing.Point($c[1], $y); $lb.Size = New-Object Drawing.Size($c[2], 20); $lb.Padding = New-Object Windows.Forms.Padding(6, 0, 6, 0)
        $lb.TextAlign = if ($c[3] -eq 'Left') { 'MiddleLeft' } else { 'MiddleRight' }
        if ($bold) { $lb.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold) }
        $lb.Tag = $fg; $kf.Controls.Add($lb); $lb
    }
    foreach ($c in $cols) { $null = & $cell $c[0] $c $y $Theme.Gold $Theme.Input $true }
    $y += 22; $r = 0
    foreach ($s in $SystemList.Keys) {
        $row = Get-TopKnownRow $s; $on = $picked -contains $s
        $fg = if ($on) { $Theme.Text } else { $Theme.Muted }; $bg = if ($r % 2) { $Theme.Back } else { $Theme.Surface }
        $vals = @("$($SystemList[$s]) ($s)", $(if ($script:topCounts) { $row[0].ToString('N0', $inv) } else { '-' }),
                  $(if ($null -eq $row[1]) { '-' } else { $row[1].ToString('N0', $inv) }), $(if ($null -eq $row[2]) { '-' } else { $row[2].ToString('N0', $inv) }), '')
        for ($i = 0; $i -lt 4; $i++) { $null = & $cell $vals[$i] $cols[$i] $y $fg $bg }
        $null = & $cell '' @('', 506, 38, 'Right') $y $fg $bg; $says[$s] = & $cell '' @('', 596, 90, 'Right') $y $fg $bg; $can[$s] = $row[3]
        $t = New-Object Windows.Forms.TextBox; $t.AutoSize = $false; $t.Location = New-Object Drawing.Point(544, $y); $t.Size = New-Object Drawing.Size(52, 20); $t.TextAlign = 'Right'; $t.MaxLength = 5; $t.Text = "$(Get-TopOf $tops $s)"; $t.Tag = $s
        $kf.Controls.Add($t); $nums[$s] = $t
        $y += 20; $r++
    }
    $script:topKnown = @{ Form = $kf; Nums = $nums; Can = $can; Says = $says; Picked = $picked; Base = $tops.Base; Num = $null }
    $judge = { param($t) $w = $script:topKnown; $s = [string]$t.Tag; $c = $w.Can[$s]; $v = $t.Text.Trim(); $lb = $w.Says[$s]; $short = $null -ne $c -and $v -match '^\d+$' -and [int]$v -gt $c
        $lb.Text = $(if ($null -eq $c -or $v -notmatch '^\d+$') { '' } elseif ($short) { "only $($c.ToString('N0', [Globalization.CultureInfo]::InvariantCulture))" } else { 'full' }); $lb.ForeColor = $(if ($short -and $w.Picked -contains $s) { $Theme.Danger } else { $Theme.Muted }); $lb.Tag = $lb.ForeColor }
    foreach ($t in $nums.Values) { & $judge $t; $t.Add_TextChanged({ & $script:topKnown.Judge $this }) }
    $script:topKnown.Judge = $judge
    $y += 8
    $null = Add-Label $kf 'Fill in the top' 16 ($y + 4) 92
    $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point(110, $y); $t.Width = 52; $t.TextAlign = 'Right'; $t.MaxLength = 5; $t.Text = "$($tops.Base)"; $kf.Controls.Add($t); $script:topKnown.Num = $t
    $null = Add-Label $kf 'for:' 170 ($y + 4) 28
    $b = Add-Button $kf 'Disc systems' 200 $y 110 24; $b.Add_Click({ $w = $script:topKnown; foreach ($s in $w.Nums.Keys) { if ($DiscNames -contains $s) { $w.Nums[$s].Text = $w.Num.Text.Trim() } } })
    $b = Add-Button $kf 'Cartridge systems' 316 $y 130 24; $b.Add_Click({ $w = $script:topKnown; foreach ($s in $w.Nums.Keys) { if ($DiscNames -notcontains $s -and $s -ne 'ARCADE') { $w.Nums[$s].Text = $w.Num.Text.Trim() } } })
    $b = Add-Button $kf 'Every system' 452 $y 110 24; $b.Add_Click({ $w = $script:topKnown; foreach ($x in $w.Nums.Values) { $x.Text = $w.Num.Text.Trim() } })
    $y += 26
    $foot = & $note ('Rated games: rated by the LaunchBox Games Database (hacks ' + $(if ($chkTopHacks.Checked) { 'included' } else { 'not counted' }) +
                     "). Ranked and Can be kept come from the last plan or build (`"-`": not done yet): ranked games have enough votes; all but the bottom-rated third can be kept (all of them with `"Fill`" in Leave out...).") ($y + 8)
    $y += 8 + $foot.PreferredHeight + 8
    $btnOk = Add-Button $kf 'OK' 500 $y 90 28; $btnOk.Tag = 'primary'; $kf.AcceptButton = $btnOk
    $btnClose = Add-Button $kf 'Cancel' 596 $y 90 28; $kf.CancelButton = $btnClose
    $btnOk.Add_Click({
        $w = $script:topKnown; $bad = @($w.Nums.Keys | Where-Object { $w.Nums[$_].Text.Trim() -notmatch '^\d*[1-9]\d*$' })[0]
        if ($bad) { [void][Windows.Forms.MessageBox]::Show("$($SystemList[$bad]): give the number of games as a number, 1 or more. To leave a system out, untick it on the Collection tab.", 'Top games'); return }
        $all = @($w.Nums.Values | ForEach-Object { [int]$_.Text.Trim() })
        # the number most systems have goes in the box on the tab; the others are kept as their own
        $base = $(if ($all -contains $w.Base) { $w.Base } else { [int]@($all | Group-Object | Sort-Object Count -Descending)[0].Name })
        $script:topBy = [ordered]@{}; foreach ($s in $w.Nums.Keys) { $v = [int]$w.Nums[$s].Text.Trim(); if ($v -ne $base) { $script:topBy[$s] = $v } }
        $txtTopN.Text = "$base"; $w.Form.Close(); Update-TopInfo; Save-Settings
    })
    $kf.ClientSize = New-Object Drawing.Size(702, ($y + 40))
    Set-Dark $kf
    foreach ($c in $kf.Controls) { if ($c -is [Windows.Forms.Label] -and $c.Tag -is [Drawing.Color]) { $c.ForeColor = $c.Tag } }   # the table's own colours
    $script:topKnownForm = $kf
    $btnClose.Add_Click({ $script:topKnownForm.Close() })
    if ($Snapshot) {
        $kf.Show(); $kf.TopMost = $true
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($kf.Width, $kf.Height); $kf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $kf.Width, $kf.Height))); $bmp.Save($Snapshot)
        $kf.Close(); $kf.Dispose(); return
    }
    [void]$kf.ShowDialog($form)
    $kf.Dispose()
}
function Get-TopArgs ([switch]$Plan) {
    $t = $txtTop.Text.Trim()
    $why = Get-TopProblem $t; if ($why) { throw $why }
    $sys = @(Get-SelectedSystems); if (-not $sys.Count) { throw 'Tick at least one system (Collection tab).' }
    if ($txtTopN.Text.Trim() -notmatch '^\d*[1-9]\d*$') { throw 'How many games of each system: give a number, 1 or more.' }
    $a = New-Object System.Collections.Generic.List[string]
    $a.Add('-Target'); $a.Add($t); $a.Add('-Top'); $tops = Get-TopNumbers; foreach ($k in @($tops.By.Keys)) { if ($sys -notcontains $k) { $tops.By.Remove($k) } }; $a.Add((Get-TopText $tops))
    if ($sys.Count -lt $SystemList.Count) { $a.Add('-Only'); $a.Add($sys -join ',') }
    if ($Plan) { $a.Add('-Plan') }
    if ($chkTopRules.Checked) {
        if (@($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0) { $a.Add('-DropAll') }
        else { foreach ($k in $catChecks.Keys) { if ($catChecks[$k].Checked) { $a.Add("-$k") } } }
        if ($txtKeep.Text.Trim()) { $a.Add('-KeepTitle'); $a.Add($txtKeep.Text.Trim()) }
    } else { $a.Add('-IgnoreRules') }
    foreach ($k in $otherChecks.Keys) { if ($otherChecks[$k].Checked -and $k -ne 'DropHacks') { $a.Add("-$k") } }
    if ($chkTopRules.Checked -and $chkOnlyRegions.Checked) { $a.Add('-OnlyRegions') }
    if ($chkTopHacks.Checked) { $a.Add('-IncludeHacks') }
    $s = $script:topLeft
    $a.Add('-LeaveOut'); $a.Add($(if ($s.Kinds.Count) { @('education', 'casino', 'quiz', 'board' | Where-Object { $s.Kinds -contains $_ }) -join ',' } else { 'none' }))
    if ($s.Unlicensed -and -not $a.Contains('-DropUnlicensed')) { $a.Add('-DropUnlicensed') }
    if ($s.Homebrew -and -not $a.Contains('-DropHomebrew')) { $a.Add('-DropHomebrew') }
    if ($s.MinVotes.Trim()) { $a.Add('-MinVotes'); $a.Add($s.MinVotes.Trim()) }
    if ($s.Fill) { $a.Add('-Fill') }
    if ($chkNoZip.Checked) { $a.Add('-NoZip') }
    if ($txtWork.Text.Trim()) { $a.Add('-Workspace'); $a.Add($txtWork.Text.Trim()) }
    $order = @(Get-RegionOrder); if (-not $order.Count) { throw 'Tick at least one region (Regions tab).' }
    $a.Add('-RegionOrder'); $a.Add($order -join ',')
    return , $a.ToArray()
}
function Start-TopGames ([switch]$Plan) {
    try { $a = Get-TopArgs -Plan:$Plan } catch { [void][Windows.Forms.MessageBox]::Show($form, $_.Exception.Message, 'Top games'); return }
    if (-not $Plan) {
        $msg = "Build a collection of $(Get-TopWords (ConvertTo-Top $a[[Array]::IndexOf($a, '-Top') + 1])) in`n`n$($txtTop.Text.Trim())`n`nEverything the last top-games build wrote there is deleted first. " +
               "This is an experimental feature: use a folder you don't mind clearing."
        if ([Windows.Forms.MessageBox]::Show($form, $msg, 'Build top games (experimental)', 'OKCancel', 'Warning') -ne 'OK') { return }
    }
    Start-Script 'Get-TopGames.ps1' $a $(if ($Plan) { 'Plan top games' } else { 'Build top games' })
}

# How to get the IGDB and RAWG keys (links), and boxes to save them as user environment variables
function Show-TopKeys ([string]$Snapshot) {
    $kf = New-Object Windows.Forms.Form
    $kf.Text = 'Rating keys (optional)'; $kf.Font = $font; $kf.Icon = $form.Icon; $kf.ShowInTaskbar = $false
    $kf.StartPosition = 'CenterParent'; $kf.Add_Load({ Enable-Resize $this }); $kf.MinimizeBox = $false
    $kf.ClientSize = New-Object Drawing.Size(600, 560); $kf.BackColor = $Theme.Surface; $kf.KeyPreview = $true
    $script:ky = 12
    $text = {
        param([string]$s, [bool]$bold = $false, $fg = $Theme.Text)
        $lb = New-Object Windows.Forms.Label; $lb.Text = $s; $lb.ForeColor = $fg; $lb.Location = New-Object Drawing.Point(16, $script:ky)
        $lb.MaximumSize = New-Object Drawing.Size(568, 0); $lb.AutoSize = $true
        if ($bold) { $lb.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $lb.ForeColor = $Theme.Gold }
        $kf.Controls.Add($lb); $script:ky += $lb.PreferredHeight + 6; $lb
    }
    $link = {
        param([string]$label, [string]$url)
        $ll = New-Object Windows.Forms.LinkLabel; $ll.Text = "$label  ($url)"; $ll.Tag = $url; $ll.Location = New-Object Drawing.Point(28, $script:ky); $ll.AutoSize = $true
        $ll.LinkColor = $Theme.Info; $ll.ActiveLinkColor = $Theme.Gold; $ll.VisitedLinkColor = $Theme.Info; $ll.LinkBehavior = 'HoverUnderline'
        $ll.Add_LinkClicked({ Start-Process $this.Tag })
        $kf.Controls.Add($ll); $script:ky += $ll.PreferredHeight + 6
    }
    & $text 'Without keys, top games uses the LaunchBox Games Database (and for arcade games Progetto-SNAPS), and speedrun.com and Wikipedia vouch for games rated by too few people (no key needed). IGDB, RAWG and RetroAchievements make the ranking better; each needs a free key. A run never stops without them.' $false $Theme.Muted | Out-Null
    & $text 'IGDB (critic and user ratings, and how many play a game: vouches too; run by Twitch)' $true | Out-Null
    & $text '1. Sign in to Twitch (a free account; Twitch asks you to turn on two-factor authentication first).' | Out-Null
    & $link 'Twitch developer sign-in' 'https://dev.twitch.tv/login'
    & $text '2. Register an application: any name, OAuth Redirect URL http://localhost, category Application Integration, client type Confidential. 3. Open it (Manage): copy the Client ID; press New Secret and copy the secret.' | Out-Null
    & $link 'Twitch developer console: your applications' 'https://dev.twitch.tv/console/apps'
    & $link 'IGDB: getting started' 'https://api-docs.igdb.com/#account-creation'
    & $text 'RAWG (user ratings)' $true | Out-Null
    & $text '1. Make a free account. 2. Press "Get API Key" on the API page (for what it is for, e.g. "personal ROM collection tool").' | Out-Null
    & $link 'RAWG sign-up' 'https://rawg.io/signup'
    & $link 'RAWG API page' 'https://rawg.io/apidocs'
    & $text 'RetroAchievements (how many people play a game: vouches for games rated by too few people)' $true | Out-Null
    & $text '1. Make a free account (Sign up; confirm your email). 2. In your settings (control panel), copy the Web API Key.' | Out-Null
    & $link 'RetroAchievements' 'https://retroachievements.org'
    & $link 'RetroAchievements settings (Web API Key)' 'https://retroachievements.org/controlpanel.php'
    & $text 'Paste them here. They are saved as your own settings (user environment variables IGDB_CLIENT_ID, IGDB_CLIENT_SECRET, RAWG_API_KEY, RA_API_KEY), never in the tools folder: keep them to yourself.' $false $Theme.Muted | Out-Null
    $boxes = [ordered]@{}
    foreach ($row in @(@('IGDB_CLIENT_ID', 'IGDB Client ID', $false), @('IGDB_CLIENT_SECRET', 'IGDB Client Secret', $true), @('RAWG_API_KEY', 'RAWG key', $true), @('RA_API_KEY', 'RetroAchievements key', $true))) {
        $lb = New-Object Windows.Forms.Label; $lb.Text = $row[1]; $lb.ForeColor = $Theme.Text; $lb.Location = New-Object Drawing.Point(16, ($script:ky + 3)); $lb.Size = New-Object Drawing.Size(150, 18); $kf.Controls.Add($lb)
        $tb = New-Object Windows.Forms.TextBox; $tb.Location = New-Object Drawing.Point(170, $script:ky); $tb.Size = New-Object Drawing.Size(414, 23); $tb.Text = Get-SavedKey $row[0]
        $tb.BackColor = $Theme.Input; $tb.ForeColor = $Theme.Text; $tb.BorderStyle = 'FixedSingle'; if ($row[2]) { $tb.UseSystemPasswordChar = $true }
        $kf.Controls.Add($tb); $boxes[$row[0]] = $tb; $script:ky += 30
    }
    $btnSave = New-Object Windows.Forms.Button; $btnSave.Text = 'Save'; $btnSave.Tag = 'primary'; $btnSave.Location = New-Object Drawing.Point(400, ($script:ky + 6)); $btnSave.Size = New-Object Drawing.Size(90, 28)
    $btnCancel = New-Object Windows.Forms.Button; $btnCancel.Text = 'Cancel'; $btnCancel.Location = New-Object Drawing.Point(496, ($script:ky + 6)); $btnCancel.Size = New-Object Drawing.Size(90, 28)
    $kf.Controls.Add($btnSave); $kf.Controls.Add($btnCancel)
    $kf.ClientSize = New-Object Drawing.Size(600, ($script:ky + 48))
    Set-Dark $kf
    $script:topKeys = @{ Form = $kf; Boxes = $boxes }
    $btnSave.Add_Click({
        foreach ($name in $script:topKeys.Boxes.Keys) {
            $val = $script:topKeys.Boxes[$name].Text.Trim()
            if ($val -ne "$(Get-Remembered $name)") { Set-Remembered $name $val }
            [Environment]::SetEnvironmentVariable($name, $(if ($val) { $val } else { $null }), 'Process')
        }
        $script:topKeys.Form.Close(); Update-TopInfo
    })
    $btnCancel.Add_Click({ $script:topKeys.Form.Close() })
    $kf.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $script:topKeys.Form.Close() } })
    if ($Snapshot) {
        $kf.Show(); $kf.TopMost = $true; $kf.ActiveControl = $btnCancel
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($kf.Width, $kf.Height); $kf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $kf.Width, $kf.Height))); $bmp.Save($Snapshot)
        $kf.Close(); $kf.Dispose(); return
    }
    [void]$kf.ShowDialog($form)
    $kf.Dispose()
}
$btnTopBrowse.Add_Click({ $p = Select-Folder 'A new or empty folder for the top games' $txtTop.Text.Trim(); if ($p) { $txtTop.Text = $p } })
$txtTop.Add_TextChanged({ Update-TopInfo }); $txtTopN.Add_TextChanged({ Update-TopInfo })
foreach ($r in $topRadios.Values) { $r.Add_CheckedChanged({ if ($this.Checked) { Update-TopInfo } }) }
$chkTopHacks.Add_CheckedChanged({ Update-TopInfo })
$btnTopKeys.Add_Click({ Show-TopKeys })
$btnTopLeft.Add_Click({ Show-TopLeft })
$btnTopKnown.Add_Click({ Show-TopKnown })
$btnTopPlan.Add_Click({ Start-TopGames -Plan })
$btnTopRun.Add_Click({ Start-TopGames })
$btnTopOpen.Add_Click({ $t = $txtTop.Text.Trim(); if ($t -and (Test-Path -LiteralPath $t)) { Start-Process explorer.exe -ArgumentList "`"$t`"" } })

# ---- Log tab
$script:txtHost = New-Object Windows.Forms.TextBox; $script:txtHost.Text = [string](Get-Setting 'HostTarget' '')   # a collection of its own to host
$script:hostFolder = ''   # the folder being hosted
$pgServers = New-Tab 'Servers'   # (filled in further down, once its functions are there)
$chkAutoPush = Add-Check $pgServers '' 8 256 $false '' 534
# ---- Settings tab
$pgSet = New-Tab 'Settings'
Add-Label $pgSet 'Folders' 8 8 -Bold | Out-Null
Add-Label $pgSet 'Temporary folder for unpacking (blank = default):' 8 28 530 | Out-Null
$txtWork = New-Object Windows.Forms.TextBox; $txtWork.Location = New-Object Drawing.Point(8, 47); $txtWork.Size = New-Object Drawing.Size(420, 23); $txtWork.Text = Get-Setting 'Workspace' ''; $pgSet.Controls.Add($txtWork)
$tips.SetToolTip($txtWork, "Default: $WorkRoot. Needs room for your biggest archive unpacked.")
$btnWork = Add-Button $pgSet 'Browse...' 436 45 106
Add-Label $pgSet "Folder holding your game sets (blank = $(if ($SetsRoot.Length -gt 46) { $SetsRoot.Substring(0, 12) + '...' + $SetsRoot.Substring($SetsRoot.Length - 31) } elseif ($SetsRoot) { $SetsRoot } else { 'none' })):" 8 80 534 | Out-Null
$txtSets = New-Object Windows.Forms.TextBox; $txtSets.Location = New-Object Drawing.Point(8, 99); $txtSets.Size = New-Object Drawing.Size(420, 23); $txtSets.Text = Get-Setting 'SetsFolder' ''; $pgSet.Controls.Add($txtSets)
$tips.SetToolTip($txtSets, 'The built-in source folders, Homebrew Downloads and the default Acquired ROMs are in this folder (ROM_SETS).')
$btnSets = Add-Button $pgSet 'Browse...' 436 97 106
Add-Label $pgSet 'Building' 8 140 -Bold | Out-Null
$chkNoZip = Add-Check $pgSet "Don't zip cartridge ROMs" 8 158 ($savedSw -contains 'NoZip') 'Copies unzipped ROMs as they are (-NoZip). Disc games are always zipped.' 400
Add-Label $pgSet 'Game databases' 8 198 300 -Bold | Out-Null
Add-Label $pgSet 'Download them again when older than (days):' 8 220 270 | Out-Null
$numAge = New-Object Windows.Forms.NumericUpDown; $numAge.Location = New-Object Drawing.Point(282, 217); $numAge.Size = New-Object Drawing.Size(60, 23); $numAge.Minimum = 1; $numAge.Maximum = 365; $numAge.Value = [int](Get-Setting 'MaxAgeDays' 30); $pgSet.Controls.Add($numAge)
$chkRefresh = Add-Check $pgSet 'Download them all again on the next run' 8 240 $false 'For that run only (-RefreshDats).' 400
Add-Label $pgSet 'Updates to these tools' 8 280 -Bold | Out-Null
$chkAskUpd = Add-Check $pgSet 'Ask before a run (once a day at most)' 8 298 ([bool](Get-Setting 'AskUpdates' $true)) '' 400
$script:updateAsked = [string](Get-Setting 'UpdateAsked' '')   # the day a run last asked
Add-Label $pgSet 'This window' 8 338 -Bold | Out-Null
$btnResetSettings = Add-Button $pgSet 'Reset window settings...' 8 358 170 26
$tips.SetToolTip($btnResetSettings, "Every choice in this window back to its default (a copy of your current ones is kept).`nYour sources file, exceptions, saved devices and Generic profiles stay as they are.")
$chkPortable = Add-Check $pgSet 'Keep my settings with these tools (portable)' 192 360 (Test-PortableOn) ("For a copy on a USB drive: your settings, exceptions, saved devices, servers and lists go along in its folder,`n" +
    'and nothing is left on the computers you use it on. Folders on that drive are found again when it has another letter.') 340
$script:NoSave = $false   # Reset window settings: closing doesn't save the old choices again
$pgLog = New-Tab 'Log'
$txtLog = New-Object Windows.Forms.TextBox; $txtLog.Multiline = $true; $txtLog.ScrollBars = 'Both'; $txtLog.ReadOnly = $true
$txtLog.Font = New-Object Drawing.Font('Consolas', 8.5); $txtLog.Location = New-Object Drawing.Point(4, 4); $txtLog.Size = New-Object Drawing.Size(538, 408)
$txtLog.BackColor = [Drawing.Color]::FromArgb(16, 16, 20); $txtLog.ForeColor = [Drawing.Color]::Gainsboro
$pgLog.Controls.Add($txtLog)
$script:wrapLog = [bool](Get-Setting 'WrapLog' $false)   # long lines folded, in every log
$txtLog.WordWrap = $script:wrapLog
$script:wrapBoxes = New-Object Collections.ArrayList; $script:wrapTicks = New-Object Collections.ArrayList; [void]$script:wrapBoxes.Add($txtLog)
function Set-LogWrap ([bool]$On) {
    $script:wrapLog = $On
    foreach ($t in @($script:wrapBoxes)) { if ($t.IsDisposed) { $script:wrapBoxes.Remove($t) } else { $t.WordWrap = $On } }
    foreach ($c in @($script:wrapTicks)) { if ($c.IsDisposed) { $script:wrapTicks.Remove($c) } else { $c.Checked = $On } }
    Save-Settings
}
# The tick box that folds long lines, for every log at once
function Add-WrapCheck ($Parent, [int]$X, [int]$Y) {
    $c = Add-Check $Parent 'Wrap lines' $X $Y $script:wrapLog "Folds long lines to the width of the box, here and in the other logs.`nUnticked, scroll sideways with the bar below." 100
    $c.Add_Click({ Set-LogWrap $this.Checked }); [void]$script:wrapTicks.Add($c)
}
Add-WrapCheck $pgLog 4 413

# ---- buttons
$btnPlan = Add-Button $panel 'Plan' 10 524 84 34; $tips.SetToolTip($btnPlan, 'Dry run: show what would happen, change nothing.')
$btnRun = Add-Button $panel 'Run' 100 524 84 34; $btnRun.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $btnRun.Tag = 'primary'
$btnStop = Add-Button $panel 'Stop' 190 524 70 34; $btnStop.Enabled = $false
$btnMine = Add-Button $panel 'Missing games...' 266 524 110 34; $tips.SetToolTip($btnMine, $MineTip)
$btnWipe = Add-Button $panel 'Wipe target...' 382 524 94 34; $btnWipe.Tag = 'danger'
$tips.SetToolTip($btnWipe, 'Remove the collection in the target: only files these scripts made. Shows what would go and asks first.')
$btnOpen = Add-Button $panel 'Open target' 482 524 82 34
$btnUpdate = Add-Button $panel 'Check for updates' 436 10 128 28
# Background music: assets\music.mp3 on a loop, through Windows' own media player; Mute is remembered
$MusicPath = Join-Path $ToolsRoot 'assets\music.mp3'
$script:musicMuted = [bool](Get-Setting 'MusicMuted' $false)
$script:music = $null
if (Test-Path -LiteralPath $MusicPath) {
    try {
        Add-Type -AssemblyName PresentationCore
        $script:music = New-Object Windows.Media.MediaPlayer
        $script:music.Open([Uri]$MusicPath)
        $script:music.Add_MediaEnded({ $script:music.Position = [TimeSpan]::Zero; $script:music.Play() })
    } catch { $script:music = $null }
}
$btnMusic = Add-Button $panel '' 336 10 94 28
# Says whether the music plays: gold "Music: on" with a gold edge, grey "Music: off"
function Show-Music {
    $note = [string][char]0x266A
    if (-not $script:music) { $btnMusic.Text = 'No music'; $btnMusic.Enabled = $false; return }
    $on = -not $script:musicMuted
    $btnMusic.Text = "$note  Music: $(if ($on) { 'on' } else { 'off' })"
    $btnMusic.ForeColor = if ($on) { $Theme.Gold } else { $Theme.Muted }
    $btnMusic.FlatAppearance.BorderColor = if ($on) { $Theme.Gold } else { $Theme.Border }
}
$btnMusic.Add_Click({
    $script:musicMuted = -not $script:musicMuted
    if ($script:music) { if ($script:musicMuted) { $script:music.Stop() } else { $script:music.Play() } }
    Show-Music
})
# the music shipped with the tools is credited on the tooltip while it is the one there (CC BY-NC 4.0)
$musicTip = 'Background music: click to turn it off or on. Remembered for next time.'
if ((Test-Path -LiteralPath $MusicPath) -and (Get-Item -LiteralPath $MusicPath).Length -eq 3976404) { $musicTip = "Sabrepulse - Famicom Connection  (CC BY-NC 4.0)`n$musicTip" }
$tips.SetToolTip($btnMusic, $musicTip)
$btnBug = Add-Button $panel 'Report a bug' 240 10 92 28
# the picture's own button, in its corner (right-clicking the picture opens the same menu)
$picMenu = New-Object Windows.Forms.ContextMenuStrip
$miPicChoose = $picMenu.Items.Add('Choose a picture...')
$miPicDefault = $picMenu.Items.Add("Kid-Boffo's poster (default)")
$picMenu.Add_Opening({ $miPicDefault.Enabled = $script:customPicture })
$miPicChoose.Add_Click({
    $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = 'A picture for the window'
    $d.Filter = 'Pictures|*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.tif;*.tiff|All files|*.*'
    if ($d.ShowDialog($form) -ne 'OK') { return }
    if (-not (Save-CustomPicture $d.FileName)) { [void][Windows.Forms.MessageBox]::Show("That file could not be read as a picture:`n$($d.FileName)", 'Picture', 'OK', 'Warning'); return }
    $script:customPicture = $true; Show-Picture; Save-Settings
})
$miPicDefault.Add_Click({
    $script:customPicture = $false; Show-Picture
    Remove-Item -LiteralPath $CustomPicturePath -Force -ErrorAction SilentlyContinue
    Save-Settings
})
$pic.ContextMenuStrip = $picMenu
$btnPicture = Add-Button $pic ([string][char]0x270E) ($picWidth - 34) 566 26 26   # the classic pencil
$btnPicture.Font = New-Object Drawing.Font('Segoe UI Symbol', 10); $btnPicture.Padding = New-Object Windows.Forms.Padding(0)
$btnPicture.Add_Click({ $picMenu.Show($btnPicture, (New-Object Drawing.Point($btnPicture.Width, 0)), [Windows.Forms.ToolStripDropDownDirection]::AboveLeft) })
$tips.SetToolTip($btnPicture, "Change the picture: your own, or Kid-Boffo's poster")
$btnBug.Add_Click({ Show-BugReport })
$tips.SetToolTip($btnBug, 'Tell us about something that went wrong: by email, or as a GitHub issue.')
Show-Music
$tips.SetToolTip($btnUpdate, 'Get the newest version of these tools from GitHub (git pull). Asks you to sign in if needed.')
# progress: a thin bar (filled when the work can be counted, a moving block when not) over the status line
$prog = New-Object Windows.Forms.Panel; $prog.Location = New-Object Drawing.Point(12, 565); $prog.Size = New-Object Drawing.Size(552, 6); $prog.Visible = $false
$progFill = New-Object Windows.Forms.Panel; $progFill.Location = New-Object Drawing.Point(0, 0); $progFill.Size = New-Object Drawing.Size(0, 6)
$prog.Controls.Add($progFill); $panel.Controls.Add($prog)
$status = Add-Label $panel 'Ready.' 12 574 552; $status.AutoEllipsis = $true
function New-Spinner ($Parent, [int]$X, [int]$Y) { $s = New-Object RomSpinner; $s.Location = New-Object Drawing.Point($X, $Y); $Parent.Controls.Add($s); $s }
$spinner = New-Spinner $panel 14 576   # turns while something runs

# ------------------------------------------------------------------ dark theme
$tabButtons = @()
$tabFont = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold)
$wide = @($tabs.TabPages | ForEach-Object { [Windows.Forms.TextRenderer]::MeasureText($_.Text, $tabFont, (New-Object Drawing.Size(999, 99)), 'NoPadding').Width })
$room = (554 - ($wide | Measure-Object -Sum).Sum - 2 * ($wide.Count - 1)) / $wide.Count; $x = 10.0; $ti = 0
foreach ($page in $tabs.TabPages) {
    $b = New-Object Windows.Forms.Button; $b.Text = $page.Text; $b.Tag = $page
    $b.Location = New-Object Drawing.Point([int]$x, 44); $b.Size = New-Object Drawing.Size([int][Math]::Floor($wide[$ti] + $room), 30); $b.Padding = New-Object Windows.Forms.Padding(0)
    $b.FlatStyle = 'Flat'; $b.FlatAppearance.BorderSize = 0; $b.Cursor = 'Hand'
    $b.Font = New-Object Drawing.Font('Segoe UI', 9)
    $b.Add_Click({ $tabs.SelectedTab = $this.Tag })
    $b.Add_Paint({   # the open tab's name in bold (a button would wrap it, for want of a few pixels)
        if ($tabs.SelectedTab -ne $this.Tag) { return }
        $_.Graphics.Clear($this.BackColor)
        [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $this.Text, $tabFont, $this.ClientRectangle, $this.ForeColor, [Windows.Forms.TextFormatFlags]'HorizontalCenter, VerticalCenter, SingleLine, NoPadding')
    })
    $panel.Controls.Add($b); $tabButtons += $b; $x += $wide[$ti] + $room + 2; $ti++
}
function Update-TabButtons {
    foreach ($b in $tabButtons) {
        $on = $tabs.SelectedTab -eq $b.Tag
        $b.BackColor = if ($on) { $Theme.Input } else { $Theme.Back }
        $b.ForeColor = if ($on) { $Theme.Gold } else { $Theme.Muted }
        $b.Invalidate()
    }
}
$tabs.Add_SelectedIndexChanged({ Update-TabButtons })

function Set-Dark ($Control) {
    foreach ($c in $Control.Controls) {
        switch ($c.GetType().Name) {
            'TabPage'   { $c.BackColor = $Theme.Surface; $c.ForeColor = $Theme.Text }
            'Label'     { if ($c.Font.Bold) { $c.ForeColor = $Theme.Gold } elseif ($c.ForeColor -ne $Theme.Info -and $c.ForeColor -ne $Theme.Good) { $c.ForeColor = $Theme.Muted } }
            'CheckBox'  { $c.ForeColor = $Theme.Text; $c.BackColor = [Drawing.Color]::Transparent }
            'RadioButton' { $c.ForeColor = $Theme.Text; $c.BackColor = [Drawing.Color]::Transparent }
            'TextBox'   { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            { $_ -in 'ListBox', 'RomGemList' } { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'CheckedListBox' { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'NumericUpDown' { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'ComboBox'  { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.FlatStyle = 'Flat' }
            'Button'    {
                if ($tabButtons -contains $c) { break }
                $c.FlatStyle = 'Flat'; $c.FlatAppearance.BorderSize = 1; $c.Cursor = 'Hand'
                $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.FlatAppearance.BorderColor = $Theme.Border
                $c.FlatAppearance.MouseOverBackColor = $Theme.Border
                if ($c.Tag -eq 'primary') { $c.BackColor = $Theme.Gold; $c.ForeColor = $Theme.Back; $c.FlatAppearance.BorderColor = $Theme.Gold; $c.FlatAppearance.MouseOverBackColor = [Drawing.Color]::FromArgb(235, 200, 130) }
                if ($c.Tag -eq 'danger') { $c.ForeColor = $Theme.Danger; $c.FlatAppearance.BorderColor = [Drawing.Color]::FromArgb(120, 60, 60) }
            }
        }
        if ($c.Controls.Count -and $c.GetType().Name -notin 'NumericUpDown', 'ComboBox') { Set-Dark $c }
    }
}
$panel.BackColor = $Theme.Back
$tabs.BackColor = $Theme.Back; $tabHost.BackColor = $Theme.Surface
Set-Dark $panel
Set-Dark $pic   # the Picture... button
Show-Music   # its colours, over the dark theme's
$title.ForeColor = $Theme.Blue
$form.Add_Shown({ Update-TabButtons })
$txtLog.BackColor = [Drawing.Color]::FromArgb(8, 10, 18); $txtLog.ForeColor = [Drawing.Color]::FromArgb(205, 214, 235)
$status.ForeColor = $Theme.Muted; $prog.BackColor = $Theme.Border; $progFill.BackColor = $Theme.Gold
$lblTopHead.ForeColor = $Theme.Danger   # experimental: a warning
Update-TabButtons
$chkDeleteLeftOut.ForeColor = $Theme.Danger   # deletes files
$btnRewind.ForeColor = $Theme.Gold; $btnRewind.Font = $boldFont; $btnRewind.Add_Click({ Show-Rewind }); $chkDeleteLeftOut.Add_CheckedChanged({ Show-Odd })
foreach ($b in $script:oddBoxes) { Set-OddLook $b; $b.Add_Click({ Show-OddWhy }) }; Show-Odd
$tips.BackColor = $Theme.Surface; $tips.ForeColor = $Theme.Text

# ------------------------------------------------------------------ list window
# Tick games in a system's missing list (the X: add them from your acquired folders) or in its skipped games
# (exceptions: never left out for their kind), with a search that narrows the list as you type.
$listSystem = [string](Get-Setting 'ListSystem' '')
$boldFont = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold)
$ListModes = @{
    missing = @{ Title = 'Missing here: your own collection'; Head = 'YOUR missing games, on this computer'
        Help = "Tick the games you want added. A ticked game is marked X in the system's missing list. When its file is in one of your acquired folders (or, with the option on the Add games tab, in your full sets), 'Add acquired games now' adds it. Where: 'In your sets' when the last search of your full sets found a version of it; 'Get a copy first' when you need to find one."
        Filters = @('All types', 'Licensed', 'Unlicensed', 'Homebrew'); TypeHead = 'Type'; Info = 'No-Intro name'
        None = 'No missing lists in this collection yet: run with List missing games ticked first.' }
    skipped = @{ Title = 'Skipped games: choose exceptions'; Head = 'Tick the games you want kept after all'
        Help = 'Games left out for their kind (board, puzzle, quiz, racing, learning, sports, multi-pack). A ticked game goes on your exceptions list, which applies to every system, and is kept from the next run: added to the folder if it is in your sets, listed as missing if not.'
        Filters = @('Everything', $WhereSets, $WhereGet); TypeHead = 'You have it?'; Info = 'Why it was skipped'
        None = 'No collection built in this target yet: run a build first.' }
    export = @{ Title = 'Games to export: choose what goes on the device'; Head = 'Tick the games you want on your device'
        Help = 'Your collection stays as it is: this only decides what an export copies. A saved device (Devices tab) has its own picks; the others share one list. To pick from nothing, clear the search and press Untick shown; ticking everything again goes back to exporting all.'
        Filters = @('All kinds', 'Game', 'Hack', '32X', 'SuperGrafx'); TypeHead = 'Type'; Info = 'File'
        None = 'No collection built in this target yet: run a build first.' }
}
$ListModes['server'] = @{ Title = 'Missing on the server'; Head = "THE SERVER'S missing games, not yours"
    Help = "Your own list is behind Missing here... Where: 'In your collection' (Push sends it), 'Sent, waiting there' (that computer has yet to add it), 'In your sets' or 'Get a copy first' (from the server's own missing-games lists)."
    Filters = @('All types', 'Licensed', 'Unlicensed', 'Homebrew', 'Hack'); TypeHead = 'Type'; Info = 'No-Intro name or file'
    None = 'Nothing is missing there: that server has every game in your collection.' }
$ListModes['games'] = @{ Title = 'Games on a server'; Head = 'Tick the games you want from this server'
    Help = 'Everything it has, whatever your rules say. Ticked games are fetched and added, and go on your exceptions, so your rules keep them from then on. The grey ones are in your collection already.'
    Filters = @('All types', 'Licensed', 'Unlicensed', 'Homebrew', 'Hack', 'Arcade'); TypeHead = 'Type'; Info = 'Your rules'
    None = 'No games found on that server.' }
$ListModes['remove'] = @{ Title = 'Remove games from this device'; Head = 'These games are on the device, but no longer go there'   # to take off it (Export-Roms.ps1 -Exact)
    Help = 'Ticked games are removed from the device, with their cover art; saves stay. Your collection is not changed. Not ticked to begin with: games only the device has, and files that differ from your copy.'
    Filters = @('Everything', 'In your collection', 'Only on the device'); TypeHead = 'Where else'; Info = 'Why'
    None = 'Nothing to remove: every game on this device goes there.' }
$ListModes['device'] = @{ Title = 'On this device'; Head = 'What is on this device, and what it does not get'   # every game for a device (Export-Roms.ps1 -GamesList)
    Help = "Tick a game that was left out, and the next export copies it: it becomes an exception of this device only. Untick a game, and exports skip it from then on; if it is on the device already, it stays there until you use Remove games... Grey games can't be ticked."
    Filters = @('Everything', 'On the device', 'Not copied yet', 'Left out', 'Only on the device'); TypeHead = 'On the device?'; Info = 'Why'
    None = 'No games found: neither in your collection for this device, nor on it.' }
$AllSystems = 'All systems'; $AllGenres = 'All genres'; $AllReasons = 'Any reason'; $AllRegions = 'All regions'
# A row's regions (an arcade set shows its emulator there); your own order of regions, for sorting: yours first, unknown last
function Get-RowRegions ($R) { foreach ($x in ([string]$R.Region -split ',\s*')) { if ($x -and $x -notin 'FBNeo', 'MAME 2003-Plus') { $x } } }
function Get-RegionRank ($R, $Order) { $best = $(if ($R.Region) { $Order.Count } else { $Order.Count + 1 }); foreach ($x in (Get-RowRegions $R)) { $i = $Order.IndexOf($x); if ($i -ge 0 -and $i -lt $best) { $best = $i } }; $best }
$RuleFilters = @('Whatever your rules say', 'Your rules take it', 'Your rules leave it out')
function Get-GameSize ([long]$N) { if ($N -ge 1GB) { '{0:n1} GB' -f ($N / 1GB) } else { '{0:n1} MB' -f [Math]::Max($N / 1MB, 0.1) } }
$LaterChoices = @('Go to the device too', 'Stay off the device')
$WhereFilters = @('Anywhere', $WhereSets, $WhereGet)
# skip reasons an exception overrides: the kinds of game (not bad dumps, other versions, -Drop switches...)
$SkipKindRe = '^(left out \()?(board|puzzle|quiz|racing|educational|sports|multi-pack|region not ticked)'

function Get-ListSystems ([string]$Target, [string]$Kind) {
    if (-not $Target -or -not (Test-Path -LiteralPath $Target)) { return @() }
    @(Get-ChildItem -LiteralPath $Target -Directory | Sort-Object { $_.Name.ToUpperInvariant() } | Where-Object {
        (Test-Path -LiteralPath (Join-Path $_.FullName '_cleanup report.csv')) -and ($Kind -ne 'missing' -or (Test-Path -LiteralPath (Join-Path $_.FullName '_missing games.csv'))) } |
        ForEach-Object { $_.Name })
}
# 'Tetris (World) (Rev 1)' -> 'Tetris'; also for file names with [!] and the like
function Get-ListTitle ([string]$Name) {
    if ($Name -match '\.\w{1,4}$') { $Name = [IO.Path]::GetFileNameWithoutExtension($Name) }
    return ($Name -replace '\s*[\(\[].*$', '').Trim()
}
function Read-Exceptions {
    if (-not (Test-Path -LiteralPath $KeepTitleFile)) { return @() }
    @([IO.File]::ReadAllLines($KeepTitleFile) | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
}
# The exception that already keeps a title (whole words, case ignored), or $null
function Get-CoveredBy ([string]$Title, [string[]]$Exceptions) {
    foreach ($e in $Exceptions) { if ($Title -match ('(?<![^\W_])' + [regex]::Escape($e) + '(?![^\W_])')) { return $e } }
    return $null
}
function New-ListRow ([string]$Key, [string]$Game, [string]$Region, [string]$Type, [string]$Name, [string]$Info, [bool]$Checked, [string]$Where = '') {
    $r = [pscustomobject]@{ Key = $Key; Game = $Game; Region = $Region; Type = $Type; Where = $Where; Name = $Name; Info = $Info; Checked = $Checked; Hay = ''; Item = $null }
    $r.Hay = "$Game $Region $Type $Where $Name $Info".ToLowerInvariant()
    return $r
}
function Read-MissingRows ([string]$Folder) {
    @((Import-AnyCsv (Join-Path $Folder '_missing games.csv')).Rows | Where-Object { $_.'No-Intro name' } | ForEach-Object {
        New-ListRow $_.'No-Intro name'.ToLowerInvariant() $_.Game $_.Region $_.Type $_.'No-Intro name' '' ([string]$_.'Manually Acquired' -match '^\s*x\s*$') $(if ($_.Where) { [string]$_.Where } else { $WhereGet }) })
}
# Writes the X marks ($Checked: lower-case No-Intro names), keeping every other column as it was
function Save-MissingMarks ([string]$Folder, $Checked) {
    $path = Join-Path $Folder '_missing games.csv'
    $csv = Import-AnyCsv $path
    $today = (Get-Date).ToString('yyyy-MM-dd')
    foreach ($r in $csv.Rows) {
        foreach ($c in 'Manually Acquired', 'Marked on') { if (-not ($r.PSObject.Properties.Name -contains $c)) { $r | Add-Member -NotePropertyName $c -NotePropertyValue '' } }
        $on = $Checked.Contains(([string]$r.'No-Intro name').ToLowerInvariant())
        $was = [string]$r.'Manually Acquired' -match '^\s*x\s*$'
        if ($on -and -not $was) { $r.'Manually Acquired' = 'X'; $r.'Marked on' = $today }
        elseif (-not $on -and $was) { $r.'Manually Acquired' = ''; $r.'Marked on' = '' }
    }
    $csv.Rows | Export-Csv -LiteralPath "$path.part" -NoTypeInformation -Encoding UTF8 -Delimiter $csv.Delimiter
    Move-Item -LiteralPath "$path.part" -Destination $path -Force
}
# One row per title left out for its kind; Checked when it is on your exceptions list. A game your exceptions keep that
# you don't have yet is no longer skipped, so it is in the missing list instead: it is listed here too, so you can still
# untick it.
function Read-SkippedRows ([string]$Folder, [string[]]$Exceptions) {
    $by = [ordered]@{}
    $add = {
        param($Title, $Region, $Have, $Why)
        if (-not $Title) { return }
        $k = $Title.ToLowerInvariant()
        if (-not $by.Contains($k)) { $by[$k] = @{ Game = $Title; Regions = New-Object Collections.Generic.List[string]; Have = $false; Why = $Why } }
        foreach ($g in ([string]$Region -split ', ')) { if ($g -and -not $by[$k].Regions.Contains($g)) { $by[$k].Regions.Add($g) } }
        if ($Have) { $by[$k].Have = $true }
    }
    $report = Join-Path $Folder '_cleanup report.csv'
    if (Test-Path -LiteralPath $report) {
        foreach ($r in (Import-AnyCsv $report).Rows) {
            if ($r.Action -ne 'dropped' -or [string]$r.Reason -notmatch $SkipKindRe) { continue }
            $n = if ($r.NoIntro) { $r.NoIntro } else { [IO.Path]::GetFileName([string]$r.Source) }
            & $add (Get-ListTitle $n) $r.Region $true ([string]$r.Reason -replace '^left out \((.*)\)$', '$1')
        }
    }
    $skip = Join-Path $Folder '_missing games (skipped).csv'
    if (Test-Path -LiteralPath $skip) {
        foreach ($r in (Import-AnyCsv $skip).Rows) {
            if ([string]$r.Reason -notmatch $SkipKindRe) { continue }
            $n = if ($r.'No-Intro name') { $r.'No-Intro name' } else { $r.Game }
            & $add (Get-ListTitle $n) $r.Region $false $r.Reason
        }
    }
    $lower = @{}; foreach ($e in $Exceptions) { $lower[$e.ToLowerInvariant()] = $true }
    $miss = Join-Path $Folder '_missing games.csv'
    if (Test-Path -LiteralPath $miss) {
        foreach ($r in (Import-AnyCsv $miss).Rows) {
            $n = [string]$r.'No-Intro name'; $t = Get-ListTitle $n
            if (-not $t) { continue }
            if ($lower.ContainsKey($t.ToLowerInvariant()) -or (Get-CoveredBy $t $Exceptions)) { & $add $t $r.Region $false 'on your exceptions list: get a copy to add it' }
        }
    }
    @($by.Keys | ForEach-Object {
        $v = $by[$_]; $on = $lower.ContainsKey($_); $why = $v.Why
        if (-not $on) { $e = Get-CoveredBy $v.Game $Exceptions; if ($e) { $on = $true; $why = "kept by your exception '$e' from the next run" } }
        New-ListRow $_ $v.Game ($v.Regions -join ', ') $(if ($v.Have) { $WhereSets } else { $WhereGet }) $v.Game $why $on
    } | Sort-Object { $_.Game.ToUpperInvariant() }, Key)
}
# The games an export would copy from a system folder: rows ticked when they are to be exported
function Read-ExportRows ([string]$Folder, [string]$Device) {
    $regions = @{}
    $report = Join-Path $Folder '_cleanup report.csv'
    if (Test-Path -LiteralPath $report) { foreach ($r in (Import-AnyCsv $report).Rows) { if ($r.Output) { $regions[[IO.Path]::GetFileName([string]$r.Output).ToLowerInvariant()] = [string]$r.Region } } }
    $picks = Read-ExportPicks $Folder $Device
    $script:lw.LaterOrig = if ($null -ne $picks -and $picks.ContainsKey('*')) { $picks['*'] } else { $true }
    $files = @(Get-ChildItem -LiteralPath $Folder -Recurse -File | Where-Object { $_.FullName -notlike "$Folder\*Cover Art\*" -and $_.Name -notlike '_*' })   # (an arcade set's own folder has one too)
    @($files | ForEach-Object { $_.FullName.Substring($Folder.Length + 1).Replace('\', '/') } | Sort-Object { $_.ToUpperInvariant() } | ForEach-Object {
        $leaf = ($_ -split '/')[-1]
        $kind = if (($_ -split '/')[0] -eq 'Hacks') { 'Hack' } elseif ($leaf -match '\(32X\)') { '32X' } elseif ($leaf -match '\(SuperGrafx\)') { 'SuperGrafx' } else { 'Game' }
        New-ListRow $_.ToLowerInvariant() ([IO.Path]::GetFileNameWithoutExtension($leaf)) ([string]$regions[$leaf.ToLowerInvariant()]) $kind $_ '' (Test-ExportPicked $picks $_)
    })
}
# Writes the picks file (a device's own, with -Device); with every game ticked and games added later exported,
# removes it (exports all). A device's file stays then, saying "all", while there is a shared file it would fall back to.
function Save-ExportPicks ([string]$Folder, $Rows, [bool]$Later, [string]$Device) {
    $path = Join-Path $Folder (Get-PicksFile $Device)
    if ($Later -and -not @($Rows | Where-Object { -not $_.Checked }).Count) {
        if ($Device -and (Test-Path -LiteralPath (Join-Path $Folder $ExportPicksFile))) { $Rows = @() }
        else { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }; return }
    }
    $data = @([pscustomobject]@{ File = '*'; Export = $(if ($Later) { 'X' } else { '' }) }) + @($Rows | ForEach-Object { [pscustomobject]@{ File = $_.Name; Export = $(if ($_.Checked) { 'X' } else { '' }) } })
    $data | Export-Csv -LiteralPath "$path.part" -NoTypeInformation -Encoding UTF8
    Move-Item -LiteralPath "$path.part" -Destination $path -Force
}
function Get-ListLaterOn { return ($script:lw.Mode -eq 'export' -and [string]$script:lw.Later.SelectedItem -eq $LaterChoices[0]) }
# Saves ticks of the device's list ($Changes: its rows ticked or unticked). A ticked game its rules leave out becomes an
# exception of the device; unticked, it is one no longer. The others go in the picks.
function Save-DeviceChoices ([string]$Target, [string]$Device, $Changes) {
    foreach ($g in @($Changes | Group-Object Folder)) {
        $folder = Join-Path $Target $g.Name; $rows = @(Read-ExportRows $folder $Device); $later = $script:lw.LaterOrig; $by = @{}; foreach ($r in $rows) { $by[$r.Key] = $r }
        $all = Read-ExportAlways $folder $Device; $was = @($all.Keys | Sort-Object) -join '|'; $picks = $false
        foreach ($c in $g.Group) {
            $k = $c.File.ToLowerInvariant()
            if ($c.Rule) { if ($c.Checked) { $all[$k] = $c.File } else { $all.Remove($k) } }
            if ($by.ContainsKey($k) -and ($c.Checked -or -not $c.Rule) -and $by[$k].Checked -ne $c.Checked) { $by[$k].Checked = $c.Checked; $picks = $true }
        }
        if ($picks) { Save-ExportPicks $folder $rows $later $Device }
        if ((@($all.Keys | Sort-Object) -join '|') -ne $was) { Save-ExportAlways $folder @($all.Keys | ForEach-Object { if ($by.ContainsKey($_)) { $by[$_].Name } else { $all[$_] } }) $Device }
    }
}
function Get-ListDirty { if ($script:lw.Mode -in 'server', 'games', 'remove') { return 0 }; @(Get-ListChanges).Count + $(if ($script:lw.Mode -eq 'export' -and (Get-ListLaterOn) -ne $script:lw.LaterOrig) { 1 } else { 0 }) }

# Adds titles to your exceptions file and takes others (exact lines, case ignored) out of it
function Save-Exceptions ([string[]]$Add, [string[]]$Remove) {
    if (-not (Test-Path -LiteralPath $KeepTitleFile)) {
        $null = [IO.Directory]::CreateDirectory((Split-Path $KeepTitleFile -Parent))
        [IO.File]::WriteAllText($KeepTitleFile, ($KeepTitleHeader -replace '\r?\n', "`r`n"))
    }
    $gone = @{}; foreach ($t in $Remove) { $gone[$t.ToLowerInvariant()] = $true }
    $lines = @([IO.File]::ReadAllLines($KeepTitleFile) | Where-Object { $_.Trim().StartsWith('#') -or -not $gone.ContainsKey($_.Trim().ToLowerInvariant()) })
    $have = @{}; foreach ($l in $lines) { $have[$l.Trim().ToLowerInvariant()] = $true }
    $lines += @($Add | Where-Object { -not $have.ContainsKey($_.ToLowerInvariant()) })
    [IO.File]::WriteAllText("$KeepTitleFile.part", (($lines -join "`r`n") + "`r`n"), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$KeepTitleFile.part" -Destination $KeepTitleFile -Force
}

function Update-ListStatus {
    $lw = $script:lw
    if ($lw.Mode -eq 'server') { $lw.Status.Text = "Showing $($lw.View.Items.Count) of $($lw.Rows.Count)   |   $($lw.Mine) of them in your collection"; $lw.Status.ForeColor = $Theme.Muted; return }
    if ($lw.Mode -in 'games', 'remove') {
        $n = 0; $size = 0L; foreach ($r in $lw.AllRows) { if ($r.Checked) { $n++; $size += $r.Size } }
        $lw.Status.Text = "Showing $($lw.View.Items.Count) of $($lw.Rows.Count)   |   $n ticked$(if ($n) { " ($(Get-GameSize $size))" })"; $lw.Status.ForeColor = if ($n) { $Theme.Gold } else { $Theme.Muted }; return
    }
    $ticked = 0; $there = 0; foreach ($r in $lw.Rows) { if ($r.Checked) { $ticked++ }; if ($r.Type -eq 'On the device') { $there++ } }; $changed = Get-ListDirty
    $s = "Showing $($lw.View.Items.Count) of $($lw.Rows.Count)   |   $(if ($lw.Mode -eq 'device') { "$there on the device" } else { "$ticked ticked" })"
    if ($changed) { $s += "   |   $changed change$(if ($changed -ne 1) { 's' }) not saved" }
    $lw.Status.Text = $s; $lw.Status.ForeColor = if ($changed) { $Theme.Gold } else { $Theme.Muted }
}
function Get-ListChanges { $orig = $script:lw.Orig; foreach ($r in $(if ($script:lw.Mode -eq 'device') { $script:lw.AllRows } else { $script:lw.Rows })) { if ($r.Checked -ne $orig[$r.Key]) { $r } } }   # (loops: a device's list can have 25,000 games)
function Set-ListItemLook ($r) { $r.Item.ForeColor = if ($script:lw.Locked.Contains($r.Key)) { $Theme.Muted } elseif ($r.Checked) { $Theme.Good } else { $Theme.Text } }

function Import-ListRows ([string]$Name) {
    $lw = $script:lw
    if ($lw.Mode -in 'server', 'games', 'device', 'remove') {
        $lw.Folder = $Name
        $lw.Rows = @(if ($Name -eq $AllSystems) { $lw.AllRows } else { foreach ($r in $lw.AllRows) { if ($r.System -eq $Name) { $r } } })
        $lw.Order = [Collections.Generic.List[object]]::new([object[]]$lw.Rows); $lw.SortCol = -1
        Set-RegionChoices; Update-ListView; return
    }
    $lw.Folder = Join-Path $lw.Target $Name
    $lw.Exceptions = @(Read-Exceptions)
    try {
        $lw.Rows = @(switch ($lw.Mode) { 'missing' { Read-MissingRows $lw.Folder } 'export' { Read-ExportRows $lw.Folder $lw.Device } default { Read-SkippedRows $lw.Folder $lw.Exceptions } })
        if ($lw.Mode -eq 'export') { $lw.Later.SelectedIndex = $(if ($lw.LaterOrig) { 0 } else { 1 }) }
    }
    catch { [void][Windows.Forms.MessageBox]::Show("Could not read the list for ${Name}: $($_.Exception.Message)", $lw.M.Title); $lw.Rows = @() }
    $exact = @{}; foreach ($e in $lw.Exceptions) { $exact[$e.ToLowerInvariant()] = $true }
    $lw.Locked = New-Object Collections.Generic.HashSet[string]
    $lw.Orig = @{}
    foreach ($r in $lw.Rows) {
        if ($lw.Mode -eq 'skipped' -and $r.Checked -and -not $exact.ContainsKey($r.Key)) { [void]$lw.Locked.Add($r.Key) }
        $lw.Orig[$r.Key] = $r.Checked
        $info = if ($lw.Mode -eq 'skipped') { $r.Info } else { $r.Name }
        $cells = if ($lw.Mode -eq 'missing') { @([string]$r.Game, [string]$r.Region, [string]$r.Type, [string]$r.Where, [string]$info) } else { @([string]$r.Game, [string]$r.Region, [string]$r.Type, [string]$info) }
        $it = [Windows.Forms.ListViewItem]::new([string[]]$cells)
        $it.Tag = $r; $it.Checked = $r.Checked; $r.Item = $it; Set-ListItemLook $r
    }
    $lw.Order = New-Object Collections.Generic.List[object]; foreach ($r in $lw.Rows) { $lw.Order.Add($r) }
    $lw.SortCol = -1
    Set-RegionChoices; Update-ListView
}
# The regions of the games listed, yours first, in the Region box
function Set-RegionChoices {
    $lw = $script:lw; $c = $lw.RegionBox; $keep = [string]$c.SelectedItem; $there = New-Object Collections.Generic.HashSet[string]
    foreach ($r in $lw.Rows) { if ($r.Region) { foreach ($x in (Get-RowRegions $r)) { [void]$there.Add($x) } } }
    $order = @(Get-RegionOrder); $names = @($order | Where-Object { $there.Contains($_) }) + @($there | Where-Object { $order -notcontains $_ } | Sort-Object)
    $lw.Busy = $true; $c.Items.Clear(); [void]$c.Items.AddRange([object[]](@($AllRegions) + $names)); $c.SelectedItem = $(if ($names -contains $keep) { $keep } else { $AllRegions }); $lw.Busy = $false
}
# Shows the rows that match the search and filters, keeping the row you were on in view
function Update-ListView {
    $lw = $script:lw; $v = $lw.View
    $keep = if ($v.FocusedItem) { $v.FocusedItem.Tag } elseif ($v.SelectedItems.Count) { $v.SelectedItems[0].Tag } else { $null }
    $terms = @($lw.Search.Text.ToLowerInvariant().Split(' ', [StringSplitOptions]::RemoveEmptyEntries))
    $kind = [string]$lw.Kind.SelectedItem; $first = $lw.M.Filters[0]; $show = [string]$lw.Show.SelectedItem; $where = [string]$lw.Where.SelectedItem
    $items = New-Object Collections.Generic.List[Windows.Forms.ListViewItem]; $mine = 0; $isServer = $lw.Mode -in 'server', 'games', 'device', 'remove'; $isGames = $lw.Mode -eq 'games'; $isDevice = $lw.Mode -in 'device', 'remove'; $region = [string]$lw.RegionBox.SelectedItem
    $genre = [string]$lw.Genre.SelectedItem; $rule = [Math]::Max($lw.Rules.SelectedIndex, 0)
    foreach ($r in $lw.Order) {
        if ($kind -ne $first -and $r.Type -ne $kind) { continue }
        if ($isGames -and (($genre -ne $AllGenres -and $r.Genre -ne $genre) -or ($rule -and [bool]$r.Rule -ne ($rule -eq 2)))) { continue }
        if ($isDevice -and $genre -ne $AllReasons -and $r.Genre -ne $genre) { continue }
        if ($region -ne $AllRegions -and $r.Region -ne $region -and @(Get-RowRegions $r) -notcontains $region) { continue }
        if (($isServer -or $lw.Mode -eq 'missing') -and $where -ne $WhereFilters[0] -and $r.Where -ne $where) { continue }
        if (($show -eq 'Ticked only' -and -not $r.Checked) -or ($show -eq 'Not ticked' -and $r.Checked)) { continue }
        $ok = $true; foreach ($t in $terms) { if (-not $r.Hay.Contains($t)) { $ok = $false; break } }
        if ($ok) { $items.Add($r.Item); if ($isServer -and $r.Where -eq 'In your collection') { $mine++ } }
    }
    $lw.Mine = $mine
    $lw.Busy = $true
    $v.BeginUpdate(); $v.Items.Clear(); $v.Items.AddRange($items.ToArray()); $v.EndUpdate()
    $lw.Busy = $false
    if ($keep -and $keep.Item.ListView) { $keep.Item.Selected = $true; $keep.Item.Focused = $true; $keep.Item.EnsureVisible() }
    Update-ListStatus
}
function Set-ListRows ($Rows, [bool]$On) {
    $lw = $script:lw; $locked = 0
    $lw.Busy = $true
    foreach ($r in $Rows) {
        if ($lw.Locked.Contains($r.Key)) { $locked++; continue }
        $r.Checked = $On; $r.Item.Checked = $On; Set-ListItemLook $r
    }
    $lw.Busy = $false
    Update-ListStatus
    if ($locked -and $lw.Mode -eq 'device') { if ($locked -eq @($Rows).Count) { $lw.Status.Text = "$(@($Rows)[0].Name): can't be ticked" } }
    elseif ($locked -and $lw.Mode -ne 'games') { $lw.Status.Text += "   ($locked kept by a wider exception: edit your exceptions file to change)" }
    elseif ($lw.Mode -eq 'skipped' -and $On) {
        # exceptions match whole words: ticking 'Baseball' keeps every game with Baseball in its name
        $picked = @($Rows | ForEach-Object { $_.Game })
        $also = @($lw.Rows | Where-Object { -not $_.Checked -and (Get-CoveredBy $_.Game $picked) } | ForEach-Object { $_.Game })
        if ($also.Count) {
            $more = if ($also.Count -gt 3) { " and $($also.Count - 3) more" } else { '' }
            $lw.Status.Text = "Note: this also keeps $(($also | Select-Object -First 3) -join ', ')$more (exceptions match whole words in any name)"; $lw.Status.ForeColor = $Theme.Info
        }
    }
    if ([string]$lw.Show.SelectedItem -ne 'Ticked or not') { $lw.Timer.Stop(); $lw.Timer.Start() }
}
function Save-ListChanges {
    $lw = $script:lw; $ch = @(Get-ListChanges)
    if (-not (Get-ListDirty)) { return $true }
    try {
        if ($lw.Mode -eq 'device') { Save-DeviceChoices $lw.Target $lw.Device $ch; foreach ($r in $ch) { $lw.Orig[$r.Key] = $r.Checked } }
        elseif ($lw.Mode -eq 'export') { Save-ExportPicks $lw.Folder $lw.Rows (Get-ListLaterOn) $lw.Device; $lw.LaterOrig = Get-ListLaterOn }
        elseif ($lw.Mode -eq 'missing') {
            $set = New-Object Collections.Generic.HashSet[string]; foreach ($r in $lw.Rows) { if ($r.Checked) { [void]$set.Add($r.Key) } }
            Save-MissingMarks $lw.Folder $set
        } else { Save-Exceptions @($ch | Where-Object { $_.Checked } | ForEach-Object { $_.Game }) @($ch | Where-Object { -not $_.Checked } | ForEach-Object { $_.Game }) }
    } catch [IO.IOException] {
        [void][Windows.Forms.MessageBox]::Show('The file is open in another program (a spreadsheet?). Close it there and save again.', $lw.M.Title, 'OK', 'Warning'); return $false
    } catch { [void][Windows.Forms.MessageBox]::Show("Could not save: $($_.Exception.Message)", $lw.M.Title, 'OK', 'Error'); return $false }
    foreach ($r in $lw.Rows) { $lw.Orig[$r.Key] = $r.Checked }
    Update-ListStatus
    return $true
}
# True to go on (saved, or not wanted), false to stay
function Confirm-ListSave {
    $lw = $script:lw
    if (-not (Get-ListDirty)) { return $true }
    $a = [Windows.Forms.MessageBox]::Show("Save your changes to $(if ($lw.Mode -ne 'device') { Split-Path $lw.Folder -Leaf } elseif ($lw.Device) { $lw.Device } else { 'this device' }) first?", $lw.M.Title, 'YesNoCancel', 'Question')
    if ($a -eq 'Cancel') { return $false }
    if ($a -eq 'Yes') { return (Save-ListChanges) }
    return $true
}

# Remove ticked, Remove and copy ($Them); Just copy (not)
function Close-RemoveList ([bool]$Them) {
    $lw = $script:lw; $rows = @(if ($Them) { foreach ($r in $lw.AllRows) { if ($r.Checked) { $r } } })
    if ($Them -and -not $rows.Count -and -not $lw.Copy) { [void][Windows.Forms.MessageBox]::Show('Tick the games to remove first.', $lw.M.Title); return }
    if ($rows.Count) {
        $only = @($rows | Where-Object { $_.Type -eq 'Only on the device' }).Count; $one = $rows.Count -eq 1
        $text = "Remove $(if ($one) { 'this game' } else { "these $($rows.Count) games" }) from the device?`n`n" + $(if ($only) {
            "Your collection does not have $(if ($one) { 'it' } elseif ($only -eq $rows.Count) { 'any of them' } else { "$only of them" }), so $(if ($only -eq 1) { 'that one is' } else { 'those are' }) gone for good."
        } else { "Your collection keeps $(if ($one) { 'it' } else { 'them' })." })
        if ([Windows.Forms.MessageBox]::Show($text, $lw.M.Title, 'YesNo', $(if ($only) { 'Warning' } else { 'Question' }), $(if ($only) { 'Button2' } else { 'Button1' })) -ne 'Yes') { return }
    }
    $script:lwRemove = @{ Rows = $rows }; $lw.Form.Close()
}

function Show-ListWindow ([string]$Mode, [string]$Snapshot, [string]$SnapSearch, $Server, [string]$Note, $Owner, [bool]$Copy) {   # $Copy: with remove, the export follows
    $m = $ListModes[$Mode]; $isRemove = $Mode -eq 'remove'
    $isGames = $Mode -eq 'games'; $isDevice = $Mode -in 'device', 'remove'; $isServer = $isGames -or $isDevice -or $Mode -eq 'server'   # (one list of every system, read from a file)
    $lwLocked = New-Object Collections.Generic.HashSet[string]; $lwOrig = @{}
    $target = $txtTarget.Text.Trim()
    $allRows = New-Object Collections.Generic.List[object]
    if ($isServer) {
        $m = $m.Clone(); if (-not $isDevice) { $m.Title = "$(if ($isGames) { 'Games on' } else { 'Missing on' }) $(Get-RemoteTitle $Server)" }; if ($Note) { $m.Help += " $($Note.Substring(0, 1).ToUpper() + $Note.Substring(1))" }
        $names = New-Object Collections.Generic.HashSet[string]
        foreach ($x in (Import-Csv -LiteralPath $(if ($isDevice) { Get-UserFile 'device games.csv' } elseif ($isGames) { Get-ServerGamesFile $Server } else { Get-ServerMissingFile $Server }) -Encoding UTF8)) {
            if ($isRemove -and (-not $x.There -or $x.Ticked)) { continue }
            [void]$names.Add($x.System)
            if ($isRemove) {   # (ticked: copies of your own games; the rest is for you to say)
                $mine = $x.Status -eq 'On the device'; $x.Ticked = $(if ($mine -and $x.Same) { 'X' } else { '' }); $x.Locked = ''; $x.Status = $(if ($mine) { 'In your collection' } else { 'Only on the device' })
                if ($mine -and -not $x.Same) { $x.Why += ' (this file differs from your copy)' }
            }
            if ($isDevice) {
                $it = [Windows.Forms.ListViewItem]::new([string[]]@($x.Game, $x.System, $x.Region, $x.Type, (Get-GameSize ([long]$x.Size)), $x.Status, $x.Why))
                $row = [pscustomobject]@{ System = $x.System; Game = $x.Game; Region = $x.Region; Type = $x.Status; Kind = $x.Type; Genre = $x.Reason; Rule = $x.Rule; Size = [long]$x.Size; Folder = $x.Folder; File = $x.File; There = $x.There; Where = ''; Name = $x.Why
                    Key = "$($x.System)/$($x.File)".ToLowerInvariant(); Checked = [bool]$x.Ticked; Item = $it; Hay = "$($x.Game) $($x.System) $($x.Region) $($x.Type) $($x.Status) $($x.Why) $($x.File)".ToLowerInvariant() }
                $it.Tag = $row; $it.Checked = $row.Checked; $lwOrig[$row.Key] = $row.Checked; $allRows.Add($row)
                if ($x.Locked) { [void]$lwLocked.Add($row.Key); $it.ForeColor = $Theme.Muted } else { $it.ForeColor = if ($row.Checked) { $Theme.Good } else { $Theme.Text } }
                continue
            }
            if ($isGames) {
                $it = [Windows.Forms.ListViewItem]::new([string[]]@($x.Game, $x.System, $x.Region, $x.Genre, $x.Type, (Get-GameSize ([long]$x.Size)), $x.Rule))
                $row = [pscustomobject]@{ System = $x.System; Game = $x.Game; Region = $x.Region; Type = $x.Type; Genre = $x.Genre; Rule = $x.Rule; Size = [long]$x.Size; Files = $x.Files; Where = $x.Here; Name = $x.Name; Key = "$($x.System)/$($x.Files)".ToLowerInvariant()
                    Checked = $false; Item = $it; Hay = "$($x.Game) $($x.System) $($x.Region) $($x.Type) $($x.Genre) $($x.Rule) $($x.Here) $($x.Name)".ToLowerInvariant() }
                $it.Tag = $row; $allRows.Add($row)
                if ($x.Here -eq 'In your collection') { [void]$lwLocked.Add($row.Key); $it.ForeColor = $Theme.Muted } else { $it.ForeColor = $Theme.Text }
                continue
            }
            $it = [Windows.Forms.ListViewItem]::new([string[]]@($x.Game, $x.System, $x.Region, $x.Type, $x.Where, $x.Name))
            $row = [pscustomobject]@{ System = $x.System; Game = $x.Game; Region = $x.Region; Type = $x.Type; Where = $x.Where; Name = $x.Name; Checked = $false; Item = $it; Hay = "$($x.Game) $($x.System) $($x.Region) $($x.Type) $($x.Where) $($x.Name)".ToLowerInvariant() }
            $it.Tag = $row; $it.ForeColor = $Theme.Text; $allRows.Add($row)
        }
        $folders = @(if ($names.Count) { $AllSystems; $names | Sort-Object })
    } else { $folders = @(Get-ListSystems $target $Mode) }
    if (-not $folders.Count) { [void][Windows.Forms.MessageBox]::Show($m.None, $m.Title); return }
    $lf = New-Object Windows.Forms.Form
    $lwDevice = if ($Mode -in 'export', 'device', 'remove') { Get-DeviceProfileName } else { $null }   # a saved device has its own picks
    $lf.Text = $m.Title + $(if ($lwDevice -and $isDevice) { ": $lwDevice" } elseif ($lwDevice) { " ($lwDevice)" } else { '' }); $lf.Font = $font; $lf.Icon = $form.Icon; $lf.ShowInTaskbar = $false
    $lf.StartPosition = 'CenterParent'; $lf.ClientSize = New-Object Drawing.Size(900, 620); $lf.MinimumSize = New-Object Drawing.Size(720, 440)
    $lf.BackColor = $Theme.Back; $lf.KeyPreview = $true
    $script:lw = @{ Mode = $Mode; M = $m; Target = $target; Device = $lwDevice; Form = $lf; Rows = @(); Busy = $false; AddNow = $false; Switching = $false; AllRows = $allRows; Mine = 0; Locked = $lwLocked; Orig = $lwOrig }
    $lw = $script:lw

    $head = New-Object Windows.Forms.Label; $head.Text = $m.Head + $(if ($Mode -eq 'missing') { ": $target" } elseif ($Mode -eq 'server') { ": $(Get-RemoteTitle $Server)" }); $head.Font = New-Object Drawing.Font('Segoe UI', 11, [Drawing.FontStyle]::Bold)
    $head.Location = New-Object Drawing.Point(12, 10); $head.Size = New-Object Drawing.Size(876, 24); $head.AutoEllipsis = $true; $head.UseMnemonic = $false; $head.Anchor = 'Top, Left, Right'; $lf.Controls.Add($head)
    $help = New-Object Windows.Forms.Label; $help.Text = $m.Help; $help.Location = New-Object Drawing.Point(12, 34); $help.Size = New-Object Drawing.Size(876, 34)
    $help.Anchor = 'Top, Left, Right'; $lf.Controls.Add($help)
    $y = 76
    $cmbLater = New-Object Windows.Forms.ComboBox; $cmbLater.DropDownStyle = 'DropDownList'; [void]$cmbLater.Items.AddRange($LaterChoices); $cmbLater.SelectedIndex = 0
    if ($Mode -eq 'export') {
        $l = New-Object Windows.Forms.Label; $l.Text = 'Games added to the collection later:'; $l.Location = New-Object Drawing.Point(12, ($y + 4)); $l.AutoSize = $true; $lf.Controls.Add($l)
        $cmbLater.Location = New-Object Drawing.Point(220, $y); $cmbLater.Width = 160; $lf.Controls.Add($cmbLater)
        $y += 32; $lf.ClientSize = New-Object Drawing.Size(900, 652)
    }
    $lw.Later = $cmbLater; $yTop = $y
    $l = New-Object Windows.Forms.Label; $l.Text = 'System'; $l.Location = New-Object Drawing.Point(12, ($y + 4)); $l.AutoSize = $true; $lf.Controls.Add($l)
    $cmbSys = New-Object Windows.Forms.ComboBox; $cmbSys.DropDownStyle = 'DropDownList'; $cmbSys.Location = New-Object Drawing.Point(62, $y); $cmbSys.Width = 150
    [void]$cmbSys.Items.AddRange($folders); $lf.Controls.Add($cmbSys); $cmbSys.MaxDropDownItems = 32
    $l = New-Object Windows.Forms.Label; $l.Text = 'Search'; $l.Location = New-Object Drawing.Point(228, ($y + 4)); $l.AutoSize = $true; $lf.Controls.Add($l)
    # (the missing list has one more filter, Where: the search box is narrower to make room)
    $narrow = if ($Mode -eq 'missing' -or $isServer) { 116 } else { 0 }
    $txtSearch = New-Object Windows.Forms.TextBox; $txtSearch.Location = New-Object Drawing.Point(276, $y); $txtSearch.Width = (240 - $narrow); $lf.Controls.Add($txtSearch)
    $btnClear = New-Object Windows.Forms.Button; $btnClear.Text = 'x'; $btnClear.Location = New-Object Drawing.Point((518 - $narrow), ($y - 1)); $btnClear.Size = New-Object Drawing.Size(24, 24); $lf.Controls.Add($btnClear)
    $cmbKind = New-Object Windows.Forms.ComboBox; $cmbKind.DropDownStyle = 'DropDownList'; $cmbKind.Location = New-Object Drawing.Point((556 - $narrow), $y); $cmbKind.Width = 110
    [void]$cmbKind.Items.AddRange($m.Filters); $cmbKind.SelectedIndex = 0; $lf.Controls.Add($cmbKind)
    $cmbWhere = New-Object Windows.Forms.ComboBox; $cmbWhere.DropDownStyle = 'DropDownList'; $cmbWhere.Location = New-Object Drawing.Point(556, $y); $cmbWhere.Width = $(if ($isServer) { 140 } else { 110 })
    [void]$cmbWhere.Items.AddRange($(if ($isServer) { @($WhereFilters[0]) + @($allRows | ForEach-Object { $_.Where } | Select-Object -Unique | Sort-Object) } else { $WhereFilters })); $cmbWhere.SelectedIndex = 0
    if (($Mode -eq 'missing' -or $isServer) -and -not $isDevice) { $lf.Controls.Add($cmbWhere) }
    $cmbShow = New-Object Windows.Forms.ComboBox; $cmbShow.DropDownStyle = 'DropDownList'; $cmbShow.Location = New-Object Drawing.Point(672, $y); $cmbShow.Width = 110
    [void]$cmbShow.Items.AddRange(@('Ticked or not', 'Ticked only', 'Not ticked')); $cmbShow.SelectedIndex = 0; if ($isGames -or $isDevice -or -not $isServer) { $lf.Controls.Add($cmbShow) }
    $mkCombo = { param($Items, $X, $W) $c = New-Object Windows.Forms.ComboBox; $c.DropDownStyle = 'DropDownList'; $c.Location = New-Object Drawing.Point($X, ($yTop + 30)); $c.Width = $W; $c.MaxDropDownItems = 24; [void]$c.Items.AddRange(@($Items)); $c.SelectedIndex = 0; $c }
    $lw.Genre = & $mkCombo (@($(if ($isDevice) { $AllReasons } else { $AllGenres })) + @(if ($isGames -or $isDevice) { $allRows | ForEach-Object { $_.Genre } | Where-Object { $_ } | Sort-Object -Unique })) 62 200
    $lw.Rules = & $mkCombo $RuleFilters 584 170
    $lw.RegionBox = & $mkCombo @($AllRegions) 62 130; $lf.Controls.Add($lw.RegionBox); $lw.RegionBox.Add_SelectedIndexChanged({ if ($script:lw.Rows -and -not $script:lw.Busy) { Update-ListView } })
    $l = New-Object Windows.Forms.Label; $l.Text = 'Region'; $l.Location = New-Object Drawing.Point(12, ($y + 34)); $l.AutoSize = $true; $lf.Controls.Add($l)
    if ($isGames -or $isDevice) {   # a second row: genre, where, rules (a device's: why)
        $l = New-Object Windows.Forms.Label; $l.Text = $(if ($isDevice) { 'Why' } else { 'Genre' }); $l.Location = New-Object Drawing.Point(208, ($y + 34)); $l.AutoSize = $true; $lf.Controls.Add($l)
        $lw.Genre.Left = 252; $lw.Genre.Width = 160; $cmbWhere.Location = New-Object Drawing.Point(420, ($y + 30)); $cmbWhere.Width = 156
        $cmbShow.Location = New-Object Drawing.Point(556, $y)
        $lf.Controls.Add($lw.Genre); if ($isGames) { $lf.Controls.Add($lw.Rules) } else { $lw.Genre.Left = 244; $lw.Genre.Width = 250; $cmbKind.Width = 130; $cmbShow.Left = 576 }
        foreach ($c in $lw.Genre, $lw.Rules) { $c.Add_SelectedIndexChanged({ if ($script:lw.Rows) { Update-ListView } }) }
    }
    $y += 32

    $v = New-Object Windows.Forms.ListView
    $v.View = 'Details'; $v.CheckBoxes = $isGames -or $isDevice -or -not $isServer; $v.FullRowSelect = $true; $v.HideSelection = $false; $v.BorderStyle = 'FixedSingle'
    $v.Location = New-Object Drawing.Point(12, ($y + 34)); $v.Size = New-Object Drawing.Size(876, 400); $v.Anchor = 'Top, Bottom, Left, Right'
    $v.BackColor = $Theme.Input; $v.ForeColor = $Theme.Text
    if ($isGames) { foreach ($c in @(@('Game', 250), @('System', 120), @('Region', 90), @('Genre', 110), @('Type', 75), @('Size', 70), @($m.Info, 150))) { [void]$v.Columns.Add($c[0], $c[1]) } }
    elseif ($isDevice) { foreach ($c in @(@('Game', 250), @('System', 115), @('Region', 80), @('Type', 65), @('Size', 65), @($m.TypeHead, 115), @($m.Info, 240))) { [void]$v.Columns.Add($c[0], $c[1]) } }
    elseif ($isServer) { foreach ($c in @(@('Game', 250), @('System', 130), @('Region', 110), @('Type', 80), @('Where', 130), @($m.Info, 160))) { [void]$v.Columns.Add($c[0], $c[1]) } }
    elseif ($Mode -eq 'missing') { [void]$v.Columns.Add('Game', 280); [void]$v.Columns.Add('Region', 120); [void]$v.Columns.Add('Type', 90); [void]$v.Columns.Add('Where', 120); [void]$v.Columns.Add($m.Info, 250) }
    else { [void]$v.Columns.Add('Game', 330); [void]$v.Columns.Add('Region', 130); [void]$v.Columns.Add($m.TypeHead, 100); [void]$v.Columns.Add($m.Info, 290) }
    $v.GetType().GetProperty('DoubleBuffered', [Reflection.BindingFlags]'NonPublic, Instance').SetValue($v, $true, $null)
    # dark column headers; rows are drawn as usual
    $v.OwnerDraw = $true
    $v.Add_DrawColumnHeader({
        $b = New-Object Drawing.SolidBrush($Theme.Surface); $_.Graphics.FillRectangle($b, $_.Bounds); $b.Dispose()
        $p = New-Object Drawing.Pen($Theme.Border); $_.Graphics.DrawLine($p, ($_.Bounds.Right - 1), $_.Bounds.Top, ($_.Bounds.Right - 1), $_.Bounds.Bottom); $_.Graphics.DrawLine($p, $_.Bounds.Left, ($_.Bounds.Bottom - 1), $_.Bounds.Right, ($_.Bounds.Bottom - 1)); $p.Dispose()
        $r = New-Object Drawing.Rectangle(($_.Bounds.X + 6), $_.Bounds.Y, ($_.Bounds.Width - 8), $_.Bounds.Height)
        [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $_.Header.Text, $script:boldFont, $r, $Theme.Gold, ([Windows.Forms.TextFormatFlags]'VerticalCenter, Left, EndEllipsis'))
    })
    $v.Add_DrawItem({ $_.DrawDefault = $true })
    $v.Add_DrawSubItem({ $_.DrawDefault = $true })
    $lf.Controls.Add($v)
    $fit = { $cs = $script:lw.View.Columns; $w = $script:lw.View.ClientSize.Width; for ($i = 0; $i -lt $cs.Count - 1; $i++) { $w -= $cs[$i].Width }; if ($w -gt 120) { $cs[$cs.Count - 1].Width = $w } }

    $fy = $lf.ClientSize.Height - 42
    $status = New-Object Windows.Forms.Label; $status.Location = New-Object Drawing.Point(12, $fy); $status.Size = New-Object Drawing.Size(500, 30); $status.TextAlign = 'MiddleLeft'
    $status.Anchor = 'Bottom, Left, Right'; $lf.Controls.Add($status)
    $mk = { param($Text, $X, $W) $b = New-Object Windows.Forms.Button; $b.Text = $Text; $b.Location = New-Object Drawing.Point($X, $fy); $b.Size = New-Object Drawing.Size($W, 30); $b.Anchor = 'Bottom, Right'; $lf.Controls.Add($b); $b }
    if ($isRemove) { $status.Width = 340 }
    elseif ($isDevice) {   # (AddNow: not asked again when it closes)
        $btnAgain = & $mk 'Look again' 288 100; $status.Width = 270; $btnAgain.Add_Click({ if (Confirm-ListSave) { $script:lwAgain = $true; $script:lw.AddNow = $true; $script:lw.Form.Close() } })
        $btnRemove = & $mk 'Remove games...' 394 120; $tips.SetToolTip($btnRemove, 'Those on the device that no longer go there. Shows them first.')
        $btnRemove.Add_Click({ $changed = Get-ListDirty; if (Confirm-ListSave) { $script:lwAgain = $(if ($changed) { 'remove, look' } else { 'remove' }); $script:lw.AddNow = $true; $script:lw.Form.Close() } })
    }
    elseif ($isServer) { $btnAgain = & $mk 'Fetch again' 708 100; $btnAgain.Add_Click({ $script:lwAgain = $true; $script:lw.Form.Close() }) }
    $btnTick = & $mk 'Tick shown' 520 100
    $btnUntick = & $mk 'Untick shown' 626 100
    $btnSave = & $mk 'Save' 732 76; $btnSave.Tag = 'primary'
    if ($isGames) {
        $btnTick.Left = 360; $btnUntick.Left = 466; $btnAgain.Left = 572; $status.Width = 340; $lf.Controls.Remove($btnSave)
        $btnGet = & $mk 'Get ticked games' 678 130; $btnGet.Tag = 'primary'
        $btnGet.Add_Click({
            $files = @(foreach ($r in $script:lw.AllRows) { if ($r.Checked) { foreach ($p in ($r.Files -split '\|')) { "$($r.System)/$p" } } })
            if (-not $files.Count) { [void][Windows.Forms.MessageBox]::Show('Tick the games you want first.', $script:lw.M.Title); return }
            $script:lwPicked = $files; $script:lw.Form.Close()
        })
    } elseif ($isRemove) {
        $lf.Controls.Remove($btnSave); $lw.Copy = $Copy; $btnTick.Left = $(if ($Copy) { 366 } else { 494 }); $btnUntick.Left = $btnTick.Left + 106
        $btnGet = & $mk $(if ($Copy) { 'Remove and copy' } else { 'Remove ticked' }) $(if ($Copy) { 578 } else { 706 }) $(if ($Copy) { 112 } else { 102 }); $btnGet.Tag = 'primary'; $btnGet.Add_Click({ Close-RemoveList $true })
        if ($Copy) { $b = & $mk 'Just copy' 696 112; $tips.SetToolTip($b, 'Copies the new games; removes nothing.'); $b.Add_Click({ Close-RemoveList $false }) }
    } elseif ($isServer -and -not $isDevice) { foreach ($b in $btnTick, $btnUntick, $btnSave) { $lf.Controls.Remove($b) } }
    $btnClose = & $mk $(if ($Copy) { 'Cancel' } else { 'Close' }) 814 74

    $timer = New-Object Windows.Forms.Timer; $timer.Interval = 120
    $lw.View = $v; $lw.Search = $txtSearch; $lw.Kind = $cmbKind; $lw.Where = $cmbWhere; $lw.Show = $cmbShow; $lw.Status = $status; $lw.Timer = $timer; $lw.Sys = $cmbSys
    Set-Dark $lf
    $head.ForeColor = $Theme.Gold; $help.ForeColor = $Theme.Muted; $status.ForeColor = $Theme.Muted

    $timer.Add_Tick({ $script:lw.Timer.Stop(); Update-ListView })
    $txtSearch.Add_TextChanged({ $script:lw.Timer.Stop(); $script:lw.Timer.Start() })
    $txtSearch.Add_KeyDown({
        if ($_.KeyCode -in 'Down', 'Return' -and $script:lw.View.Items.Count) {
            $v = $script:lw.View; $it = if ($v.FocusedItem) { $v.FocusedItem } else { $v.Items[0] }
            $v.Focus(); $v.SelectedItems.Clear(); $it.Selected = $true; $it.Focused = $true; $it.EnsureVisible(); $_.SuppressKeyPress = $true
        }
    })
    $btnClear.Add_Click({ $script:lw.Search.Text = ''; Update-ListView; $script:lw.Search.Focus() })
    $cmbKind.Add_SelectedIndexChanged({ if ($script:lw.Rows) { Update-ListView } })
    $cmbWhere.Add_SelectedIndexChanged({ if ($script:lw.Rows) { Update-ListView } })
    $cmbShow.Add_SelectedIndexChanged({ if ($script:lw.Rows) { Update-ListView } })
    $cmbLater.Add_SelectedIndexChanged({ if ($script:lw.Rows) { Update-ListStatus } })
    $v.Add_ItemCheck({
        if ($script:lw.Busy) { return }
        $r = $script:lw.View.Items[$_.Index].Tag
        # a locked row can't change: say why, when it is a real click (not the list being drawn)
        if ($script:lw.Locked.Contains($r.Key)) { if ($_.NewValue -ne $_.CurrentValue) { $_.NewValue = $_.CurrentValue; $script:lw.Blocked = $r } }
    })
    $v.Add_ItemChecked({
        if ($script:lw.Busy) { return }
        $r = $_.Item.Tag
        if ($script:lw.Locked.Contains($r.Key)) { if ($script:lw.Blocked -eq $r) { $script:lw.Blocked = $null; Set-ListRows @($r) $true }; return }
        if ($r.Checked -ne $_.Item.Checked) { Set-ListRows @($r) $_.Item.Checked }
    })
    $v.Add_ColumnClick({
        $lw = $script:lw; $c = $_.Column
        $field = $(if ($lw.Mode -in 'device', 'remove') { @('Game', 'System', 'Region', 'Kind', 'Size', 'Type', 'Name') } elseif ($lw.Mode -eq 'games') { @('Game', 'System', 'Region', 'Genre', 'Type', 'Size', 'Rule') } elseif ($lw.Mode -eq 'server') { @('Game', 'System', 'Region', 'Type', 'Where', 'Name') } elseif ($lw.Mode -eq 'missing') { @('Game', 'Region', 'Type', 'Where', 'Name') } else { @('Game', 'Region', 'Type', $(if ($lw.Mode -eq 'skipped') { 'Info' } else { 'Name' })) })[$c]
        $desc = $lw.SortCol -eq $c -and -not $lw.SortDesc
        $order = [Collections.Generic.List[string]]@(Get-RegionOrder)   # (by region: your own first, in your order)
        $sorted = @(if ($field -eq 'Region') { $rank = @{}; foreach ($r in $lw.Order) { if (-not $rank.ContainsKey([string]$r.Region)) { $rank[[string]$r.Region] = Get-RegionRank $r $order } }; $lw.Order | Sort-Object -Property @{ Expression = { $rank[[string]$_.Region] }; Descending = $desc }, @{ Expression = 'Region'; Descending = $desc }, @{ Expression = 'Game'; Descending = $false } } elseif ($lw.Mode -in 'server', 'games', 'device', 'remove') { $lw.Order | Sort-Object -Property @{ Expression = $field; Descending = $desc }, @{ Expression = 'Game'; Descending = $false } } else { $lw.Order | Sort-Object -Property @{ Expression = { ([string]$_.$field).ToUpperInvariant() }; Descending = $desc }, @{ Expression = { $_.Game.ToUpperInvariant() }; Descending = $false } })
        $lw.Order = New-Object Collections.Generic.List[object]; foreach ($r in $sorted) { $lw.Order.Add($r) }
        $lw.SortCol = $c; $lw.SortDesc = $desc
        Update-ListView
    })
    $v.Add_Resize($fit)
    $btnTick.Add_Click({ Set-ListRows @($script:lw.View.Items | ForEach-Object { $_.Tag }) $true })
    $btnUntick.Add_Click({ Set-ListRows @($script:lw.View.Items | ForEach-Object { $_.Tag }) $false })
    $btnSave.Add_Click({
        $lw = $script:lw; $ch = @(Get-ListChanges); $newly = @($ch | Where-Object { $_.Checked }).Count
        if (-not (Save-ListChanges)) { return }
        if ($lw.Mode -eq 'device') { $lw.Status.Text = $(if ($ch.Count) { "Saved: $newly more and $($ch.Count - $newly) fewer. Press Export now to copy them." } else { 'Nothing changed.' }); $lw.Status.ForeColor = $Theme.Good; return }
        $ticked = @($lw.Rows | Where-Object { $_.Checked }).Count
        if ($lw.Mode -eq 'export') { $lw.Status.Text = $(if ($ticked -eq $lw.Rows.Count -and (Get-ListLaterOn)) { "Saved: all $ticked games are exported." } else { "Saved: $ticked of $($lw.Rows.Count) games go to the device." }) }
        else { $lw.Status.Text = "Saved: $ticked ticked, $(if ($lw.Mode -eq 'missing') { 'marked X in the missing list' } else { 'on your exceptions list' })." }
        $lw.Status.ForeColor = $Theme.Good
        if ($lw.Mode -eq 'missing' -and $newly -and -not ($script:runner -and $script:runner.Running) -and $txtAcq.Text.Trim()) {
            $a = [Windows.Forms.MessageBox]::Show("Add the games you ticked from your acquired folders now?`n`nOnly games whose files are there are added; the rest stay ticked for later.", $lw.M.Title, 'YesNo', 'Question')
            if ($a -eq 'Yes') { $lw.AddNow = $true; $lw.Form.Close() }
        }
    })
    $btnClose.Add_Click({ $script:lw.Form.Close() })
    $cmbSys.Add_SelectedIndexChanged({
        $lw = $script:lw
        if ($lw.Switching) { return }
        $name = [string]$lw.Sys.SelectedItem
        if ($lw.Folder -and $name -eq (Split-Path $lw.Folder -Leaf)) { return }
        if ($lw.Folder -and $lw.Mode -ne 'device' -and -not (Confirm-ListSave)) { $lw.Switching = $true; $lw.Sys.SelectedItem = (Split-Path $lw.Folder -Leaf); $lw.Switching = $false; return }
        if ($lw.Mode -notin 'server', 'games', 'device', 'remove') { $script:listSystem = $name }
        Import-ListRows $name
    })
    $lf.Add_KeyDown({
        if ($_.Control -and $_.KeyCode -eq 'F') { $script:lw.Search.Focus(); $script:lw.Search.SelectAll(); $_.SuppressKeyPress = $true }
        elseif ($_.KeyCode -eq 'Escape') { if ($script:lw.Search.Text) { $script:lw.Search.Text = ''; Update-ListView; $script:lw.Search.Focus() } else { $script:lw.Form.Close() }; $_.SuppressKeyPress = $true }
    })
    $lf.Add_FormClosing({ if (-not $script:lw.AddNow -and -not (Confirm-ListSave)) { $_.Cancel = $true } })
    $lf.Add_Shown({ $script:lw.Search.Focus() })

    $cmbSys.SelectedItem = $(if (-not $isServer -and $folders -contains $script:listSystem) { $script:listSystem } else { $folders[0] })
    if ($isDevice) { $lf.ClientSize = New-Object Drawing.Size(980, 620) }
    & $fit
    if ($Snapshot) {
        $lf.Show(); $lf.TopMost = $true
        if ($SnapSearch) { $txtSearch.Text = $SnapSearch; Update-ListView }
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($lf.Width, $lf.Height); $lf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $lf.Width, $lf.Height))); $bmp.Save($Snapshot)
        $lw.AddNow = $true; $lf.Close(); $lf.Dispose(); return
    }
    [void]$lf.ShowDialog($(if ($Owner) { $Owner } else { $form }))
    $lf.Dispose()
    if ($isServer) { return }
    Update-MissingProgress
    if ($lw.AddNow -and $btnAddAcq.Enabled) { $btnAddAcq.PerformClick() }
}

# ---- ROM hacks: the hacks a scan found (Add-RomHacks.ps1 -Plan), to tick, retitle, give a base, and add
$HackPlanColumns = @('Id', 'Use', 'Title', 'Version', 'System', 'Base', 'BaseName', 'Form', 'Format', 'Status', 'Output', 'Patch', 'PatchFile', 'Readme')
$NoPatchesText = 'No patches found there: ROM hacks come as .ips, .bps, .ups, .xdelta, .ppf, .aps, .rup or .bdf files, often inside a .zip or .7z.'
$HackHelp = "Each patch and the game it was made for (its base). A ticked hack is patched onto a copy of its base (your files are never changed) and put in that system's folder, named after the hack. Double-click a title or version to change it. A hack that needs a game you don't have, or an IPS patch whose base is unknown, can be given one: select it and press Choose base ROM (for a disc game, its zip in your collection). Most patches are checked against their base; the status says when one can't be (IPS, bsdiff, and some xdelta and PPF patches), so check those games play. Disc games are patched when added, into a new zip beside the base. An SNES hack with MSU-1 audio beside its patch goes in its own folder with its .msu and .pcm files."
# A hack with a base and a format this tool applies; another copy of the same hack, or one already added, starts unticked
function Test-HackTickable ($R) { [bool]$R.Base -and $R.Status -notmatch '^(not supported|not used: another copy|not used: the patch)' }
function Update-HackStatus {
    $hw = $script:hw; $on = @($hw.Rows | Where-Object { $_.Use -eq '1' -and (Test-HackTickable $_) }).Count
    $hw.Status.Text = "$on of $($hw.Rows.Count) ticked"; $hw.Status.ForeColor = $Theme.Muted
    Set-ButtonOn $hw.Add ($on -gt 0)
}
function Show-HackDetail {
    $hw = $script:hw
    if (-not $hw.View.SelectedItems.Count) { $hw.Detail.Text = 'Select a hack to see its patch and status in full.'; $hw.Detail.ForeColor = $Theme.Muted; return }
    $r = $hw.Rows[[int]$hw.View.SelectedItems[0].Tag]
    $hw.Detail.Text = "$($r.Patch)`n$($r.Status)"; $hw.Detail.ForeColor = $Theme.Text
}
function Update-HackView {
    $hw = $script:hw; $v = $hw.View
    $sel = if ($v.SelectedItems.Count) { [int]$v.SelectedItems[0].Tag } else { -1 }
    $hw.Busy = $true; $v.BeginUpdate(); $v.Items.Clear()
    for ($i = 0; $i -lt $hw.Rows.Count; $i++) {
        $r = $hw.Rows[$i]; $ok = Test-HackTickable $r
        $it = New-Object Windows.Forms.ListViewItem([string]$r.Title)
        foreach ($c in @($r.Version, $r.System, $r.BaseName, $r.Status)) { [void]$it.SubItems.Add([string]$c) }
        $it.Tag = $i; $it.Checked = $r.Use -eq '1' -and $ok
        $it.ForeColor = if ($it.Checked) { $Theme.Good } elseif ($ok) { $Theme.Text } else { $Theme.Muted }
        [void]$v.Items.Add($it)
        if ($i -eq $sel) { $it.Selected = $true; $it.Focused = $true }
    }
    $v.EndUpdate(); $hw.Busy = $false
    Update-HackStatus; Show-HackDetail
}
function Get-HackRow {
    $hw = $script:hw
    if (-not $hw.View.SelectedItems.Count) { [void][Windows.Forms.MessageBox]::Show('Select a hack in the list first.', 'ROM hacks'); return $null }
    return $hw.Rows[[int]$hw.View.SelectedItems[0].Tag]
}
function Edit-HackField ([string]$Field) {
    $r = Get-HackRow; if (-not $r) { return }
    $prompt = if ($Field -eq 'Title') { "The hack's title: its file is named `"<title> (v<version>) (Hack)`"." } else { "The hack's version, such as 1.2 (leave it empty for none)." }
    $v = Read-TextBox "Hack $($Field.ToLower())" $prompt ([string]$r.$Field) -AllowEmpty:($Field -eq 'Version')
    if ($null -eq $v) { return }
    if ($Field -eq 'Version' -and $v -match '^[vV](\d.*)$') { $v = $Matches[1] }
    $r.$Field = $v
    Update-HackView
}
function Set-HackBase ($R, [string]$File) {
    $R.Base = $File; $R.BaseName = [IO.Path]::GetFileNameWithoutExtension($File); $R.Form = ''; $R.Use = '1'
    $R.Status = 'base you chose: ' + $(if ($R.Format -in 'UPS', 'BPS', 'RUP', 'APS', 'APS-N64') { 'checked against the patch when added' } elseif ($R.Format -in 'IPS', 'IPS32', 'bsdiff', '') { "$(if ($R.Format) { $R.Format } else { 'IPS' }) patches hold no checksums, so check the game plays" } else { 'checked against the patch when added, if the patch holds a checksum' })
}
# Writes the edited plan (reports\hacks-apply.csv) that Add-RomHacks.ps1 -ApplyPlan reads
function Save-HackApply {
    $hw = $script:hw; $out = Join-Path (Split-Path $hw.PlanFile -Parent) 'hacks-apply.csv'
    for ($i = 0; $i -lt $hw.Rows.Count; $i++) {
        $r = $hw.Rows[$i]
        if (-not (Test-HackTickable $r)) { $r.Use = '0' }
        if (-not $r.Id) { $r.Id = [string]($i + 1) }
    }
    $hw.Rows | Select-Object $HackPlanColumns | Export-Csv -LiteralPath $out -NoTypeInformation -Encoding UTF8
    return $out
}
function Show-HackWindow ([string]$PlanFile, [string]$Snapshot) {
    $rows = @(if (Test-Path -LiteralPath $PlanFile) { Import-Csv -LiteralPath $PlanFile })
    if (-not $rows.Count) { [void][Windows.Forms.MessageBox]::Show($NoPatchesText, 'ROM hacks'); return }
    foreach ($r in $rows) { foreach ($c in $HackPlanColumns) { if ($null -eq $r.PSObject.Properties[$c]) { $r | Add-Member -NotePropertyName $c -NotePropertyValue '' } } }
    $hf = New-Object Windows.Forms.Form; $hf.Text = 'ROM hacks: choose what to add'; $hf.Font = $font; $hf.Icon = $form.Icon; $hf.ShowInTaskbar = $false
    $hf.StartPosition = 'CenterParent'; $hf.ClientSize = New-Object Drawing.Size(1000, 560); $hf.MinimumSize = New-Object Drawing.Size(780, 420)
    $hf.BackColor = $Theme.Back; $hf.KeyPreview = $true
    $script:hw = @{ Form = $hf; Rows = $rows; PlanFile = $PlanFile; Busy = $false; NoCheck = $false; Apply = $null }
    $hw = $script:hw

    $head = New-Object Windows.Forms.Label; $head.Text = 'Tick the hacks you want added to your collection'; $head.Font = New-Object Drawing.Font('Segoe UI', 11, [Drawing.FontStyle]::Bold)
    $head.Location = New-Object Drawing.Point(12, 10); $head.AutoSize = $true; $hf.Controls.Add($head)
    $help = New-Object Windows.Forms.Label; $help.Text = $HackHelp; $help.Location = New-Object Drawing.Point(12, 34); $help.Size = New-Object Drawing.Size(976, 48)
    $help.Anchor = 'Top, Left, Right'; $hf.Controls.Add($help)

    $v = New-Object Windows.Forms.ListView
    $v.View = 'Details'; $v.CheckBoxes = $true; $v.FullRowSelect = $true; $v.HideSelection = $false; $v.MultiSelect = $false; $v.BorderStyle = 'FixedSingle'
    $v.Location = New-Object Drawing.Point(12, 86); $v.Size = New-Object Drawing.Size(976, 330); $v.Anchor = 'Top, Bottom, Left, Right'
    $v.BackColor = $Theme.Input; $v.ForeColor = $Theme.Text
    foreach ($c in @(@('Title', 230), @('Version', 70), @('System', 60), @('Base', 240), @('Status', 350))) { [void]$v.Columns.Add($c[0], $c[1]) }
    $v.GetType().GetProperty('DoubleBuffered', [Reflection.BindingFlags]'NonPublic, Instance').SetValue($v, $true, $null)
    $v.OwnerDraw = $true
    $v.Add_DrawColumnHeader({
        $b = New-Object Drawing.SolidBrush($Theme.Surface); $_.Graphics.FillRectangle($b, $_.Bounds); $b.Dispose()
        $p = New-Object Drawing.Pen($Theme.Border); $_.Graphics.DrawLine($p, ($_.Bounds.Right - 1), $_.Bounds.Top, ($_.Bounds.Right - 1), $_.Bounds.Bottom); $_.Graphics.DrawLine($p, $_.Bounds.Left, ($_.Bounds.Bottom - 1), $_.Bounds.Right, ($_.Bounds.Bottom - 1)); $p.Dispose()
        $r = New-Object Drawing.Rectangle(($_.Bounds.X + 6), $_.Bounds.Y, ($_.Bounds.Width - 8), $_.Bounds.Height)
        [Windows.Forms.TextRenderer]::DrawText($_.Graphics, $_.Header.Text, $script:boldFont, $r, $Theme.Gold, ([Windows.Forms.TextFormatFlags]'VerticalCenter, Left, EndEllipsis'))
    })
    $v.Add_DrawItem({ $_.DrawDefault = $true })
    $v.Add_DrawSubItem({ $_.DrawDefault = $true })
    $hf.Controls.Add($v)
    $fit = { $cs = $script:hw.View.Columns; $w = $script:hw.View.ClientSize.Width; for ($i = 0; $i -lt $cs.Count - 1; $i++) { $w -= $cs[$i].Width }; if ($w -gt 120) { $cs[$cs.Count - 1].Width = $w } }

    # the selected hack in full (the table cuts long statuses short)
    $detail = New-Object Windows.Forms.Label; $detail.Location = New-Object Drawing.Point(12, 422); $detail.Size = New-Object Drawing.Size(976, 36)
    $detail.Anchor = 'Bottom, Left, Right'; $detail.AutoEllipsis = $true; $hf.Controls.Add($detail)
    $chkZip = Add-Check $hf 'Zip the patched games' 12 462 $true '' 180; $chkZip.Anchor = 'Bottom, Left'
    $chkReplace = Add-Check $hf 'Make a hack again when it is already in the collection' 200 462 $false '' 380; $chkReplace.Anchor = 'Bottom, Left'

    $fy = $hf.ClientSize.Height - 42
    $mk = { param($Text, $X, $W, $Anchor) $b = New-Object Windows.Forms.Button; $b.Text = $Text; $b.Location = New-Object Drawing.Point($X, $fy); $b.Size = New-Object Drawing.Size($W, 30); $b.Anchor = $Anchor; $hf.Controls.Add($b); $b }
    $btnBase = & $mk 'Choose base ROM...' 12 140 'Bottom, Left'
    $btnTitle = & $mk 'Edit title...' 158 100 'Bottom, Left'
    $btnVer = & $mk 'Edit version...' 264 110 'Bottom, Left'
    $status = New-Object Windows.Forms.Label; $status.Location = New-Object Drawing.Point(384, $fy); $status.Size = New-Object Drawing.Size(410, 30); $status.TextAlign = 'MiddleLeft'
    $status.Anchor = 'Bottom, Left, Right'; $status.AutoEllipsis = $true; $hf.Controls.Add($status)
    $btnAdd = & $mk 'Add ticked' 800 110 'Bottom, Right'; $btnAdd.Tag = 'primary'
    $btnClose = & $mk 'Close' 916 72 'Bottom, Right'
    $hw.View = $v; $hw.Detail = $detail; $hw.Status = $status; $hw.Add = $btnAdd; $hw.Zip = $chkZip; $hw.Replace = $chkReplace
    Set-Dark $hf
    $head.ForeColor = $Theme.Gold; $help.ForeColor = $Theme.Muted

    # a double-click edits (it would tick or untick the box too: not then)
    $v.Add_MouseDown({ $script:hw.NoCheck = $_.Clicks -gt 1 })
    $v.Add_MouseUp({ $script:hw.NoCheck = $false })
    $v.Add_ItemCheck({
        $hw = $script:hw
        if ($hw.Busy) { return }
        if ($hw.NoCheck) { $_.NewValue = $_.CurrentValue; return }
        $r = $hw.Rows[[int]$hw.View.Items[$_.Index].Tag]
        if (-not (Test-HackTickable $r)) {
            $_.NewValue = $_.CurrentValue
            $hw.Status.Text = "That one can't be added: " + $(if ($r.Status) { $r.Status } else { 'it has no base' }) + $(if ($r.Status -like 'not supported*') { '' } else { ' (Choose base ROM gives it one)' })
            $hw.Status.ForeColor = $Theme.Danger
        }
    })
    $v.Add_ItemChecked({
        $hw = $script:hw
        if ($hw.Busy) { return }
        $r = $hw.Rows[[int]$_.Item.Tag]; $r.Use = if ($_.Item.Checked) { '1' } else { '0' }
        $_.Item.ForeColor = if ($_.Item.Checked) { $Theme.Good } else { $Theme.Text }
        Update-HackStatus
    })
    $v.Add_SelectedIndexChanged({ Show-HackDetail })
    $v.Add_MouseDoubleClick({
        $hit = $script:hw.View.HitTest($_.Location)
        if ($hit.Item -and $hit.SubItem) {
            $col = $hit.Item.SubItems.IndexOf($hit.SubItem)
            if ($col -eq 0) { Edit-HackField 'Title' } elseif ($col -eq 1) { Edit-HackField 'Version' }
        }
    })
    $v.Add_Resize($fit)
    $btnTitle.Add_Click({ Edit-HackField 'Title' })
    $btnVer.Add_Click({ Edit-HackField 'Version' })
    $btnBase.Add_Click({
        $r = Get-HackRow; if (-not $r) { return }
        if ($r.Status -like 'not supported*') { [void][Windows.Forms.MessageBox]::Show("$($r.Patch): $($r.Status). A base won't help: this tool can't apply that kind of patch.", 'ROM hacks'); return }
        $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = "The game $(if ($r.Title) { $r.Title } else { 'this hack' }) was made for"; $d.Filter = 'Games (ROMs or zips)|*.*'
        $start = if ($r.Base) { Split-Path ($r.Base -split '\|')[0] -Parent } else { $txtTarget.Text.Trim() }
        if ($start -and (Test-Path -LiteralPath $start)) { $d.InitialDirectory = $start }
        if ($d.ShowDialog($script:hw.Form) -ne 'OK') { return }
        Set-HackBase $r $d.FileName
        Update-HackView
    })
    $btnAdd.Add_Click({
        $hw = $script:hw; $out = Save-HackApply
        $hw.Apply = @('-ApplyPlan', $out) + @(if (-not $hw.Zip.Checked) { '-NoZip' }) + @(if ($hw.Replace.Checked) { '-Replace' })
        $hw.Form.Close()
    })
    $btnClose.Add_Click({ $script:hw.Form.Close() })
    $hf.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $script:hw.Form.Close(); $_.SuppressKeyPress = $true } })

    Update-HackView
    & $fit
    if ($Snapshot) {
        # (tests: ROMGUI_HACKEDIT = <patch name ends with>|<base file>|<title>|<version>, done as the buttons do them)
        if ($env:ROMGUI_HACKEDIT) {
            $e = $env:ROMGUI_HACKEDIT -split '\|'
            $i = [Array]::FindIndex([object[]]$rows, [Predicate[object]] { param($x) $x.Patch.EndsWith($e[0]) })
            if ($i -ge 0) {
                Set-HackBase $rows[$i] $e[1]; $rows[$i].Title = $e[2]; $rows[$i].Version = $e[3]
                Update-HackView; $v.Items[$i].Selected = $true; $v.Items[$i].Focused = $true
            }
        }
        $hf.Show(); $hf.TopMost = $true
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($hf.Width, $hf.Height); $hf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $hf.Width, $hf.Height))); $bmp.Save($Snapshot)
        [void](Save-HackApply); $hf.Close(); $hf.Dispose(); return
    }
    [void]$hf.ShowDialog($form)
    $hf.Dispose()
    if ($hw.Apply) { Start-Hacks $hw.Apply 'Add ROM hacks' }
}
# Runs Add-RomHacks.ps1 on the collection; $After gets the exit code when it ends
function Start-Hacks ([string[]]$Arguments, [string]$What, [scriptblock]$After) {
    $t = $txtTarget.Text.Trim()
    if (-not $t -or (Test-DriveRoot $t)) { [void][Windows.Forms.MessageBox]::Show('Choose where your collection is first (Collection tab: Target).', $What); return }
    $a = @($Arguments) + @('-Target', $t)
    if ($txtAcq.Text.Trim()) { $a += @('-AcquiredPath', $txtAcq.Text.Trim()) }
    Start-Script 'Add-RomHacks.ps1' $a $What
    $script:afterRun = $After
}
# Add ROM hacks...: a patch or archive, or a folder of them; scanned first (-Plan), then the hacks window
function Start-HackScan ([bool]$Folder) {
    $start = if ($script:hacksFrom -and (Test-Path -LiteralPath $script:hacksFrom)) { $script:hacksFrom } else { Join-Path $env:USERPROFILE 'Downloads' }
    $p = $null
    if ($Folder) { $p = Select-Folder 'A folder of ROM hacks (patches, or archives holding them)' $start }
    else {
        $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = 'A ROM hack: its patch, or the archive it came in'
        $d.Filter = 'ROM hacks|*.ips;*.bps;*.ups;*.ebp;*.xdelta;*.vcdiff;*.aps;*.ppf;*.rup;*.bdf;*.bsdiff;*.zip;*.7z;*.rar|All files|*.*'
        if (Test-Path -LiteralPath $start) { $d.InitialDirectory = $start }
        if ($d.ShowDialog($form) -eq 'OK') { $p = $d.FileName }
    }
    if (-not $p) { return }
    $script:hacksFrom = if ($Folder) { $p } else { Split-Path $p -Parent }
    $plan = Join-Path $ReportsHome 'hacks-plan.csv'
    Remove-Item -LiteralPath $plan -Force -ErrorAction SilentlyContinue   # (a scan that finds nothing leaves none)
    Start-Hacks @('-Path', $p, '-Plan', '-PlanFile', $plan) 'Scan ROM hacks' {
        param($Code)
        $plan = Join-Path $ReportsHome 'hacks-plan.csv'
        if (Test-Path -LiteralPath $plan) { Show-HackWindow $plan }
        elseif ($Code -eq 0) { [void][Windows.Forms.MessageBox]::Show($NoPatchesText, 'ROM hacks') }
    }
}

# ------------------------------------------------------------------ behaviour
# The systems a pull fetches: those ticked on the Collection tab (of them, the ones this server was saved for). None, and a
# message, when there are none, or no region is ticked.
function Get-PullSystems ($R) {
    $ticked = @(Get-SelectedSystems); $own = @($R.Systems | Where-Object { $_ })
    $some = @($ticked | Where-Object { -not $own.Count -or $own -contains $_ })
    if ($some.Count -and @(Get-RegionOrder).Count) { return $some }
    $say = if (-not $ticked.Count) { 'Tick at least one system first (Collection tab): a pull fetches games for those.' }
           elseif (-not $some.Count) { "None of the systems ticked on the Collection tab are among this server's own ($($own -join ', ')). Tick one of those, or change the server's (Edit...)." }
           else { 'Tick at least one region first (Regions tab).' }
    [void][Windows.Forms.MessageBox]::Show($say, 'Pull')
}
# What a pull will and won't fetch, for its question
function Get-PullRules ([string[]]$Some) {
    $cats = @(@($catChecks.Keys | Where-Object { $catChecks[$_].Checked } | ForEach-Object { $catChecks[$_].Text }) + @($otherChecks.Keys | Where-Object { $otherChecks[$_].Checked } | ForEach-Object { $otherChecks[$_].Text }) | ForEach-Object { $_ -replace ' \(.*|:.*', '' })
    "Systems (Collection tab): $(if ($Some.Count -eq $SystemList.Count) { 'all' } else { $Some -join ', ' })`nRegions (Regions tab): $(@(Get-RegionOrder) -join ', ')`nLeft out (Rules tab): $(if ($cats.Count) { $cats -join ', ' } else { 'nothing' })"
}
function Get-SelectedSystems { @($SystemList.Keys | Where-Object { $sysChecks[$_].Checked }) }
function Get-RegionOrder { @(for ($i = 0; $i -lt $lstReg.Items.Count; $i++) { if ($lstReg.GetItemChecked($i)) { $lstReg.Items[$i] } }) }

# Turns a button on or off; the gold Run button greys out too, so off looks off
function Set-ButtonOn ($B, [bool]$On) {
    $B.Enabled = $On
    if ($B.Tag -eq 'primary') { $B.BackColor = if ($On) { $Theme.Gold } else { $Theme.Input }; $B.FlatAppearance.BorderColor = if ($On) { $Theme.Gold } else { $Theme.Border } }
}
function Update-TargetStatus {
    $t = $txtTarget.Text.Trim()
    $ok = [bool]$t
    if ($ok) { try { $ok = -not (Test-DriveRoot $t) } catch { $ok = $false } }
    if (-not $script:Busy) { foreach ($b in @($btnPlan, $btnRun, $btnWipe, $btnRewind, $btnAddAcq, $btnAddHacks, $btnCold, $btnExportPlan, $btnExportNow, $btnFromDevice)) { if ($b) { Set-ButtonOn $b $ok } }; if ($ok) { $btnRewind.ForeColor = $Theme.Gold } }
    if (-not $t) {
        $lblTarget.Text = 'Choose where your collection goes (Browse...): a folder on the drive or card you want. Plan and Run stay off until you do.'
        $lblTarget.ForeColor = $Theme.Danger; return
    }
    if (-not $ok) {
        $lblTarget.Text = "A whole drive can't be the target: choose or make a folder on it, such as $(Join-Path ($t.TrimEnd('\', '/') + '\') 'Curated ROMs')."
        $lblTarget.ForeColor = $Theme.Danger; return
    }
    $where = try { " On $(Get-DriveText $t)." } catch { '' }
    if (-not (Test-Path -LiteralPath $t)) { $lblTarget.Text = "New folder: a new collection will be built there.$where"; $lblTarget.ForeColor = $Theme.Good; return }
    $ours = @(Get-ChildItem -LiteralPath $t -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName '_cleanup report.csv') })
    if ($ours.Count) {
        $shown = @()   # as many names as fit on the two lines
        foreach ($o in $ours) { if ($shown.Count -and (($shown + $o.Name) -join ', ').Length -gt 40) { break }; $shown += $o.Name }
        $more = if ($shown.Count -lt $ours.Count) { " and $($ours.Count - $shown.Count) more" } else { '' }
        $lblTarget.Text = "Collection found ($($ours.Count) systems: $($shown -join ', ')$more). New games are added; missing systems are built.$where"; $lblTarget.ForeColor = $Theme.Info
    }
    else { $lblTarget.Text = "No collection made by these scripts here yet: one will be built (other files are left alone).$where"; $lblTarget.ForeColor = $Theme.Good }
}

function Save-Settings {
    $sw = @($catChecks.Keys | Where-Object { $catChecks[$_].Checked }) + @($otherChecks.Keys | Where-Object { $otherChecks[$_].Checked }) + @(if ($chkNoZip.Checked) { 'NoZip' }) + @(if ($chkDeleteLeftOut.Checked) { 'DeleteLeftOut' }) + @(if ($chkOnlyRegions.Checked) { 'OnlyRegions' })
    $steps = @(if ($chkBuild.Checked) { 'Build' }) + @(if ($chkHomebrew.Checked) { 'Homebrew' }) + @(if ($chkArt.Checked) { 'Art' }) + @(if ($chkMissing.Checked) { 'Missing' })
    $o = [ordered]@{ Sources = @($script:sources); Target = $txtTarget.Text.Trim(); HostTarget = $script:txtHost.Text.Trim(); Systems = @(Get-SelectedSystems); Switches = $sw; RegionOrder = @(Get-RegionOrder)
        Steps = $steps; Export = $chkExport.Checked; Device = "$($cmbDevice.SelectedItem)"; ExportTo = $txtExport.Text.Trim(); NoHacks = $chkNoHacks.Checked; NoDeviceArt = $chkNoDevArt.Checked
        DeviceSystems = [string[]]@($script:devChoice.Systems); DeviceLeaveOut = [string[]]@($script:devChoice.LeaveOut); DeviceTop = $script:devChoice.Top.Base; DeviceTopBy = $script:devChoice.Top.By; Exact = $chkExact.Checked
        DeviceProfile = $(if (Get-DeviceProfileName) { Get-DeviceProfileName } else { '' }); GenericNoPrompt = $chkDontAsk.Checked
        MaxAgeDays = [int]$numAge.Value; Workspace = $txtWork.Text.Trim(); SetsFolder = $txtSets.Text.Trim(); AskUpdates = $chkAskUpd.Checked; UpdateAsked = $script:updateAsked
        Acquired = $txtAcq.Text.Trim(); SearchAll = $chkSearchAll.Checked; SwapBetter = $chkSwapBetter.Checked; TopTarget = $txtTop.Text.Trim(); TopSize = (Get-TopNumbers).Base; TopSizeBy = $script:topBy; TopRules = $chkTopRules.Checked; TopHacks = $chkTopHacks.Checked; TopUnlicensed = $script:topLeft.Unlicensed; TopHomebrew = $script:topLeft.Homebrew
        TopLeaveOut = (@('education', 'casino', 'quiz', 'board' | Where-Object { $script:topLeft.Kinds -contains $_ }) -join ','); TopFill = $script:topLeft.Fill; TopMinVotes = $script:topLeft.MinVotes; WrapLog = $script:wrapLog; MusicMuted = $script:musicMuted; CustomPicture = $script:customPicture; ListSystem = $script:listSystem; HacksFrom = $script:hacksFrom; KeyNoteRead = [bool]$script:keyNoteRead; Cold = $script:cold }
    # where these folders are, to find them again when their drive has another letter
    $o.ToolsAt = $ToolsRoot
    try { $o.Drives = Get-DrivesUsed (@($PathSettings | ForEach-Object { $o[$_] } | Where-Object { $_ -is [string] } | ForEach-Object { $_.Split(';') }) + @($script:sources) + @(Get-SourceList | ForEach-Object { $_.Where })) (Get-Setting 'Drives' $null) } catch { }
    foreach ($k in 'KeepUnpacked', 'FastDiscZip', 'Threads') { $v = Get-Setting $k $null; if ($null -ne $v) { $o[$k] = $v } }   # the Python window's own
    try { [IO.File]::WriteAllText($SettingsPath, ($o | ConvertTo-Json -Depth 4)) } catch { }
}

# Quotes one argument for a Windows command line
function ConvertTo-Arg ([string]$A) {
    if ($A -notmatch '[\s"]' -and $A) { return $A }
    $q = $A -replace '(\\*)"', '$1$1\"'
    if ($q.EndsWith('\')) { $q = $q -replace '(\\+)$', '$1$1' }
    return '"' + $q + '"'
}

# Generic export: shows what it will do and asks. The profile name to save; '' when a saved profile fits; $null if cancelled
function Show-GenericAsk ([string]$Dest, [string]$Snapshot) {
    Sync-SetsEnv
    Open-Busy "Looking at $Dest..."
    foreach ($k in $script:destEnv.Keys) { [Environment]::SetEnvironmentVariable($k, $script:destEnv[$k], 'Process') }
    try { $out = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Export-Roms.ps1'), '-Device', 'Generic', '-Destination', $Dest, '-DetectOnly', '-Source', $txtTarget.Text.Trim()) }
    finally { Close-Busy; foreach ($k in $script:destEnv.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
    $line = @($out -split "`r?`n" | Where-Object { $_.StartsWith('PLAN-JSON ') })[0]
    if (-not $line) { throw "Could not look at ${Dest}:`n`n$(if ($out.Length -gt 1500) { $out.Substring($out.Length - 1500) } else { $out })" }
    $prof = $line.Substring(10) | ConvertFrom-Json
    if ($prof.Saved) { return '' }
    $gf = New-Object Windows.Forms.Form
    $gf.Text = 'Export: Generic'; $gf.Font = $font; $gf.Icon = $form.Icon; $gf.ShowInTaskbar = $false
    $gf.StartPosition = 'CenterParent'; $gf.Add_Load({ Enable-Resize $this }); $gf.MinimizeBox = $false
    $gf.ClientSize = New-Object Drawing.Size(560, 470); $gf.BackColor = $Theme.Surface
    $head = New-Object Windows.Forms.Label; $head.Text = 'This is what the export will do'; $head.Font = New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)
    $head.Location = New-Object Drawing.Point(16, 12); $head.AutoSize = $true; $gf.Controls.Add($head)
    $intro = Add-Label $gf ('It fits the folders it found on the destination. Go ahead, and these choices are saved under the name below: ' +
        'later exports there use them without asking, and the name appears in the device list.') 16 42 528
    $intro.Height = 54
    $box = New-Object Windows.Forms.TextBox; $box.Multiline = $true; $box.ScrollBars = 'Both'; $box.WordWrap = $script:wrapLog; $box.ReadOnly = $true
    $box.Font = New-Object Drawing.Font('Consolas', 9); $box.Location = New-Object Drawing.Point(16, 100); $box.Size = New-Object Drawing.Size(528, 274)
    $box.Text = (@($prof.Lines) -join "`r`n"); $gf.Controls.Add($box)
    Add-Label $gf 'Save as:' 16 391 60 | Out-Null
    $txtName = New-Object Windows.Forms.TextBox; $txtName.Location = New-Object Drawing.Point(80, 388); $txtName.Size = New-Object Drawing.Size(464, 23); $txtName.Text = $prof.Name; $gf.Controls.Add($txtName)
    $btnGo = Add-Button $gf 'Go ahead' 344 426 100 30; $btnGo.Tag = 'primary'; $btnGo.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $btnGo.DialogResult = 'OK'
    $btnNo = Add-Button $gf 'Cancel' 450 426 94 30; $btnNo.DialogResult = 'Cancel'
    $gf.AcceptButton = $btnGo; $gf.CancelButton = $btnNo
    Set-Dark $gf
    $head.ForeColor = $Theme.Gold; $intro.ForeColor = $Theme.Text; $box.BackColor = $Theme.Input; $box.ForeColor = $Theme.Text
    $gf.Add_Shown({ $btnGo.Focus() }.GetNewClosure())
    if ($Snapshot) {
        $gf.Add_Shown({ $gf.Refresh(); $bmp = New-Object Drawing.Bitmap($gf.Width, $gf.Height)
            $gf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $gf.Width, $gf.Height))); $bmp.Save($Snapshot); $gf.Close() }.GetNewClosure())
    }
    $res = $gf.ShowDialog($form)
    $name = $txtName.Text.Trim(); $gf.Dispose()
    if ($res -ne 'OK') { return $null }
    if ($name) { return $name } else { return $prof.Name }
}

# -NoAsk: never show the Generic plan box (Add acquired games exports nothing)
# The Rules tab's switches, with the Regions tab's order
function Get-RuleArgs {
    if (@($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0) { '-DropAll' }
    else { foreach ($k in $catChecks.Keys) { if ($catChecks[$k].Checked) { "-$k" } } }
    foreach ($k in $otherChecks.Keys) { if ($otherChecks[$k].Checked) { "-$k" } }
    $order = @(Get-RegionOrder); if ($order.Count) { '-RegionOrder'; $order -join ',' }
    if (-not $chkArt.Checked) { '-NoArt' }
}
# The Devices tab's choices, as options of Update-Collection.ps1
function Get-ExportArgs ([switch]$Plan, [switch]$NoAsk) {
    $a = New-Object System.Collections.Generic.List[string]
    if (-not $txtExport.Text.Trim()) { throw 'Choose where to export to (Devices tab: Card or folder).' }
    $script:destEnv = @{}
    if (-not $NoAsk) { $e = Get-ExportEnv; if ($null -eq $e) { throw '' }; $script:destEnv = $e }   # (no password given: no message)
    $dev = "$($cmbDevice.SelectedItem)"
    $a.Add('-ExportTo'); $a.Add($txtExport.Text.Trim()); $a.Add('-Device')
    if ($dev -like 'Generic: *') { $a.Add('Generic'); $a.Add('-ProfileName'); $a.Add($dev.Substring(9)) }
    elseif ($dev -eq 'Generic') {
        $a.Add('Generic')
        if ($Plan -or $NoAsk -or $chkDontAsk.Checked) { $a.Add('-NoPrompt') }
        else {
            $name = Show-GenericAsk $txtExport.Text.Trim()
            if ($null -eq $name) { throw '' }   # cancelled: no message
            if ($name) { $a.Add('-SaveProfile'); $a.Add($name) }
        }
    }
    else { $a.Add($dev) }
    if ($chkNoHacks.Checked) { $a.Add('-NoHacks') }
    if ($chkNoDevArt.Checked) { $a.Add('-NoDeviceArt') }
    $saved = Get-DeviceProfileName; $c = $script:devChoice
    if ($saved -or $c.Systems.Count -or $c.LeaveOut.Count -or (Test-Top $c.Top)) {
        $a.Add('-DeviceOnly'); $a.Add($(if ($c.Systems.Count) { $c.Systems -join ',' } else { 'all' })); $a.Add('-DeviceLeaveOut'); $a.Add($(if ($c.LeaveOut.Count) { $c.LeaveOut -join ',' } else { 'none' }))
        $a.Add('-DeviceTop'); $a.Add((Get-TopText $c.Top))
    }
    if ($saved) {
        # the saved device gets what is on the Devices tab now (picked, then changed), and brings its picks
        if (-not $Plan) { Save-DeviceChanges }
        $a.Add('-DeviceProfile'); $a.Add($saved)
    }
    return @($a)
}
function Get-RunArgs ([switch]$Plan, [switch]$NoAsk) {
    $a = New-Object System.Collections.Generic.List[string]
    $sys = @(Get-SelectedSystems)
    if (-not $sys.Count) { throw 'Tick at least one system (Collection tab).' }
    if ($sys.Count -lt $SystemList.Count) { $a.Add('-Only'); $a.Add($sys -join ',') }
    if ($Plan) { $a.Add('-Plan') }
    $t = $txtTarget.Text.Trim(); if (-not $t) { throw 'Choose where your collection goes (Collection tab: Target).' }
    if (Test-DriveRoot $t) { throw "A whole drive ($t) can't be the target: choose a folder on it (Collection tab: Target)." }
    $a.Add('-Target'); $a.Add($t)
    if ($txtWork.Text.Trim()) { $a.Add('-Workspace'); $a.Add($txtWork.Text.Trim()) }
    if ($script:sources.Count) { $a.Add('-Scan'); $a.Add((@($script:sources) -join ';')) }
    if (@($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0) { $a.Add('-DropAll') }
    else { foreach ($k in $catChecks.Keys) { if ($catChecks[$k].Checked) { $a.Add("-$k") } } }
    foreach ($k in $otherChecks.Keys) { if ($otherChecks[$k].Checked) { $a.Add("-$k") } }
    if ($chkNoZip.Checked) { $a.Add('-NoZip') }
    if ($chkDeleteLeftOut.Checked) { $a.Add('-DeleteLeftOut') }
    if ($chkOnlyRegions.Checked) { $a.Add('-OnlyRegions') }
    if ($txtKeep.Text.Trim()) { $a.Add('-KeepTitle'); $a.Add($txtKeep.Text.Trim()) }
    $order = @(Get-RegionOrder); if (-not $order.Count) { throw 'Tick at least one region (Regions tab).' }
    $a.Add('-RegionOrder'); $a.Add($order -join ',')
    if (-not $chkBuild.Checked) { $a.Add('-NoBuild') }
    if (-not $chkHomebrew.Checked) { $a.Add('-NoHomebrew') }
    if (-not $chkArt.Checked) { $a.Add('-NoArt') }
    if (-not $chkMissing.Checked) { $a.Add('-NoMissing') }
    if ($chkExport.Checked) { foreach ($x in @(Get-ExportArgs -Plan:$Plan -NoAsk:$NoAsk)) { $a.Add($x) } }
    if ($chkRefresh.Checked) { $a.Add('-RefreshDats') }
    $a.Add('-MaxAgeDays'); $a.Add("$([int]$numAge.Value)")
    if ($txtAcq.Text.Trim()) { $a.Add('-AcquiredPath'); $a.Add($txtAcq.Text.Trim()) }
    if ($chkSearchAll.Checked) { $a.Add('-SearchAllSources') }
    if (-not $chkSwapBetter.Checked) { $a.Add('-NoSwap') }
    return @($a)
}

$runner = $null
$afterRun = $null   # called with the exit code when a run ends (the ROM hacks scan opens its window)
$timer = New-Object Windows.Forms.Timer; $timer.Interval = 200
function Add-Log ([string]$Line) { $txtLog.AppendText($Line + "`r`n") }
function Set-Busy ([bool]$Busy) {
    $script:Busy = $Busy
    foreach ($b in @($btnUpdate, $btnAddAcq, $btnAddHacks, $btnCold, $btnPlan, $btnRun, $btnWipe, $btnRewind, $btnTopPlan, $btnTopRun, $btnExportPlan, $btnExportNow, $btnFromDevice)) { Set-ButtonOn $b (-not $Busy) }
    $btnStop.Enabled = $Busy; $btnStop.ForeColor = if ($Busy) { $Theme.Danger } else { $Theme.Muted }
    $spinner.On = $Busy; Update-StopPlace
    if (-not $Busy) { Update-TargetStatus; Update-TopInfo }   # Plan, Run, Wipe and Add stay off without a target
}

# ---- what a run is doing, read from its output
$progress = @{}
function Reset-Progress { $script:progress = @{ Start = Get-Date; Last = Get-Date; Step = 0; StepName = ''; Sys = ''; Detail = ''; Total = 0; Done = -1; Phase = 0 } }
function Read-ProgressLine ([string]$Line) {
    $t = $Line.Trim(); if (-not $t -or $t.StartsWith('> ')) { return }
    $p = $script:progress; $p.Last = Get-Date
    if ($t -match 'would be deleted \(([\d.]+) MB for Rewind to keep\)$') { $script:planned += [double]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture) * 1MB }
    if ($t -match '^#####\s+(.+)$') { $p.Step++; $p.StepName = $Matches[1]; $p.Sys = ''; $p.Detail = ''; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^===\s+(\S+)') { $p.Sys = $Matches[1]; $p.Detail = 'starting'; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^unpacking (.+?)(\s+\(.*\))?$') { $p.Detail = "unpacking $(Split-Path $Matches[1] -Leaf) (big archives take minutes)"; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^(\d+) files$') { $p.Total = [int]$Matches[1]; $p.Done = 0; $p.Began = Get-Date; $p.Detail = "identifying $($p.Total) files"; return }
    if ($t -match '^(Reading|Packing|Checking) (\d+) of (\d+) (MB|%)$') { $p.Total = [int]$Matches[3]; $p.Done = [int]$Matches[2]; $p.Detail = "$($Matches[1].ToLower()): $($Matches[2]) of $($Matches[3]) $($Matches[4])"; return }
    if ($t -match '^identified (\d+)(?: of (\d+))?$' -or $t -match '^identifying (\d+) of (\d+)\.\.\.$') {
        $done = [int]$Matches[1]; $total = $(if ($Matches[2]) { [int]$Matches[2] } else { $p.Total })
        if ($total) {
            if ($p.Done -lt 0 -or -not $p.Began) { $p.Began = Get-Date }
            $took = ((Get-Date) - $p.Began).TotalSeconds
            $left = $(if ($done -and $took -ge 15) { $took / $done * ($total - $done) } else { 0 })   # (a guess, once there is something to go by)
            $p.Total = $total; $p.Done = $done
            $p.Detail = "identified $done of $total files$(if ($left -ge 45) { ", about $([Math]::Max(1, [Math]::Round($left / 60))) min left" } elseif ($left -gt 0) { ', under a minute left' })"
            return
        }
    }
    if ($p.Done -ge 0 -and $p.Done -lt $p.Total -and $t -notmatch '^(Kept|Added|Adding|Copied|Packing|Packed|Reading|All|\d+ (files known|discs?|games?))\b') { return }   # keep the count while identifying
    $p.Total = 0; $p.Done = -1
    $p.Detail = if ($t.Length -gt 80) { $t.Substring(0, 77) + '...' } else { $t }
}
function Update-Progress {
    $p = $script:progress; if (-not $p.Start) { return }
    $w = $prog.Width
    if ($p.Total -gt 0 -and $p.Done -ge 0) { $progFill.Left = 0; $progFill.Width = [int]($w * [Math]::Min([double]1, [double]$p.Done / $p.Total)) }
    else { $p.Phase = ($p.Phase + 10) % ($w + 120); $progFill.Width = 120; $progFill.Left = $p.Phase - 120 }
    $parts = @($script:runWhat)
    if ($p.StepName -and -not ($p.Total -gt 0 -and $p.Done -ge 0)) { $sn = $p.StepName; if ($sn.Length -gt 34) { $sn = $sn.Substring(0, 31) + '...' }; $parts += "step $($p.Step): $sn" }
    $d = if ($p.Sys) { "$($p.Sys): $($p.Detail)" } else { $p.Detail }
    if ($d) { $parts += $d }
    $quiet = [int]((Get-Date) - $p.Last).TotalSeconds
    $txt = ("[{0:h\:mm\:ss}] " -f ((Get-Date) - $p.Start)) + ($parts -join ' - ')
    if ($quiet -ge 20) { $txt += " - still working ($quiet s since its last message)" }
    $status.Text = $txt
}

# ---- a small "working" window for the few things the window itself waits on
$busy = $null
function Open-Busy ([string]$Text) {
    if ($script:busyWin) { $script:busyWin.Msg.Text = $Text; [Windows.Forms.Application]::DoEvents(); return }
    $f = New-Object Windows.Forms.Form
    $f.FormBorderStyle = 'None'; $f.ShowInTaskbar = $false; $f.StartPosition = 'Manual'; $f.Size = New-Object Drawing.Size(380, 92)
    $f.BackColor = $Theme.Gold; $f.Padding = New-Object Windows.Forms.Padding(1)
    $at = $panel.PointToScreen((New-Object Drawing.Point(0, 0))); $f.Location = New-Object Drawing.Point(($at.X + [int](($panel.Width - 380) / 2)), ($at.Y + [int](($panel.Height - 92) / 2)))
    $in = New-Object Windows.Forms.Panel; $in.Dock = 'Fill'; $in.BackColor = $Theme.Surface; $f.Controls.Add($in)
    $h = New-Object Windows.Forms.Label; $h.Text = 'Working...'; $h.Font = New-Object Drawing.Font('Segoe UI', 10, [Drawing.FontStyle]::Bold); $h.ForeColor = $Theme.Gold; $h.Location = New-Object Drawing.Point(16, 12); $h.AutoSize = $true; $in.Controls.Add($h)
    $m = New-Object Windows.Forms.Label; $m.Text = $Text; $m.ForeColor = $Theme.Text; $m.Location = New-Object Drawing.Point(16, 36); $m.Size = New-Object Drawing.Size(346, 18); $m.AutoEllipsis = $true; $in.Controls.Add($m)
    $bar = New-Object Windows.Forms.Panel; $bar.BackColor = $Theme.Border; $bar.Location = New-Object Drawing.Point(16, 64); $bar.Size = New-Object Drawing.Size(346, 6); $in.Controls.Add($bar)
    $fill = New-Object Windows.Forms.Panel; $fill.BackColor = $Theme.Gold; $fill.Size = New-Object Drawing.Size(90, 6); $fill.Left = -90; $bar.Controls.Add($fill)
    $t = New-Object Windows.Forms.Timer; $t.Interval = 30
    $t.Add_Tick({ $fill.Left = (($fill.Left + 90 + 6) % ($bar.Width + 90)) - 90 }.GetNewClosure())
    $f.Show($form); $t.Start(); $form.Cursor = 'WaitCursor'
    $script:busyWin = @{ Form = $f; Msg = $m; Timer = $t }
    [Windows.Forms.Application]::DoEvents()
}
function Close-Busy { if ($script:busyWin) { $script:busyWin.Timer.Stop(); $script:busyWin.Form.Close(); $script:busyWin.Form.Dispose(); $script:busyWin = $null }; $form.Cursor = 'Default' }
# runs a program without freezing the window; returns its output
function Invoke-Quiet ([string]$Exe, [string[]]$Arguments) {
    $psi = New-Object Diagnostics.ProcessStartInfo($Exe, (($Arguments | ForEach-Object { ConvertTo-Arg $_ }) -join ' '))
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    $proc = [Diagnostics.Process]::Start($psi)
    $o = $proc.StandardOutput.ReadToEndAsync(); $e = $proc.StandardError.ReadToEndAsync()
    while (-not $proc.HasExited) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 40 }
    ($o.Result + "`n" + $e.Result).Trim()
}

# The scripts find the built-in source folders, Homebrew Downloads and Acquired ROMs in the Game sets folder
function Sync-SetsEnv { $v = $txtSets.Text.Trim(); if ($v) { $env:ROM_SETS = $v } else { Remove-Item Env:ROM_SETS -ErrorAction SilentlyContinue } }
function Start-Script ([string]$Script, [string[]]$Arguments, [string]$What) {
    Save-Settings
    Sync-SetsEnv
    $cmd = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot $Script)) + $Arguments
    $line = ($cmd | ForEach-Object { ConvertTo-Arg $_ }) -join ' '
    $txtLog.Clear()
    Add-Log "> powershell.exe $line"; Add-Log ''
    $tabs.SelectedTab = $pgLog
    $script:runner = New-Object RomGuiRunner
    $script:runner.Start($PS51, $line)
    $script:runWhat = $What; $script:logPath = ''; $script:runServers = $script:envServers; $script:envServers = @(); $script:runAt = ''; Reset-Progress; $prog.Visible = $true; $script:planned = 0.0; $script:wasStopped = $false
    Set-Busy $true; $status.Text = "$What..."
    $timer.Start()
}

# A run's log says a server refused the login: its password is asked for again the next time
function Read-RefusedLine ([string]$Line) {
    if ($Line -match '^##### (?:Push to|Pull from) (.+) \(\d+ of \d+\)$') { $script:runAt = $Matches[1] }   # (all servers, one after the other)
    elseif ($script:runServers.Count -and $Line -match $RefusedText) { foreach ($r in $script:runServers) { if ($script:runAt -in '', (Get-RemoteTitle $r)) { Clear-RemotePasswords $r.Name } } }
}
$timer.Add_Tick({
    $l = $null; $n = 0; $sb = New-Object Text.StringBuilder
    while ($n -lt 500 -and $script:runner.Lines.TryDequeue([ref]$l)) {
        if (-not $script:logPath -and $l -like 'Log: *') { $script:logPath = $l.Substring(5).Trim() }
        [void]$sb.AppendLine($l); Read-ProgressLine $l; Read-RefusedLine $l; $n++
    }
    if ($sb.Length) { $txtLog.AppendText($sb.ToString()) }
    if (-not $script:runner.Running -and $script:runner.Lines.IsEmpty) {
        $timer.Stop(); Set-Busy $false; $prog.Visible = $false
        $took = ' (took {0:h\:mm\:ss})' -f ((Get-Date) - $script:progress.Start)
        $code = $script:runner.ExitCode
        $status.Text = if ($code -eq 0) { "$($script:runWhat): finished$took." } else { "$($script:runWhat): finished with problems (exit code $code)$took; see the log." }
        Add-Log ''; Add-Log "[$($status.Text)]"
        if ($script:logPath) { Add-Log "The log is saved in $($script:logPath) (Report a bug can open its folder)." }
        Update-TargetStatus; Update-MissingProgress; Update-Devices
        $script:rewindNeed = $(if ($script:runWhat -eq 'Plan' -and $code -eq 0 -and $chkDeleteLeftOut.Checked) { $script:planned }); Show-Odd
        if ($script:wasStopped) { Complete-StoppedRun }
        $after = $script:afterRun; $script:afterRun = $null
        if ($after) { & $after $code }
    } else { Update-Progress }
})

$btnAddSrc.Add_Click({ $f = Select-Folder 'A folder of games to scan (any systems, any layout)' ''; if ($f -and -not $script:sources.Contains($f)) { $script:sources.Add($f); Update-Sources } })
$openSources = { if (-not (Test-Path -LiteralPath $SourcesFile)) { Set-SourceList @() }; Start-Process notepad.exe -ArgumentList "`"$SourcesFile`"" }
$btnSrcFile.Add_Click({ & $openSources })
$btnDelSrc.Add_Click({
    $i = $lstSrc.SelectedIndex; if ($i -lt 0) { return }
    if ($i -lt $script:sources.Count) { $script:sources.RemoveAt($i); Update-Sources }
    elseif ([Windows.Forms.MessageBox]::Show('That folder is a line in your sources file. Open the file to take it out?', 'Remove', 'YesNo', 'Question') -eq 'Yes') { & $openSources }
})
$btnReconnect.Add_Click({
    if ($script:Busy) { return }
    $f = if ($lstSrc.SelectedIndex -ge 0) { [string]$script:srcRows[$lstSrc.SelectedIndex].Where } elseif ($script:sources.Count -eq 1) { $script:sources[0] } else { '' }
    $f = ($f -split '[\\/]_rom-workspace(?:[\\/]|$)')[0]   # (a line of the sources file points inside it)
    if (-not $f) { $f = Select-Folder 'The folder you sorted before (the one holding _rom-workspace)' '' }
    if (-not $f) { return }
    if (-not (Test-Path -LiteralPath (Join-Path $f '_rom-workspace') -PathType Container)) {
        [void][Windows.Forms.MessageBox]::Show("$f has no _rom-workspace folder, so there is nothing to reconnect.`nAdd it to Sources to scan and press Run to sort it.", 'Reconnect')
        return
    }
    Start-Script 'Sort-Sources.ps1' @('-Path', $f, '-Reconnect') 'Reconnect'
})
$btnTarget.Add_Click({ $f = Select-Folder 'Where the finished collection goes' $txtTarget.Text; if ($f) { $txtTarget.Text = $f } })
$txtTarget.Add_TextChanged({ Update-TargetStatus })
$btnAll.Add_Click({ foreach ($c in $sysChecks.Values) { $c.Checked = $true } })
$btnNone.Add_Click({ foreach ($c in $sysChecks.Values) { $c.Checked = $false } })
$btnKeepFile.Add_Click({ if (Test-Path -LiteralPath $KeepTitleFile) { Start-Process notepad.exe -ArgumentList "`"$KeepTitleFile`"" } else { [void][Windows.Forms.MessageBox]::Show("Your exceptions file doesn't exist yet; it is created on the first run.", 'Exceptions') } })
# The ticked regions in their order, then the others in the usual order
function Set-Regions ([string[]]$Order, [string]$Pick) {
    $script:fillingReg = $true
    $lstReg.BeginUpdate(); $lstReg.Items.Clear()
    foreach ($r in $Order) { $i = $lstReg.Items.Add($r); $lstReg.SetItemChecked($i, $true) }
    foreach ($r in $KnownRegions) { if ($Order -notcontains $r) { [void]$lstReg.Items.Add($r) } }
    if ($Pick) { $lstReg.SelectedItem = $Pick }
    $lstReg.EndUpdate(); $script:fillingReg = $false
}
# (a click beside the box only picks the region, to move it)
$script:regX = 0
$lstReg.Add_MouseDown({ $script:regX = $_.X }); $lstReg.Add_KeyDown({ $script:regX = 0 })
$lstReg.Add_ItemCheck({
    if ($script:fillingReg) { return }
    if ($script:regX -gt 18) { $_.NewValue = $_.CurrentValue; return }
    $script:regName = [string]$lstReg.Items[$_.Index]; $script:regOn = $_.NewValue -eq 'Checked'
    [void]$form.BeginInvoke([Action]{ $n = $script:regName; $o = @(Get-RegionOrder | Where-Object { $_ -ne $n }); Set-Regions $(if ($script:regOn) { @($o) + $n } else { $o }) $n })
})
$moveReg = { param($d)
    $o = @(Get-RegionOrder); $i = $lstReg.SelectedIndex; $j = $i + $d
    if ($i -lt 0 -or $i -ge $o.Count -or $j -lt 0 -or $j -ge $o.Count) { return }   # (only the ticked ones have an order)
    $r = $o[$i]; $o[$i] = $o[$j]; $o[$j] = $r
    Set-Regions $o $r
}
$btnUp.Add_Click({ & $moveReg -1 })
$btnDown.Add_Click({ & $moveReg 1 })
$btnRegReset.Add_Click({ Set-Regions $DefaultRegionOrder '' })
# The export the Devices tab stands for, as Export-Roms.ps1's options; nothing (having said why) when something is missing
function Get-ExportCommand ([bool]$Plan) {
    $t = $txtTarget.Text.Trim()
    try {
        if (-not (Test-Path -LiteralPath $t -PathType Container)) { throw 'There is no collection to copy yet: the target folder (Collection tab) is not there.' }
        $sys = @(Get-SelectedSystems); if (-not $sys.Count) { throw 'Tick at least one system (Collection tab).' }
        $a = @(Get-ExportArgs -Plan:$Plan | ForEach-Object { if ($_ -ceq '-ExportTo') { '-Destination' } elseif ($_ -ceq '-NoDeviceArt') { '-NoArt' } elseif ($_ -ceq '-DeviceLeaveOut') { '-LeaveOut' } elseif ($_ -ceq '-DeviceTop') { '-Top' } else { $_ } })
    } catch { if ($_.Exception.Message) { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Export') }; return }
    if (-not $chkArt.Checked -and $a -cnotcontains '-NoArt') { $a += '-NoArt' }
    if ($sys.Count -lt $SystemList.Count -and -not $script:devChoice.Systems.Count) { $a += '-Only'; $a += (@($sys | ForEach-Object { Get-ExportNames $_ }) -join ',') }   # (the device's own systems, whatever is ticked for runs)
    if ($script:devChoice.LeaveOut -contains 'regions' -and @(Get-RegionOrder).Count) { $a += '-RegionOrder'; $a += (@(Get-RegionOrder) -join ',') }
    @('-Source', $t) + $a
}
# Plan export, Export now: only the copy to the device, without a run
function Start-Export ([bool]$Plan) {
    if (-not $Plan -and $chkExact.Checked) { Start-ExactExport; return }
    $a = @(Get-ExportCommand $Plan)
    if ($a.Count) { Start-ScriptWith 'Export-Roms.ps1' ($a + @(if ($Plan) { '-Plan'; if ($chkExact.Checked) { '-Exact' } } else { '-NoExact' })) $(if ($Plan) { 'Plan export' } else { 'Export' }) $script:destEnv }
}
# Writes the list of what is on the device and what it doesn't get (Export-Roms.ps1 -GamesList); $true when it is there
function Read-DeviceList ([string]$Title) {
    if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', $Title); return $false }
    $a = @(Get-ExportCommand $true); if (-not $a.Count) { return $false }
    Sync-SetsEnv
    foreach ($k in $script:destEnv.Keys) { [Environment]::SetEnvironmentVariable($k, $script:destEnv[$k], 'Process') }
    Open-Busy 'Looking at your collection and the device...'
    try { $out = Invoke-Quiet $PS51 (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Export-Roms.ps1')) + $a + '-GamesList') }
    finally { Close-Busy; foreach ($k in $script:destEnv.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
    $lines = @(($out -split '(?m)^At .+:\d+ char:\d+')[0] -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if (@($lines | Where-Object { $_ -like 'List: *' }).Count) { return $true }
    $say = @($lines | Where-Object { $_ -notmatch '^(Log: |The full log|Target:|Device )' } | Select-Object -Last 6) -join "`n"
    [void][Windows.Forms.MessageBox]::Show($(if ($say) { $say } else { 'The device could not be read.' }), $Title, 'OK', 'Error')
    return $false
}
# On this device...: looks at the device, and shows its games and those it doesn't get
function Show-DeviceList {
    do {
        $script:lwAgain = $false
        if (-not (Read-DeviceList 'On this device')) { return }
        Show-ListWindow 'device' '' '' $null $(if (Get-DeviceProfileName) { '' } else { 'No saved device is picked, so your ticks count for every device without picks of its own.' })
    } while ($script:lwAgain -is [bool] -and $script:lwAgain)
    if ($script:lwAgain -notlike 'remove*') { return }   # Remove games...: takes games off it, without copying
    if ($script:lwAgain -eq 'remove, look' -and -not (Read-DeviceList 'On this device')) { return }
    $script:exactArgs = @(Get-ExportCommand $true)
    if ($script:exactArgs.Count) { Show-RemoveList $false }
}
# Export now to an exact copy: first the games on the device that no longer go there, if any
function Start-ExactExport {
    if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', 'Export'); return }
    $script:exactArgs = @(Get-ExportCommand $false)   # (settled now: a Generic card is asked about once)
    if (-not $script:exactArgs.Count -or -not (Read-DeviceList 'Export')) { return }
    if (@(Import-Csv -LiteralPath (Get-UserFile 'device games.csv') -Encoding UTF8 | Where-Object { $_.There -and -not $_.Ticked -and $_.Same -and $_.Status -eq 'On the device' }).Count) { Show-RemoveList $true }
    else { Start-RemoveAndCopy @() $true }
}
function Show-RemoveList ([bool]$Copy) {
    $script:lwRemove = $null
    Show-ListWindow 'remove' '' '' $null '' $null $Copy
    if ($script:lwRemove) { Start-RemoveAndCopy $script:lwRemove.Rows $Copy }
}
# Removes these games (rows of the games list) from the device, then copies what it doesn't have yet ($Copy)
function Start-RemoveAndCopy ($Rows, [bool]$Copy) {
    $a = $script:exactArgs + '-NoExact'; $Rows = @($Rows)
    if ($Rows.Count) {
        $path = Get-UserFile 'device remove.json'; $null = [IO.Directory]::CreateDirectory((Split-Path $path -Parent))
        [object[]]$list = @(foreach ($r in $Rows) { , [string[]]@($r.System, $r.File, $r.There) })
        [IO.File]::WriteAllText($path, (ConvertTo-Json -InputObject $list -Depth 3 -Compress), (New-Object Text.UTF8Encoding $false)); $a += '-RemoveList', $path
    }
    Start-ScriptWith 'Export-Roms.ps1' ($a + @(if (-not $Copy) { '-NoCopy' })) $(if ($Copy) { 'Export' } else { 'Remove games' }) $script:destEnv
}
# Add games from this device...: its card read like an acquired folder; what the collection doesn't have is added
$btnFromDevice.Add_Click({ try {
    $card = $txtExport.Text.Trim()
    if (-not $card -or $card -like 'server:*') { throw 'Put the card in this computer and choose it at Card or folder. (Games can not be added over Wi-Fi yet.)' }
    if (-not (Test-Path -LiteralPath $card -PathType Container)) { throw "$card is not there. Is the card in?" }
    $dev = "$($cmbDevice.SelectedItem)"; $where = @('-FromDevice', $card, '-Device', $(if ($dev -like 'Generic*') { 'Generic' } else { $dev }))
    $all = @(Get-RunArgs -NoAsk); $runArgs = @(for ($i = 0; $i -lt $all.Count; $i++) {
        if ($all[$i] -ceq '-AcquiredPath' -or $all[$i] -ceq '-Device') { $i++ } elseif ($all[$i] -cne '-SearchAllSources') { $all[$i] } })
    if (-not (Confirm-Acquired $where)) { return }
    Start-Script 'Update-Collection.ps1' ($runArgs + $where + '-NoUpdateCheck' + '-NoPush') 'Add games from the device'
    $script:ranSystems = @(Get-SelectedSystems); $script:afterRun = { param($Code) Invoke-PushOffer $Code $script:ranSystems } } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Add games from this device') } })
$btnDevList.Add_Click({ Show-DeviceList })
$btnExportPlan.Add_Click({ Start-Export $true })
$btnExportNow.Add_Click({ Start-Export $false })
$btnExportOpen.Add_Click({
    $t = $txtExport.Text.Trim()
    if ($t -like 'server:*') { [void][Windows.Forms.MessageBox]::Show('This device is on your network: there is no folder on this computer to open.', 'Open folder'); return }
    if ($t -and (Test-Path -LiteralPath $t -PathType Container)) { Start-Process explorer.exe -ArgumentList "`"$t`"" }
    else { [void][Windows.Forms.MessageBox]::Show($(if ($t) { 'That folder is not there. Is the card or drive plugged in?' } else { 'Choose the card or folder first.' }), 'Open folder') }
})
$btnExport.Add_Click({ $f = Select-Folder 'The SD card or drive to copy to' $txtExport.Text; if ($f) { $txtExport.Text = $f } })
Update-SavedDevices
$cmbSaved.Add_SelectedIndexChanged({
    if ($script:fillingSaved) { return }
    $d = Get-Device (Get-DeviceProfileName)
    if (-not $d) { return }
    $want = if ($d.Device -eq 'Generic' -and $d.Layout) { "Generic: $($d.Layout)" } elseif ($d.Device) { [string]$d.Device } else { 'Onion' }
    Update-Devices
    $cmbDevice.SelectedItem = if ($cmbDevice.Items -contains $want) { $want } elseif ($want -like 'Generic*') { 'Generic' } else { 'Onion' }
    $txtExport.Text = [string]$d.Destination; $chkNoHacks.Checked = [bool]$d.NoHacks; $chkNoDevArt.Checked = [bool]$d.NoArt
    $script:devChoice = @{ Systems = @($d.Systems | Where-Object { $_ }); LeaveOut = @($d.LeaveOut | Where-Object { $_ }); Top = New-Top $d.Top $d.TopBy }; $chkExact.Checked = [bool]$d.Exact; Show-DeviceChoices
})
$btnSaveDev.Add_Click({
    if (-not $txtExport.Text.Trim()) { [void][Windows.Forms.MessageBox]::Show('Choose where this device is first (Card or folder).', 'Save device', 'OK', 'Warning'); return }
    $cur = Get-DeviceProfileName
    $name = Read-TextBox 'Save device' 'A name for this device (for example "Handheld" or "Phone"). It keeps its kind, place, hacks and cover art settings, its systems and rules, and its own game picks (Pick games...).' $(if ($cur) { $cur } else { '' })
    if (-not $name) { return }
    $old = Get-Device $name
    $fields = Get-DeviceFields $name
    if ($old) { $fields.RetroArchPath = [string]$old.RetroArchPath }
    $saved = Save-Device $fields
    Update-SavedDevices $saved.Name
    Save-Settings
})
$btnDelDev.Add_Click({
    $name = Get-DeviceProfileName
    if (-not $name) { [void][Windows.Forms.MessageBox]::Show('Pick a saved device in the list first.', 'Delete device', 'OK', 'Warning'); return }
    $ans = [Windows.Forms.MessageBox]::Show("Forget the device '$name' and its game picks? The games on it and your collection stay as they are.", 'Delete device', 'YesNo', 'Question')
    if ($ans -ne 'Yes') { return }
    [void](Remove-Device $name)
    [void](Remove-DevicePicks $txtTarget.Text.Trim() $name)
    Update-SavedDevices $NotSaved
    Save-Settings
})
$btnWork.Add_Click({ $f = Select-Folder 'Temporary folder for unpacking archives' $txtWork.Text; if ($f) { $txtWork.Text = $f } })
$btnSets.Add_Click({ $f = Select-Folder 'Folder holding your game sets' $txtSets.Text; if ($f) { $txtSets.Text = $f } })
# The portable tick box: asks, moves the settings, and opens the window again (they are read when it starts)
$chkPortable.Add_CheckedChanged({
    $on = $chkPortable.Checked
    if ($on -eq (Test-PortableOn)) { return }
    $why = Get-PortableProblem
    if (-not $why -and ($script:Busy -or (Test-HostOn) -or $script:conn -or $script:links.Count)) { $why = 'Not while a run is going, or while you host or are connected. Try again after that.' }
    $ask = if ($on) {
        "Keep your settings in this copy of the tools?`n`n$ToolsRoot`n`nYour settings, exceptions, saved devices, servers and lists are copied there, and used from there on every computer. " +
        "This computer keeps its own copy, for other copies of the tools.`n`nLogin keys stay on each computer: pair or test a server once on a new one. Whoever has the drive can read these settings, " +
        'with your rating keys and the identity of your hosting. Passwords of servers are not in them.'
    } else { "Use the settings of each computer again?`n`nWhat this copy holds stays in $ToolsRoot (.portable.old). A computer that has no settings yet gets them." }
    if ($why) { [void][Windows.Forms.MessageBox]::Show($why, 'Portable') }
    elseif ([Windows.Forms.MessageBox]::Show($ask, 'Portable', 'OKCancel', 'Question') -eq 'OK') {
        Save-Settings
        try {
            if ($on) { $null = Enable-Portable } else { $null = Disable-Portable }
            $script:NoSave = $true
            Open-WindowAgain; return
        } catch { [void][Windows.Forms.MessageBox]::Show("That did not work: $($_.Exception.GetBaseException().Message)", 'Portable') }
    }
    $chkPortable.Checked = Test-PortableOn
})
# The window closes and opens again
function Open-WindowAgain {
    Start-Process $PS51 -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', "`"$(Join-Path $PSScriptRoot 'Start-RomGui.ps1')`"")
    $form.Close()
}
$btnResetSettings.Add_Click({
    if ($script:Busy) { return }
    $bak = Join-Path (Split-Path $SettingsPath -Parent) 'gui-settings.bak.json'
    $msg = "Put every choice in this window back to its default: folders, systems, rules, regions, steps, settings and the rest?`n`n" +
           "Your sources file, exceptions, saved devices and Generic profiles stay as they are. Your current choices are kept as $bak`: " +
           "to get them back, close the window and rename it gui-settings.json.`n`nThe window opens again with the defaults."
    if ([Windows.Forms.MessageBox]::Show($msg, 'Reset window settings', 'YesNo', 'Question') -ne 'Yes') { return }
    try { if (Test-Path -LiteralPath $SettingsPath) { Move-Item -LiteralPath $SettingsPath -Destination $bak -Force -ErrorAction Stop } }
    catch { [void][Windows.Forms.MessageBox]::Show("Could not reset: $($_.Exception.Message)", 'Reset window settings'); return }
    try { Start-Process $PS51 -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-File', "`"$(Join-Path $PSScriptRoot 'Start-RomGui.ps1')`"") }
    catch { [void][Windows.Forms.MessageBox]::Show('The settings were reset; open the window again to see them.', 'Reset window settings') }
    $script:NoSave = $true
    $form.Close()
})
$btnOpen.Add_Click({ $t = $txtTarget.Text.Trim(); if ($t -and (Test-Path -LiteralPath $t)) { Start-Process explorer.exe -ArgumentList "`"$t`"" } })

# ------------------------------------------------------------------ cold storage
. "$PSScriptRoot\ColdArchive.ps1"
$cold = @{ Type = 'zip'; Archive = ''; Once = $true; Delete = $true; Ask = $true; NoteRead = $false }   # the cold storage window's choices
$savedCold = Get-Setting 'Cold' $null
if ($savedCold) { foreach ($p in $savedCold.PSObject.Properties) { $cold[$p.Name] = $p.Value } }
function Get-ColdSize ([double]$N) { if ($N -ge 1e8) { '{0:N1} GB' -f ($N / 1e9) } else { '{0:N1} MB' -f ($N / 1e6) } }

# After adding acquired games: Archive to cold storage?, unless that was turned off or there is nothing to archive
function Invoke-ColdOffer ([int]$Code) { if ($Code -eq 0 -and $cold.Ask -and -not $script:Busy) { Show-ColdStorage -After } }

# Saves a picture of a window for the tests, or shows it until it is closed
function Show-Over ($F, $Owner, [string]$Snapshot) {
    if (-not $Snapshot) { [void]$F.ShowDialog($Owner); $F.Dispose(); return }
    $F.Show(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
    $bmp = New-Object Drawing.Bitmap($F.Width, $F.Height); $F.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $F.Width, $F.Height))); $bmp.Save($Snapshot)
    $F.Close(); $F.Dispose()
}
function New-Over ([string]$Title, [int]$W, [int]$H) {
    $f = New-Object Windows.Forms.Form; $f.Text = $Title; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false; $f.StartPosition = 'CenterParent'
    $f.MinimizeBox = $false; $f.ClientSize = New-Object Drawing.Size($W, $H); $f.BackColor = $Theme.Surface; $f.KeyPreview = $true
    $f.Add_Load({ Enable-Resize $this }); $f.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $this.Close() } })
    return $f
}

# Zip or 7z: what differs, with our own measurements
function Show-ColdNote ($Owner, [string]$Snapshot) {
    $f = New-Over 'Zip or 7z?' 640 560
    $t = New-Object Windows.Forms.RichTextBox; $t.Location = New-Object Drawing.Point(12, 12); $t.Size = New-Object Drawing.Size(616, 496); $t.ReadOnly = $true; $t.BorderStyle = 'None'
    $t.BackColor = $Theme.Input; $t.ForeColor = $Theme.Text; $t.Font = $font; $t.TabStop = $false; $f.Controls.Add($t)
    $t.SelectionTabs = [int[]](250, 340, 430, 520)
    foreach ($line in $ColdNote.Trim() -split "`r?`n") {
        $t.SelectionStart = $t.TextLength; $t.SelectionTabs = [int[]](250, 340, 430, 520)
        if ($line.StartsWith('#')) { $t.SelectionFont = $boldFont; $t.SelectionColor = $Theme.Gold } else { $t.SelectionFont = $font; $t.SelectionColor = $Theme.Text }
        $t.AppendText($line.TrimStart('#').Trim() + "`n")
    }
    $t.SelectionStart = 0
    $b = Add-Button $f 'Close' 538 518 90 30; $b.Tag = 'primary'; $b.Add_Click({ $this.FindForm().Close() })
    Set-Dark $f; $f.ActiveControl = $b
    $cold.NoteRead = $true; Save-Settings
    Show-Over $f $Owner $Snapshot
}

# The acquired files whose games aren't in the collection, and why, as this look found them
function Show-ColdList ($Owner, [string]$Snapshot) {
    try { $rows = @(Import-Csv -LiteralPath (Join-Path $ReportsHome $ColdListName)) } catch { [void][Windows.Forms.MessageBox]::Show("The list could not be read: $($_.Exception.Message)", 'Cold storage'); return }
    $f = New-Over 'Not in your collection' 760 440
    [void](Add-Label $f "$('{0:N0}' -f $rows.Count) acquired $(if ($rows.Count -eq 1) { 'file' } else { 'files' }) whose games aren't in your collection. They stay in the folder unless you tick the box." 12 10 736)
    $v = New-Object Windows.Forms.ListView; $v.View = 'Details'; $v.FullRowSelect = $true; $v.Location = New-Object Drawing.Point(12, 36); $v.Size = New-Object Drawing.Size(736, 356)
    $v.BackColor = $Theme.Input; $v.ForeColor = $Theme.Text; $v.BorderStyle = 'FixedSingle'; $v.HeaderStyle = 'Nonclickable'
    foreach ($c in @('File', 290), @('Why', 230), @('Folder', 194)) { [void]$v.Columns.Add($c[0], $c[1]) }
    $items = @($rows | Sort-Object Why, { Split-Path $_.File -Leaf } | ForEach-Object { New-Object Windows.Forms.ListViewItem(, [string[]]@([IO.Path]::GetFileName($_.File), $_.Why, [IO.Path]::GetDirectoryName($_.File))) })
    if ($items.Count) { $v.Items.AddRange([Windows.Forms.ListViewItem[]]$items) }
    $f.Controls.Add($v)
    $b = Add-Button $f 'Close' 658 402 90 30; $b.Tag = 'primary'; $b.Add_Click({ $this.FindForm().Close() })
    Set-Dark $f; Show-Over $f $Owner $Snapshot
}

# Looks at what could go in, then shows what goes in, zip or 7z, which file, and whether the originals go
function Show-ColdStorage ([switch]$After, [string]$Snapshot) {
    try {
        if (-not $txtAcq.Text.Trim()) { throw 'Choose your acquired-games folder first.' }
        Save-Settings; Sync-SetsEnv
        $was = $env:ROM_ACQUIRED, $env:ROM_TARGET
        $env:ROM_ACQUIRED = $txtAcq.Text.Trim(); $env:ROM_TARGET = $txtTarget.Text.Trim()
        Open-Busy 'Looking at your acquired games...'
        try { $out = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Cold-Storage.ps1'), '-Plan') }
        finally { Close-Busy; $env:ROM_ACQUIRED = $was[0]; $env:ROM_TARGET = $was[1] }
        $lines = @($out -split "`r?`n" | Where-Object { $_.Trim() }); $at = -1
        for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^In .*: (\S+) files, ') { $at = $i; $every = [int]($Matches[1] -replace '\D', ''); break } }
        if ($at -lt 0) { throw "Could not look at your acquired games:`n`n$(if ($out.Length -gt 1200) { $out.Substring($out.Length - 1200) } else { $out })" }
        $ready = if ("$($lines[$at + 1])" -match '^\s*(\S+) are for games in your collection') { [int]($Matches[1] -replace '\D', '') } else { 0 }
        if ($After -and -not $ready) { return }
        if (-not $every) { throw 'There is nothing in your acquired-games folder.' }
    } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Cold storage'); return }
    $f = New-Over $(if ($After) { 'Archive to cold storage?' } else { 'Archive to cold storage' }) 600 520
    [void](Add-Label $f 'Packs your acquired games into one archive, checks every file in it, then deletes the unpacked originals.' 12 10 576)
    $t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.ReadOnly = $true; $t.ScrollBars = 'Vertical'; $t.Location = New-Object Drawing.Point(12, 34); $t.Size = New-Object Drawing.Size(576, 122)
    $t.Text = (@($lines | Select-Object -Skip $at | ForEach-Object { $_.Trim() }) -join "`r`n"); $t.TabStop = $false; $f.Controls.Add($t)
    $have7 = Test-Path -LiteralPath (Get-SevenZip)
    [void](Add-Label $f 'Archive type' 12 170 96 -Bold)
    $zip = New-Object Windows.Forms.RadioButton; $zip.Text = 'Zip: quick to add to'; $zip.Location = New-Object Drawing.Point(112, 166); $zip.Size = New-Object Drawing.Size(150, 24)
    $seven = New-Object Windows.Forms.RadioButton; $seven.Text = $(if ($have7) { '7z: smaller, slow to add to' } else { '7z: needs 7-Zip installed' }); $seven.Location = New-Object Drawing.Point(270, 166); $seven.Size = New-Object Drawing.Size(200, 24); $seven.Enabled = $have7
    $f.Controls.Add($zip); $f.Controls.Add($seven)
    if ($cold.Type -eq '7z' -and $have7) { $seven.Checked = $true } else { $zip.Checked = $true }
    $which = Add-Button $f 'Which one?...' 478 164 110 26
    [void](Add-Label $f 'Archive (a new one, or one to add to)' 12 202 400 -Bold)
    $first = @(Split-Paths $txtAcq.Text)[0].TrimEnd('\'); $beside = [IO.Path]::GetDirectoryName("$first\".TrimEnd('\')); if (-not $beside) { $beside = "$first\" }
    $path = New-Object Windows.Forms.TextBox; $path.Location = New-Object Drawing.Point(12, 224); $path.Size = New-Object Drawing.Size(470, 23)
    $path.Text = $(if ($cold.Archive) { [string]$cold.Archive } else { Join-Path $beside "Cold storage $((Get-Date).ToString('yyyy-MM-dd')).$(if ($seven.Checked) { '7z' } else { 'zip' })" }); $f.Controls.Add($path)
    $browse = Add-Button $f 'Browse...' 488 222 100 26
    $told = Add-Label $f '' 12 254 576; $told.Height = 54
    $n = $every - $ready
    $others = Add-Check $f "Also pack the $('{0:N0}' -f $n) $(if ($n -eq 1) { "file whose game isn't" } else { "files whose games aren't" }) in your collection" 12 316 $false ("Games your rules leave out, files that were not recognised, demos and tools. The box above says why.`n" +
        'Unticked, they stay in the folder. Ticked, with the originals deleted below, the archive holds your only copy.') 460
    if ($n -gt 0) { $list = Add-Button $f $(if ($n -gt 1) { 'Show them...' } else { 'Show it...' }) 478 313 110 26; $list.Add_Click({ Show-ColdList $script:coldForm.Form }) } else { $others.Enabled = $false }
    $once = Add-Check $f 'Store identical files once (a list in the archive tells their other names)' 12 342 ([bool]$cold.Once) '' 576
    $delete = Add-Check $f 'Delete the originals, once every file has been read back from the archive and matches' 12 368 ([bool]$cold.Delete) '' 576
    $ask = Add-Check $f 'Ask this after every time I add acquired games' 12 394 ([bool]$cold.Ask) '' 576
    [void](Add-Label $f 'You can stop at any time: the originals are only deleted at the very end.' 12 430 576)
    $go = Add-Button $f 'Archive' 382 476 110 32; $go.Tag = 'primary'
    $no = Add-Button $f $(if ($After) { 'Not now' } else { 'Cancel' }) 498 476 90 32
    Set-Dark $f
    $script:coldForm = @{ Form = $f; Zip = $zip; Seven = $seven; Have7 = $have7; Path = $path; Told = $told; Others = $others; Once = $once; Delete = $delete; Ask = $ask; Ready = $ready; Go = $null; Setting = $false }
    # the size of the 7z that would be written anew, or 0
    $script:coldBig = { $p = $script:coldForm.Path.Text.Trim(); if ($p -like '*.7z' -and [IO.File]::Exists($p)) { (New-Object IO.FileInfo($p)).Length } else { 0 } }
    $script:coldTell = {
        $c = $script:coldForm; $p = $c.Path.Text.Trim(); $big = & $script:coldBig
        $c.Setting = $true
        if ($p -like '*.zip') { $c.Zip.Checked = $true } elseif ($p -like '*.7z' -and $c.Have7) { $c.Seven.Checked = $true }
        $c.Setting = $false
        $c.Told.ForeColor = $(if ($big) { $Theme.Gold } else { $Theme.Text })
        $c.Told.Text = $(if ($big -gt 1e9) { "This 7z exists ($(Get-ColdSize $big)). Adding writes the whole archive anew: $(Get-ColdSize $big) is read and written again, and needs that much free space. A new archive beside it is much quicker." }
            elseif ($big) { 'This 7z exists: the games are added to it.' }
            elseif ([IO.File]::Exists($p)) { "This zip exists ($(Get-ColdSize (New-Object IO.FileInfo($p)).Length)): the games are added at its end. What is in it is not touched." }
            else { 'A new archive is made.' })
    }
    $switch = {
        $c = $script:coldForm; if (-not $this.Checked -or $c.Setting) { return }
        $c.Path.Text = ($c.Path.Text.Trim() -replace '(?i)\.(zip|7z)$', '') + $(if ($c.Seven.Checked) { '.7z' } else { '.zip' })
        if ($c.Seven.Checked -and -not $cold.NoteRead) { Show-ColdNote $c.Form }
    }
    $zip.Add_CheckedChanged($switch); $seven.Add_CheckedChanged($switch)
    $path.Add_TextChanged({ & $script:coldTell }); & $script:coldTell
    $which.Add_Click({ Show-ColdNote $script:coldForm.Form })
    $browse.Add_Click({
        $c = $script:coldForm; $p = $c.Path.Text.Trim()
        $d = New-Object Windows.Forms.SaveFileDialog; $d.Title = 'A new archive, or one to add to'; $d.OverwritePrompt = $false; $d.Filter = 'Zip and 7z archives|*.zip;*.7z'; $d.DefaultExt = $(if ($c.Seven.Checked) { '7z' } else { 'zip' })
        try { if ([IO.Directory]::Exists([IO.Path]::GetDirectoryName($p))) { $d.InitialDirectory = [IO.Path]::GetDirectoryName($p) }; $d.FileName = [IO.Path]::GetFileName($p) } catch { }
        if ($d.ShowDialog($c.Form) -eq 'OK') { $c.Path.Text = $d.FileName }
        $d.Dispose()
    })
    $no.Add_Click({ $script:coldForm.Form.Close() })
    $go.Add_Click({
        $c = $script:coldForm; $p = $c.Path.Text.Trim()
        if ($p -notmatch '(?i)^([a-z]:\\|\\\\).+\.(zip|7z)$') { [void][Windows.Forms.MessageBox]::Show($c.Form, 'Choose the archive: a .zip or .7z file.', 'Cold storage'); return }
        if (-not $c.Ready -and -not $c.Others.Checked) { [void][Windows.Forms.MessageBox]::Show($c.Form, 'None of these games are in your collection yet. Add them first, or tick the box to archive them anyway.', 'Cold storage'); return }
        $big = & $script:coldBig
        if ($big -gt 4e9 -and [Windows.Forms.MessageBox]::Show($c.Form, "$([IO.Path]::GetFileName($p)) is $(Get-ColdSize $big). Adding to it writes the whole archive anew, which can take hours.`n`nA new archive beside it is much quicker. Add to this one anyway?", 'A big 7z', 'YesNo', 'Warning', 'Button2') -ne 'Yes') { return }
        $c.Go = $p; $c.Form.Close()
    })
    $f.Add_FormClosing({
        $c = $script:coldForm
        $cold.Type = $(if ($c.Seven.Checked) { '7z' } else { 'zip' }); $cold.Once = $c.Once.Checked; $cold.Delete = $c.Delete.Checked; $cold.Ask = $c.Ask.Checked
        if ($c.Go) { $cold.Archive = $(if ([IO.File]::Exists($c.Go)) { $c.Go } else { '' }) }
        Save-Settings
    })
    $f.ActiveControl = $go
    Show-Over $f $form $Snapshot
    $c = $script:coldForm; if (-not $c.Go) { return }
    $a = @('-Archive', $c.Go) + @(if ($c.Others.Checked) { '-Everything' }) + @(if ($c.Once.Checked) { '-RepeatsOnce' }) + @(if ($c.Delete.Checked) { '-DeleteOriginals' })
    Start-ScriptWith 'Cold-Storage.ps1' $a 'Cold storage' @{ ROM_ACQUIRED = $txtAcq.Text.Trim(); ROM_TARGET = $txtTarget.Text.Trim() }
    # the run ended: the archive is remembered for next time; after a stop, a zip is put back as it was
    $script:afterRun = { param($Code)
        $p = $script:coldForm.Go
        if ($Code -ne 0) { Add-Log (Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Cold-Storage.ps1'), '-Recover', '-Archive', $p)) }
        elseif ([IO.File]::Exists($p)) { $cold.Archive = $p; Save-Settings }
    }
}
$btnCold.Add_Click({ if (-not $script:Busy) { Show-ColdStorage } })

# ---- updates: git pull in the folder these tools were opened from; never fatal
function Invoke-Git ([string]$Arguments, [int]$TimeoutSec = 60) {
    $git = (Get-Command git.exe -ErrorAction SilentlyContinue).Source
    $psi = New-Object Diagnostics.ProcessStartInfo($git, $Arguments)
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    # no hidden password prompts: they would hang the window
    $psi.EnvironmentVariables['GIT_TERMINAL_PROMPT'] = '0'; $psi.EnvironmentVariables['GCM_INTERACTIVE'] = 'Never'
    $proc = [Diagnostics.Process]::Start($psi)
    $o = $proc.StandardOutput.ReadToEndAsync(); $e = $proc.StandardError.ReadToEndAsync()
    $until = (Get-Date).AddSeconds($TimeoutSec)
    while (-not $proc.HasExited -and (Get-Date) -lt $until) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
    if (-not $proc.HasExited) { try { $proc.Kill() } catch { }; return [pscustomobject]@{ Code = -1; Text = 'timed out' } }
    [pscustomobject]@{ Code = $proc.ExitCode; Text = ($o.Result + "`n" + $e.Result).Trim() }
}
function Get-GitProblem ([string]$Text) {
    switch -Regex ($Text) {
        'timed out' { 'GitHub did not answer in time (no network?)'; break }
        'Authentication failed|could not read Username|terminal prompts disabled|Permission denied|Repository not found|403|401' { 'signin'; break }
        'Could not resolve host|unable to access|Connection (timed out|refused)|Failed to connect' { 'GitHub could not be reached (no network?)'; break }
        'no tracking information|No remote repository|does not appear to be a git repository|No such remote|no upstream' { 'this copy of the tools has no GitHub remote to pull from'; break }
        'no such ref was fetched|couldn''t find remote ref' { 'the branch you track does not exist on GitHub (nothing pushed yet?)'; break }
        'would be overwritten|local changes|Not possible to fast-forward|divergent' { 'you have local changes that conflict with the update (commit or stash them, then try again)'; break }
        default { 'git could not update' }
    }
}
# The newest published version of these tools (1.15.0), or '' when GitHub can't be asked
function Get-NewestRelease {
    $ps = [PowerShell]::Create()
    [void]$ps.AddScript({ param($Url)
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $c = New-Object Net.WebClient; $c.Headers.Add('User-Agent', 'romtools'); $c.Encoding = [Text.Encoding]::UTF8; $c.DownloadString($Url)
    }).AddArgument($ReleasesApi)
    try {
        $r = $ps.BeginInvoke(); $until = (Get-Date).AddSeconds(20)
        while (-not $r.IsCompleted) { if ((Get-Date) -gt $until) { $ps.Stop(); return '' }; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 40 }
        $tags = @((-join $ps.EndInvoke($r) | ConvertFrom-Json) | ForEach-Object { $_ } | Where-Object { $_.tag_name -match '^roms-v\d+\.\d+\.\d+$' -and -not $_.draft -and -not $_.prerelease } | ForEach-Object { [version]$_.tag_name.Substring(6) } | Sort-Object -Descending)
        if ($tags.Count) { "$($tags[0])" } else { '' }
    } catch { '' } finally { $ps.Dispose() }
}
# A copy from a zip can't update itself: says whether there is a newer version, and opens its page
function Invoke-ReleaseCheck ($Warn, [string]$After) {
    Open-Busy 'Looking for a newer version on GitHub...'
    try { $new = Get-NewestRelease } finally { Close-Busy }
    $have = Get-VersionFile
    if (-not $new) { & $Warn "GitHub did not answer. You have $have; every version is on $ReleasesUrl"; return }
    if ([version]$new -le [version]$have) { $status.Text = 'Up to date.'; [void][Windows.Forms.MessageBox]::Show("You already have the newest version ($have).", 'Check for updates', 'OK', 'Information'); return }
    $q = "Version $new is out; you have $have.`n`nOpen its download page? This copy came from a zip: unzip the new version over it, and your settings stay.$After"
    if ([Windows.Forms.MessageBox]::Show($q, 'Check for updates', 'YesNo', 'Question') -eq 'Yes') { Start-Process "$ReleasesUrl/tag/roms-v$new" }
}
# Returns $true to carry on, $false if the user cancelled. -ForRun: the question comes before a run.
function Invoke-UpdateCheck ([switch]$ForRun) {
    $after = if ($ForRun) { "`n`nThe run carries on with the version you have." } else { '' }
    $warn = { param($m) Close-Busy; [void][Windows.Forms.MessageBox]::Show("Could not check for updates: $m.$after", 'Check for updates', 'OK', 'Warning') }
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) { Invoke-ReleaseCheck $warn $after; return $true }
    Open-Busy 'Checking for updates on GitHub...'; $status.Text = 'Checking for updates...'
    try {
        $top = Invoke-Git "-C `"$PSScriptRoot`" rev-parse --show-toplevel" 15
        if ($top.Code) { Invoke-ReleaseCheck $warn $after; return $true }
        $root = ($top.Text -split "`n")[0].Trim()
        $remote = (Invoke-Git "-C `"$root`" config --get remote.origin.url" 15).Text.Trim()
        if (-not $remote) { & $warn 'this copy of the tools has no GitHub remote to pull from'; return $true }
        # 1. can we reach the repository without a prompt? (signed in, or it is public)
        while ($true) {
            $probe = Invoke-Git "-C `"$root`" ls-remote --heads origin" 45
            if ($probe.Code -eq 0) { break }
            $why = Get-GitProblem $probe.Text
            if ($why -ne 'signin') { & $warn $why; return $true }
            Close-Busy
            $skip = if ($ForRun) { 'No = skip the update and run with the version you have' } else { 'No = skip for now' }
            $ans = [Windows.Forms.MessageBox]::Show("You are not signed in to GitHub, or your account has no access to:`n$remote`n`nSign in now?`n`nYes = open the GitHub sign-in`n$skip`nCancel = stop", 'Sign in to GitHub', 'YesNoCancel', 'Question')
            if ($ans -eq 'Cancel') { $status.Text = 'Cancelled.'; return $false }
            if ($ans -eq 'No') { $status.Text = 'Update skipped.'; return $true }
            # sign in: the same check with prompts allowed, in a window the user can type into
            # (Git Credential Manager opens its own browser sign-in)
            $status.Text = 'Waiting for the GitHub sign-in...'
            $cmd = "/c echo Signing in to GitHub for $remote ... & git -C `"$root`" ls-remote --heads origin >nul && (echo. & echo Signed in. This window closes in a moment. & timeout /t 3 >nul) || (echo. & echo Sign-in failed. & pause)"
            $si = Start-Process cmd.exe -ArgumentList $cmd -PassThru
            while (-not $si.HasExited) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }
            Open-Busy 'Checking the GitHub sign-in...'
        }
        # 2. pull
        $status.Text = 'Getting updates...'; Open-Busy 'Getting the newest version (git pull)...'
        $old = Get-VersionFile
        $pull = Invoke-Git "-C `"$root`" pull --ff-only" 120
        Close-Busy
        if ($pull.Code -eq 0) {
            $new = Get-VersionFile
            $head = if ($new -ne $old) { "Updated from $old to $new. CHANGELOG.md says what is new." } else { "Updated (still ${new}: changes made since that version, not released yet)." }
            $txt = if ($pull.Text -match 'Already up to date') { "You already have the newest version ($old)." }
                   else { "$head`n`n$(@($pull.Text -split "`n" | Select-Object -Last 12) -join "`n")`n`nClose and reopen this window to use the new version of the window itself." }
            [void][Windows.Forms.MessageBox]::Show($txt, 'Check for updates', 'OK', 'Information')
            $status.Text = 'Up to date.'
        } else {
            $first = @($pull.Text -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 2) -join "`n"
            & $warn "$(Get-GitProblem $pull.Text)`n`ngit said: $first"
            $status.Text = 'Update failed; see the message.'
        }
        return $true
    } finally { Close-Busy }
}
$btnUpdate.Add_Click({ [void](Invoke-UpdateCheck) })
# several acquired folders are separated by ;
$btnAcq.Add_Click({
    $have = @(Split-Paths $txtAcq.Text)
    $f = Select-Folder 'A folder where you put games you acquire' $(if ($have.Count) { $have[0] } else { '' })
    if ($f -and @($have | ForEach-Object { $_.ToLower() }) -notcontains $f.TrimEnd('\').ToLower()) { $txtAcq.Text = (@($have) + $f.TrimEnd('\')) -join '; ' }
})
$btnAcqOpen.Add_Click({
    $paths = @(Split-Paths $txtAcq.Text)
    for ($i = 0; $i -lt $paths.Count; $i++) {
        if ($i -eq 0) { $null = [IO.Directory]::CreateDirectory($paths[0]) }   # the first is made if missing; the others must exist
        if (Test-Path -LiteralPath $paths[$i]) { Start-Process explorer.exe -ArgumentList "`"$($paths[$i])`"" }
    }
})
$hackMenu = New-Object Windows.Forms.ContextMenuStrip
$miHackFile = $hackMenu.Items.Add('A patch or archive...')
$miHackFolder = $hackMenu.Items.Add('A folder of hacks...')
$miHackFile.Add_Click({ Start-HackScan $false })
$miHackFolder.Add_Click({ Start-HackScan $true })
$btnAddHacks.Add_Click({ $hackMenu.Show($btnAddHacks, (New-Object Drawing.Point(0, $btnAddHacks.Height))) })
# Shows what is in the acquired folders, by system, and asks before adding it
# Shows what is in the acquired folders (or on a device's card: $Where), by system, and asks before adding it
function Confirm-Acquired ([string[]]$Where = @()) {
    Sync-SetsEnv
    $was = $env:ROM_ACQUIRED, $env:ROM_TARGET
    $env:ROM_ACQUIRED = $txtAcq.Text.Trim(); $env:ROM_TARGET = $txtTarget.Text.Trim()
    Open-Busy $(if ($Where) { 'Looking at the card...' } else { 'Looking in your acquired folders...' })
    try { $out = Invoke-Quiet $PS51 (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Find-MissingGames.ps1'), '-ListAcquired', '-Only', (@(Get-SelectedSystems) -join ',')) + $Where) }
    finally { Close-Busy; $env:ROM_ACQUIRED = $was[0]; $env:ROM_TARGET = $was[1] }
    $lines = @($out -split "`r?`n"); $at = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^In .*:$') { $at = $i; break } }
    if ($at -lt 0) { throw "Could not look $(if ($Where) { 'at the card' } else { 'in your acquired folders' }):`n`n$(if ($out.Length -gt 1500) { $out.Substring($out.Length - 1500) } else { $out })" }
    $found = @($lines | Select-Object -Skip ($at + 1) | Where-Object { $_.StartsWith('  ') } | ForEach-Object { $_.Trim() })
    $text = (@($lines[$at], '') + $found + @('', 'Add the games your collection is missing, by your rules, and update the missing lists?')) -join "`n"
    return [Windows.Forms.MessageBox]::Show($text, $(if ($Where) { 'Add games from this device' } else { 'Add acquired games' }), 'YesNo', 'Question') -eq 'Yes'
}
$btnAddAcq.Add_Click({ try {
    if (-not $txtAcq.Text.Trim()) { throw 'Choose your acquired-games folder first.' }
    $runArgs = @(Get-RunArgs -NoAsk)
    if (-not (Confirm-Acquired)) { return }
    Start-Script 'Update-Collection.ps1' ($runArgs + '-AddAcquired' + '-NoUpdateCheck' + '-NoPush') 'Add acquired games'
    $script:ranSystems = @(Get-SelectedSystems); $script:afterRun = { param($Code) Invoke-PushOffer $Code $script:ranSystems; Invoke-ColdOffer $Code } } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Add acquired games') } })
$btnPickMissing.Add_Click({ Show-ListWindow 'missing' })
$btnPickSkipped.Add_Click({ Show-ListWindow 'skipped' })
$btnPickExport.Add_Click({ Show-ListWindow 'export' })
$btnOpenLists.Add_Click({
    $t = $txtTarget.Text.Trim()
    $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = 'Open a missing-games list'; $d.Filter = 'Missing-games lists|_missing games.csv|All CSV files|*.csv'
    if ($t -and (Test-Path -LiteralPath $t)) { $d.InitialDirectory = $t }
    if ($d.ShowDialog() -eq 'OK') { Start-Process -FilePath $d.FileName }
})
foreach ($b in $btnMine, $btnDevMissing) { $b.Add_Click({ Show-ListWindow 'missing' }) }
# Plan, Run and Wipe build the collection: only on the tabs that say what a build does. The others get their row for themselves
function Update-TabActions {
    $own = $tabs.SelectedTab -notin $pgColl, $pgRules, $pgRegions
    $tabHost.Height = $(if ($own) { 480 } else { 438 }); $tabs.Height = $(if ($own) { 490 } else { 448 })
    foreach ($b in $btnPlan, $btnRun, $btnMine, $btnWipe, $btnOpen) { $b.Visible = -not $own }
    Update-StopPlace
}
# Stop: beside Run; on the tabs without Run it shows at the bottom while something is running
function Update-StopPlace {
    $busy = [bool]$script:Busy; $own = -not $btnPlan.Visible -and $form.Visible
    if (-not $own) { $btnStop.Location = New-Object Drawing.Point(190, 524); $btnStop.Size = New-Object Drawing.Size(70, 34); $btnStop.Visible = $true }
    else { $btnStop.Location = New-Object Drawing.Point(484, 565); $btnStop.Size = New-Object Drawing.Size(80, 28); $btnStop.Visible = $busy; if ($busy) { $btnStop.BringToFront() } }
    $room = $(if ($own -and $busy) { 88 } else { 0 })   # (the text and the progress bar end before it)
    $status.Left = $(if ($busy) { 32 } else { 12 }); $status.Width = $(if ($busy) { 532 } else { 552 }) - $room; $prog.Width = 552 - $room
}
$tabs.Add_SelectedIndexChanged({ Update-TabActions; if ($tabs.SelectedTab -eq $pgColl) { Update-Sources }; if ($tabs.SelectedTab -eq $pgMiss) { Update-MissingProgress }; if ($tabs.SelectedTab -eq $pgTop) { Update-TopInfo }; if ($tabs.SelectedTab -eq $pgServers) { Update-RemoteDialog } })

$btnPlan.Add_Click({ try { $a = @(Get-RunArgs -Plan) + '-NoUpdateCheck'; Start-ScriptWith 'Update-Collection.ps1' $a 'Plan' $(if ($chkExport.Checked) { $script:destEnv } else { @{} }) } catch { if ($_.Exception.Message) { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Plan') } } })
$btnRun.Add_Click({ try {
    $runArgs = @(Get-RunArgs)
    $today = Get-Date -Format 'yyyy-MM-dd'
    if ($chkAskUpd.Checked -and $script:updateAsked -ne $today) {
        $ask = [Windows.Forms.MessageBox]::Show("Look for a newer version of these tools on GitHub first?`n`nYou are asked once a day at most; the Settings tab can switch it off.", 'Check for updates', 'YesNoCancel', 'Question')
        if ($ask -eq 'Cancel') { return }
        $script:updateAsked = $today
        if ($ask -eq 'Yes' -and -not (Invoke-UpdateCheck -ForRun)) { return }
    }
    $runArgs += '-NoUpdateCheck', '-NoPush'
    Start-ScriptWith 'Update-Collection.ps1' $runArgs 'Run' $(if ($chkExport.Checked) { $script:destEnv } else { @{} })
    $chkRefresh.Checked = $false   # (for one run)
    $script:ranSystems = @(Get-SelectedSystems); $script:afterRun = { param($Code) Invoke-PushOffer $Code $script:ranSystems } } catch { if ($_.Exception.Message) { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Run') } } })
$btnStop.Add_Click({ if ($script:runner) { $script:wasStopped = $true; $script:runner.Kill(); Add-Log '[stopped]' } })

$btnWipe.Add_Click({
    $t = $txtTarget.Text.Trim()
    if (-not $t -or -not (Test-Path -LiteralPath $t)) { [void][Windows.Forms.MessageBox]::Show('The target folder does not exist; there is nothing to wipe.', 'Wipe'); return }
    $sys = @(Get-SelectedSystems)
    Sync-SetsEnv
    Show-Wipe $t @(if ($sys.Count -lt $SystemList.Count) { '-Only'; ($sys -join ',') })
})
# Shows what a wipe would delete, with or without the scan workspaces, and does it after a yes
function Show-Wipe ([string]$Target, [string[]]$Only) {
    $f = New-Object Windows.Forms.Form; $f.Text = 'Wipe the collection'; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(560, 424); $f.BackColor = $Theme.Surface
    $head = New-Object Windows.Forms.Label; $head.Text = 'This is what a wipe deletes'; $head.Font = New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)
    $head.Location = New-Object Drawing.Point(16, 12); $head.AutoSize = $true; $f.Controls.Add($head)
    Add-Label $f 'Only files these tools made; anything else stays.' 16 42 528 | Out-Null
    $box = New-Object Windows.Forms.TextBox; $box.Multiline = $true; $box.ScrollBars = 'Both'; $box.WordWrap = $script:wrapLog; $box.ReadOnly = $true
    $box.Font = New-Object Drawing.Font('Consolas', 9); $box.Location = New-Object Drawing.Point(16, 64); $box.Size = New-Object Drawing.Size(528, 250); $f.Controls.Add($box)
    $ws = Add-Check $f 'Also remove the scan workspaces, and forget them as sources' 16 322 $false 'The _rom-workspace folders: links to your files, not the files themselves.' 528
    $keep = Add-Check $f 'Keep the games for Rewind, so this can be taken back (frees no space until you clear it)' 16 344 $true 'Unticked, the files are really deleted, and nothing brings them back.' 528
    $go = Add-Button $f 'Delete them' 340 382 110 28; $go.Tag = 'danger'; $go.DialogResult = 'OK'
    $no = Add-Button $f 'Cancel' 456 382 88 28; $no.DialogResult = 'Cancel'; $f.CancelButton = $no; $f.ActiveControl = $no
    Set-Dark $f; $head.ForeColor = $Theme.Danger
    $script:wipeUi = @{ Box = $box; Ws = $ws; Go = $go; Seen = @{}; Target = $Target; Only = @($Only | Where-Object { $_ }) }
    $show = {
        $u = $script:wipeUi; $on = $u.Ws.Checked
        if (-not $u.Seen.ContainsKey($on)) {
            Open-Busy "Looking at what a wipe of $($u.Target) would remove..."
            try { $text = Invoke-Quiet $PS51 (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Remove-Collection.ps1'), '-Target', $u.Target, '-Plan') + $u.Only + @(if ($on) { '-Workspaces' })) }
            finally { Close-Busy }
            $u.Seen[$on] = (($text -replace "`r?`n-Plan: nothing was deleted\.", '' -replace '(?m)^(Log|Target): .*\r?\n', '') -split "`r?`n") -join "`r`n"
        }
        $u.Box.Text = $u.Seen[$on]; Set-ButtonOn $u.Go ($u.Seen[$on] -notmatch 'Nothing to wipe')
    }
    $ws.Add_Click($show)
    & $show
    $yes = $f.ShowDialog($form) -eq 'OK'; $with = $ws.Checked; $held = $keep.Checked; $f.Dispose()
    if ($yes) { Start-Script 'Remove-Collection.ps1' (@('-Target', $Target, '-Force') + $script:wipeUi.Only + @(if ($with) { '-Workspaces' }) + @(if (-not $held) { '-NoRewind' })) 'Wipe' }
}

$form.Add_FormClosing({
    if ($script:runner -and $script:runner.Running) {
        if ([Windows.Forms.MessageBox]::Show('A run is still going. Stop it and close?', 'Close', 'YesNo', 'Question') -ne 'Yes') { $_.Cancel = $true; return }
        $script:runner.Kill()
    }
    if (Test-HostOn) {
        if ([Windows.Forms.MessageBox]::Show('Hosting is on. Stop it and close? Your devices are cut off.', 'Close', 'YesNo', 'Question') -ne 'Yes') { $_.Cancel = $true; return }
        $script:hostRun.End(8000)
    }
    Stop-AllConnections
    if (-not $script:NoSave) { Save-Settings }
    if ($script:music) { $script:music.Stop(); $script:music.Close() }
})

Update-Sources
Update-TargetStatus
Update-TopInfo
# ------------------------------------------------------------------ Report a bug (the Python window has the same box)
$BugEmail = 'kid-boffo@proton.me'
$IssuesUrl = 'https://github.com/StoryTyme/Big-Time-Phun/issues/new'
$BugTemplate = "What I did:`n`n`nWhat happened:`n`n`nWhat I expected:`n`n`n"
# The version and commit of these tools: from git in a cloned copy, else version.txt in a shared zip
function Get-ToolsVersion {
    $git = Get-Command git -ErrorAction SilentlyContinue
    if ($git -and (Test-Path -LiteralPath (Join-Path (Split-Path (Split-Path $ToolsRoot)) '.git'))) {
        try { $v = & $git.Source -C $ToolsRoot log -1 '--format=%h %cs' 2>$null; if ($LASTEXITCODE -eq 0 -and $v) { return "$script:ToolsVer ($("$v".Trim()))" } } catch { }
    }
    $f = Join-Path $ToolsRoot 'version.txt'
    if (Test-Path -LiteralPath $f) { $v = @(Get-Content -LiteralPath $f -TotalCount 1); if ($v -and $v[0].Trim()) { return $v[0].Trim() } }
    return $script:ToolsVer
}
# The run's log file (tools\roms\logs), else the newest there
function Get-BugLogFile {
    if ($script:logPath -and (Test-Path -LiteralPath $script:logPath)) { return $script:logPath }
    if (-not (Test-Path -LiteralPath $RomLogDir)) { return '' }
    $f = Get-ChildItem -LiteralPath $RomLogDir -Filter '*.log' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($f) { return $f.FullName } else { return '' }
}
# What a report should say about this copy, and the end of the log
function Get-BugDetails ([int]$Lines = 40) {
    $out = @("Kid-Boffo's ROM Utilities, PowerShell version", "Tools version: $script:toolsVersion",
             "System: $([Environment]::OSVersion.VersionString)", "PowerShell: $($PSVersionTable.PSVersion)")
    $lf = Get-BugLogFile
    if ($lf) { $out += "Full log (please attach it): $([IO.Path]::GetFileName($lf))" }
    $log = @($txtLog.Text.TrimEnd() -split "`r?`n")
    if ($Lines -gt 0 -and $txtLog.Text.Trim()) {
        $log = @($log | Select-Object -Last $Lines)
        $out += @('', "Last $($log.Count) lines of the log:") + $log
    }
    return ($out -join "`n")
}
# The longest link (fewest log lines dropped) that fits in $Limit characters
function Get-BugLink ([string]$Start, [string]$TitleName, [string]$Title, [int]$Limit) {
    $n = 40
    while ($true) {
        $body = $BugTemplate + "---`n" + (Get-BugDetails $n)
        $url = $Start + $TitleName + '=' + [Uri]::EscapeDataString($Title) + '&body=' + [Uri]::EscapeDataString($body)
        if ($url.Length -le $Limit -or $n -eq 0) { return $url }
        $n = [Math]::Max(0, $n - 5)
    }
}
function Copy-BugDetails {
    try { [Windows.Forms.Clipboard]::SetText($script:bug.Full); $script:bug.Note.Text = 'The details are on your clipboard.' }
    catch { $script:bug.Note.Text = 'Could not use the clipboard: select the details and copy them.' }
}
function Show-BugReport ([string]$Snapshot) {
    if (-not $script:toolsVersion) { $script:toolsVersion = Get-ToolsVersion }
    $full = Get-BugDetails
    $bf = New-Object Windows.Forms.Form
    $bf.Text = 'Report a bug'; $bf.Font = $font; $bf.Icon = $form.Icon; $bf.ShowInTaskbar = $false
    $bf.StartPosition = 'CenterParent'; $bf.Add_Load({ Enable-Resize $this }); $bf.MinimizeBox = $false
    $bf.ClientSize = New-Object Drawing.Size(520, 430); $bf.BackColor = $Theme.Surface; $bf.KeyPreview = $true
    $head = New-Object Windows.Forms.Label; $head.Text = 'Report a bug'; $head.Font = New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)
    $head.Location = New-Object Drawing.Point(16, 12); $head.AutoSize = $true; $bf.Controls.Add($head)
    $intro = Add-Label $bf ('Something not working right? Thanks for telling us. Say what you did, what happened and what you expected. ' +
        'The details below help us find it; look them over first, as they can show your folder names.') 16 42 488
    $intro.Height = 52
    $box = New-Object Windows.Forms.TextBox; $box.Multiline = $true; $box.ScrollBars = 'Both'; $box.WordWrap = $script:wrapLog; $box.ReadOnly = $true
    $box.Font = New-Object Drawing.Font('Consolas', 8.5); $box.Location = New-Object Drawing.Point(16, 100); $box.Size = New-Object Drawing.Size(488, 188)
    $box.Text = $full -replace "`n", "`r`n"; $bf.Controls.Add($box)
    $btnMail = Add-Button $bf "Email $BugEmail" 16 298 200 30; $btnMail.Tag = 'primary'; $btnMail.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold)
    $btnCopy = Add-Button $bf 'Copy details' 222 298 110 30
    $btnIssue = Add-Button $bf 'Open a GitHub issue' 338 298 166 30
    $note = Add-Label $bf '' 16 336 488
    $access = Add-Label $bf 'A GitHub issue needs a free GitHub account (github.com/signup); no account? Email works just as well.' 16 358 488
    $access.Height = 34
    $btnLogs = Add-Button $bf 'Open log folder' 16 394 140 28
    $btnClose = Add-Button $bf 'Close' 414 394 90 28
    Set-Dark $bf
    $head.ForeColor = $Theme.Gold; $intro.ForeColor = $Theme.Text; $note.ForeColor = $Theme.Good; $box.BackColor = $Theme.Input; $box.ForeColor = $Theme.Text
    $script:bug = @{ Form = $bf; Note = $note; Box = $box; Mail = $btnMail; Full = ($full -replace "`n", "`r`n") }
    $btnCopy.Add_Click({ Copy-BugDetails })
    $btnMail.Add_Click({
        Copy-BugDetails
        $url = Get-BugLink "mailto:$($BugEmail)?" 'subject' 'ROM Utilities bug: ' 1900
        try { Start-Process $url; $script:bug.Note.Text = 'Your email program should open. The full details are on your clipboard too.' }
        catch { $script:bug.Note.ForeColor = $Theme.Gold; $script:bug.Note.Text = "No email program opened: write to $BugEmail. The details are on your clipboard." }
    })
    $btnIssue.Add_Click({
        Copy-BugDetails
        try { Start-Process (Get-BugLink "$($IssuesUrl)?" 'title' 'Bug: ' 7000); $script:bug.Note.Text = 'GitHub should open in your browser. The details are on your clipboard too.' }
        catch { $script:bug.Note.Text = "Open $IssuesUrl in your browser." }
    })
    $btnLogs.Add_Click({
        $lf = Get-BugLogFile
        if ($lf) { Start-Process explorer.exe "/select,`"$lf`"" }
        else { $script:bug.Note.ForeColor = $Theme.Gold; $script:bug.Note.Text = 'No logs yet: they are saved from the next run on.' }
    })
    $btnClose.Add_Click({ $script:bug.Form.Close() })
    $bf.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { $script:bug.Form.Close() } })
    if ($Snapshot) {
        $bf.Show(); $bf.TopMost = $true; $box.SelectionLength = 0; $bf.ActiveControl = $btnMail
        [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($bf.Width, $bf.Height); $bf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $bf.Width, $bf.Height))); $bmp.Save($Snapshot)
        $bf.Close(); $bf.Dispose(); return
    }
    $bf.Add_Shown({ $script:bug.Box.SelectionLength = 0; $script:bug.Form.ActiveControl = $script:bug.Mail })
    [void]$bf.ShowDialog($form)
    $bf.Dispose()
}

# ---- your servers (SFTP; Sync-Remote.ps1). remotes.json, known_hosts and mirror-password.json in your own folder, shared with the Python version
$RemotesFile = Join-Path $UserDir 'remotes.json'
$script:remotePasswords = @{}   # of your servers: asked once, until you disconnect or close the program; never saved
$script:internetPasswords = @{}
$script:envServers = @(); $script:runServers = @(); $script:runAt = ''
$RefusedText = 'refused the login|wants its internet password'
function Clear-RemotePasswords ([string]$Name) { $script:remotePasswords.Remove($Name.ToLower()); $script:internetPasswords.Remove($Name.ToLower()) }   # asked for again the next time
function Read-RemoteList {
    if (-not (Test-Path -LiteralPath $RemotesFile)) { return @() }
    try { @(([IO.File]::ReadAllText($RemotesFile) | ConvertFrom-Json).Remotes | Where-Object { $_ -and $_.Name }) } catch { @() }
}
function Write-RemoteList ($Remotes) {
    $null = [IO.Directory]::CreateDirectory($UserDir)
    $list = @(foreach ($r in $Remotes) {
        [ordered]@{ Name = [string]$r.Name; Host = [string]$r.Host; Port = [int]$(if ($r.Port) { $r.Port } else { 22 }); User = [string]$r.User
            Key = [string]$r.Key; Agent = [bool]$r.Agent; Path = [string]$r.Path; AutoPush = [bool]$r.AutoPush; Systems = [string[]]@($r.Systems | Where-Object { $_ })
            ToolsHost = [bool]$r.ToolsHost; Nickname = [string]$r.Nickname } })
    [IO.File]::WriteAllText("$RemotesFile.part", (ConvertTo-Json -InputObject ([ordered]@{ Remotes = [object[]]$list }) -Depth 5), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath "$RemotesFile.part" -Destination $RemotesFile -Force
}
# What a remote is called on screen: its nickname, or its name
function Get-RemoteTitle ($R) { if ($R.Nickname) { [string]$R.Nickname } else { [string]$R.Name } }
# The collection this window shows, said outright: a ROM_TARGET set elsewhere must never decide what a push or mirror works on
function Get-TargetArg { $t = $txtTarget.Text.Trim(); if ($t) { '-Target'; $t } }
function Get-RemoteLine ($R) {
    $called = if ($R.Nickname) { "$($R.Nickname) ($($R.Name))" } else { $R.Name }
    $login = if ($R.Key) { "key $($R.Key)" } elseif ($R.Agent) { 'ssh-agent' } else { 'password' }
    $sys = if (@($R.Systems | Where-Object { $_ }).Count) { @($R.Systems) -join ', ' } else { 'all systems' }
    if ($R.ToolsHost) { return "$($called): ROM tools host $($R.Host):$(if ($R.Port) { $R.Port } else { 22 }) ($login; $sys$(if ($R.AutoPush) { '; auto-push' }))" }
    "$($called): $($R.User)@$($R.Host):$(if ($R.Port) { $R.Port } else { 22 }) $(if ($R.Path) { $R.Path } else { '.' }) ($login; $sys$(if ($R.AutoPush) { '; auto-push' }))"
}
function Get-RemoteToken ($R) { $p = if ($R.Port) { [int]$R.Port } else { 22 }; if ($p -eq 22) { $R.Host } else { "[$($R.Host)]:$p" } }
function Test-RemoteKnown ($R) {
    $kh = Join-Path $UserDir 'known_hosts'; $tok = Get-RemoteToken $R
    if (-not (Test-Path -LiteralPath $kh)) { return $false }
    foreach ($line in [IO.File]::ReadAllLines($kh)) { $p = @($line.Trim() -split '\s+'); if ($p.Count -ge 3 -and (@($p[0] -split ',') -contains $tok)) { return $true } }
    $false
}
function Get-RcloneFound {
    foreach ($d in @((Join-Path $UserDir 'bin'), (Join-Path $ToolsRoot 'bin'))) { $p = Join-Path $d 'rclone.exe'; if (Test-Path -LiteralPath $p) { return $p } }
    $c = Get-Command rclone -ErrorAction SilentlyContinue; if ($c) { $c.Source } else { $null }
}
# The mirror password deletes need: checked here (a salted PBKDF2 hash in mirror-password.json), set by Sync-Remote.ps1 MirrorPassword
function Get-MirrorPwRecord {
    $f = Join-Path $UserDir 'mirror-password.json'
    if (-not (Test-Path -LiteralPath $f)) { return $null }
    try { $a = [IO.File]::ReadAllText($f) | ConvertFrom-Json } catch { return $null }
    if ($a.Hash -and $a.Salt) { $a } else { $null }
}
function Test-MirrorPw ([string]$Pw) {
    $a = Get-MirrorPwRecord
    if (-not $a -or -not $Pw) { return $false }
    $kdf = New-Object Security.Cryptography.Rfc2898DeriveBytes ([Text.Encoding]::UTF8.GetBytes($Pw)), ([Convert]::FromBase64String($a.Salt)), ([int]$a.Iterations), ([Security.Cryptography.HashAlgorithmName]::SHA256)
    try { $got = $kdf.GetBytes(32) } finally { $kdf.Dispose() }
    $want = [Convert]::FromBase64String($a.Hash)
    if ($got.Length -ne $want.Length) { return $false }
    $d = 0; for ($i = 0; $i -lt $got.Length; $i++) { $d = $d -bor ($got[$i] -bxor $want[$i]) }; $d -eq 0
}
# The settings a run needs for these remotes (their passwords), or $null if one was not given. $Outside: the names of those
# outside your network, when that was looked up already
function Get-RemoteEnv ($Remotes, $Outside = $null) {
    $envs = @{ ROM_NO_PROMPT = '1' }
    $script:envServers = @($Remotes | Where-Object { $_ })   # (the run started next: when it says one of these refused the login, its password is asked for again)
    foreach ($r in @($Remotes)) {
        if (-not $r) { continue }
        $k = $r.Name.ToLower(); $safe = $r.Name.ToUpper() -replace '[^A-Z0-9]', '_'
        if ($r.Key -or $r.Agent) {
            if (-not $r.ToolsHost -or -not $(if ($null -eq $Outside) { Test-Outside $r } else { $Outside -contains $r.Name })) { continue }
            if (-not $script:internetPasswords.ContainsKey($k)) {
                $pw = Read-TextBox 'Internet password' "$(Get-RemoteTitle $r) ($($r.Host)) is outside your network. Its internet password (leave it empty if the host has none turned on). Asked once, until you disconnect or close the program; never saved." '' -Secret -AllowEmpty
                if ($null -eq $pw) { return $null }
                $script:internetPasswords[$k] = $pw
            }
            if ($script:internetPasswords[$k]) { $envs["ROM_INTERNET_PASSWORD_$safe"] = $script:internetPasswords[$k] }
            continue
        }
        if (-not $script:remotePasswords.ContainsKey($k)) {
            $pw = Read-TextBox 'Password' "$(if ($r.ToolsHost) { "Home password of $(Get-RemoteTitle $r) ($($r.Host))" } else { "Password for $($r.User)@$($r.Host) ($(Get-RemoteTitle $r))" }). Asked once, until you disconnect or close the program; never saved. An SSH key avoids this." '' -Secret
            if (-not $pw) { return $null }
            $script:remotePasswords[$k] = $pw
        }
        $envs["ROM_SFTP_PASSWORD_$safe"] = $script:remotePasswords[$k]
    }
    $envs
}
# Starts a script with some settings for it only (they are taken away again once it has started)
function Start-ScriptWith ([string]$Script, [string[]]$Arguments, [string]$What, $Envs) {
    $was = @{}; foreach ($k in $Envs.Keys) { $was[$k] = [Environment]::GetEnvironmentVariable($k); [Environment]::SetEnvironmentVariable($k, $Envs[$k], 'Process') }
    try { Start-Script $Script $Arguments $What } finally { foreach ($k in $was.Keys) { [Environment]::SetEnvironmentVariable($k, $was[$k], 'Process') } }
}

$KeyGuideText = @'
An SSH key logs you in without typing a password, from anywhere.

1. Make a key on this computer (once): "Make a key for me" (Sync-Remote.ps1 MakeKey) makes {key}
   and {key}.pub. Or make one yourself: ssh-keygen -t ed25519
   The file without .pub is your private key: it stays on this computer, never give it to anyone.

2. Add the public key (the .pub file, one line) to the server, for the user you log in as:
   - Easiest, for a remote you can log into with its password: "Send my key to a server..."
     (Sync-Remote.ps1 SendKey NAME) adds it for you, limited to file transfer, then switches the remote
     to the key. Advanced: read the safety notes first.
   - Linux, a NAS, macOS, or a handheld with SSH turned on (muOS, Knulli, ROCKNIX, Batocera...):
     from Windows (PowerShell):
       type "{key}.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
     from macOS or Linux:   ssh-copy-id -i ~/.ssh/romtools_ed25519.pub USER@SERVER
     or paste the line yourself at the end of ~/.ssh/authorized_keys on the server.
     A NAS may need its SSH service (and user home folders) turned on first, in its settings.
     Advised: put this and a space in front of the key's line there, so the key can only transfer files:
       restrict,command="internal-sftp"        (or, to only read:  restrict,command="internal-sftp -R")
   - A Windows PC running OpenSSH Server: paste the line into C:\Users\USER\.ssh\authorized_keys.
     If that user is an administrator, Windows reads C:\ProgramData\ssh\administrators_authorized_keys
     instead; after pasting it there, run (as administrator):
       icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"

3. In the remote, log in with "SSH key file" and pick {key} (the file without .pub), then Test.
'@
$RomKeyFile = Join-Path (Join-Path $HOME '.ssh') 'romtools_ed25519'
function Update-KeyHelpText {
    $pub = if (Test-Path -LiteralPath "$RomKeyFile.pub") { ([IO.File]::ReadAllText("$RomKeyFile.pub")).Trim() } else { '' }
    $body = $KeyGuideText.Replace('{key}', $RomKeyFile)
    if ($pub) { $body = "Your key: $RomKeyFile`nIts public key (the line to add on the server):`n$pub`n`n" + $body }
    $script:keyHelp.Text.Text = $body -replace "`r?`n", "`r`n"
}
# How to make an SSH key and add it to the server; can make one and copy its public key
function Send-KeyTo ([string]$Name) {
    $r = @(Read-RemoteList | Where-Object { $_.Name -eq $Name })[0]; if (-not $r) { return }
    if (-not (Test-Path -LiteralPath "$RomKeyFile.pub")) {
        if ([Windows.Forms.MessageBox]::Show('You have no key yet. Make one now?', 'Send my key', 'YesNo', 'Question') -ne 'Yes') { return }
        $null = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), 'MakeKey')
        if (-not (Test-Path -LiteralPath "$RomKeyFile.pub")) { [void][Windows.Forms.MessageBox]::Show('Could not make the key (is the OpenSSH Client installed?).', 'Make a key', 'OK', 'Error'); return }
    }
    if (-not (Test-RemoteKnown $r)) { [void][Windows.Forms.MessageBox]::Show("Test $(Get-RemoteTitle $r) first, to check the login and trust the server's key.", 'Send my key'); return }
    $push = Show-KeyAsk $script:keyHelp.Form $r; if ($null -eq $push) { return }
    if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', 'Send my key'); return }
    # the password, also when it logs in with the key already: a pull only key can't change its line
    $envs = Get-RemoteEnv @([pscustomobject]@{ Name = $r.Name; Nickname = $r.Nickname; Host = $r.Host; User = $r.User; Key = ''; Agent = $false; ToolsHost = $false }); if ($null -eq $envs) { return }
    # close the key help and the dialogs under it: the log shows what happens
    if ($script:keyHelp -and $script:keyHelp.Form) { $script:keyHelp.Form.Close() }
    if ($script:rmForm -and $script:rmForm.Form -and -not $script:rmForm.Form.IsDisposed) { $script:rmForm.Form.Close() }
    Start-ScriptWith 'Sync-Remote.ps1' @(@('SendKey', $r.Name) + @(if ($push) { '-AllowPush' })) "Send my key to $(Get-RemoteTitle $r)" $envs
}
# What sending your key means. -Must: the first time, it has to be read before the key can be sent. Returns whether to go on.
$script:keyNoteRead = [bool](Get-Setting 'KeyNoteRead' $false)
function Show-KeyNote ($Owner, [switch]$Must, [string]$Snapshot) {
    $nf = New-Object Windows.Forms.Form; $nf.Text = $(if ($Must) { 'Before you send your key' } else { 'Safety notes: sending your key' }); $nf.Font = $font; $nf.Icon = $form.Icon
    $nf.ShowInTaskbar = $false; $nf.MinimizeBox = $false; $nf.StartPosition = 'CenterParent'; $nf.Add_Load({ Enable-Resize $this })
    $nf.ClientSize = New-Object Drawing.Size(720, 560); $nf.BackColor = $Theme.Surface
    $head, $body = $KeyNote -replace "`r", '' -split "`n`n", 2
    $l = New-Object Windows.Forms.Label; $l.Text = $head; $l.Font = New-Object Drawing.Font($font, [Drawing.FontStyle]::Bold); $l.Location = New-Object Drawing.Point(12, 10); $l.Size = New-Object Drawing.Size(696, 22); $nf.Controls.Add($l)
    $t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.ReadOnly = $true; $t.ScrollBars = 'Vertical'; $t.WordWrap = $true
    $t.Location = New-Object Drawing.Point(12, 36); $t.Size = New-Object Drawing.Size(696, 466); $nf.Controls.Add($t)
    $t.Text = $body -replace "(?<!`n)`n(?![`n-])\s*", ' ' -replace "`n", "`r`n"   # the window wraps the lines itself
    if ($Must) {
        $script:keyNoteGo = Add-Button $nf 'Continue' 508 516 100 30; $script:keyNoteGo.Tag = 'primary'; $script:keyNoteGo.DialogResult = 'OK'; $script:keyNoteGo.Enabled = $false
        $c = Add-Check $nf 'I have read this' 12 520 $false '' 300; $c.Add_CheckedChanged({ $script:keyNoteGo.Enabled = $this.Checked })
    }
    $bx = Add-Button $nf $(if ($Must) { 'Cancel' } else { 'Close' }) 618 516 90 30; $bx.DialogResult = 'Cancel'; $nf.CancelButton = $bx
    Set-Dark $nf
    $nf.ActiveControl = $bx
    if ($Snapshot) {
        $nf.Show(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($nf.Width, $nf.Height); $nf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $nf.Width, $nf.Height))); $bmp.Save($Snapshot)
        $nf.Close(); $nf.Dispose(); return $false
    }
    $ok = $nf.ShowDialog($Owner) -eq 'OK'; $nf.Dispose()
    if ($ok) { $script:keyNoteRead = $true; Save-Settings }
    $ok
}
# Asks what the key may do on that server. $true: pull and push; $false: pull only; $null: don't send it.
function Show-KeyAsk ($Owner, $R, [string]$Snapshot) {
    $af = New-Object Windows.Forms.Form; $af.Text = 'Send my key'; $af.Font = $font; $af.Icon = $form.Icon; $af.ShowInTaskbar = $false; $af.MinimizeBox = $false; $af.StartPosition = 'CenterParent'
    $af.Add_Load({ Enable-Resize $this }); $af.ClientSize = New-Object Drawing.Size(560, 300); $af.BackColor = $Theme.Surface
    $texts = @(
        @("$(if ($R.Key) { 'Send your key again' } else { 'Add your key' }) to $($R.User)@$($R.Host) ($(Get-RemoteTitle $R))?", 16, 12, 22),
        @("It logs in with the password once more and puts the key's line in ~/.ssh/authorized_keys there, labelled with $($R.Name) and this computer's name (the old file is kept). The key can only transfer files.", 16, 40, 62),
        @('It can read files there, and change or delete nothing.', 36, 128, 22), @('It can also change and delete whatever that account can.', 36, 182, 22))
    foreach ($x in $texts) {
        $l = New-Object Windows.Forms.Label; $l.Text = $x[0]; $l.UseMnemonic = $false; $l.Location = New-Object Drawing.Point($x[1], $x[2]); $l.Size = New-Object Drawing.Size((544 - $x[1]), $x[3])
        if ($x[2] -eq 12) { $l.Font = New-Object Drawing.Font($font, [Drawing.FontStyle]::Bold) }
        $af.Controls.Add($l)
    }
    $r1 = New-Object Windows.Forms.RadioButton; $r1.Text = 'Pull only (safest)'; $r1.Location = New-Object Drawing.Point(16, 106); $r1.Size = New-Object Drawing.Size(528, 22); $r1.Checked = $true; $af.Controls.Add($r1)
    $r2 = New-Object Windows.Forms.RadioButton; $r2.Text = 'Pull and push'; $r2.Location = New-Object Drawing.Point(16, 160); $r2.Size = New-Object Drawing.Size(528, 22); $af.Controls.Add($r2)
    $script:keyAsk = $af
    $bn = Add-Button $af 'Safety notes...' 16 254 110 30; $bn.Add_Click({ $null = Show-KeyNote $script:keyAsk })
    $bs = Add-Button $af 'Send my key' 340 254 110 30; $bs.Tag = 'primary'; $bs.DialogResult = 'OK'
    $bx = Add-Button $af 'Cancel' 456 254 90 30; $bx.DialogResult = 'Cancel'; $af.CancelButton = $bx
    Set-Dark $af
    if ($Snapshot) {
        $af.Show(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($af.Width, $af.Height); $af.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $af.Width, $af.Height))); $bmp.Save($Snapshot)
        $af.Close(); $af.Dispose(); return $null
    }
    $ok = $af.ShowDialog($Owner) -eq 'OK'; $push = $r2.Checked; $af.Dispose()
    if ($ok) { $push } else { $null }
}
function Show-KeyHelp ($Owner, [string]$Snapshot) {
    $kf = New-Object Windows.Forms.Form; $kf.Text = 'SSH key help'; $kf.Font = $font; $kf.Icon = $form.Icon; $kf.ShowInTaskbar = $false
    $kf.Add_Load({ Enable-Resize $this }); $kf.MinimizeBox = $false; $kf.StartPosition = 'CenterParent'
    $kf.ClientSize = New-Object Drawing.Size(760, 560); $kf.BackColor = $Theme.Surface
    $t = New-Object Windows.Forms.TextBox; $t.Multiline = $true; $t.ReadOnly = $true; $t.ScrollBars = 'Vertical'; $t.WordWrap = $true
    $t.Location = New-Object Drawing.Point(12, 12); $t.Size = New-Object Drawing.Size(736, 464); $kf.Controls.Add($t)
    $la = New-Object Windows.Forms.Label; $la.Text = 'Advanced: Send my key gives this computer a login on that server. Use it with care. For a ROM tools host, Pair... is safer.'
    $la.Location = New-Object Drawing.Point(12, 484); $la.Size = New-Object Drawing.Size(736, 22); $kf.Controls.Add($la)
    $script:keyHelp = @{ Text = $t; Form = $kf; Made = $false }
    $bm = Add-Button $kf 'Make a key for me' 12 516 150 30; $bm.Tag = 'primary'
    $bm.Add_Click({
        $out = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), 'MakeKey')
        if (Test-Path -LiteralPath "$RomKeyFile.pub") {
            $script:keyHelp.Made = $true; Update-KeyHelpText
            [void][Windows.Forms.MessageBox]::Show("Your key: $RomKeyFile`n`nNext: add its public key to the server (step 2; Copy public key helps).", 'Make a key')
        } else { [void][Windows.Forms.MessageBox]::Show("Could not make the key:`n$(@($out -split "`n" | Where-Object { $_ -notlike 'Log:*' } | Select-Object -First 3) -join "`n")", 'Make a key', 'OK', 'Error') }
    })
    $bc = Add-Button $kf 'Copy public key' 170 516 130 30
    $bc.Add_Click({
        if (-not (Test-Path -LiteralPath "$RomKeyFile.pub")) { [void][Windows.Forms.MessageBox]::Show('Make a key first (or copy the .pub file of your own key).', 'Copy public key'); return }
        [Windows.Forms.Clipboard]::SetText(([IO.File]::ReadAllText("$RomKeyFile.pub")).Trim())
        [void][Windows.Forms.MessageBox]::Show('The public key is on the clipboard: paste it on the server (step 2).', 'Copy public key')
    })
    $bs = Add-Button $kf 'Send my key to a server...' 308 516 190 30
    $tips.SetToolTip($bs, "Advanced, use with care. For a remote you log into with a password: adds your key to its ~/.ssh/authorized_keys,`nlimited to file transfer, then switches the remote to the key. Send it again to change what it may do.")
    $bn = Add-Button $kf 'Safety notes...' 506 516 110 30; $bn.Add_Click({ $null = Show-KeyNote $script:keyHelp.Form })
    $tips.SetToolTip($bn, 'What sending your key means, and how to do it safely.')
    $bs.Add_Click({
        if (-not $script:keyNoteRead -and -not (Show-KeyNote $script:keyHelp.Form -Must)) { return }
        $rs = @(Read-RemoteList | Where-Object { -not $_.ToolsHost -and -not $_.Agent -and (-not $_.Key -or [IO.Path]::GetFullPath($_.Key) -eq $RomKeyFile) })
        if (-not $rs.Count) { [void][Windows.Forms.MessageBox]::Show('None of your remotes logs in with a password. Add the remote first (with its password), press Test once, then send your key to it. (For a ROM tools host: press Pair... instead.)', 'Send my key'); return }
        $menu = New-Object Windows.Forms.ContextMenuStrip
        foreach ($r in $rs) { $mi = $menu.Items.Add((Get-RemoteLine $r)); $mi.Tag = $r.Name; $mi.Add_Click({ Send-KeyTo $this.Tag }) }
        $menu.Show($this, (New-Object Drawing.Point(0, -($menu.Height))))
    })
    $bx = Add-Button $kf 'Close' 658 516 90 30; $bx.DialogResult = 'Cancel'; $kf.CancelButton = $bx
    Update-KeyHelpText
    Set-Dark $kf
    $la.ForeColor = $Theme.Gold; $bs.ForeColor = $Theme.Gold; $bs.FlatAppearance.BorderColor = $Theme.Gold
    $kf.ActiveControl = $bx
    $kf.Add_Shown({ $script:keyHelp.Text.Select(0, 0) })
    if ($Snapshot) {
        $kf.Show(); $kf.TopMost = $true; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($kf.Width, $kf.Height); $kf.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $kf.Width, $kf.Height))); $bmp.Save($Snapshot)
        $kf.Close(); $kf.Dispose(); return $false
    }
    [void]$kf.ShowDialog($Owner); $kf.Dispose()
    $script:keyHelp.Made
}

function Show-RemoteForm ($Owner, $R, [string]$Snapshot) {
    if (-not $R) { $R = [pscustomobject]@{ Name = ''; Host = ''; Port = 22; User = ''; Path = ''; Key = ''; Agent = $false; AutoPush = $false; Systems = @(); ToolsHost = $false; Nickname = '' } }
    $f = New-Object Windows.Forms.Form; $f.Text = $(if ($R.Name) { 'Edit remote' } else { 'Add a remote' }); $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(560, 454); $f.BackColor = $Theme.Surface
    $boxes = @{}; $i = 0
    foreach ($pair in @(@('Name', 'Name'), @('Nickname', 'Nickname (optional)'), @('Host', 'Server or handheld'), @('Port', 'SSH port'), @('User', 'User'), @('Path', 'Folder there'))) {
        Add-Label $f $pair[1] 16 (18 + $i * 30) 130 | Out-Null
        $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point(150, (14 + $i * 30)); $t.Size = New-Object Drawing.Size(394, 23); $t.Text = "$($R.($pair[0]))"; $f.Controls.Add($t)
        $boxes[$pair[0]] = $t; $i++
    }
    $chkHost = Add-Check $f 'It is a ROM tools host (a computer with "Host my collection" on)' 150 194 ([bool]$R.ToolsHost) '' 394
    if ($R.ToolsHost) { $boxes.User.Text = ''; $boxes.User.Enabled = $false; $boxes.Path.Enabled = $false }
    $chkHost.Add_CheckedChanged({   # a ROM tools host needs no user and no folder
        $on = $script:rmForm.IsHost.Checked; $b = $script:rmForm.Boxes
        $b.User.Enabled = -not $on; $b.Path.Enabled = -not $on
        if ($b.Port.Text.Trim() -in '', '22', '2022') { $b.Port.Text = $(if ($on) { '2022' } else { '22' }) }
    })
    $y = 224
    Add-Label $f 'Log in with' 16 ($y + 2) 130 | Out-Null
    $rbKey = New-Object Windows.Forms.RadioButton; $rbKey.Text = 'SSH key file'; $rbKey.Location = New-Object Drawing.Point(150, $y); $rbKey.Size = New-Object Drawing.Size(108, 22); $f.Controls.Add($rbKey)
    $rbAgent = New-Object Windows.Forms.RadioButton; $rbAgent.Text = 'SSH agent'; $rbAgent.Location = New-Object Drawing.Point(260, $y); $rbAgent.Size = New-Object Drawing.Size(100, 22); $f.Controls.Add($rbAgent)
    $rbPw = New-Object Windows.Forms.RadioButton; $rbPw.Text = 'Password (asked, never saved)'; $rbPw.Location = New-Object Drawing.Point(362, $y); $rbPw.Size = New-Object Drawing.Size(196, 22); $f.Controls.Add($rbPw)
    if ($R.Key) { $rbKey.Checked = $true } elseif ($R.Agent) { $rbAgent.Checked = $true } else { $rbPw.Checked = $true }
    $txtKey = New-Object Windows.Forms.TextBox; $txtKey.Location = New-Object Drawing.Point(150, ($y + 28)); $txtKey.Size = New-Object Drawing.Size(300, 23); $txtKey.Text = "$($R.Key)"; $f.Controls.Add($txtKey)
    $btnKey = Add-Button $f 'Browse...' 456 ($y + 26) 88 26
    $btnKeyHelp = Add-Button $f 'Key help...' 16 ($y + 26) 100 26
    $tips.SetToolTip($btnKeyHelp, 'How to make an SSH key and add it to your server (can make one for you).')
    $btnKeyHelp.Add_Click({ if ((Show-KeyHelp $script:rmForm.Form) -and (Test-Path -LiteralPath "$RomKeyFile.pub")) { $script:rmForm.Key.Text = $RomKeyFile; $script:rmForm.RbKey.Checked = $true } })
    $btnKey.Add_Click({ $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = 'Your SSH private key'; if ($d.ShowDialog() -eq 'OK') { $script:rmForm.Key.Text = $d.FileName; $script:rmForm.RbKey.Checked = $true } })
    Add-Label $f 'Systems (blank = all)' 16 ($y + 64) 134 | Out-Null
    $txtSys = New-Object Windows.Forms.TextBox; $txtSys.Location = New-Object Drawing.Point(150, ($y + 60)); $txtSys.Size = New-Object Drawing.Size(394, 23); $txtSys.Text = (@($R.Systems | Where-Object { $_ }) -join ','); $f.Controls.Add($txtSys)
    $note = Add-Label $f 'A push never deletes or overwrites anything there (only Mirror... deletes, with a password).' 16 ($y + 96) 528
    $note.Size = New-Object Drawing.Size(528, 36); $note.ForeColor = $Theme.Muted
    $ok = Add-Button $f 'Save' 358 410 90 28; $ok.Tag = 'primary'
    $no = Add-Button $f 'Cancel' 454 410 90 28; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    $script:rmForm = @{ Saved = $false; OldName = "$($R.Name)"; Boxes = $boxes; Sys = $txtSys; Key = $txtKey; RbKey = $rbKey; RbAgent = $rbAgent; Auto = [bool]$R.AutoPush; IsHost = $chkHost; Form = $f }
    $ok.Add_Click({
        $F = $script:rmForm
        $n = @{}; foreach ($k in $F.Boxes.Keys) { $n[$k] = $F.Boxes[$k].Text.Trim() }
        if ($F.IsHost.Checked) { $n.User = 'collection'; $n.Path = '' }
        if (-not $n.Name -or -not $n.Host -or -not $n.User) { [void][Windows.Forms.MessageBox]::Show('Name, server and user are needed.', 'Remote'); return }
        $port = 0; if (-not [int]::TryParse($(if ($n.Port) { $n.Port } elseif ($F.IsHost.Checked) { '2022' } else { '22' }), [ref]$port)) { [void][Windows.Forms.MessageBox]::Show('The port is a number (usually 22).', 'Remote'); return }
        $sys = @($F.Sys.Text -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
        $bad = @($sys | Where-Object { -not $SystemList.Contains($_) })
        if ($bad.Count) { [void][Windows.Forms.MessageBox]::Show("Unknown system(s): $($bad -join ', ').`nUse: $(@($SystemList.Keys) -join ' ')", 'Remote'); return }
        $key = if ($F.RbKey.Checked) { $F.Key.Text.Trim() } else { '' }
        if ($F.RbKey.Checked -and -not (Test-Path -LiteralPath $key -PathType Leaf)) { [void][Windows.Forms.MessageBox]::Show('Pick your SSH private key file (Browse...).', 'Remote'); return }
        $nick = ($n.Nickname -replace '\s+', ' ').Trim()
        if ($nick.Length -gt 60) { [void][Windows.Forms.MessageBox]::Show('A nickname has up to 60 characters.', 'Remote'); return }
        foreach ($o in @(Read-RemoteList | Where-Object { $_.Name -ine $F.OldName -and $_.Name -ine $n.Name })) {
            if ($nick -and ($nick -ieq $o.Name -or $nick -ieq $o.Nickname)) { [void][Windows.Forms.MessageBox]::Show("Another remote is called $nick already ($(Get-RemoteLine $o)).", 'Remote'); return }
            if ($o.Nickname -and $n.Name -ieq $o.Nickname) { [void][Windows.Forms.MessageBox]::Show("Another remote has the nickname $($n.Name) already ($(Get-RemoteLine $o)).", 'Remote'); return }
        }
        $rest = @(Read-RemoteList | Where-Object { $_.Name -ine $F.OldName -and $_.Name -ine $n.Name })
        Write-RemoteList (@($rest) + @([pscustomobject]@{ Name = $n.Name; Host = $n.Host; Port = $port; User = $n.User; Path = $n.Path; Key = $key; Agent = $F.RbAgent.Checked; AutoPush = $F.Auto; Systems = $sys; ToolsHost = $F.IsHost.Checked; Nickname = $nick }))
        $F.Saved = $true; $F.Form.Close()
    })
    Set-Dark $f
    if ($Snapshot) {
        $f.Show(); $f.TopMost = $true; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($f.Width, $f.Height); $f.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height))); $bmp.Save($Snapshot)
        $f.Close(); $f.Dispose(); return $false
    }
    [void]$f.ShowDialog($Owner); $f.Dispose()
    $script:rmForm.Saved
}

function Update-RemoteDialog {
    $l = $script:rmUi.List; $at = [Math]::Max($l.SelectedIndex, 0); $l.Items.Clear(); foreach ($r in @(Read-RemoteList)) { [void]$l.Items.Add((Get-RemoteLine $r)) }
    if ($l.Items.Count) { $l.SelectedIndex = [Math]::Min($at, $l.Items.Count - 1) }   # (the one picked stays picked; the first one to begin with)
    $exe = Get-RcloneFound; $script:rmUi.Rclone.Text = $(if ($exe) { "rclone: $exe" } else { 'rclone: not found yet (press Get rclone)' })
    Update-ServerGems
}
# The gems of the servers, and in a few words who is there
function Update-ServerGems {
    $u = $script:rmUi; if (-not $u -or -not $u.Said) { return }
    $rs = @(Read-RemoteList); $on = Get-ConnectedRemote
    if ($on -and (Get-BoardStatus $script:conn)[0] -ne 'on') { $on = $null }
    $linked = @(@($script:links.Values | Where-Object { (Get-BoardStatus $_)[0] -eq 'on' } | ForEach-Object { [string]$_.Remote.Name }) + @(if ($on) { [string]$on.Name }) | Select-Object -Unique)
    $at = $u.List.SelectedIndex; $name = $(if ($at -ge 0 -and $at -lt $rs.Count) { Get-RemoteTitle $rs[$at] })
    $picked = $(if ($name) { "Picked: $name. Test, Connect, Push, Mirror, Pull... below are for this one." } elseif (-not $rs.Count) { 'No servers yet: press Add...' } else { 'Pick a server in the list.' })
    if ($u.Picked.Text -cne $picked) { $u.Picked.Text = $picked }
    $see = $tabs.SelectedTab -eq $pgServers -and $form.WindowState -ne 'Minimized'
    $gems = [int[]]@(foreach ($r in $rs) {
        $port = $(if ($r.Port) { [int]$r.Port } else { 22 })
        # (a server that is not one of these tools' hosts is asked less often: some count connections without a login)
        if ($see) { [RomWatch]::Look([string]$r.Host, $port, $(if ($r.ToolsHost) { 30 } else { 300 })) }
        if ($linked -contains $r.Name) { 1 } else { [RomWatch]::State([string]$r.Host, $port) }
    })
    $u.List.Gems = $gems
    $text = $(if (-not $rs.Count) { '' } elseif ($gems -contains -1) { 'Looking for your servers...' } else { "$(@($gems | Where-Object { $_ -eq 1 }).Count) of $($rs.Count) online" })
    if ($on) {
        $x = if ($script:conn.HasBoard) { Read-JsonFile (Join-Path $script:conn.Dir 'board.json') }
        $here = @($x.Devices | Where-Object { $_ -and $_.Now -and $_.Name -ne $x.You }).Count
        $text = "Connected to $(Get-RemoteTitle $on)$(if ($here) { ", with $here other device$(if ($here -ne 1) { 's' })" })"
    }
    if ($linked.Count -gt 1 -or ($linked.Count -and -not $on)) { $text = "Connected to $($linked.Count) server$(if ($linked.Count -ne 1) { 's' })" }
    if ($u.Said.Text -cne $text) { $u.Said.Text = $text }
    $u.Said.ForeColor = $(if ($linked.Count) { $Theme.Good } else { $Theme.Muted })
}
function Get-PickedRemote ([string]$Text = 'Pick a remote in the list first.') {
    $rs = @(Read-RemoteList)
    if ($script:rmUi.List.SelectedIndex -lt 0 -or $script:rmUi.List.SelectedIndex -ge $rs.Count) { [void][Windows.Forms.MessageBox]::Show($Text, 'Your servers'); return $null }
    $rs[$script:rmUi.List.SelectedIndex]
}
# A ROM tools host this computer has no key for: offers to pair now
function Invoke-PairWith ($R) { & $script:rmUi.Pair $R }
function Invoke-PairFirst ($R, [string]$What) {
    $home_ = $(if (-not (Test-Outside $R)) { "`n`n(On your own network its home password works too, if it has one: press No, then Test.)" })
    $ask = "This computer is not paired with $(Get-RemoteTitle $R) yet, so it can't log in there.`n`nOn that computer: Host my collection..., Start hosting, Pair a device... It shows a one-time code to type here.`n`nPair now?$home_"
    if ([Windows.Forms.MessageBox]::Show($ask, $What, 'YesNo', 'Question') -eq 'Yes' -and (Test-RemoteReady $R $false)) { Invoke-PairWith $R }
}
# May this one be used yet? If not, says what comes first: pairing for a ROM tools host, a test for another server
function Test-RemoteUsable ($R, [string]$What) {
    $known = Test-RemoteKnown $R
    if ((Test-NeedsPairing $R) -and (-not $known -or (Test-Outside $R))) { Invoke-PairFirst $R $What; return $false }
    if (-not $known) { [void][Windows.Forms.MessageBox]::Show("Test it first, to check the login and trust the server's key.", $What); return $false }
    $true
}
function Test-RemoteReady ($R, [bool]$NeedKey) {
    if (-not (Get-RcloneFound)) { [void][Windows.Forms.MessageBox]::Show('rclone is needed first: press Get rclone (or install it from rclone.org).', 'Your servers'); return $false }
    if ($NeedKey -and -not (Test-RemoteUsable $R 'Your servers')) { return $false }
    if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', 'Your servers'); return $false }
    $true
}
function Start-RemoteAction ($R, [string[]]$A, [string]$What, $Extra) {
    $envs = if ($R) { Get-RemoteEnv @($R) } else { @{ ROM_NO_PROMPT = '1' } }
    if ($null -eq $envs) { return }
    if ($Extra) { foreach ($k in $Extra.Keys) { $envs[$k] = $Extra[$k] } }
    Start-ScriptWith 'Sync-Remote.ps1' $A $What $envs
}

# A new server's key fingerprints, read by Sync-Remote.ps1 Test, which without -Trust shows them and stops before logging in
function Get-ServerFingerprints ($R) {
    $old = $env:ROM_NO_PROMPT; $env:ROM_NO_PROMPT = '1'
    try { $out = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), 'Test', $R.Name) }
    finally { $env:ROM_NO_PROMPT = $old }
    $lines = @($out -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch '^(Log:|Testing )' })
    @{ Fingerprints = @($lines | Where-Object { $_ -match '^\S+\s+SHA256:\S+$' })
        Text = $(if ($lines.Count) { $lines -join "`n" } else { "The key of $($R.Host) could not be read." }) }
}

# The key of a server not seen before, for you to agree to: '-Trust' once you did, '' when it is remembered already, $null for no
function Get-TrustAnswer ($R, [string]$What) {
    if (Test-RemoteKnown $R) { return '' }
    $found = Get-ServerFingerprints $R
    $fps = $found.Fingerprints
    if (-not $fps.Count) { [void][Windows.Forms.MessageBox]::Show($found.Text, $What); return $null }
    $msg = "$($R.Host) has not been seen before. Its key fingerprints:`n`n$($fps -join "`n")`n`nCompare them with $(if ($R.ToolsHost) { 'the one the host shows in its window (Host my collection)' } else { "the server's own (on the server: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub)" }). Trust it? Later connections stop if its key ever changes."
    if ([Windows.Forms.MessageBox]::Show($msg, 'Trust this server?', 'YesNo', 'Question') -ne 'Yes') { return $null }
    '-Trust'
}

# Fetches the games a server doesn't have (Sync-Remote.ps1 Missing), and shows them
function Get-ServerMissingFile ($R) { Join-Path (Join-Path $UserDir 'server-missing') ((($R.Name -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.')) + '.csv') }
function Get-ServerGamesFile ($R) { Join-Path (Join-Path $UserDir 'server-games') ((($R.Name -replace '[<>:"/\\|?*\x00-\x1f]', '_').Trim(' ', '.')) + '.csv') }
function Show-ServerMissing ($R, $Owner) { Show-ServerList $R $Owner 'Missing' 'server' 'Missing games' @() }
# The list of every game on a server, to tick the ones to get
function Show-ServerGames ($R, $Owner) { Show-ServerList $R $Owner 'Games' 'games' 'Games on the server' @(Get-RuleArgs | Where-Object { $_ -ne '-NoArt' }) }
function Show-ServerList ($R, $Owner, [string]$Action, [string]$Mode, [string]$Title, [string[]]$Extra) {
    $script:lwPicked = $null
    do {
        $envs = Get-RemoteEnv @($R); if ($null -eq $envs) { return }
        Sync-SetsEnv
        foreach ($k in $envs.Keys) { [Environment]::SetEnvironmentVariable($k, $envs[$k], 'Process') }
        Open-Busy "Asking $(Get-RemoteTitle $R) what it has..."
        try { $out = Invoke-Quiet $PS51 (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), $Action, $R.Name) + @(Get-TargetArg) + $Extra) }
        finally { Close-Busy; foreach ($k in $envs.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
        $lines = @($out -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        if (-not @($lines | Where-Object { $_ -like 'List: *' }).Count) {
            $say = @($lines | Where-Object { $_ -notmatch '^(Log: |The full log|Target:|Missing games of|Games on )' } | Select-Object -Last 6) -join "`n"
            if ($say -match $RefusedText) { Clear-RemotePasswords $R.Name }
            [void][Windows.Forms.MessageBox]::Show($(if ($say) { $say } else { 'The list could not be fetched.' }), $Title, 'OK', 'Error'); return
        }
        $note = "$(@($lines | Where-Object { $_ -like 'Note: *' })[0])" -replace '^Note: ', ''
        $script:lwAgain = $false
        Show-ListWindow $Mode '' '' $R $note $Owner
    } while ($script:lwAgain)
    if ($script:lwPicked) {   # fetches the games ticked in that list
        $file = Get-UserFile 'picked-games.txt'
        [IO.File]::WriteAllText($file, (@($script:lwPicked | ForEach-Object { "$_`n" }) -join ''), (New-Object Text.UTF8Encoding $false))
        Start-RemoteAction $R (@('Pull', $R.Name, '-Pick', $file) + @(Get-TargetArg) + @(Get-RuleArgs)) "Get games from $(Get-RemoteTitle $R)" $null
    }
}

# The Servers tab: your servers at the top, this computer as one below
function Initialize-ServersTab ($pg) {
    $lst = New-Object RomGemList; $lst.Location = New-Object Drawing.Point(8, 26); $lst.Size = New-Object Drawing.Size(534, 76); $pg.Controls.Add($lst)
    $tips.SetToolTip($lst, "Green: the server answers. Red and hollow: it does not. Grey: not looked at yet.`nLooked at while this tab is open; nothing is logged in to.")
    Add-Label $pg 'Your servers' 8 6 200 -Bold | Out-Null
    $script:rmUi = @{ List = $lst; Rclone = (Add-Label $pg '' 8 316 534); Picked = (Add-Label $pg '' 8 106 534); Form = $form; Said = (Add-Label $pg '' 212 6 330) }
    $lst.Add_SelectedIndexChanged({ Update-ServerGems })
    $script:rmUi.Said.TextAlign = 'TopRight'
    $b = @{}
    Add-Label $pg 'All of your servers:' 8 231 118 | Out-Null
    foreach ($row in @(@(128, 8, 'Add...', 84, 'Edit...', 84, 'Remove', 84, 'Test', 84, 'Pair...', 84, 'Key help...', 84),
                       @(160, 8, 'Connect', 84, 'Push now', 92, 'Plan push', 92, 'Mirror...', 84, 'Mirror password...', 158),
                       @(192, 8, 'Pull new games...', 114, 'Choose games...', 104, 'Missing here...', 94, 'Missing on server...', 122, 'Get rclone', 76),
                       @(226, 130, 'Connect to all', 120, 'Push to all...', 120, 'Pull from all...', 120))) {
        $x = $row[1]; for ($i = 2; $i -lt $row.Count; $i += 2) { $b[$row[$i]] = Add-Button $pg $row[$i] $x $row[0] $row[$i + 1] 26; $x += $row[$i + 1] + 6 }
    }
    $b['Connect'].Tag = 'primary'
    $tips.SetToolTip($b['Add...'], 'An SFTP server, NAS or handheld, or a computer with "Host my collection" on.')
    $tips.SetToolTip($b['Missing here...'], "$MineTip`nThe server picked above makes no difference to this list.")
    $b['Missing here...'].Add_Click({ Show-ListWindow 'missing' })
    $tips.SetToolTip($b['Connect to all'], "Stay connected to every ROM tools host this computer is paired with, and see their message boards together.`nNothing is pushed or pulled.")
    $b['Connect to all'].Add_Click({
        if (-not (Get-RcloneFound)) { [void][Windows.Forms.MessageBox]::Show('rclone is needed first: press Get rclone (or install it from rclone.org).', 'Your servers'); return }
        Connect-AllRemotes
    })
    $tips.SetToolTip($b['Push to all...'], "Send every server you tick the games it doesn't have yet, one after the other.`nServers that are off, or that refuse pushes from this computer, are skipped. Nothing is deleted.")
    $b['Push to all...'].Add_Click({ Show-AllServers 'Push' })
    $tips.SetToolTip($b['Pull from all...'], "Fetch the games your collection is missing from every server you tick, one after the other:`nfor the systems ticked on the Collection tab, as your own rules and regions want them.")
    $b['Pull from all...'].Add_Click({ Show-AllServers 'Pull' })
    $tips.SetToolTip($b['Test'], "Checks the login, and shows the server's key fingerprint to trust.")
    $tips.SetToolTip($b['Push now'], "Sends the games it doesn't have yet. Nothing there is overwritten or deleted.")
    $tips.SetToolTip($b['Plan push'], 'Only shows what a push would send.')
    $tips.SetToolTip($b['Get rclone'], 'The free program that does the copying (rclone.org).')
    $b['Add...'].Add_Click({ if (Show-RemoteForm $script:rmUi.Form $null) { Update-RemoteDialog } })
    $b['Edit...'].Add_Click({ $r = Get-PickedRemote; if ($r -and (Show-RemoteForm $script:rmUi.Form $r)) { Update-RemoteDialog } })
    $b['Remove'].Add_Click({
        $r = Get-PickedRemote; if (-not $r) { return }
        if ([Windows.Forms.MessageBox]::Show("Forget $(Get-RemoteTitle $r)? Nothing on it is touched.", 'Remove', 'YesNo', 'Question') -ne 'Yes') { return }
        Write-RemoteList @(Read-RemoteList | Where-Object { $_.Name -ine $r.Name }); Clear-RemotePasswords $r.Name
        $c = $script:links[$r.Name]; if ($c) { $script:links.Remove($r.Name); Stop-Connections @($c) }
        Update-RemoteDialog
    })
    $b['Test'].Add_Click({
        $r = Get-PickedRemote; if (-not $r -or -not (Test-RemoteReady $r $false)) { return }
        if ((Test-NeedsPairing $r) -and (Test-Outside $r)) { Invoke-PairFirst $r 'Test'; return }   # (only a key gets in from outside)
        $trust = Get-TrustAnswer $r 'Test'; if ($null -eq $trust) { return }
        $a = @('Test', $r.Name) + @(if ($trust) { $trust })
        Start-RemoteAction $r $a "Test $(Get-RemoteTitle $r)" $null
    })
    $b['Plan push'].Add_Click({ $r = Get-PickedRemote; if ($r -and (Test-RemoteReady $r $true)) { Start-RemoteAction $r (@('Push', $r.Name, '-Plan') + @(Get-TargetArg)) "Plan push to $(Get-RemoteTitle $r)" $null } })
    $b['Push now'].Add_Click({ $r = Get-PickedRemote; if ($r -and (Test-RemoteReady $r $true)) { Start-RemoteAction $r (@('Push', $r.Name) + @(Get-TargetArg)) "Push to $(Get-RemoteTitle $r)" $null } })
    $tips.SetToolTip($b['Missing on server...'], "The games that server doesn't have: what your collection has and it lacks,`nand, for a computer with these tools, what its own missing-games lists say.")
    $b['Missing on server...'].Add_Click({ $r = Get-PickedRemote; if ($r -and (Test-RemoteReady $r $true)) { Show-ServerMissing $r $script:rmUi.Form } })
    $tips.SetToolTip($b['Pair...'], "For a computer with `"Host my collection`" on: it lets this computer in with its key,`nso no password is needed any more. Type the one-time code it shows, and approve it there. No test is needed first.")
    $b['Pair...'].Add_Click({
        $r = Get-PickedRemote "Pair... lets this computer in at another one: pick that one in the list first (Add... it if it is not there).`n`nTo let a device in here, press Host my collection..., Start hosting, then Pair a device..."; if (-not $r -or -not (Test-RemoteReady $r $false)) { return }
        Invoke-PairWith $r
    })
    # (also offered when something else needs the pairing first)
    $script:rmUi.Pair = {
        param($r)
        if (-not $r.ToolsHost) { [void][Windows.Forms.MessageBox]::Show("$(Get-RemoteTitle $r) is not a ROM tools host. For another server, press Key help..., Send my key.`n`nTo let a device in here, press Host my collection..., Start hosting, then Pair a device...", 'Pair'); return }
        $trust = Get-TrustAnswer $r 'Pair'; if ($null -eq $trust) { return }
        $code = Read-TextBox 'Pair' "On $(Get-RemoteTitle $r): Host my collection, Pair a device... Type the code it shows. Only your public key is sent, and it is approved there:" '' -OkText 'Pair'
        if (-not "$code".Trim()) { return }
        Start-ScriptWith 'Sync-Remote.ps1' (@('Pair', $r.Name) + @(if ($trust) { $trust })) "Pair with $(Get-RemoteTitle $r)" @{ ROM_NO_PROMPT = '1'; ROM_PAIR_CODE = $code.Trim() }
    }
    $ready = {   # the picked server, when games can come from it
        param([string]$What)
        $r = Get-PickedRemote; if (-not $r -or -not (Test-RemoteReady $r $true)) { return }
        if (-not $txtTarget.Text.Trim()) { [void][Windows.Forms.MessageBox]::Show('Choose your target folder first (Collection tab): that is where the games go.', $What); return }
        $r
    }
    $script:rmUi.Ready = $ready
    $tips.SetToolTip($b['Pull new games...'], "Fetch the games your collection is missing, for the systems ticked on the Collection tab,`nas your own rules and regions want them, and add them.")
    $b['Pull new games...'].Add_Click({
        $r = & $script:rmUi.Ready 'Pull new games'; if (-not $r) { return }
        $some = @(Get-PullSystems $r); if (-not $some.Count) { return }
        $ans = [Windows.Forms.MessageBox]::Show("Fetch from $(Get-RemoteTitle $r) the games your collection is missing, and add them?`n`n$(Get-PullRules $some)`n`nYes: fetch and add them now.`nNo: only list what would be fetched.`nCancel: nothing.", 'Pull new games', 'YesNoCancel', 'Question')
        if ($ans -eq 'Cancel') { return }
        Start-RemoteAction $r (@('Pull', $r.Name, '-Only', ($some -join ',')) + @(Get-TargetArg) + @(Get-RuleArgs) + @(if ($ans -eq 'No') { '-Plan' })) "$(if ($ans -eq 'No') { 'Plan pull' } else { 'Pull' }) from $(Get-RemoteTitle $r)" $null
    })
    $tips.SetToolTip($b['Choose games...'], "See every game on that server and tick the ones you want. Those are fetched whatever your rules say,`nand go on your exceptions, so they stay from then on.")
    $b['Choose games...'].Add_Click({ $r = & $script:rmUi.Ready 'Choose games'; if ($r) { Show-ServerGames $r $script:rmUi.Form } })
    $tips.SetToolTip($b['Connect'], "Stay connected without pushing or pulling anything: opens a window of its own with your devices that are`nconnected now, and a message board they all share. Close it to disconnect.")
    $b['Connect'].Add_Click({
        $r = Get-PickedRemote; if (-not $r) { return }
        if (-not (Get-RcloneFound)) { [void][Windows.Forms.MessageBox]::Show('rclone is needed first: press Get rclone (or install it from rclone.org).', 'Your servers'); return }
        if (-not (Test-RemoteUsable $r 'Connect')) { return }
        [void](Connect-Remote $r)
    })
    $help = Add-Label $pg ('A push never deletes or overwrites anything there; only Mirror... deletes, with a password. Log in with an SSH key ' +
        '(recommended) or a password, which is asked once and never saved.') 8 280 534
    $help.Size = New-Object Drawing.Size(534, 34)
    $b['Get rclone'].Add_Click({
        if ([Windows.Forms.MessageBox]::Show("Download rclone (free, from rclone.org) for this computer into your own folder? It is checked against rclone's published checksums.", 'Get rclone', 'YesNo', 'Question') -ne 'Yes') { return }
        if ($script:runner -and $script:runner.Running) { [void][Windows.Forms.MessageBox]::Show('Something is running; wait for it to finish.', 'Your servers'); return }
        Start-RemoteAction $null @('GetRclone') 'Get rclone' $null
    })
    $tips.SetToolTip($b['Mirror...'], "Push, then delete there what your collection no longer has (asks first).`nNever saved and never automatic: only when you press it, with your mirror password.")
    $b['Mirror...'].Add_Click({
        $r = Get-PickedRemote; if (-not $r) { return }
        if (-not (Test-RemoteReady $r $true)) { return }
        $sys = if (@($r.Systems | Where-Object { $_ }).Count) { @($r.Systems) -join ', ' } else { 'all systems' }
        $ans = [Windows.Forms.MessageBox]::Show("Push to $(Get-RemoteTitle $r), then DELETE there the games your collection no longer has ($sys).`n`nYes: push and delete now (each file is listed in the log).`nNo: only show what would be sent and deleted.`nCancel: nothing.", 'Mirror', 'YesNoCancel', 'Warning')
        if ($ans -eq 'Cancel') { return }
        if ($ans -eq 'No') { Start-RemoteAction $r (@('Push', $r.Name, '-Mirror', '-Plan') + @(Get-TargetArg)) "Plan mirror to $(Get-RemoteTitle $r)" $null; return }
        if ($r.ToolsHost) {   # the host checks it, and moves the games to its own trash
            $pw = Read-TextBox 'Delete password of the host' "Delete password of $(Get-RemoteTitle $r). It is set on that computer (Host my collection), which checks it and moves the games to its trash folder:" '' -Secret
            if ($pw) { Start-RemoteAction $r (@('Push', $r.Name, '-Mirror') + @(Get-TargetArg)) "Mirror to $(Get-RemoteTitle $r)" @{ ROM_DELETE_PASSWORD = $pw } }
            return
        }
        if (-not (Get-MirrorPwRecord)) { [void][Windows.Forms.MessageBox]::Show('Deletes need a mirror password, and none is set yet: press "Mirror password..." first.', 'Mirror'); return }
        $pw = Read-TextBox 'Mirror password (this computer)' "Mirror password, to delete on $(Get-RemoteTitle $r):" '' -Secret
        if (-not $pw) { return }
        if (-not (Test-MirrorPw $pw)) { [void][Windows.Forms.MessageBox]::Show('That is not the mirror password; nothing was done.', 'Mirror', 'OK', 'Error'); return }
        Start-RemoteAction $r (@('Push', $r.Name, '-Mirror') + @(Get-TargetArg)) "Mirror to $(Get-RemoteTitle $r)" @{ ROM_MIRROR_PASSWORD = $pw }
    })
    $tips.SetToolTip($b['Mirror password...'], "The password deletes (Mirror) from this computer need: set or change it here.`nIt guards against deleting by accident. The server doesn't know it,`nso it doesn't protect the server from other programs or computers.`nOnly a salted hash is kept, in your own folder.")
    $b['Mirror password...'].Add_Click({
        $envs = @{}
        $rs = @(Read-RemoteList); $at = $script:rmUi.List.SelectedIndex
        if ($at -ge 0 -and $at -lt $rs.Count -and $rs[$at].ToolsHost) {   # (it has a password of its own)
            [void][Windows.Forms.MessageBox]::Show("$(Get-RemoteTitle $rs[$at]) is a ROM tools host: its delete password is set on that computer. There: Host my collection..., then Set password... next to `"Delete password`".`n`nMirror asks you for that one. The mirror password here is only for other servers (a NAS...).", 'Mirror password'); return
        }
        if (Get-MirrorPwRecord) {
            $old = Read-TextBox 'Mirror password (this computer)' 'Current mirror password:' '' -Secret
            if ($null -eq $old) { return }
            if (-not (Test-MirrorPw $old)) { [void][Windows.Forms.MessageBox]::Show('That is not the current mirror password; nothing was changed.', 'Mirror password (this computer)', 'OK', 'Error'); return }
            $envs['ROM_MIRROR_PASSWORD'] = $old
        }
        $new = Read-TextBox 'Mirror password (this computer)' 'New mirror password (at least 6 characters). Deletes (Mirror) from this computer need it; only a salted hash is kept:' '' -Secret
        if (-not $new) { return }
        if ((Read-TextBox 'Mirror password (this computer)' 'Once more:' '' -Secret) -cne $new) { [void][Windows.Forms.MessageBox]::Show('The two did not match; nothing was changed.', 'Mirror password (this computer)', 'OK', 'Error'); return }
        if ($new.Length -lt 6) { [void][Windows.Forms.MessageBox]::Show('The mirror password needs at least 6 characters.', 'Mirror password (this computer)', 'OK', 'Error'); return }
        $envs['ROM_MIRROR_PASSWORD_NEW'] = $new; $envs['ROM_NO_PROMPT'] = '1'
        foreach ($k in $envs.Keys) { [Environment]::SetEnvironmentVariable($k, $envs[$k], 'Process') }
        try { $out = Invoke-Quiet $PS51 @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Sync-Remote.ps1'), 'MirrorPassword') }
        finally { foreach ($k in $envs.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
        $ok = $out -match 'Mirror password (set|changed)'
        [void][Windows.Forms.MessageBox]::Show($(if ($ok) { "Mirror password $(if ($envs.ContainsKey('ROM_MIRROR_PASSWORD')) { 'changed' } else { 'set' })." } else { "Could not set it:`n$out" }), 'Mirror password (this computer)')
    })
    $tips.SetToolTip($b['Key help...'], 'How to make an SSH key and add it to your server as an authorized key.')
    $b['Key help...'].Add_Click({ [void](Show-KeyHelp $script:rmUi.Form) })

    # this computer as the server
    Add-Label $pg 'This computer as the server' 8 342 220 -Bold | Out-Null
    $h = @{ State = (Add-Label $pg '' 232 342 310) }
    Add-Label $pg 'Collection to host:' 8 366 112 | Out-Null
    $script:txtHost.Location = New-Object Drawing.Point(122, 363); $script:txtHost.Size = New-Object Drawing.Size(238, 23); $pg.Controls.Add($script:txtHost)
    $tips.SetToolTip($script:txtHost, "Blank: the target folder of the Collection tab. Another folder here is only for hosting: runs, pushes and pulls`non this computer keep using the Collection tab. Games your devices send go into the hosted collection.")
    [RomGuiRunner]::Hint($script:txtHost.Handle, 'Same as the Collection tab')   # (shown while it is empty)
    $h.Browse = Add-Button $pg 'Browse...' 366 362 84
    $h.Browse.Add_Click({ $d = Select-Folder 'The collection to host' (Get-HostedFolder); if ($d) { $script:txtHost.Text = $d } })
    $h.Clear = Add-Button $pg 'Same' 456 362 86; $h.Clear.Add_Click({ $script:txtHost.Text = '' })
    $tips.SetToolTip($h.Clear, 'Back to the target folder of the Collection tab.')
    $h.Go = Add-Button $pg 'Start hosting' 8 396 128 28; $h.Go.Tag = 'primary'; $h.Go.Add_Click({ Switch-Hosting "$((Read-HostSettings).Port)" })
    $h.Settings = Add-Button $pg 'Host my collection...' 142 396 150 28; $h.Settings.Add_Click({ Show-Host })
    $tips.SetToolTip($h.Settings, "Its settings: port, passwords, the devices that may log in, pairing a new one, what they may send you,`nand who connected.")
    $h.Board = Add-Button $pg 'Message board...' 298 396 134 28; $h.Board.Add_Click({ Show-HostBoard })
    $tips.SetToolTip($h.Board, "Your devices that are connected now, and the messages they and this computer leave for each other.`nA window of its own; closing it keeps hosting on.")
    $h.Gems = New-Object RomGemStrip; $h.Gems.Location = New-Object Drawing.Point(8, 434); $h.Gems.Size = New-Object Drawing.Size(534, 34); $h.Gems.ForeColor = $Theme.Text; $pg.Controls.Add($h.Gems)
    $h.Gems.Add_Click({ if ($this.Count) { Show-HostBoard } })
    $tips.SetToolTip($h.Gems, 'Your devices. Green: connected now (its Connect window is open). Red and hollow: not connected.')
    $h.Spin = New-Spinner $pg 212 344
    $script:hostTab = $h
    Set-Dark $pg
    Update-RemoteDialog
    $script:gemTimer = New-Object Windows.Forms.Timer; $script:gemTimer.Interval = 1000; $script:gemTimer.Add_Tick({ Update-ServerGems }); $script:gemTimer.Start()
}
# The collection that is hosted, or would be: a folder of its own, else the target folder
function Get-HostedFolder { if ((Test-HostOn) -and $script:hostFolder) { $script:hostFolder } elseif ($script:txtHost.Text.Trim()) { $script:txtHost.Text.Trim() } else { $txtTarget.Text.Trim() } }
function Update-HostTab {
    $h = $script:hostTab; if (-not $h) { return }
    $on = Test-HostOn; $up = $on -and @($script:hostLog | Where-Object { $_ -like 'Hosting *' }).Count
    $at = $(if ($on) { "$(@($script:hostLog | Where-Object { $_ -like '  Address: *' })[0])".Replace('  Address: ', '') })
    $h.State.Text = $(if ($up -and $at) { "Hosting is on: $at" } elseif ($up) { 'Hosting is on' } elseif ($on) { 'Starting...' } else { 'Hosting is off' }); $h.State.ForeColor = $(if ($up) { $Theme.Good } else { $Theme.Muted })
    $h.Go.Text = $(if ($on) { 'Stop hosting' } else { 'Start hosting' })
    $script:txtHost.ReadOnly = $on; Set-ButtonOn $h.Browse (-not $on); Set-ButtonOn $h.Clear (-not $on)
    $h.Spin.On = $on -and -not $up
    $ds = @(if ($up) { Get-HostDevices })
    $h.Gems.Show([string[]]@($ds | ForEach-Object { $_.Name }), [int[]]@($ds | ForEach-Object { $_.Gem }), $(if ($up) { 'No devices yet. Let one in with "Host my collection...", "Pair a device...".' }
        else { 'Your own devices read the collection and can send it games. Off until you start it; it stops when this program closes.' }))
}
# The devices this computer hosts for, as the message board shows them; the connected ones first
function Get-HostDevices {
    $x = Read-JsonFile (Join-Path (Join-Path $BoardBoxes $BoardHere) 'board.json')
    foreach ($d in @($x.Devices | Where-Object { $_ })) { @{ Name = [string]$d.Name; Gem = $(if ($d.Now) { 1 } else { 0 }) } }
}
# Starts or stops hosting
function Switch-Hosting ([string]$PortText) {
    if (Test-HostOn) { $script:hostRun.End(8000); Update-HostUi; return }
    $t = Get-HostedFolder
    if (-not $t -or -not (Test-Path -LiteralPath $t -PathType Container)) { [void][Windows.Forms.MessageBox]::Show($(if ($t) { "The collection to host is not there: $t" } else { 'Choose your target folder first (Collection tab), or a collection to host (Servers tab).' }), $HostTitle); return }
    if (-not (Get-RcloneFound)) { [void][Windows.Forms.MessageBox]::Show('rclone is needed first: press Get rclone on the Servers tab.', $HostTitle); return }
    $n = 0
    if (-not [int]::TryParse($PortText.Trim(), [ref]$n) -or $n -lt 1 -or $n -gt 65535) { [void][Windows.Forms.MessageBox]::Show('The port is a number from 1 to 65535.', $HostTitle); return }
    $script:hostFolder = $t
    Start-HostRun $n
}

# ---- connected to your servers
. "$PSScriptRoot\BoardWindows.ps1"
$chkAutoPush.Add_Click({ Save-AutoPush })
$tips.SetToolTip($chkAutoPush, "After a run, offers to push what it worked on to the server you are connected to.`nIt always asks first; untick it for a run that should stay on this computer.")
Show-Connection


# ---- hosting: this computer as the server (Host-Collection.ps1). Its settings are in the host folder in your own folder, shared with the Python version
$HostTitle = 'Host my collection'
$script:hostRun = $null; $script:hostLog = New-Object Collections.Generic.List[string]; $script:hostUi = $null
function Test-HostOn { [bool]($script:hostRun -and $script:hostRun.Running) }
function Read-HostSettings {
    $s = $null; $f = Join-Path $UserDir 'host\settings.json'
    if (Test-Path -LiteralPath $f) { try { $s = [IO.File]::ReadAllText($f) | ConvertFrom-Json } catch { [void][Windows.Forms.MessageBox]::Show("$f could not be read; move it away to start over.", $HostTitle, 'OK', 'Error') } }
    @{ Port = $(if ($s.Port) { [int]$s.Port } else { 2022 }); Password = [bool]$s.HomePassword; Delete = [bool]$s.DeletePassword
        LocalOnly = [bool](Test-LocalOnly $s); Outside = [bool]$s.OutsidePassword; KeyOnly = [bool]$s.OutsideKeyOnly; OpenPort = [bool]$s.OpenPort; NoPushes = [bool]$s.NoPushes; Devices = @($s.Devices | Where-Object { $_ })
        AnyRegion = [bool]$s.Accept.AnyRegion; OtherVersions = [bool]$s.Accept.OtherVersions; MyRules = [bool]$s.Accept.MyRules }
}
# Runs a Host-Collection.ps1 action and gives what it said (without the log and target lines)
function Invoke-HostAction ([string[]]$A, $Envs) {
    if (-not $Envs) { $Envs = @{} }
    $Envs['ROM_NO_PROMPT'] = '1'
    foreach ($k in $Envs.Keys) { [Environment]::SetEnvironmentVariable($k, $Envs[$k], 'Process') }
    try { $out = Invoke-Quiet $PS51 (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Host-Collection.ps1')) + $A) }
    finally { foreach ($k in $Envs.Keys) { [Environment]::SetEnvironmentVariable($k, $null, 'Process') } }
    (@($out -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch '^(Log:|Target:|The full log)' }) -join "`n")
}
function Update-HostWho {
    $s = Read-HostSettings; $u = $script:hostUi
    $u.Pw.Text = 'Home password: ' + $(if ($s.Password) { 'set (works on your own network only)' } else { 'not set' })
    $u.Del.Text = 'Delete password: ' + $(if ($s.Delete) { 'set (games go to the trash folder)' } else { 'not set (nobody can delete)' })
    $u.Net.Text = 'Internet password: ' + $(if ($s.LocalOnly) { 'not used (own network only)' } elseif ($s.KeyOnly) { 'not needed (turned off below)' } elseif ($s.Outside) { 'set' } else { 'not set (nobody gets in from outside)' })
    $u.Inet.Checked = -not $s.LocalOnly; $u.Need.Checked = -not $s.KeyOnly; $u.None.Checked = $s.NoPushes
    foreach ($b in $u.NetOnly) { Set-ButtonOn $b (-not $s.LocalOnly) }
    foreach ($c in @($u.Need) + $u.Take) { $can = $(if ($c -eq $u.Need) { -not $s.LocalOnly } else { -not $s.NoPushes }); $c.AutoCheck = $can; $c.ForeColor = $(if ($can) { $Theme.Text } else { $Theme.Muted }) }   # (Windows draws a disabled tick's text smeared on a dark window)
    $u.List.Items.Clear(); foreach ($d in $s.Devices) { [void]$u.List.Items.Add("$($d.Name)   (added $($d.Added))$(if ($d.PullOnly) { '   pull only' })") }
    Update-HostGems
}
# The gems of the devices with a key, in the host's window
function Update-HostGems {
    $u = $script:hostUi; $up = (Test-HostOn) -and @($script:hostLog | Where-Object { $_ -like 'Hosting *' }).Count
    $now = @{}; if ($up) { foreach ($d in @(Get-HostDevices)) { $now[$d.Name] = $d.Gem } }
    $u.List.Gems = [int[]]@(foreach ($i in $u.List.Items) { if (-not $up) { -1 } else { [int]$now[($i -split '   \(added ')[0]] } })
}
function Update-HostUi {
    $on = Test-HostOn
    Update-HostTab
    $u = $script:hostUi; if (-not $u -or $u.Form.IsDisposed) { return }
    $up = $on -and @($script:hostLog | Where-Object { $_ -like 'Hosting *' }).Count
    $u.State.Text = $(if ($up) { 'Hosting is on' } elseif ($on) { 'Starting...' } else { 'Hosting is off' }); $u.State.ForeColor = $(if ($on) { $Theme.Gold } else { $Theme.Muted })
    $u.Go.Text = $(if ($on) { 'Stop hosting' } else { 'Start hosting' }); $u.Port.Enabled = -not $on
    $top = @(if ($on) { $script:hostLog | Where-Object { $_ -match '^  (Address|Fingerprint): ' } | ForEach-Object { $_.Trim() } })
    $info = $(if ($top.Count) { $top -join "`r`n" } else { 'The address and key fingerprint for your devices show here once it is on.' })
    if ($u.Info.Text -cne $info) { $u.Info.Text = $info }
    Update-HostGems
    $act = @($script:hostLog | Where-Object { $_.Trim() -and $_ -notmatch '^(  Address: |  Fingerprint: |Log: |Target: )' } | ForEach-Object { $_.Trim() }) -join "`r`n"
    if ($u.Act.Text -cne $act) { $u.Act.Text = $act; $u.Act.SelectionStart = $act.Length; $u.Act.ScrollToCaret() }
}
# Collects what the host says, whether its window is open or not
$hostTimer = New-Object Windows.Forms.Timer; $hostTimer.Interval = 300
$hostTimer.Add_Tick({
    $going = Test-HostOn   # looked at before the last lines are read, so none are missed
    $l = $null; while ($script:hostRun.Lines.TryDequeue([ref]$l)) { $script:hostLog.Add($l) }
    while ($script:hostLog.Count -gt 500) { $script:hostLog.RemoveAt(0) }
    if (-not $going) { $hostTimer.Stop() }
    Update-HostUi
})
function Start-HostRun ([int]$Port) {
    Save-Settings
    Sync-SetsEnv
    $script:hostLog.Clear()
    $line = (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Host-Collection.ps1'), 'Start', '-StdinGuard', '-Port', "$Port", '-Target', $script:hostFolder) + @(Get-RuleArgs) | ForEach-Object { ConvertTo-Arg $_ }) -join ' '
    $script:hostRun = New-Object RomGuiRunner; $script:hostRun.Guard = $true
    $script:hostRun.Start($PS51, $line)
    $hostTimer.Start(); Update-HostUi
}

# Let a device in with its public key; $true when one was added
function Show-HostDeviceForm ($Owner, [string]$Snapshot) {
    $f = New-Object Windows.Forms.Form; $f.Text = 'Add a device'; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(540, 190); $f.BackColor = $Theme.Surface
    $l = Add-Label $f 'On the device: Servers tab, Key help..., Copy public key. Paste that line here, or pick its .pub file. Never a private key.' 16 10 508
    $l.Size = New-Object Drawing.Size(508, 36)
    $boxes = @{}; $i = 0
    foreach ($x in @(@('Name', 424), @('Public key', 330))) {
        Add-Label $f $x[0] 16 (60 + $i * 34) 80 | Out-Null
        $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point(100, (56 + $i * 34)); $t.Size = New-Object Drawing.Size($x[1], 23); $f.Controls.Add($t)
        $boxes[$x[0]] = $t; $i++
    }
    $br = Add-Button $f 'Browse...' 436 88 88 26
    $br.Add_Click({ $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = "The device's public key (.pub)"; $d.Filter = 'Public keys (*.pub)|*.pub|All files|*.*'; if ($d.ShowDialog() -eq 'OK') { $script:hostDev.Boxes['Public key'].Text = $d.FileName } })
    $ok = Add-Button $f 'Add' 338 146 90 28; $ok.Tag = 'primary'
    $no = Add-Button $f 'Cancel' 434 146 90 28; $no.DialogResult = 'Cancel'; $f.CancelButton = $no
    $script:hostDev = @{ Boxes = $boxes; Form = $f; Added = $false }
    $ok.Add_Click({
        $n = $script:hostDev.Boxes['Name'].Text.Trim(); $k = $script:hostDev.Boxes['Public key'].Text.Trim()
        if (-not $n -or -not $k) { [void][Windows.Forms.MessageBox]::Show('A name and a public key are needed.', 'Add a device'); return }
        if ($n.StartsWith('-')) { [void][Windows.Forms.MessageBox]::Show('A device name starts with a letter or digit.', 'Add a device'); return }
        $out = Invoke-HostAction @('AddKey', $n, '-Key', $k)
        if ($out -notmatch 'can now log in') { [void][Windows.Forms.MessageBox]::Show($out, 'Add a device', 'OK', 'Error'); return }
        $script:hostDev.Added = $true; $script:hostDev.Form.Close()
    })
    Set-Dark $f
    if ($Snapshot) {
        $f.Show(); $f.TopMost = $true; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($f.Width, $f.Height); $f.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height))); $bmp.Save($Snapshot)
        $f.Close(); $f.Dispose(); return $false
    }
    [void]$f.ShowDialog($Owner); $f.Dispose()
    $script:hostDev.Added
}

# Shows the one-time code, then the device that used it, for your yes or no
function Read-HostJson ([string]$Name) { try { [IO.File]::ReadAllText([IO.Path]::Combine($UserDir, 'host', $Name)) | ConvertFrom-Json } catch { $null } }
function Get-HostPairLeft { $p = Read-HostJson 'pairing.json'; if (-not $p -or $p.Done) { 0 } else { [Math]::Max(0, [long]$p.Until - [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) } }
function Update-HostPair {
    $u = $script:hostPair; if (-not $u -or $u.Over -or $u.Form.IsDisposed) { return }
    $left = $(if ($u.Example) { 541 } else { Get-HostPairLeft })
    if (-not $left -or -not ($u.Example -or (Test-HostOn))) {
        $u.Over = $true; foreach ($c in $u.Asked) { $c.Visible = $false }
        $u.Left.Text = ''; $u.Info.Text = ''
        $u.State.Text = $(if (Test-HostOn) { 'The code no longer works. Close this box and pair again for a new one.' } else { 'Hosting has stopped.' })
        return
    }
    $u.Left.Text = "Works once, for $([Math]::Floor($left / 60)):$(([int]($left % 60)).ToString('00'))"
    $ask = $(if ($u.Example) { $u.Example } else { Read-HostJson 'pairing-request.json' })
    if ($ask -and $u.Id -cne [string]$ask.Id) {
        $u.Id = [string]$ask.Id
        $u.State.Text = "$($ask.Name) asks to be let in"
        $u.Info.Text = "From: $($ask.Ip), $($ask.Where)`nIts key: $($ask.Fingerprint)`nThe device shows the same fingerprint; if they differ, it is not your device."
        $u.Info.ForeColor = $(if ($ask.Home) { $Theme.Muted } else { $Theme.Danger })
        $u.Name.Text = [string]$ask.Name
        foreach ($c in $u.Asked) { $c.Visible = $true }
        $u.Form.Activate()
    }
}
function Send-HostPairAnswer ([bool]$Yes) {
    $u = $script:hostPair; $n = $u.Name.Text.Trim()
    if ($n.StartsWith('-')) { [void][Windows.Forms.MessageBox]::Show('A device name starts with a letter or digit.', 'Pair a device'); return }
    $u.Timer.Stop()
    $out = Invoke-HostAction $(if ($Yes) { @('Approve') + @(if ($n) { $n }) } else { @('Deny') })
    if ($out -notmatch $(if ($Yes) { '(?m)^Approved: (.+)$' } else { 'was not let in' })) { [void][Windows.Forms.MessageBox]::Show($out, 'Pair a device', 'OK', 'Error'); $u.Timer.Start(); return }
    $said = $(if ($Yes) { "$($Matches[1].Trim()) can now log in with its key." } else { 'It was not let in.' })
    $u.Over = $true; Update-HostWho; $u.Form.Close()
    [void][Windows.Forms.MessageBox]::Show($said, 'Pair a device')
}
function Show-HostPair ($Owner, [string]$Snapshot) {
    $code = 'K7PM-3XQD'
    if (-not $Snapshot) {
        if (-not (Test-HostOn) -or -not @($script:hostLog | Where-Object { $_ -like 'Hosting *' }).Count) { [void][Windows.Forms.MessageBox]::Show('Start hosting first: the new device has to reach this computer.', $HostTitle); return }
        $out = Invoke-HostAction @('Pair')
        if ($out -cnotmatch 'Pairing code: (\S+)') { [void][Windows.Forms.MessageBox]::Show($out, 'Pair a device', 'OK', 'Error'); return }
        $code = $Matches[1]
    }
    $f = New-Object Windows.Forms.Form; $f.Text = 'Pair a device'; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(540, 300); $f.BackColor = $Theme.Surface
    $l = Add-Label $f 'On the new device: Servers tab, Add... this computer (tick "It is a ROM tools host"), then press Pair... and type this code:' 16 10 508
    $l.Size = New-Object Drawing.Size(508, 36)
    $big = Add-Label $f $code 12 48 250 -Bold; $big.Size = New-Object Drawing.Size(250, 42); $big.Font = New-Object Drawing.Font('Segoe UI', 22, [Drawing.FontStyle]::Bold)
    $left = Add-Label $f '' 280 64 244
    $state = Add-Label $f 'Waiting for the device...' 16 102 508 -Bold
    $info = Add-Label $f '' 16 126 508; $info.Size = New-Object Drawing.Size(508, 72)
    $nl = Add-Label $f 'Name for it' 16 212 80
    $name = New-Object Windows.Forms.TextBox; $name.Location = New-Object Drawing.Point(100, 208); $name.Size = New-Object Drawing.Size(424, 23); $f.Controls.Add($name)
    $yes = Add-Button $f 'Let it in' 242 256 90 28; $yes.Tag = 'primary'
    $no = Add-Button $f 'Turn it down' 338 256 90 28; $no.Tag = 'danger'
    $cl = Add-Button $f 'Close' 434 256 90 28; $cl.DialogResult = 'Cancel'; $f.CancelButton = $cl
    Set-Dark $f; $state.ForeColor = $Theme.Text
    $asked = @($nl, $name, $yes, $no); foreach ($c in $asked) { $c.Visible = $false }
    $t = New-Object Windows.Forms.Timer; $t.Interval = 300; $t.Add_Tick({ Update-HostPair })
    $script:hostPair = @{ Form = $f; Left = $left; State = $state; Info = $info; Name = $name; Asked = $asked; Timer = $t; Id = ''; Over = $false
        Example = $(if ($Snapshot) { [pscustomobject]@{ Id = '1'; Name = 'LAPTOP'; Ip = '192.168.1.44'; Where = 'your own network'; Home = $true; Fingerprint = 'SHA256:FPGulZjDt+GoaPgD2HiXXcldK47N7HUNVUlgC4y6Vko' } } else { $null }) }
    $yes.Add_Click({ Send-HostPairAnswer $true }); $no.Add_Click({ Send-HostPairAnswer $false })
    Update-HostPair
    if ($Snapshot) {
        $f.Show(); $f.TopMost = $true; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        $bmp = New-Object Drawing.Bitmap($f.Width, $f.Height); $f.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $f.Width, $f.Height))); $bmp.Save($Snapshot)
        $f.Close(); $f.Dispose(); $script:hostPair = $null; return
    }
    $t.Start(); [void]$f.ShowDialog($Owner); $t.Stop(); $t.Dispose()
    if (-not $script:hostPair.Over) {   # closed without an answer: the code ends with the box
        foreach ($n in 'pairing.json', 'pairing-request.json') { Remove-Item -LiteralPath ([IO.Path]::Combine($UserDir, 'host', $n)) -Force -ErrorAction SilentlyContinue }
    }
    $f.Dispose(); $script:hostPair = $null
}

# The three passwords ('Password': the home password; 'DeletePassword'; 'InternetPassword'), set and turned off
$HostPw = @{
    Password = @{ Name = 'Home password'; Has = 'Password'; Set = 'ROM_HOST_PASSWORD_NEW'; What = 'Devices on your own network can log in with it'; Off = 'Turn the home password off? Only devices with a key can log in then.' }
    DeletePassword = @{ Name = 'Delete password'; Has = 'Delete'; Set = 'ROM_HOST_DELETE_PASSWORD_NEW'; What = 'A device that gives it (Mirror...) can have games here moved to the trash folder'; Off = 'Turn the delete password off? No device can have games deleted here then.' }
    InternetPassword = @{ Name = 'Internet password'; Has = 'Outside'; Set = 'ROM_HOST_INTERNET_PASSWORD_NEW'; What = 'A device outside your network has to give it each time it connects, besides its key'
        Off = 'Forget the internet password? No device gets in from outside your network then, unless you untick the box below it.' }
}
function Set-HostPw ([string]$Which) {
    $p = $HostPw[$Which]; $label = $p.Name; $had = (Read-HostSettings)[$p.Has]
    $new = Read-TextBox $label "New $($label.ToLower()) (at least 8 characters). $($p.What); only a salted hash is kept:" '' -Secret
    if (-not $new) { return }
    if ((Read-TextBox $label 'Once more:' '' -Secret) -cne $new) { [void][Windows.Forms.MessageBox]::Show('The two did not match; nothing was changed.', $label, 'OK', 'Error'); return }
    $out = Invoke-HostAction @($Which) @{ $p.Set = $new }
    if ($out -notmatch "$label (set|changed)") { [void][Windows.Forms.MessageBox]::Show($out, $label, 'OK', 'Error'); return }
    Update-HostWho
    [void][Windows.Forms.MessageBox]::Show("$label $(if ($had) { 'changed' } else { 'set' }).", $label)
}
function Clear-HostPw ([string]$Which) {
    $p = $HostPw[$Which]
    if (-not (Read-HostSettings)[$p.Has]) { return }
    if ([Windows.Forms.MessageBox]::Show($p.Off, $p.Name, 'YesNo', 'Question') -ne 'Yes') { return }
    $null = Invoke-HostAction @($Which, '-Remove'); Update-HostWho
}
# Changes a setting of the host (a running host follows by itself). $true when it now is as asked; else says what went wrong
function Set-HostOption ([string[]]$A, [string]$Field, $Want) {
    $out = Invoke-HostAction $A
    if ((Read-HostSettings)[$Field] -eq $Want) { return $true }
    [void][Windows.Forms.MessageBox]::Show($out, $HostTitle, 'OK', 'Error'); $false
}
# The device picked in the host's list, or $null
function Get-PickedDevice ([string]$What) {
    $ds = (Read-HostSettings).Devices; $i = $script:hostUi.List.SelectedIndex
    if ($i -ge 0 -and $i -lt $ds.Count) { return $ds[$i] }
    [void][Windows.Forms.MessageBox]::Show('Pick a device in the list first.', $What)
}
# Kick: disconnects a device without taking its key away
function Invoke-HostKick ([string]$Name) {
    if (-not $Name) { [void][Windows.Forms.MessageBox]::Show('Pick a device in the list first.', 'Kick'); return }
    if (-not (Test-HostOn)) { [void][Windows.Forms.MessageBox]::Show('Hosting is off, so nobody is connected.', 'Kick'); return }
    if ([Windows.Forms.MessageBox]::Show("Disconnect $Name now? What it is copying stops.`n`nIt can connect again after five minutes. To keep it out for good, use Revoke.", 'Kick', 'YesNo', 'Question') -ne 'Yes') { return }
    $out = Invoke-HostAction @('Kick', $Name)
    if ($out -notmatch 'is disconnected') { [void][Windows.Forms.MessageBox]::Show($out, 'Kick', 'OK', 'Error') }
}
function Open-HostFolder ([string]$What) {
    $t = Get-HostedFolder; $d = ''
    if ($t) { $t = [IO.Path]::GetFullPath($t).TrimEnd('\'); $d = "$t $What" }
    if ($d -and (Test-Path -LiteralPath $d -PathType Container)) { Start-Process explorer.exe -ArgumentList "`"$d`"" }
    else { [void][Windows.Forms.MessageBox]::Show("There is no $What folder yet.", $HostTitle) }
}

# Reaching this host from the internet: the port opened on the router by itself, and how to do it by hand (HostNet.ps1)
function Show-HostInternet ($Owner, [string]$Snapshot) {
    $title = 'Reach this computer from the internet'
    $f = New-Object Windows.Forms.Form; $f.Text = $title; $f.Font = $font; $f.Icon = $form.Icon; $f.ShowInTaskbar = $false
    $f.Add_Load({ Enable-Resize $this }); $f.MinimizeBox = $false; $f.StartPosition = 'CenterParent'
    $f.ClientSize = New-Object Drawing.Size(820, 620); $f.BackColor = $Theme.Surface
    $null = Add-Label $f 'Your devices can reach your collection from anywhere once your router lets them through to this computer. Many routers can be asked to.' 16 10 788
    $auto = Add-Check $f 'Open the port on my router while I host, and close it afterwards' 16 34 (Read-HostSettings).OpenPort 'Uses UPnP or NAT-PMP. Only the port of the host, only to this computer.' 440
    $state = Add-Label $f '' 16 62 788 -Bold
    $why = Add-Label $f '' 16 84 788; $why.Size = New-Object Drawing.Size(788, 52)
    $null = Add-Label $f 'By hand, with the details of your network' 16 146 400 -Bold
    $box = New-Object Windows.Forms.TextBox; $box.Multiline = $true; $box.ReadOnly = $true; $box.ScrollBars = 'Vertical'; $box.Font = New-Object Drawing.Font('Consolas', 8.25)
    $box.Location = New-Object Drawing.Point(16, 170); $box.Size = New-Object Drawing.Size(788, 402); $box.Text = 'Looking at your network...'; $f.Controls.Add($box)
    $look = Add-Button $f 'Look up my public address' 16 580 190 28; $copy = Add-Button $f 'Copy these steps' 212 580 130 28
    $x = Add-Button $f 'Close' 714 580 90 28; $x.DialogResult = 'Cancel'; $f.CancelButton = $x
    $script:hostNet = @{ Form = $f; State = $state; Why = $why; Box = $box; Run = $null; Text = $null; Shown = $null; Public = $false; Title = $title; Busy = $false }
    $auto.Add_Click({
        $u = $script:hostNet; $on = $this.Checked; $out = Invoke-HostAction @('Internet', '-Open', $(if ($on) { 'On' } else { 'Off' }))
        if ((Read-HostSettings).OpenPort -ne $on) { $this.Checked = -not $on; [void][Windows.Forms.MessageBox]::Show($out, $u.Title) }
        Update-HostInternet
    })
    $look.Add_Click({
        $u = $script:hostNet; if ($u.Run) { return }
        if ([Windows.Forms.MessageBox]::Show('This asks the website https://api.ipify.org which address you have on the internet. Nothing else is sent.', $u.Title, 'OKCancel', 'Question') -ne 'OK') { return }
        $u.Public = $true; Start-HostGuide
    })
    $copy.Add_Click({ $t = $script:hostNet.Box.Text.Trim(); if ($t) { [Windows.Forms.Clipboard]::SetText($t) } })
    Set-Dark $f
    $t = New-Object Windows.Forms.Timer; $t.Interval = 300; $t.Add_Tick({ Update-HostInternet })
    Start-HostGuide; Update-HostInternet; $t.Start()
    if ($Snapshot) {
        $f.Show(); $f.TopMost = $true; $until = (Get-Date).AddSeconds(15); while ($script:hostNet.Run -and (Get-Date) -lt $until) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
        Save-FormPicture $f $Snapshot; $t.Stop(); $f.Close(); $f.Dispose(); return
    }
    [void]$f.ShowDialog($Owner); $t.Stop(); $t.Dispose(); $f.Dispose(); $script:hostNet = $null
}
# The steps are written by Host-Collection.ps1 Internet, in the background (looking at the network takes a moment)
function Start-HostGuide {
    $u = $script:hostNet; $u.Text = New-Object Text.StringBuilder; $u.Run = New-Object RomGuiRunner
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Host-Collection.ps1'), 'Internet') + @(if ($u.Public) { '-LookUp' })
    $u.Run.Start($PS51, (($a | ForEach-Object { ConvertTo-Arg $_ }) -join ' '))
}
function Update-HostInternet {
    $u = $script:hostNet; if (-not $u -or $u.Form.IsDisposed) { return }
    $st = Read-HostJson 'port.json'; $s = Read-HostSettings
    if ($u.Run) {
        $going = $u.Run.Running; $l = $null; while ($u.Run.Lines.TryDequeue([ref]$l)) { [void]$u.Text.AppendLine($l) }
        if (-not $going) {
            $u.Run = $null; $all = $u.Text.ToString(); $i = $all.IndexOf('YOUR NETWORK'); if ($i -ge 0) { $u.Box.Text = $all.Substring($i).TrimEnd() } else { $u.Box.Text = $all.Trim() }
            if ($u.Public -and $all -match 'could not be looked up (\(.+\))') { $u.Public = $false; [void][Windows.Forms.MessageBox]::Show("The address could not be looked up $($Matches[1]).", $u.Title) }
        }
    }
    $upper = { param([string]$T) if ($T) { $T.Substring(0, 1).ToUpper() + $T.Substring(1) + '.' } }
    $said = $(if (-not $s.OpenPort) { @('Not opened by itself', '', 'Muted') }
        elseif ($s.LocalOnly -or -not ($s.KeyOnly -or $s.Outside)) { @('Waiting for an internet password', 'Set one in Host my collection; the port is opened then.', 'Danger') }
        elseif (-not (Test-HostOn)) { @('Opens when you start hosting', '', 'Muted') }
        elseif (-not $st) { @('Asking your router...', '', 'Muted') }
        elseif ($st.Open -and $st.Reachable) { @("Open ($($st.How))", "Your devices can now use $($st.Outside), port $($st.Port). Try it with a device that is not on your network; if it fails, see the firewall step below.", 'Gold') }
        elseif ($st.Open) { @("Open on your router ($($st.How)), but not reachable yet", (& $upper $st.Why), 'Danger') }
        else { @('Your router could not be set up by itself', "$(& $upper $st.Why) The steps below do it by hand.", 'Danger') })
    if ($u.State.Text -cne $said[0]) { $u.State.Text = $said[0]; $u.State.ForeColor = $Theme[$said[2]] }
    if ($u.Why.Text -cne $said[1]) { $u.Why.Text = $said[1] }
    $now = "$($st.Open) $($st.Reachable) $($st.Outside) $($st.Why) $($st.How) $($st.Port)"
    if ($null -ne $u.Shown -and $now -cne $u.Shown -and -not $u.Run) { Start-HostGuide }
    if (-not $u.Run -or $null -eq $u.Shown) { $u.Shown = $now }
}

function Show-Host ([string]$Snapshot) {
    $hf = New-Object Windows.Forms.Form; $hf.Text = $HostTitle; $hf.Font = $font; $hf.Icon = $form.Icon; $hf.ShowInTaskbar = $false
    $hf.Add_Load({ Enable-Resize $this }); $hf.MinimizeBox = $false; $hf.StartPosition = 'CenterParent'
    $hf.ClientSize = New-Object Drawing.Size(600, 750); $hf.BackColor = $Theme.Surface
    $intro = Add-Label $hf ('This computer becomes the host. Clients can pull any game from your collection; games they push are added when it is missing ' +
        'them, as ticked below. Nobody can change a game, or delete one without the delete password. It stops when the main window closes.') 16 8 568
    $intro.Size = New-Object Drawing.Size(568, 52)
    $mk = { param($X, $Y, $W, $H, $Multi) $t = New-Object Windows.Forms.TextBox; $t.Location = New-Object Drawing.Point($X, $Y); $t.Multiline = $Multi; $t.Size = New-Object Drawing.Size($W, $H); if ($Multi) { $t.ReadOnly = $true; $t.ScrollBars = 'Vertical'; $t.Font = New-Object Drawing.Font('Consolas', 9) }; $hf.Controls.Add($t); $t }
    $take = Read-HostSettings
    $state = Add-Label $hf '' 16 66 330 -Bold
    Add-Label $hf 'Port:' 356 68 34 | Out-Null
    $port = & $mk 392 65 56 23 $false; $port.Text = "$($take.Port)"
    $go = Add-Button $hf 'Start hosting' 460 62 124 28; $go.Tag = 'primary'
    $info = & $mk 16 96 568 40 $true; $info.ScrollBars = 'None'
    $pw = Add-Label $hf '' 16 148 334; $del = Add-Label $hf '' 16 178 334; $net = Add-Label $hf '' 16 238 334
    $rows = @{}
    foreach ($x in @(@(144, 'Password'), @(174, 'DeletePassword'), @(234, 'InternetPassword'))) {
        $a = Add-Button $hf 'Set password...' 354 $x[0] 110 26; $a.Name = $x[1]; $a.Add_Click({ Set-HostPw $this.Name })
        $b = Add-Button $hf 'Remove password' 470 $x[0] 114 26; $b.Name = $x[1]; $b.Add_Click({ Clear-HostPw $this.Name }); $rows[$x[1]] = @($a, $b)
    }
    # from the internet too, or this network only
    $inet = Add-Check $hf 'Let devices in from the internet too (unticked: my own network only)' 16 206 (-not $take.LocalOnly) ("Unticked: only devices on the network this computer is on. Everything else is refused, whatever password or key it has,`n" +
        "and the port on your router is not opened. A VPN such as Tailscale counts as the internet here.") 446
    $inet.Add_Click({
        $on = $this.Checked
        if (Set-HostOption @('Internet', '-Allow', $(if ($on) { 'On' } else { 'Off' })) 'LocalOnly' (-not $on)) {
            $s = Read-HostSettings
            if ($on -and -not $s.Outside -and -not $s.KeyOnly) {
                Set-HostPw 'InternetPassword'
                if (-not (Read-HostSettings).Outside) {
                    $null = Set-HostOption @('Internet', '-Allow', 'Off') 'LocalOnly' $true
                    [void][Windows.Forms.MessageBox]::Show('Without an internet password this host stays on your own network only.', $HostTitle)
                }
            }
        }
        Update-HostWho
    })
    $bNet = Add-Button $hf 'Internet...' 470 204 114 26; $bNet.Add_Click({ Show-HostInternet $script:hostUi.Form })
    $tips.SetToolTip($bNet, "Reach this computer from outside your home: open the port on your router by itself,`nor see how to do it by hand.")
    $need = Add-Check $hf 'Devices outside my network need the internet password too, besides their key' 16 266 (-not $take.KeyOnly) ("On (recommended): a key alone opens nothing from the internet, so a lost or stolen device can not get in.`n" +
        "Off: a key is enough, from anywhere. On your own network a key is always enough.") 560
    $need.Add_Click({
        if (-not $this.Checked -and [Windows.Forms.MessageBox]::Show("Let devices in from the internet with their key alone?`n`nWhoever gets hold of a device or its key can then read your collection from anywhere, until you revoke it here.", 'Internet password', 'YesNo', 'Warning') -ne 'Yes') { $this.Checked = $true; return }
        $null = Set-HostOption @('InternetPassword', '-Required', $(if ($this.Checked) { 'On' } else { 'Off' })) 'KeyOnly' (-not $this.Checked)
        Update-HostWho
    })
    # what they may send
    Add-Label $hf 'What devices may send to my collection' 16 302 262 -Bold | Out-Null
    Add-Label $hf 'What they copy from it follows their own rules.' 290 302 294 | Out-Null
    $none = Add-Check $hf 'Refuse all pushes, from every device (for one device: Pull only, below)' 16 320 $take.NoPushes ("For pull-only clients, such as a computer the kids use.`n" +
        "This computer turns every push away, whatever the other one is set to. Pulls, messages and the lists of missing games keep working.") 560
    $none.Add_Click({ $null = Set-HostOption @('Accept', '-Pushes', $(if ($this.Checked) { 'Off' } else { 'On' })) 'NoPushes' $this.Checked; Update-HostWho })
    $take_ = @(foreach ($x in @(@(340, 'AnyRegion', $true, 'Accept only games from the regions I ticked (Regions tab)', "A game sent from another region is rejected, and the device is told why.`nUntick to accept games from any region. This does not limit what devices copy from you."),   # (the first two are shown as what is turned away: ticked is the usual)
                     @(360, 'OtherVersions', $true, 'Reject games I already have in another version or region', "Example: you have Super Mario Bros. 3 from the USA, and a device sends the Japanese one.`nUntick to keep both, side by side."),
                     @(380, 'MyRules', $false, 'Also check them against my Rules tab (hacks, prototypes, genres...)', "Unticked, your Rules tab only shapes this computer's own builds.`nEither way it does not limit what devices copy from you."))) {
        $c = Add-Check $hf $x[3] 16 $x[0] ($take[$x[1]] -ne $x[2]) $x[4] 560; $c.Tag = @($x[1], $x[2])
        $c.Add_Click({ $on = $this.Checked -ne $this.Tag[1]; $null = Set-HostOption @('Accept', "-$($this.Tag[0])", $(if ($on) { 'On' } else { 'Off' })) $this.Tag[0] $on })
        $c
    })
    # the devices
    Add-Label $hf 'Devices with a key' 16 414 400 -Bold | Out-Null
    $lst = New-Object RomGemList; $lst.Location = New-Object Drawing.Point(16, 434); $lst.Size = New-Object Drawing.Size(448, 114); $hf.Controls.Add($lst)
    $tips.SetToolTip($lst, 'Green: connected now. Red and hollow: not connected. Grey: hosting is off.')
    $bPair = Add-Button $hf 'Pair a device...' 470 434 114 24
    $tips.SetToolTip($bPair, "Let a new device in without copying its key by hand: a one-time code opens the request,`nand you approve it here.")
    $bAdd = Add-Button $hf 'Add device...' 470 464 114 24
    $bOnly = Add-Button $hf 'Pull only' 470 494 114 24
    $tips.SetToolTip($bOnly, "For the device picked in the list: it can copy games from here, and send or delete nothing.`nPress again to let it push. The other devices are not affected.")
    $bKick = Add-Button $hf 'Kick' 470 524 50 24
    $tips.SetToolTip($bKick, 'Disconnects the device picked in the list, now. It keeps its key: after five minutes it can connect again.')
    $bRev = Add-Button $hf 'Revoke' 526 524 58 24; $bRev.Tag = 'danger'
    $tips.SetToolTip($bRev, 'Takes the key of the device picked in the list away, for good: it has to be paired again.')
    Add-Label $hf 'Who connected, and what arrived' 16 563 220 -Bold | Out-Null
    Add-WrapCheck $hf 244 560
    $bArr = Add-Button $hf 'Open arrivals' 354 559 110 24
    $bTrash = Add-Button $hf 'Open trash' 470 559 114 24
    $act = & $mk 16 588 568 112 $true; $act.ScrollBars = 'Both'; $act.WordWrap = $script:wrapLog; [void]$script:wrapBoxes.Add($act)
    $note = Add-Label $hf "Closing this box keeps hosting on. If Windows asks,`nlet rclone use private networks." 16 707 330; $note.Size = New-Object Drawing.Size(330, 34)
    $bBoard = Add-Button $hf 'Message board...' 354 710 134 28; $bBoard.Add_Click({ Show-HostBoard })
    $tips.SetToolTip($bBoard, "Your devices that are connected now, and the messages they and this computer leave for each other.`nA window of its own; closing it keeps hosting on.")
    $bx = Add-Button $hf 'Close' 494 710 90 28; $bx.DialogResult = 'Cancel'; $hf.CancelButton = $bx
    $script:hostUi = @{ Form = $hf; State = $state; Port = $port; Go = $go; Info = $info; Pw = $pw; Del = $del; Net = $net; Inet = $inet; Need = $need; NetOnly = @($bNet) + $rows['InternetPassword']; None = $none; Take = $take_; List = $lst; Act = $act }
    $go.Add_Click({
        Switch-Hosting $script:hostUi.Port.Text
    })
    $bArr.Add_Click({ Open-HostFolder 'arrivals' }); $bTrash.Add_Click({ Open-HostFolder 'trash' })
    $bPair.Add_Click({ Show-HostPair $script:hostUi.Form })
    $bAdd.Add_Click({ if (Show-HostDeviceForm $script:hostUi.Form) { Update-HostWho } })
    $bOnly.Add_Click({
        $d = Get-PickedDevice 'Pull only'; if (-not $d) { return }
        $i = $script:hostUi.List.SelectedIndex; $on = -not $d.PullOnly
        $out = Invoke-HostAction (@('PullOnly', $d.Name) + @(if (-not $on) { '-Remove' }))
        if ([bool]@((Read-HostSettings).Devices | Where-Object { $_.Name -eq $d.Name })[0].PullOnly -ne $on) { [void][Windows.Forms.MessageBox]::Show($out, 'Pull only', 'OK', 'Error') }
        Update-HostWho; $script:hostUi.List.SelectedIndex = $i
    })
    $bKick.Add_Click({ $d = Get-PickedDevice 'Kick'; if ($d) { Invoke-HostKick $d.Name } })
    $bRev.Add_Click({
        $d = Get-PickedDevice 'Revoke'; if (-not $d) { return }
        if ([Windows.Forms.MessageBox]::Show("Stop $($d.Name) from logging in with its key? Its open connection is closed at once.", 'Revoke', 'YesNo', 'Question') -ne 'Yes') { return }
        $out = Invoke-HostAction @('Revoke', $d.Name)
        if ($out -notmatch 'can no longer log in') { [void][Windows.Forms.MessageBox]::Show($out, 'Revoke', 'OK', 'Error') }
        Update-HostWho
    })
    Set-Dark $hf
    $note.ForeColor = $Theme.Muted
    Update-HostWho; Update-HostUi
    if ($Snapshot) {
        $hf.Show(); $hf.TopMost = $true; [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents()
        Save-FormPicture $hf $Snapshot; $hf.Close(); $hf.Dispose(); $script:hostUi = $null; return
    }
    [void]$hf.ShowDialog($form); $hf.Dispose(); $script:hostUi = $null
}
Initialize-ServersTab $pgServers
Show-Connection; Update-HostTab

# For testing: ROMGUI_SNAPSHOT=<file.png>[|<tab number>[|plan:<seconds>|busy|bug|remotes|remoteform|servermissing[:<search>]|servergames[:<search>]|host|hostdevice|hostpair|keyhelp|generic:<folder>|list:<missing or skipped>[:<search>]|hacks:<plan file>]]
# saves a picture of the window and closes it; plan:N presses Plan and takes the picture N seconds in (stopping the
# plan), busy shows the working popup, list: and bug save a picture of the list window or the Report a bug box instead
if ($env:ROMGUI_SNAPSHOT) {
    $form.Add_Shown({
        $parts = $env:ROMGUI_SNAPSHOT -split '\|'
        $shot = { $form.Refresh(); $bmp = New-Object Drawing.Bitmap($form.Width, $form.Height)
            $form.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
            if ($script:busyWin) { $bf = $script:busyWin.Form; $g = [Drawing.Graphics]::FromImage($bmp); $bb = New-Object Drawing.Bitmap($bf.Width, $bf.Height); $bf.DrawToBitmap($bb, (New-Object Drawing.Rectangle(0, 0, $bf.Width, $bf.Height))); $g.DrawImage($bb, $bf.Left - $form.Left, $bf.Top - $form.Top); $g.Dispose() }
            $bmp.Save($parts[0]) }
        if ($parts.Count -gt 2 -and $parts[2] -match '^plan:(\d+)') {
            $btnPlan.PerformClick(); $until = (Get-Date).AddSeconds([int]$Matches[1])
            while ((Get-Date) -lt $until) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
            if ($parts.Count -gt 1) { $tabs.SelectedIndex = [int]$parts[1] }
            & $shot; if ($script:runner) { $script:runner.Kill() }; $timer.Stop(); $form.Close(); return
        }
        if ($parts.Count -gt 1) { $tabs.SelectedIndex = [int]$parts[1] }
        if ($parts.Count -gt 2 -and $parts[2] -match '^list:(\w+)(?::(.*))?$') { Show-ListWindow $Matches[1] $parts[0] $Matches[2]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -like 'hacks:*') { Show-HackWindow $parts[2].Substring(6) $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'bug') { Show-BugReport $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'cold') { Show-ColdStorage -Snapshot $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'coldnote') { Show-ColdNote $form $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'coldlist') { Show-ColdList $form $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'keyhelp') { [void](Show-KeyHelp $form $parts[0]); $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'remotes') { $tabs.SelectedTab = $pgServers; [Windows.Forms.Application]::DoEvents(); & $shot; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -like 'servermissing*') { Show-ListWindow 'server' $parts[0] "$(@($parts[2] -split ':')[1])" @(Read-RemoteList)[0]; $form.Close(); return }   # the last list fetched for the first remote
        if ($parts.Count -gt 2 -and $parts[2] -like 'servergames*') { Show-ListWindow 'games' $parts[0] "$(@($parts[2] -split ':')[1])" @(Read-RemoteList)[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'host') { Show-Host $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'hostinternet') { Show-HostInternet $form $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'hostdevice') { [void](Show-HostDeviceForm $form $parts[0]); $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'hostpair') { Show-HostPair $form $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'remoteform') { [void](Show-RemoteForm $form @(Read-RemoteList)[0] $parts[0]); $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'devrules') { Show-DeviceRules $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'topkeys') { Show-TopKeys $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'topleft') { Show-TopLeft $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'topknown') { Show-TopKnown $parts[0]; $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -like 'generic:*') { [void](Show-GenericAsk $parts[2].Substring(8) $parts[0]); $form.Close(); return }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'busy') { Open-Busy 'Looking at what a wipe of the target would remove...'; Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents() }
        & $shot; Close-Busy; $form.Close()
    })
}
if ($script:music -and -not $script:musicMuted -and -not $env:ROMGUI_SNAPSHOT) { $form.Add_Shown({ $script:music.Play() }) }
[void]$form.ShowDialog()
