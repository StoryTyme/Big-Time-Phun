# Reaching your host from the internet: asks the router to send the host's port to this computer (UPnP or NAT-PMP, which many
# routers have), looks at what stands in the way, and writes the steps to do it by hand with this network's own details. Loaded by
# Host-Collection.ps1 and the window; its twin is netsetup.py of the Python version.
# The port is open only while you host: the host opens it, renews it, and closes it when it stops.
if (-not ('RomNet' -as [type])) {
Add-Type -ReferencedAssemblies System.Web.Extensions, System.Xml -TypeDefinition @'
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;

public class NoRouter : Exception { public NoRouter(string s) : base(s) { } }
public class RouterSaysNo : Exception { public int Code; public RouterSaysNo(string s, int code) : base(s) { Code = code; } }

public class RomNetwork { public string Router = "", Address = "", Name = "", Vpn = ""; }

public static class RomNet {
    public const int Lease = 3600;     // seconds the router keeps it open by itself; renewed at half time
    public const string Name = "romtools host";
    public static IPEndPoint Ssdp = new IPEndPoint(IPAddress.Parse("239.255.255.250"), 1900);
    public static int PmpPort = 5351;
    public static RomNetwork Fixed;    // (for tests)

    // This computer's address on the network that holds this address (nothing is sent)
    public static string LanAddress(string to) {
        using (var s = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp)) {
            s.Connect(IPAddress.Parse(to), 9);
            return ((IPEndPoint)s.LocalEndPoint).Address.ToString();
        }
    }
    public static List<string> Gateways() {
        var all = new List<string>();
        foreach (var n in NetworkInterface.GetAllNetworkInterfaces()) {
            if (n.OperationalStatus != OperationalStatus.Up) continue;
            foreach (var g in n.GetIPProperties().GatewayAddresses) {
                string a = g.Address.ToString();
                if (g.Address.AddressFamily == AddressFamily.InterNetwork && a != "0.0.0.0" && !all.Contains(a)) all.Add(a);
            }
        }
        return all;
    }
    // This computer in its network. Vpn: what goes to the internet leaves by another way than the router.
    public static RomNetwork Look() {
        if (Fixed != null) return Fixed;
        var o = new RomNetwork(); o.Name = Dns.GetHostName();
        foreach (string g in Gateways()) { try { o.Address = LanAddress(g); o.Router = g; break; } catch (SocketException) { } }
        try { string way = LanAddress("198.51.100.1"); if (o.Address != "" && way != o.Address) o.Vpn = way; } catch (SocketException) { }   // (an address nobody has)
        return o;
    }
    static byte[] Bytes(string ip) { IPAddress a; if (!IPAddress.TryParse(ip ?? "", out a)) return null; if (a.IsIPv4MappedToIPv6) a = a.MapToIPv4(); return a.GetAddressBytes(); }
    public static bool IsShared(string ip) { var b = Bytes(ip); return b != null && b.Length == 4 && b[0] == 100 && (b[1] & 0xC0) == 64; }   // 100.64/10: what providers use between them and customers who share an address
    public static bool IsPublic(string ip) {
        var b = Bytes(ip); if (b == null) return false;
        if (b.Length != 4) return (b[0] & 0xE0) == 0x20;
        return !(IsShared(ip) || b[0] == 0 || b[0] == 10 || b[0] == 127 || b[0] >= 224 || (b[0] == 169 && b[1] == 254) || (b[0] == 172 && b[1] >= 16 && b[1] <= 31) || (b[0] == 192 && b[1] == 168)
            || (b[0] == 192 && b[1] == 0 && (b[2] == 0 || b[2] == 2)) || (b[0] == 198 && (b[1] == 18 || b[1] == 19)) || (b[0] == 198 && b[1] == 51 && b[2] == 100) || (b[0] == 203 && b[1] == 0 && b[2] == 113));
    }
    // What stands between the router and the internet, from the router's outside address, or ""
    public static string Behind(string ip) {
        if (Bytes(ip) == null) return "the router has no internet address right now";
        if (IsShared(ip)) return "your provider shares one internet address between customers (the router's is " + ip + "), so no port can be opened from outside. Ask your provider for an address of your own, or use a private VPN";
        if (!IsPublic(ip)) return "your router is behind another router (its own address is " + ip + "), so the port has to be opened on that one too: it may be your provider's box. Do it there by hand, or set that box to bridge mode";
        return "";
    }
    // The router, ready to be asked; NoRouter with why not, in words
    public static RomRouter Find(RomNetwork net) {
        if (net.Router == "" || net.Address == "") throw new NoRouter("no router was found: is this computer connected to a network?");
        try { return new RomUpnp(net.Router, net.Address); } catch (Exception) { }
        try { return new RomPmp(net.Router, net.Address); } catch (Exception) { }
        throw new NoRouter("your router didn't answer. It may not be able to open ports by itself, or that is turned off (look for UPnP in its settings)");
    }
}

public abstract class RomRouter {
    public string How = "", Model = "", Address = "";
    public abstract string Outside();
    public abstract int Open(int port);     // opens or renews it; the seconds it lasts (0: until it is closed)
    public abstract void Close(int port);
}

public class RomUpnp : RomRouter {
    string control, kind;
    public RomUpnp(string router, string address) {
        How = "UPnP"; Address = address;
        using (var s = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp)) {
            s.Bind(new IPEndPoint(IPAddress.Parse(address), 0)); s.ReceiveTimeout = 500;
            foreach (string k in new[] { "InternetGatewayDevice:1", "InternetGatewayDevice:2" }) {
                byte[] ask = Encoding.ASCII.GetBytes("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: urn:schemas-upnp-org:device:" + k + "\r\n\r\n");
                foreach (var to in new[] { RomNet.Ssdp, new IPEndPoint(IPAddress.Parse(router), RomNet.Ssdp.Port) }) { try { s.SendTo(ask, to); } catch (SocketException) { } }
            }
            DateTime end = DateTime.UtcNow.AddSeconds(3.5); var seen = new HashSet<string>(); var buf = new byte[4000];
            while (DateTime.UtcNow < end) {
                EndPoint who = new IPEndPoint(IPAddress.Any, 0); int n;
                try { n = s.ReceiveFrom(buf, ref who); } catch (SocketException) { continue; }
                var m = Regex.Match(Encoding.ASCII.GetString(buf, 0, n), @"^LOCATION:\s*(\S+)", RegexOptions.IgnoreCase | RegexOptions.Multiline);
                Uri url;   // only the router itself, at its own address
                if (!m.Success || !Uri.TryCreate(m.Groups[1].Value, UriKind.Absolute, out url) || !seen.Add(url.ToString()) || ((IPEndPoint)who).Address.ToString() != router || url.Host != router || url.Scheme != "http") continue;
                if (Read(url)) return;
            }
        }
        throw new NoRouter("no answer");
    }
    static string Tag(string text, string name) { var m = Regex.Match(text ?? "", @"<(?:\w+:)?" + name + @"\b[^>]*>\s*([^<]*?)\s*</", RegexOptions.IgnoreCase); return m.Success ? m.Groups[1].Value : ""; }
    static string Body(WebResponse r) {
        using (var s = r.GetResponseStream()) {
            var all = new MemoryStream(); var b = new byte[8192]; int n;
            while (all.Length < 300000 && (n = s.Read(b, 0, b.Length)) > 0) all.Write(b, 0, n);
            return Encoding.UTF8.GetString(all.ToArray());
        }
    }
    // The router itself, never through a proxy or to another address
    static string Ask(Uri url, string action, string body) {
        var q = (HttpWebRequest)WebRequest.Create(url); q.Proxy = null; q.AllowAutoRedirect = false; q.Timeout = q.ReadWriteTimeout = 6000; q.KeepAlive = false; q.ServicePoint.Expect100Continue = false;
        if (action != null) {
            q.Method = "POST"; q.ContentType = "text/xml; charset=\"utf-8\""; q.Headers["SOAPAction"] = action;
            byte[] b = Encoding.UTF8.GetBytes(body); q.ContentLength = b.Length;
            using (var s = q.GetRequestStream()) s.Write(b, 0, b.Length);
        }
        try { using (var r = q.GetResponse()) return Body(r); }
        catch (WebException e) {
            if (e.Response == null) throw;
            using (e.Response) {
                string t = Body(e.Response), d = Tag(t, "errorDescription"); int code; int.TryParse(Tag(t, "errorCode"), out code);
                throw new RouterSaysNo(d != "" ? d : "error " + (int)((HttpWebResponse)e.Response).StatusCode, code);
            }
        }
    }
    bool Read(Uri url) {
        string text; try { text = Ask(url, null, null); } catch (Exception) { return false; }
        foreach (Match m in Regex.Matches(text, "<service>.*?</service>", RegexOptions.IgnoreCase | RegexOptions.Singleline)) {
            string k = Tag(m.Value, "serviceType"), b = Tag(text, "URLBase"); Uri from, c;
            if (!Regex.IsMatch(k, @":WAN(IP|PPP)Connection:\d$")) continue;
            if (!Uri.TryCreate(b, UriKind.Absolute, out from)) from = url;
            if (!Uri.TryCreate(from, Tag(m.Value, "controlURL"), out c) || c.Host != url.Host || c.Scheme != "http") continue;
            control = c.ToString(); kind = k; Model = (Tag(text, "manufacturer") + " " + Tag(text, "modelName")).Trim(); if (Model.Length > 80) Model = Model.Substring(0, 80);
            try { if (RomNet.IsPublic(Outside())) return true; } catch (Exception) { }
        }
        return control != null;
    }
    string Call(string action, params object[] args) {
        var b = new StringBuilder("<?xml version=\"1.0\"?><s:Envelope xmlns:s=\"http://schemas.xmlsoap.org/soap/envelope/\" s:encodingStyle=\"http://schemas.xmlsoap.org/soap/encoding/\"><s:Body><u:" + action + " xmlns:u=\"" + kind + "\">");
        for (int i = 0; i < args.Length; i += 2) b.Append("<" + args[i] + ">" + args[i + 1] + "</" + args[i] + ">");
        b.Append("</u:" + action + "></s:Body></s:Envelope>");
        return Ask(new Uri(control), "\"" + kind + "#" + action + "\"", b.ToString());
    }
    public override string Outside() { return Tag(Call("GetExternalIPAddress"), "NewExternalIPAddress"); }
    // The computer the port goes to now, and what for, or null
    string[] Holder(int port) {
        try { string t = Call("GetSpecificPortMappingEntry", "NewRemoteHost", "", "NewExternalPort", port, "NewProtocol", "TCP"); return new[] { Tag(t, "NewInternalClient"), Tag(t, "NewPortMappingDescription") }; }
        catch (Exception) { return null; }
    }
    public override int Open(int port) {
        var has = Holder(port);
        if (has != null && has[0] != "" && has[0] != Address) throw new RouterSaysNo("the router already sends port " + port + " to another device (" + has[0] + (has[1] != "" ? ", " + has[1] : "") + "); pick another port", 0);
        Func<int, string> add = secs => Call("AddPortMapping", "NewRemoteHost", "", "NewExternalPort", port, "NewProtocol", "TCP", "NewInternalPort", port, "NewInternalClient", Address, "NewEnabled", 1, "NewPortMappingDescription", RomNet.Name, "NewLeaseDuration", secs);
        try { add(RomNet.Lease); return RomNet.Lease; }
        catch (RouterSaysNo e) { if (e.Code != 402 && e.Code != 725) throw; }
        add(0); return 0;   // (this router only knows "until closed")
    }
    public override void Close(int port) {
        var has = Holder(port);
        if (has != null && has[0] == Address) Call("DeletePortMapping", "NewRemoteHost", "", "NewExternalPort", port, "NewProtocol", "TCP");   // never another device's
    }
}

public class RomPmp : RomRouter {
    string router;
    public RomPmp(string r, string address) { How = "NAT-PMP"; router = r; Address = address; Outside(); }
    byte[] Ask(byte[] data, int size) {
        using (var s = new Socket(AddressFamily.InterNetwork, SocketType.Dgram, ProtocolType.Udp)) {
            s.Bind(new IPEndPoint(IPAddress.Parse(Address), 0)); s.Connect(IPAddress.Parse(router), RomNet.PmpPort);
            foreach (int wait in new[] { 250, 500, 1000, 1500 }) {
                var a = new byte[64]; int n;
                try { s.ReceiveTimeout = wait; s.Send(data); n = s.Receive(a); } catch (SocketException) { continue; }
                if (n < 4 || a[1] != data[1] + 128) continue;
                int code = a[2] << 8 | a[3];
                if (code != 0 || n < size) throw new RouterSaysNo(code == 2 ? "the router does not allow it" : code == 3 ? "the router has no internet connection" : code == 4 ? "the router has no room for more ports" : "the router said no (" + code + ")", code);
                return a;
            }
        }
        throw new NoRouter("no answer");
    }
    public override string Outside() { var a = Ask(new byte[] { 0, 0 }, 12); return a[8] + "." + a[9] + "." + a[10] + "." + a[11]; }
    static byte[] Map(int inside, int outside, int secs) { return new byte[] { 0, 2, 0, 0, (byte)(inside >> 8), (byte)inside, (byte)(outside >> 8), (byte)outside, (byte)(secs >> 24), (byte)(secs >> 16), (byte)(secs >> 8), (byte)secs }; }
    public override int Open(int port) {
        var a = Ask(Map(port, port, RomNet.Lease), 16); int got = a[10] << 8 | a[11];
        if (got != port) { Close(port); throw new RouterSaysNo("the router has port " + port + " in use already and offered " + got + "; pick another port", 0); }
        return a[12] << 24 | a[13] << 16 | a[14] << 8 | a[15];
    }
    public override void Close(int port) { Ask(Map(port, 0, 0), 16); }
}

// Keeps the port open while the host runs, in the background: a router can take its time to answer. What it did is in port.json,
// for the window; what there is to say waits in Said.
public class RomPort {
    readonly string file; readonly int port; RomRouter router; DateTime renew = DateTime.MinValue; Thread thread; readonly ManualResetEvent over = new ManualResetEvent(false);
    Dictionary<string, object> state = new Dictionary<string, object>();
    public readonly ConcurrentQueue<string> Said = new ConcurrentQueue<string>();
    public RomPort(string folder, int p) { file = Path.Combine(folder, "port.json"); port = p; }
    static string Get(Dictionary<string, object> d, string k) { object v; return d != null && d.TryGetValue(k, out v) && v != null ? v.ToString() : ""; }
    static bool IsOpen(Dictionary<string, object> d) { return Get(d, "Open") == "True"; }
    static string Why(Exception e) { return string.IsNullOrEmpty(e.Message) ? "the router did not answer" : e.Message; }
    void Note(bool open, bool reachable, string outside, string why, string how, string address, int lasts) {
        state = new Dictionary<string, object> { { "Port", port }, { "Time", (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalSeconds }, { "Open", open }, { "Reachable", reachable }, { "Outside", outside }, { "Why", why }, { "How", how }, { "Address", address }, { "Lasts", lasts } };
        try { File.WriteAllText(file + ".part", new JavaScriptSerializer().Serialize(state)); if (File.Exists(file)) File.Delete(file); File.Move(file + ".part", file); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }
    // Opens it, or renews it. Never throws.
    void Open() {
        bool first = !IsOpen(state);
        try {
            var net = RomNet.Look(); router = RomNet.Find(net);
            int lasts = router.Open(port); string ip = router.Outside(), why = RomNet.Behind(ip);
            Note(true, why == "", ip, why, router.How, net.Address, lasts);
            renew = DateTime.UtcNow.AddSeconds(lasts > 0 ? lasts / 2 : RomNet.Lease);
            if (first) Said.Enqueue("  Port " + port + " is open on your router (" + router.How + ")." + (why != "" ? " But " + why + "." : " From outside, your devices use " + ip + ", port " + port + "."));
        } catch (Exception e) {
            string why = Why(e);
            if (first && Get(state, "Why") != why) Said.Enqueue("  Port " + port + " could not be opened on your router: " + why + ". To do it by hand: Internet... in the window, or .\\Host-Collection.ps1 Internet.");
            Note(false, false, "", why, "", "", 0);
            renew = DateTime.UtcNow.AddSeconds(600);
        }
    }
    public RomPort Start() {
        thread = new Thread(() => { do { if (DateTime.UtcNow >= renew) Open(); } while (!over.WaitOne(1000)); }); thread.IsBackground = true; thread.Start();
        return this;
    }
    public void Stop() { over.Set(); if (thread != null) thread.Join(20000); Close(); }
    // Closes it again, also one an earlier run left open. Never throws.
    public void Close() {
        try {
            var old = state.Count > 0 ? state : Read(file);
            if (IsOpen(old)) { int p = int.Parse(Get(old, "Port")); (router ?? RomNet.Find(RomNet.Look())).Close(p); Said.Enqueue("  Port " + p + " is closed again on your router."); }
        } catch (Exception e) { int lasts; int.TryParse(Get(state, "Lasts"), out lasts); Said.Enqueue("  The router was not reached to close the port again (" + Why(e) + ")" + (lasts > 0 ? "; it closes by itself within the hour." : ".")); }
        state = new Dictionary<string, object>();
        try { File.Delete(file); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }
    static Dictionary<string, object> Read(string f) { try { return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(f)); } catch (Exception) { return null; } }
}
'@
}

# What the port did last (port.json), or $null
function Read-PortState { try { [IO.File]::ReadAllText((Join-Path $HostDir 'port.json')) | ConvertFrom-Json } catch { $null } }
# Shows what the router part has to say
function Show-PortNews ($P) { $t = ''; while ($P -and $P.Said.TryDequeue([ref]$t)) { Write-Host $t } }
# Closes a port that a run which was cut off left open
function Close-LeftPort ([int]$Port) { if ((Read-PortState).Open) { $p = New-Object RomPort $HostDir, $Port; $p.Close(); Show-PortNews $p } }

# This connection's address, as an outside website sees it; asked only when you press the button
function Get-PublicAddress {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $ip = ([string](Invoke-WebRequest -Uri 'https://api.ipify.org' -UseBasicParsing -UserAgent 'romtools' -TimeoutSec 10).Content).Trim()
    $a = $null; if (-not [Net.IPAddress]::TryParse($ip, [ref]$a)) { throw 'the website gave no address' }
    $ip
}

# The steps to do it yourself, with this network's details filled in
function Get-NetGuide ([int]$Port, [string]$Public, $State, [string]$PasswordText) {
    $net = [RomNet]::Look()
    $me = $(if ($net.Address) { $net.Address } else { "(this computer's address: ipconfig)" }); $router = $(if ($net.Router) { $net.Router } else { "(your router's address: the Default Gateway in ipconfig)" })
    $out = $(if ($Public) { $Public } elseif ($State.Outside) { [string]$State.Outside } else { '' })
    $l = New-Object Collections.Generic.List[string]
    $add = { param([string[]]$Lines) foreach ($x in $Lines) { $l.Add($x) } }
    & $add @('YOUR NETWORK', "  This computer      $($net.Name), $me", "  Router             $router", "  Port               $Port (TCP)", "  Public address     $(if ($out) { $out } else { 'not looked up yet' })")
    if ($net.Vpn) { & $add @('', "  NOTE: a VPN seems to be on (this computer reaches the internet as $($net.Vpn)). The public address shown to websites is then", "  the VPN's, not yours. Turn the VPN off to look yours up. Some VPNs also block devices from coming in.") }
    if ($State.Why) { & $add @('', "  NOTE: $($State.Why).") }
    if ($Public -and $State.Outside -and [RomNet]::IsPublic($State.Outside) -and $Public -ne $State.Outside -and -not $net.Vpn) { & $add @('', "  NOTE: the router says $($State.Outside), websites see $Public. Your provider may be sharing addresses: then a port can't be opened.") }
    & $add @('', 'OPEN THE PORT ON YOUR ROUTER',
        "  1. In a browser, open http://$(if ($net.Router) { $net.Router } else { 'ROUTER' }) and log in. The name and password are often on a sticker on the router.",
        '  2. Give this computer a fixed address, so the rule keeps working: look for "DHCP reservation", "Address reservation" or',
        "     `"Static lease`", pick $($net.Name) and keep $me.",
        '  3. Look for "Port forwarding", "Virtual server" or "NAT" (often under Advanced, Firewall or Security). Add a rule:',
        "       Name              $([RomNet]::Name)", '       Protocol          TCP', "       External port     $Port", "       Internal address  $me", "       Internal port     $Port",
        '  4. Save. Some routers restart. Never put this computer in the "DMZ": that opens every port.',
        '', "LET IT THROUGH THIS COMPUTER'S FIREWALL",
        '  Windows asks about rclone the first time you host: allow it. If you missed that, in PowerShell as administrator:',
        "    New-NetFirewallRule -DisplayName `"$([RomNet]::Name)`" -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow",
        '', 'TRY IT',
        "  1. Keep hosting on. Use a device that is NOT on your network, such as a laptop on your phone's hotspot. From home it may fail", '     even when it works from outside.',
        "  2. There, add this computer as a server: $(if ($out) { $out } else { 'your public address' }), port $Port, `"It is a ROM tools host`".",
        '     Paired already: press Test. Not yet: press Pair a device here and Pair... there.',
        "  3. Compare the fingerprint with the one shown on this computer.$(if ($PasswordText) { " $PasswordText" })",
        '', 'IF YOUR ADDRESS CHANGES',
        '  Many providers change it now and then. Free "dynamic DNS" services (many routers have one built in) give it a name that', '  follows along; use that name on your devices.',
        '', 'NO PORT CAN BE OPENED, OR YOU WOULD RATHER NOT',
        '  A private VPN between your own devices works without opening anything, and is safer: nobody else can even try to log in.',
        '  Install Tailscale (tailscale.com) or WireGuard on this computer and your devices, and add this computer by its VPN address.',
        '  (With Tailscale they count as outside your network, so they are asked for the internet password too.)',
        '  Mobile and satellite connections often share one address between customers; then this is the way.')
    $l -join "`n"
}
