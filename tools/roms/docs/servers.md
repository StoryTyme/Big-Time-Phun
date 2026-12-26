[Guide](../README.md) › **Your own servers, and hosting**

# Your own servers, and hosting

Keep your own devices in step: a NAS or handheld over SFTP, or one of your computers as the server.

**On this page:** [Your own servers (SFTP)](#your-own-servers-sftp) · [Hosting your collection](#hosting-your-collection) · [Hosting over the internet](#hosting-over-the-internet) · [Hosting without a window](#hosting-without-a-window)

## Your own servers (SFTP)

Keep a copy of your collection on **your own** server, NAS, other computer or
handheld (any SFTP server: a Linux box or NAS, a handheld running an SSH
server, Windows' own OpenSSH Server): send it what's new, and pull from it what
this computer is missing.
This is for your own copies only: the tools are not for sharing games with
other people.

The copying is done by [rclone](https://rclone.org) (free, for Windows, macOS
and Linux). Press **Get rclone** in the window, or run `remote get-rclone`: it
downloads the current rclone from rclone.org into your own folder and checks it
against rclone's published checksums. An rclone you installed yourself is used
too. Your own rclone setup is never read or changed.

In the window: the **Servers** tab. **Add...** a remote (a name,
the server, its SSH port, your user, the folder there, how you log in, and
optionally which systems), press **Test**, then **Push now**.

**How a push works.** It asks the server what it already has, system by
system. Games it doesn't have are sent into their system folders, already
cleaned up and named by your rules (they come from your collection). Games it
has are listed as **already on the server** and left as they are, even if the copy there
differs (it says so). **A push never deletes or overwrites anything on the
server**: removing games there is something you do on the server yourself.
`--plan` / `-Plan` (**Plan push**) shows what would be sent.

**Mirror** (on purpose only). **Mirror...** (`--mirror` / `-Mirror`) also
deletes on the server the games your collection no longer has, in the systems
pushed. It is never saved with a remote and never runs by itself. It lists every
file it would delete, and deletes only after you give your **mirror password**,
which you set once with **Mirror password...** (`remote mirror-password` /
`Sync-Remote.ps1 MirrorPassword`). Only a salted hash of it is kept (in
`mirror-password.json` in your own folder), and changing it needs the old one.
With no mirror password set, Mirror deletes nothing. Mirror with plan only lists.

The mirror password guards against **deleting by accident from this computer**.
It is not security for the server: it is set and checked here, and the server
doesn't know it. Anyone who can log in to the server and change files there can
also delete them, with these tools on another computer or with any other
program. To prevent that, limit what the account may do on the server itself.

**Logging in.**

- **An SSH key (recommended)**: there is then no password to type. How to make one is below.
- **ssh-agent**: the keys your agent holds.
- **A password**: asked once while the window is open, or at each command-line
  run (`ROM_SFTP_PASSWORD_<NAME>` or `ROM_SFTP_PASSWORD` for scripts). It is
  never saved, and it is masked in the logs. Use a password only on your home
  network; over the internet, use a key (a ROM tools host also asks for its [internet password](#hosting-your-collection)).

**Making a key.** **Key help...** (on the **Servers** tab and next to the key
box) walks through it. **Make a key for me** (`remote make-key` /
`Sync-Remote.ps1 MakeKey`) makes `romtools_ed25519` and `romtools_ed25519.pub`
in your `.ssh` folder (an existing one is kept, never overwritten), with no
passphrase, so nothing is asked when it logs in. The file without `.pub` is your
private key: it stays on your computer. **Copy public key** puts the one line
to add on the server on the clipboard. Then add it on the server, for the user
you log in as:

- **Easiest, for a remote you can log into with its password**: **Send my key
  to a server...** (`remote send-key NAME` / `Sync-Remote.ps1 SendKey NAME`).
  It logs in with the password once more and adds your key to
  `~/.ssh/authorized_keys` there, unless it is already in it. The old file is
  kept as `authorized_keys.romtools-bak`, and the new line is labelled
  `romtools: <remote name> from <this computer>, <date>`, so you can see later
  which device it is. Then it logs in with the key, and if that works, switches
  the remote to it. If not, the remote keeps its password and you are told why.
  No other approval is needed: you proved the account is yours with its
  password.
- **Linux, a NAS, macOS, or a handheld with SSH turned on** (muOS, Knulli,
  ROCKNIX, Batocera...): from macOS or Linux,
  `ssh-copy-id -i ~/.ssh/romtools_ed25519.pub USER@SERVER`; from Windows
  (PowerShell):
  ```powershell
  type "$env:USERPROFILE\.ssh\romtools_ed25519.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
  ```
  Or paste the line at the end of `~/.ssh/authorized_keys` on the server. A NAS
  may need its SSH service (and user home folders) turned on first.
- **A Windows PC running OpenSSH Server**: paste the line into
  `C:\Users\USER\.ssh\authorized_keys`. For a user who is an administrator,
  Windows reads `C:\ProgramData\ssh\administrators_authorized_keys` instead;
  after pasting it there, run as administrator:
  `icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"`
  (see [Microsoft's guide](https://learn.microsoft.com/windows-server/administration/openssh/openssh_keymanagement)).

Then, in the remote, choose **SSH key file**, pick `romtools_ed25519` (the
file without `.pub`), and press **Test**.

**The server's key.** The first **Test** shows the server's key fingerprint.
Compare it with the server's own (on the server:
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`) and trust it. From then on
every connection checks it, and stops with a warning, sending nothing, if it
ever changes.

**A nickname.** Give a remote a **Nickname** ("Living room NAS") to see that in the
window and the messages. Commands take the name or the nickname.

**What a server doesn't have.** **Missing games...** asks the server what it has and
shows what it lacks, with a search and filters for system, type and where the game
can come from: **In your collection** (a push sends it), **Sent, waiting there** (a
ROM tools host has yet to add it), **In your sets** or **Get a copy first**. A server
that another copy of these tools fills also has missing-games lists of its own, and
those are included; for any other, you see what your collection has and it lacks.

**What a server doesn't have is the full list**: your rules don't shorten it.

**Pulling.** **Pull new games...** (`remote pull NAME` / `Sync-Remote.ps1 Pull NAME`)
fetches the games on the server that your collection is missing, as **this computer's own**
rules, regions and exceptions want them, and adds them like a build does: named, cleaned
up and in the right system folder. It asks first; **No** only lists what it would fetch
(`--plan` / `-Plan`).

**Choosing games yourself.** **Choose games...** (`remote games NAME`, then `remote pull NAME
--pick FILE` / `Sync-Remote.ps1 Games NAME` and `Pull NAME -Pick FILE`) shows everything the
server has, whatever your rules say, with a search and filters for system, genre, type and
what your rules think of each game. **Get ticked games** fetches those no matter what your
rules say, and puts them on your exceptions (`keep-titles.txt`, as `=Title`: only the game with
exactly that name), so later runs keep them.

**Which servers are online.** Each saved server on the Servers tab has a gem: green when it
answers, red and hollow when it doesn't, grey when it hasn't been looked at yet. The window
looks while that tab is open (every half minute for a ROM tools host, every five minutes for
another server) and only waits for the server's hello; it doesn't log in. While you are
connected, the line above the list says so, and how many other devices are there too.

**Connecting.** **Connect** opens a window of its own that stays connected without pushing
or pulling anything. On a [ROM tools host](#hosting-your-collection) it shows which of your
devices are connected and a **message board** they all share, where you can leave a message
for the server and your other devices. Put it wherever you like; closing it only
disconnects. (`remote connect NAME`, and `remote message NAME --text "..."` to leave just
one / `Sync-Remote.ps1 Connect NAME`, `Message NAME -Text "..."`.)

**A direct message** goes to one device: pick it beside **To:** (or double-click it in the list)
instead of Everyone. Only that device and yours show it. The server passes it on and keeps it in its
files with the others, but doesn't show it in its window or log unless it is one of the two. A device
that is away reads it when it comes back. (`remote message NAME --to DEVICE --text "..."` / `Message
NAME -To DEVICE -Text "..."`; `server` is the server itself; while connected at a terminal, `@DEVICE:
text`.) The server needs version 1.17.0 or newer: with an older one nothing is sent, as it would show
the message to everyone.

**Auto push**, off unless you tick it. While you are connected, tick **Auto push to ... when
a run ends** on the Servers tab or in the connected window. After a run it asks **Proceed with
auto push? Yes / No**, and sends nothing without a yes. On the command line, a remote saved
with `--auto-push` / `-AutoPush` is offered the same way at the end of an update;
`--push NAME` / `-Push NAME` pushes for that run without asking, and `--no-push` / `-NoPush`
skips it. Handhelds often have no checksum tools, so sizes and dates decide what changed,
and nothing is run on the server.

```sh
py romtools.py remote get-rclone
py romtools.py remote add nas --host 192.168.1.20 --user me --path /srv/roms --key ~/.ssh/id_ed25519 --auto-push
py romtools.py remote test nas
py romtools.py remote push nas --only NES,SNES --plan
py romtools.py remote mirror-password
py romtools.py remote push nas --mirror
py romtools.py remote pull nas --plan
py romtools.py remote connect pc
py romtools.py update --push nas
```
```powershell
.\Sync-Remote.ps1 GetRclone
.\Sync-Remote.ps1 Add nas -HostName 192.168.1.20 -User me -Path /srv/roms -Key $HOME\.ssh\id_ed25519 -AutoPush
.\Sync-Remote.ps1 Test nas                 # shows the key fingerprint; -Trust once you have checked it
.\Sync-Remote.ps1 Push nas -Only NES,SNES -Plan
.\Sync-Remote.ps1 Push nas -Mirror -Plan    # what a mirror would delete
.\Sync-Remote.ps1 Pull nas -Plan            # what your collection is missing and your rules want
.\Sync-Remote.ps1 Connect pc                # until Ctrl+C; type to leave a message
.\Sync-Remote.ps1 List
```

## Hosting your collection

Another computer of yours can be the server: no NAS and no SSH server to set
up. It hosts its collection, and your other devices read it and send it new
games. For your own copies and your own devices only.

In the window: **Servers** tab, **Start hosting**. Then press **Host my collection...** to
pair your devices, or set a home password. That box shows the address, the key fingerprint, who connected and what arrived. Hosting is off
until you start it, goes on when you close the box, and stops when the main
window closes. It needs rclone (**Get rclone** on the same tab).
If Windows asks whether rclone may use the network, allow private networks.

**Which collection.** The target folder of the Collection tab, unless you pick another
folder at **Collection to host** (`--target` / `-Target`). That one is only for hosting, so you
can host your finished collection while runs, pushes and pulls on this computer work on
another. Games your devices send go into the hosted one. It can't be changed while hosting is on.

**What devices can do.** They read the collection; they can't change or overwrite anything
in it, and can't delete from it without the delete password. What they send lands in an
arrivals folder next to the collection first. The host then adds each game it is **missing**,
the way a build would: checked, renamed, cleaned up and in the right system folder. A game it
doesn't take is rejected, and the device is told why.

**What devices may send to your collection** is up to the host. This only concerns games sent *to* you: what a
device copies *from* you follows that device's own rules, not yours. The ticks in the box
(`host accept` / `Host-Collection.ps1 Accept`) are followed at once by a running host.

- **Refuse all pushes** (off; set in the Python version only for now): devices can copy games from your collection, and send or
  delete nothing. For a collection shared with computers other people use, such as the kids'. The host itself turns every
  push away, whatever the other computer is set to, and a mirror too, even with the right delete password. Pulls, the
  message board and the lists of missing games keep working. Games that were still waiting in the arrivals folder stay
  there until you untick it. In a terminal: `host accept --pushes off` (and `--pushes on`).
- **Accept only games from the regions I ticked** (on): a game from a region that isn't ticked on the
  host's Regions tab is rejected. Off takes any region.
- **Reject games I already have in another version or region** (on): with the USA Super
  Mario Bros. 3 there, the Japanese one is turned away. Off keeps both, side by side.
- **Also check them against my Rules tab** (off): hacks, prototypes, genres and the rest of the Rules
  tab. Off, those rules only shape the host's own builds.

**Your devices at a glance.** While hosting is on, the bottom of the Servers tab shows a gem
for each of your devices: green while its **Connect** window is open, red and hollow when it
isn't. A device that only pushes or pulls stays red. Click the row for the message board,
which lists them all; the settings box has the same gems beside the devices with a key.

**Message board...** shows the devices that are connected now and the messages they and the
host leave for each other. The last 500 are kept, so a device also sees what was
written while it was away. Beside **To:** you can pick one device instead of Everyone
(`host message --to DEVICE --text "..."` / `Message -To DEVICE -Text "..."`).

**Who can log in.**

- **A device with a key**, on your own network. **Pair a device...** lets one in (below), or
  **Add device...** takes its public key by hand (on the device: **Servers**
  tab, **Key help...**, **Copy public key**). **Revoke** takes it away and cuts
  its open connection.
- **The home password**: any of your devices, on your own network only. Only a
  salted hash of it is kept, and ten wrong tries from an address block it for ten
  minutes. **Remove password** turns it off.
- **From outside your network**, a device needs its key **and the internet password** (on by default;
  asking for it is Python only for now). Set it with **Set password...** (`host internet-password`); until then
  nobody gets in from outside. So a lost device, or a copied key, opens nothing from the internet. The device asks
  you for it each time it connects, or once while its **Connect** window is open. It is never saved or sent, only
  proof of it, and ten wrong tries block that device for ten minutes.
  - To let a key in on its own, untick **Devices outside my network need the internet password too**
    (`host internet-password --required off`). Pushes that run unattended from outside need that.
  - Both ends need version 1.21.0 or newer. A PowerShell host lets nobody in from outside while this is on
    (`Host-Collection.ps1 InternetPassword -Required Off` turns it off), and a PowerShell device can't give the password.

**Pairing a device.** No password and no copying of keys:

1. On the host: **Pair a device...** shows a code. It works once, for ten minutes.
2. On the device: **Servers** tab, **Add...** the host's address, tick **It is a
   ROM tools host**, save it, then press **Pair...** Compare the host's fingerprint with
   the one it shows, and type the code.
3. The host shows the device's name, its address, whether that is your own network, and
   its key fingerprint. If the device shows the same one, press **Let it in**.

Only the device's public key is sent, and the code alone lets nobody in: you do, on
the host. Ten wrong codes end the pairing. Closing the box does too.

**Deleting.** Off until you set a **delete password** on the host. A device that
mirrors (**Mirror...**, or `push --mirror`) is then asked for it, wherever that device
is. The host itself checks it: the password is never sent, only proof of it, and ten
wrong tries block that device for ten minutes. It must differ from the home password.
The host moves the games to a trash folder next to the collection
(`Curated ROMs trash\<date> <device>`), where they stay until you delete them; to undo,
move them back. A later run on the host can add a deleted game again if it is still
in its sets.

**On the other device.** On the **Servers** tab, add a remote with the
host's address and tick **It is a ROM tools host** (the port becomes 2022; no user
or folder is needed). Then press **Pair...**; no test is needed first. (On your own network
**Test** works too, with the home password.) Either way, compare the fingerprint with
the one the host shows. Then **Push now** sends what the host doesn't have.

**From outside your home**: see [Hosting over the internet](#hosting-over-the-internet).

```sh
py romtools.py host start
py romtools.py host pair
py romtools.py host password
py romtools.py host delete-password
py romtools.py host internet-password
py romtools.py host internet
py romtools.py host add-key Laptop laptop.pub
py romtools.py host revoke Laptop
py romtools.py host accept --other-versions on
py romtools.py host accept --pushes off        # devices may only copy from here
py romtools.py host message --text "New games are in"
py romtools.py remote add pc --host 192.168.1.20 --tools-host
py romtools.py remote pair pc
```
```powershell
.\Host-Collection.ps1 Start                # until Ctrl+C
.\Host-Collection.ps1 Pair                 # in a second window, while it hosts
.\Host-Collection.ps1 Password             # or a home password
.\Host-Collection.ps1 DeletePassword       # only if devices may delete
.\Host-Collection.ps1 AddKey Laptop -Key D:\laptop.pub
.\Host-Collection.ps1 Revoke Laptop
.\Host-Collection.ps1 Accept -OtherVersions On    # keep other versions too
.\Host-Collection.ps1 Message -Text "New games are in"
.\Sync-Remote.ps1 Add pc -HostName 192.168.1.20 -ToolsHost             # on the other device
.\Sync-Remote.ps1 Pair pc
```

## Hosting over the internet

Python only for now. Your devices can reach your collection from anywhere, once your router lets
them through to the host.

1. **Set an internet password** in **Host my collection...** From outside, a device needs it besides
   its key. Pair your devices at home first if you can. From outside it works too (**Pair...**),
   as long as somebody at the host gives you the code and approves the device.
2. Press **Internet...** there and tick **Open the port on my router while I host**. Many routers can be asked to
   (UPnP or NAT-PMP). The port is closed again when hosting stops, and by itself within the hour if
   the computer is cut off, unless your router doesn't know time limits. Only the host's own port is opened.
3. On the device, use the public address shown there. Try it from a network that isn't yours,
   such as your phone's hotspot.

If your router can't be set up like that, the window says why, and lists **the steps to do it by hand** with your
own details filled in: this computer's address, the router's, the port, and the firewall. It also notices a
second router, a VPN, and providers that share one address between customers (then no port can be opened).
**Look up my public address** asks the website api.ipify.org, only when you press it.

In a terminal: `host internet` (the steps), `host internet --look-up`, `host internet --open on` / `off`.

**Safer still: a private VPN** between your own devices, such as Tailscale or WireGuard. It needs no open port, and
nobody else can even try to log in. Add the host by its VPN address. With Tailscale, devices count as outside
your network, so they give the internet password too.

## Hosting without a window

For a home server, a NAS or a small PC with no screen. Everything the window does for hosting has a command, and
Python needs no window toolkit (`tkinter`) for it. In `tools/roms/python`, on the server, as the user that will host:

```sh
python3 romtools.py remote get-rclone                              # once: rclone does the serving
python3 romtools.py host start --target "/srv/Curated ROMs"        # try it; Ctrl+C stops it
python3 romtools.py host pair                                      # in a second terminal: shows a code for a new device
python3 romtools.py host approve                                   # let that device in, once it has used the code
```

`ssh-keygen` (package `openssh-client`) is needed once. Then set what you want:

```sh
python3 romtools.py host internet-password        # needed for devices outside your network
python3 romtools.py host delete-password          # only if devices may delete
python3 romtools.py host accept --other-versions on --my-rules off
python3 romtools.py host internet --open on       # open the port on the router while hosting
python3 romtools.py host list                     # passwords set, devices let in
```

A running host follows these at once, no restart needed. For scripts, the passwords can come from
`ROM_HOST_INTERNET_PASSWORD_NEW`, `ROM_HOST_DELETE_PASSWORD_NEW` and `ROM_HOST_PASSWORD_NEW` instead.

**Starting with the computer.** This prints a ready-made setup with your paths filled in, and changes nothing itself:

```sh
python3 romtools.py host service --target "/srv/Curated ROMs"
```

- **Linux**: a systemd service. It starts again by itself when something fails, for example when the
  drive with the collection isn't there yet.
- **macOS**: a launchd service.
- **Windows**: a Task Scheduler task that runs with nobody logged in. The collection must be on a drive of
  that computer, not a network drive.

Good to know:

- The service must run as the user whose settings, devices and passwords it uses: they are in that user's own folder
  (see [Your own files](getting-started.md#your-own-files)).
- That user needs to be able to write next to the collection: what devices send waits in a folder beside it.
- To build or update the collection there too, run `python3 romtools.py update --help`, by hand or from cron.
- The Linux and macOS setups are written to those systems' rules but were not run on them yet. Please report
  anything that doesn't work.

---

← [Devices](devices.md) · [Guide](../README.md) · [Systems](systems.md) →
