[Guide](../README.md) › **Servers and hosting**

# Servers and hosting

Sync the collection with an SFTP server, or host it on one computer for others to connect to.

**On this page:** [SFTP servers](#sftp-servers) · [Hosting your collection](#hosting-your-collection) · [Hosting over the internet](#hosting-over-the-internet) · [Hosting without a window](#hosting-without-a-window)

<a name="your-own-servers-sftp"></a>

## SFTP servers

Push new games to any SFTP server, and pull the ones this computer is missing: a NAS,
a Linux box, a handheld running an SSH server, or Windows' own OpenSSH Server.

The copying is done by [rclone](https://rclone.org) (free, for Windows, macOS
and Linux). The `-windows` and `-linux` downloads bring it. With any other, press **Get rclone** in the window, or run `remote get-rclone`: it
downloads the current rclone from rclone.org into your own folder and checks it
against rclone's published checksums. An rclone you installed yourself is used
too. Your own rclone setup is never read or changed.

For a handheld, [Find handhelds...](devices.md#find-handhelds) fills all of this in.

In the window: the **Servers** tab. **Add...** a remote (a name,
the server, its SSH port, your user, the folder there, how you log in, and
optionally which systems), press **Test**, then **Push now**.

**How a push works.** It asks the server what it already has, system by
system. Games it doesn't have are sent into their system folders, already
cleaned up and named by your rules (they come from your collection). Games it
has are listed as **already on the server** and left as they are, even if the copy there
differs (it says so). **A push never deletes or overwrites anything on the
server**: removing games there is something you do on the server yourself.
`--plan` (**Preview push**) shows what would be sent.

**Mirror** (on purpose only). **Mirror...** (`--mirror`) also
deletes on the server the games your collection no longer has, in the systems
pushed. It is never saved with a remote and never runs by itself. It lists every
file it would delete, and deletes only after you give your **mirror password**,
which you set once with **Mirror password...** in the server's **Edit...** (`remote mirror-password`). Only a salted hash of it is kept (in
`mirror-password.json` in your own folder), and changing it needs the old one.
With no mirror password set, Mirror deletes nothing. A preview only lists.

The mirror password guards against **deleting by accident from this computer**.
It is not security for the server: it is set and checked here, and the server
doesn't know it. Anyone who can log in to the server and change files there can
also delete them, with these tools on another computer or with any other
program. To prevent that, limit what the account may do on the server itself.

**Logging in.**

- **An SSH key (recommended)**: there is then no password to type. How to make one is below.
- **ssh-agent**: the keys your agent holds.
- **A password**: asked once, until you disconnect from that server or close the program, or at each command-line
  run (`ROM_SFTP_PASSWORD_<NAME>` or `ROM_SFTP_PASSWORD` for scripts). It is
  never saved, and it is masked in the logs. Use a password only on your home
  network; over the internet, use a key (a ROM tools host also asks for its [internet password](#hosting-your-collection), unless that is turned off there).

**Making a key.** **Key help...** (in the server's **Add...** or **Edit...** window, next to the key
box) walks through it. **Make a key for me** (`remote make-key`) makes `romtools_ed25519` and `romtools_ed25519.pub`
in your `.ssh` folder (an existing one is kept, never overwritten), with no
passphrase, so nothing is asked when it logs in. The file without `.pub` is your
private key: it stays on your computer. **Copy public key** puts the one line
to add on the server on the clipboard. Then add it on the server, for the user
you log in as:

- **Send my key to a server...** (`remote send-key NAME`), for a remote you log into with a password.
  It is an advanced option: see
  [Sending your key safely](#sending-your-key-safely) first. It logs in with
  the password once more and puts your key's line in `~/.ssh/authorized_keys`
  there. The old file is kept as `authorized_keys.romtools-bak`, and the line
  is labelled `romtools: <remote name> from <this computer>, <date>`, so you
  can see later which computer it is. Then it logs in with the key, and if that
  works, switches the remote to it. If not, the file is put back as it was, the
  remote keeps its password, and you are told why.
- **Linux, a NAS, macOS, or a handheld with SSH turned on** (muOS, Knulli,
  ROCKNIX, Batocera...): from macOS or Linux,
  `ssh-copy-id -i ~/.ssh/romtools_ed25519.pub USER@SERVER`; from Windows
  (PowerShell):
  ```powershell
  type "$env:USERPROFILE\.ssh\romtools_ed25519.pub" | ssh USER@SERVER "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
  ```
  Or paste the line at the end of `~/.ssh/authorized_keys` on the server. A NAS
  may need its SSH service (and user home folders) turned on first. Advised:
  put `restrict,command="internal-sftp"` and a space in front of that line, so
  the key can only transfer files (`restrict,command="internal-sftp -R"` to
  only read them).
- **A Windows PC running OpenSSH Server**: paste the line into
  `C:\Users\USER\.ssh\authorized_keys`. For a user who is an administrator,
  Windows reads `C:\ProgramData\ssh\administrators_authorized_keys` instead;
  after pasting it there, run as administrator:
  `icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"`
  (see [Microsoft's guide](https://learn.microsoft.com/windows-server/administration/openssh/openssh_keymanagement)).

Then, in the remote, choose **SSH key file**, pick `romtools_ed25519` (the
file without `.pub`), and press **Test**.

### Sending your key safely

**Send my key** gives this computer a login on the server. The first time you
use it, the window shows these notes; **Safety notes...** opens them again.

It is meant for a NAS, a Linux server or a handheld. For a computer that hosts
with these tools, use **Pair...** instead: you approve each client on the host,
and it only ever reaches the games. An ordinary server asks nobody: the
account's password is the approval, and the key works right away.

What the tools do for you:

- The key is limited to file transfer: no command line, no programs, no tunnels
  to other computers.
- It is **pull only** unless you choose **Pull and push** (`--allow-push` /
  `--allow-push`): the server then refuses every change made with it. Send the
  key again to change this. It always asks for the password.
- If the server can't limit a key this way (it needs OpenSSH 7.2 or newer), the
  key is taken out again.

What that can't do:

- The key can read every file that account can read, not only your games.
- With pull and push it can also change or delete those files, even the one that
  holds its limits. Somebody with a copy of the key could lift them.
- The key has no passphrase: whoever copies the file from your computer can use
  it.

To be safe:

- Use an account on the server that is only for this and only reaches the games
  folder; never an administrator.
- Choose pull only when you don't push to that server.
- A server you can reach from the internet should turn down passwords and take
  only keys. **Send my key** can't get in there then: send it from your home
  network if passwords still work there, or add the key by hand, as above.
- Changing the account's password does not stop a key. After a leaked password,
  or when a computer is lost or sold, delete its line from
  `.ssh/authorized_keys` on the server.
- A key sent with version 1.22.0 or older has no limits. Send it again to
  replace it with a limited one.

**The server's key.** The first **Test** shows the server's key fingerprint.
Compare it with the server's own (on the server:
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`) and trust it. From then on
every connection checks it, and stops with a warning, sending nothing, if it
ever changes.

**A nickname.** Give a remote a **Nickname** ("Living room NAS") to see that in the
window and the messages. Commands take the name or the nickname.

**What a server doesn't have.** **Missing on server...** (your own list is **Missing here...**, beside it) asks the server what it has and
shows what it lacks, with a search and filters for system, type and where the game
can come from: **In your collection** (a push sends it), **Sent, waiting there** (a
ROM tools host has yet to add it), **In your folders** or **Get a copy first**. A server
that another copy of these tools fills also has missing-games lists of its own, and
those are included; for any other, you see what your collection has and it lacks.

**What a server doesn't have is the full list**: your rules don't shorten it.

**Pulling.** **Pull new games...** (`remote pull NAME`)
fetches the games on the server that your collection is missing, as **this computer's own**
rules, regions and always-keep list want them, and adds them like a build does: named, cleaned
up and in the right system folder. The window fetches for the systems ticked on its Collection tab (of
those, the server's own, if you saved it for some systems only), and asks first, naming the systems,
regions and rules it goes by; **Only show what would be fetched** just lists it (`--plan`). On the command
line: `--only NES,SNES`. From a ROM tools host, small games come 16 at a time and big ones 4; a push goes the same way.

<a id="other-folder-names"></a>
**Other folder names.** A server or handheld that isn't laid out like your collection works too. A system's own folder name is looked for first (`Game Boy`), then the usual ones: `gb`, `sfc`, `genesis`,
`psx` and all the names that the handhelds, front ends and game sets these tools know have for it. They can be in the folder you saved for that server, or in a `roms` folder there. The log says which folder was
taken for which system. In such folders:

- Only files that can be games count, not saves, pictures or BIOS files.
- Arcade games stay there: nothing in such a folder tells a good set from a bad one. They need a folder laid out like your collection.
- A game the databases don't know by its name is not fetched by itself: pick it with **Choose games...** below.
- Folder names that say too little (`atari`, `nintendo`) aren't used.

**Pulling by genre.** Press **Choose...** beside **Genres** in that window (or in **Pull from all...**), and tick the genres you like: a
pull then only fetches games of those. Your rules, regions and systems still count, so a kind of game your Rules tab leaves out
isn't fetched either. A game can have several genres, and one of them ticked is enough. **Unknown** is for games whose
genre isn't known. The choice is kept until you close the program. (`remote pull NAME --genre "Puzzle,Role-playing"`.) The genres are: Action, Adventure, Beat 'em up, Board and card, Educational, Fighting, Hacks, Horror, Music, Party, Pinball, Platform,
Puzzle, Quiz, Racing, Role-playing, Shooter, Simulation, Sports, Strategy, Visual novel, Other and Unknown.

**Choosing games yourself.** **Choose games...** (`remote games NAME`, then `remote pull NAME
--pick FILE`) shows everything the
server has, whatever your rules say, with a search and filters for system, region, genre, type and
what your rules think of each game. Click a heading to sort by it: **Region** puts your own regions
first, in your order. **Get ticked games** fetches those no matter what your
rules say, and puts them on your always-keep list (`keep-titles.txt`, as `=Title`: only the game with
exactly that name), so later runs keep them.

**Which servers are online.** Each saved server on the Servers tab has one short line: a gem, its name, and what it is doing
(*hosting now*, *online*, *connected to you, not hosting*, *no answer*). Press the arrow before its name, or double-click the line, to
see its address, login and systems; press it again to hide them. A right click copies the address.

The gem is green when the server
answers, red and hollow when it doesn't, grey when it hasn't been looked at yet. It is amber when the server isn't hosting, but is connected
to *your* computer or has its ROM Utilities open (only while you are hosting yourself: that is how yours knows). The window
looks while that tab is open (every half minute for a ROM tools host, every five minutes for
another server) and only waits for the server's hello; it doesn't log in. A ROM tools host that is
acting Boffo (hosting) right now gets a pair of shades. While you are
connected, the line above the list says so, and how many other clients are there too.

**Connecting.** **Connect** opens a window of its own that stays connected without pushing
or pulling anything. On a [ROM tools host](#hosting-your-collection) it shows which
clients are connected and a **message board** they all share, where you can leave a message
for the host and the other clients. Put it wherever you like; closing it only
disconnects. (`remote connect NAME`, and `remote message NAME --text "..."` to leave just
one.)

**Versions.** A host shows its version of these tools after its name, such as `Attic v2.3.0`, wherever you pick one: the list of servers,
**Push to all...**, **Pull from all...** and **All boards**. It is the version it had when this computer last tested, connected, pushed or pulled, so
a new server has none until then. The clients on a board show theirs too, with **(older)** or **(newer)** when it differs from the host's, and
the host keeps the last known one of each under **How to act Boffo...** (`remote list`, `host list`). A client with 2.2.1 or older shows as
**(old version)**: it doesn't tell. Only devices that may log in can see any of this.

**Longer messages and logs.** A message can have 4,000 letters and several lines: **Enter** sends it, **Shift+Enter** starts a new
line. Near the limit a counter shows how much room is left, and a message that is too long isn't sent, so nothing is ever cut off
without you knowing. For more, use **Send log...**: it sends the log of your last run, or another file you choose, along with a
message. Click the log in the message to read, copy or save it. Of a big log only the end is sent (500 KB), and your own user folder is written as
`~`. Who gets the message gets the log: everyone on the board, or only the client you picked beside **To:**. The host keeps the last 30
logs. In a terminal: `remote message NAME --log last` (or a file), and `--save-log ID` to save one. Both sides need version 2.1.0 or newer;
an older host takes 1,000 letters and no logs.

**Direct messages in their own window.** *Direct...* lists the other computers on the board; pick one for a window with only the messages between it and this
computer, and a box to answer in. A double click on a direct message opens it too. You can move, resize and close it: a new message between the two, sent or received,
opens it again. They stay on the board as well. Prefer no windows opening by themselves? Untick **Open a window for new direct messages** (Settings tab, or under
*Direct...*): the button then shows how many are waiting.

Each thread, two computers on one server's board, has a colour of its own, also in *All boards* and in the lists of devices. Messages for everyone have a gold name.

**Computers that host for each other.** When you are a client of a computer that is also a client of yours, the windows treat the two connections as one: it is
listed once, it shows as connected whichever of you connected, and your direct messages are one thread, sent over the connection there is. The computers know
each other by their keys, not by their names. Both need version 2.7.0 or newer.

**One window.** When this computer hosts and is connected to a server too, both boards are in the same window, each with its own tab:
**Message board...** and **Connect** bring that window to the front. Closing it disconnects; hosting goes on.

**All boards.** The last tab of that window shows the message boards of all your servers in one
list, by time, each message with its board's name in front; your own board is there too while this
computer hosts. **Connect to all** (there, and on the Servers tab) connects to every ROM tools host
this computer is paired with. One that is off is tried again until it answers. On the left are the
servers with their devices. To write, pick the board beside **To:**, or click a message to answer on
its board (a direct message is answered to that device only). Messages are only shown together: each stays on its own server,
so no device sees one from a server it isn't connected to. **Disconnect all**, or closing the last
window with the boards, ends these connections.

**A direct message** (shown in violet) goes to one client: pick it beside **To:** (or double-click it in the list)
instead of Everyone. Only that client and yours show it. The server passes it on and keeps it in its
files with the others, but doesn't show it in its window or log unless it is one of the two. A client
that is away reads it when it comes back. (`remote message NAME --to DEVICE --text "..."`; `server` is the server itself; while connected at a terminal, `@DEVICE:
text`.) The server needs version 1.17.0 or newer: with an older one nothing is sent, as it would show
the message to everyone.

**Push to all, pull from all.** **Push to all...** sends every server you tick the games it doesn't
have yet; **Pull from all...** fetches the games you are missing, by your rules, from every server you
tick. They work through the servers one after the other (unless you [split the pull](#split-a-pull-between-servers)), so a game that came from the first is not
fetched again from the next. The list shows which are ready; one that is off, or not paired or
tested yet, is skipped, and so is a host that refuses pushes from this computer. If one has
trouble the others still go on, and the log ends with a line for each. Nothing is
deleted: **Mirror...** stays one server at a time. (`remote push --all`, `remote pull --all`, with
`--plan`, `--only`, `--genre` for a pull, and `--except NAME` to leave one out.)

**Try all servers**, at the top of both lists, ticks every server that is ready, or none.

### Split a pull between servers

> **Experimental**, and off until you tick it. If it runs into trouble, the pull goes on the usual way.

<p align="center">
<img src="img/pieces-dark.svg" alt="Experimental: three computers that have the same big game each send a piece of it. Your PC puts the pieces together and checks the result.">
<br><sub>Any computer with these tools can be the one that downloads.</sub>
</p>

When several of your servers have the same games, they can all send at once. Tick **Download from several servers** (experimental) on the Servers
tab, and every pull looks which of your other servers have the games you are getting. Then it fetches different games from each at the same time.
It is one choice for every pull: the small lightning bolt beside each button that pulls is the same switch, and lights up when it is on.
(`--split` with any `remote pull`.) It is greyed out until two servers are saved.

With it or without, games you pick in **What should I get next?**, your wish list or the list of missing games come from as many servers as it
takes: *Pull 12 from 2 servers*. Without the bolt, one server after the other. (`remote pull --all --pick FILE`.)

**When it helps.** When your servers' connections are the slow part: a slow upload line, a NAS on Wi-Fi, a small computer. If your own
internet connection is already full, more servers can't make it faster. In our test, 114 MB from three servers limited to 4, 6 and
10 MB/s took 12 seconds, against 34 seconds from the first one alone. The log ends with how much came from each server, and how fast.

**How it works.**

- Most games come whole, from one server. A fast server takes more of them, a slow one fewer.
- **A big game (256 MB or more) comes in pieces from several servers at once**, as long as their zips are exactly alike. Zips made with these tools
  on the same kind of computer nearly always are; when they are not, the game comes whole and the log says so. The finished zip is tested
  before it is added, and fetched whole if a piece was wrong. If a server drops out, the others fetch the rest of its piece.
- Only the exact same version counts: the same game, region and revision, as each server's own report names it. On a server without a report,
  such as a NAS, the name and size have to match.
- A game that came from another server than the one you picked is tested before it is added.
- Any server you saved can help: a ROM tools host, a NAS or another SFTP server. It needs nothing new.
- A pull of less than 64 MB is not split: asking the other servers would take longer than it saves.

**Which servers help.** The ones that are on and ready. A server that is off, isn't paired or tested yet, or needs a password you haven't given
since you opened the program stays out, and the log says why. In **Pull from all...** only the servers you tick take part.

**When something goes wrong.** A server that stops answering is left out, and the others take over its games. What none of them could send is
fetched the usual way at the end. If the splitting itself fails, the pull says so and goes on as it would without it. Either way the log has the details:
please [send it to us](help.md) if you see that.

**Auto push**, off unless you tick it. While you are connected, tick **Auto push to ... when
a run ends** on the Servers tab or in the connected window. After a run it asks **Proceed with
auto push? Yes / No**, and sends nothing without a yes. On the command line, a remote saved
with `--auto-push` is offered the same way at the end of an update;
`--push NAME` pushes for that run without asking, and `--no-push`
skips it. Handhelds often have no checksum tools, so sizes and dates decide what changed,
and nothing is run on the server.

```sh
py romtools.py remote get-rclone
py romtools.py remote add nas --host 192.168.1.20 --user me --path /srv/roms --key ~/.ssh/id_ed25519 --auto-push
py romtools.py remote test nas                 # shows the key fingerprint; --trust once you have checked it
py romtools.py remote push nas --only NES,SNES --plan
py romtools.py remote mirror-password
py romtools.py remote push nas --mirror        # lists what it deletes, and asks for the mirror password
py romtools.py remote pull nas --plan          # what your collection is missing and your rules want
py romtools.py remote pull nas --genre "Puzzle,Role-playing"
py romtools.py remote connect pc               # until Ctrl+C; type to leave a message
py romtools.py update --push nas
```

## Hosting your collection

One computer is the **host**: it serves its collection over SFTP, with no NAS or SSH server to set
up. **Clients** are the computers that connect to it. They pull games from the host and push
new ones to it.

In the window: **Servers** tab, **Act Boffo (start hosting)**. Then press **How to act Boffo...** to
pair clients, or set a home password. That box shows the address, the key fingerprint, who connected and what arrived. Hosting is off
until you start it, goes on when you close the box, and stops when the main
window closes. It needs rclone, which the `-windows` and `-linux` downloads bring (else **Get rclone** on the same tab).
If Windows asks whether rclone may use the network, allow private networks.

**Which collection.** Your own, as on the Collection tab, unless you pick another
folder at **Collection to host** (`--target`). That one is only for hosting, so you
can host your finished collection while runs, pushes and pulls on this computer work on
another. Games clients send go into the hosted one. It can't be changed while hosting is on.

**What clients can do.** They read the collection; they can't change or overwrite anything
in it, and can't delete from it without the delete password. What they send lands in an
arrivals folder next to the collection first (made when a client sends something, and taken away once it is empty). The host then adds each game it is **missing**,
the way a build would: checked, renamed, cleaned up and in the right system folder. A game it
doesn't take is rejected, and the client is told why.

**What clients may send to your collection** is up to the host. This only concerns games sent *to* you: what a
client copies *from* you follows that client's own rules, not yours. The ticks in the box
(`host accept`) are followed at once by a running host.

- **Refuse all pushes** (off): clients can copy games from your collection, and send or
  delete nothing. For pull-only clients: useful for shared computers and environments. The host itself turns every
  push away, whatever the other computer is set to, and a mirror too, even with the right delete password. Pulls, the
  message board and the lists of missing games keep working. Games that were still waiting in the arrivals folder stay
  there until you untick it. In a terminal: `host accept --pushes off` (and `--pushes on`).
  For **one client** only, pick it under **Devices with a key** and press **Pull only** (`host pull-only NAME`, and
  `--remove` to let it push again); the others can go on pushing. Somebody who knows the home password can still log in with
  that instead of the client's key, so keep it to yourself or remove it.
- **Accept only games from the regions I ticked** (on): a game from a region that isn't ticked on the
  host's Regions tab is rejected. Off takes any region.
- **Reject games I already have in another version or region** (on): with the USA Super
  Mario Bros. 3 there, the Japanese one is turned away. Off keeps both, side by side.
- **Also check them against my Rules tab** (off): hacks, prototypes, genres and the rest of the Rules
  tab. Off, those rules only shape the host's own builds.

**Clients at a glance.** While hosting is on, the bottom of the Servers tab shows a gem
for each client: green while its **Connect** window is open, amber and half lit when it isn't connected but its ROM Utilities
is open, red and hollow when neither is so. Click the row for the message board,
which lists them all; the settings box has the same gems beside the clients that have a key.
A crown instead of a gem is a computer with a [full trophy case](window.md#how-boffo-are-you).

For the amber gem, an open window says hello about once a minute to the hosts it is paired with (both need 2.16.0 or newer). It uses its key,
never asks for a password, and leaves out a host that wants the internet password from there. Rather not? Untick **Tell my hosts when it is
open** on the Settings tab. Nobody is ever disconnected for being idle.

**Name** is what this computer is called on the message boards and when it asks to be paired. Without one, it goes by its Windows or Linux name. You can change
it at any time, also while hosting; the messages it left go along. (`romtools host name NAME`)

**Message board...** shows the clients that are connected now and the messages they and the
host leave for each other. The last 500 are kept, so a client also sees what was
written while it was away. Beside **To:** you can pick one client instead of Everyone
(`host message --to DEVICE --text "..."`).

**Who can log in.**

- **A client with a key**, on the local network. **Pair a device...** lets one in (below), or
  **Add device...** takes its public key by hand (on the client: **Servers**
  tab, **Add...**, **Key help...**, **Copy public key**). **Kick** disconnects a client now and turns it away for five minutes; it keeps its key and can
  then connect again (`host kick NAME`). **Revoke** takes the key away and cuts
  its open connection.
- **The home password**: for any client, on the local network only. Only a
  salted hash of it is kept, and ten wrong tries from an address block it for ten
  minutes. **Remove password** turns it off.
- **From outside your network**: nobody, until you tick **Let devices in from the internet too**
  (`host internet --allow on`). While it is off, the host refuses every login and pairing from outside, even with the
  right key and password, and doesn't open the port on your router. It is off unless you had set up internet hosting
  with an older version. A client then needs its key **and the internet password** (on by default). Set it with **Set password...** (`host internet-password`); until then
  nobody gets in from outside. So a lost laptop, or a copied key, opens nothing from the internet. The client asks
  you for it once, and again only after you disconnect from that host, close the program, or the host refuses it. It is never saved or sent, only
  proof of it, and ten wrong tries block that client for ten minutes. An address outside your network that keeps trying to log in
  without a key you let in is blocked after ten tries, until it has been quiet for ten minutes. Clients you
  let in are never blocked by that, also not from the same address, and nobody is ever disconnected for being connected long.
  - To let a key in on its own, untick **Devices outside my network need the internet password too**
    (`host internet-password --required off`). Pushes that run unattended from outside need that.
  - Both ends need version 1.21.0 or newer.

**Pairing a client.** No password and no copying of keys:

1. On the host: **Pair a device...** shows a code. You have ten minutes to use it, and it lets in one client.
2. On the client: **Servers** tab, **Add...** the host's address, tick **Is it
   Boffo?**, save it, then press **Pair...** Compare the host's fingerprint with
   the one it shows, and type the code.
3. The host shows the client's name, its address, whether that is the local network, and
   its key fingerprint. If the client shows the same one, press **Let it in**.

That's it: the client stays paired, with no time limit. It connects by itself from then on, without a code, until you **Revoke** it.

Only the client's public key is sent, and the code alone lets nobody in: you do, on
the host. Ten wrong codes end the pairing. Closing the box does too.

### Vouch: let a client in from elsewhere

Pairing needs somebody at the host. **Vouch** doesn't: a computer you trust lets new ones in, at one host or at all of them, from where it is.
Handy for hosts without a screen, or miles away. It is for your own computers and devices. All of them need version 2.17.0 or newer.

1. **Once, on each host:** in **How to act Boffo...**, pick the computer you trust in the list, press **May vouch...**
   and tick the first line (`host vouch NAME`). A small key beside its gem shows that it may. It has to be paired with that host already.
2. **On that computer:** **Servers** tab, **Vouch...** Tick the hosts, give the new computer a name, and press **Make a code**.
3. **On the new computer:** **Vouch...** there too. At the bottom, type the address of *one* of those hosts and the code, and press **Knock**.
   (Or add the host as usual and type the code after **Pair...**)
4. **Back on the computer you trust:** a window says who is at the door, with its key fingerprint. If the new computer shows the same one, press
   **Let them in**. Tick **Pull only** first if it should only copy games from those hosts, and send or delete nothing.

The new computer is now paired with every host you ticked, and has them all among its servers. A host that is off at that moment is told
as soon as it can be reached, while the code lasts and the window that made it is open.

Good to know:

- **A code works once, within 24 hours**, and you can take it back. That is no limit on the connection: who was let in stays until you **Revoke** it on the host.
- **The code alone lets nobody in.** If two computers use the same code, you are told, and neither can be let in with it.
- **Ten wrong codes** from one address block that address for ten minutes.
- **No fingerprint to compare for the host**: the code itself proves to the new computer that it reached the right one.
- **From outside a host's network** the new computer still has to give that host's internet password, and a host for its own network only stays so.
- **A new computer can't vouch in turn**, unless you allow it on the host. If the one you trust is pull only there, those it vouches for are too.
- **Pull only** at the door needs 2.18.0 on the hosts and on the computer you trust. If a host is older, you are told, and nobody is let in yet. On the host you can change it later.
- **The host's list says who vouched** for whom. When you revoke a computer that vouched for others, you are asked whether those go too.
- **Another address for the new computer?** One like 192.168.1.20 only works at home. **Address for it...** gives it the one from the internet.

Whoever uses the computer you trust can let others in, so allow it for one or two, not for all.

```sh
py romtools.py host vouch Laptop               # on each host, once (--remove: no more)
py romtools.py vouch make pc attic             # on Laptop: a code for these two; then it waits, and asks you
py romtools.py vouch use 192.168.1.20 K7QM-3XWP-9RTA    # on the new computer
py romtools.py vouch list                      # on Laptop: how it stands (also: vouch yes, no, cancel)
py romtools.py vouch yes --pull-only           # it may copy games from there, and nothing else
```

### Link two hosts, from a third computer

You have two hosts that don't know each other, and a computer that both of them trust. From that computer you can **link** them: each gets the other
among its servers, and may copy games from it. Nobody has to be at either host, and no code is needed. Both hosts and the computer need version 2.29.0 or newer.

1. **Once, on each of the two hosts:** in **How to act Boffo...**, pick the computer you trust, press **May vouch...** and tick both lines. The second one,
   **May add servers here**, is off until you tick it (`host add-servers NAME`).
2. **On that computer:** **Servers** tab, **Vouch...**, **Link two hosts...** Tick the two and press **Link them**.

Good to know:

- **Nothing is copied by itself.** The link only makes it possible to pull, both ways. Neither can push to the other, or delete anything there.
- **You can allow more later.** To let the other host push too: on the host that gets the games, **How to act Boffo...**, pick the other one and press **Pull only**, which
  turns that limit off (`host pull-only NAME --remove`). Each host decides this for itself, so for both ways do it on both. It can't be done from the third computer.
- **Nothing of yours is changed.** If a host has the other one among its servers already, that stays as it is. If another key is remembered for that address,
  nothing is linked and you are told.
- **You see whether they reach each other.** An address like 192.168.1.20 only works at home: for a host somewhere else, **Address for it...** gives the one from the internet.
- **From outside its network** a host still wants its internet password. Type that once at the other host.
- **Take back** undoes both halves: each goes off the list of the other, and can't log in there any more. A host that is off at that moment follows when it is back, while
  the window on your computer is open.

```sh
py romtools.py host vouch Laptop               # on both hosts, once
py romtools.py host add-servers Laptop         # on both hosts, once (--remove: no more)
py romtools.py vouch link pc attic             # on Laptop
py romtools.py vouch links                     # how they stand
py romtools.py vouch unlink pc attic           # take it back
```

**Deleting.** Off until you set a **delete password** on the host. A client that
mirrors (**Mirror...**, or `push --mirror`) is then asked for it, wherever that client
is. The host itself checks it: the password is never sent, only proof of it, and ten
wrong tries block that client for ten minutes. It must differ from the home password.
The host moves the games to a trash folder next to the collection
(`Curated ROMs trash\<date> <device>`), where they stay until you delete them; to undo,
move them back. A later run on the host can add a deleted game again if it is still
in its sets.

**On the client.** On the **Servers** tab, add a remote with the
host's address and tick **Is it Boffo?**, which means that it runs these tools and hosts its collection (the port becomes 2022; no user
or folder is needed). Then press **Pair...**; no test is needed first. (On the local network
**Test** works too, with the home password.) Either way, compare the fingerprint with
the one the host shows. Then **Push now** sends what the host doesn't have.

**From outside your home**: see [Hosting over the internet](#hosting-over-the-internet).

```sh
py romtools.py host start              # until Ctrl+C
py romtools.py host pair               # in a second window, while it hosts
py romtools.py host password           # or a home password
py romtools.py host delete-password    # only if clients may delete
py romtools.py host internet-password
py romtools.py host internet
py romtools.py host add-key Laptop laptop.pub
py romtools.py host revoke Laptop
py romtools.py host accept --other-versions on    # keep other versions too
py romtools.py host pull-only KidsPC            # this client may only copy from here
py romtools.py host accept --pushes off        # pull-only clients
py romtools.py host message --text "New games are in"
py romtools.py remote add pc --host 192.168.1.20 --tools-host   # on the client
py romtools.py remote pair pc
```

## Hosting over the internet

Clients can reach your collection from anywhere, once your router lets
them through to the host.

1. Press **How to act Boffo...**, tick **Let devices in from the internet too**, and choose an internet password when
   it asks. From outside, a client needs that password besides its key. The password is optional: once the box is ticked, untick
   **Devices outside my network need the internet password too** and a key is enough. Pair clients at home first if you can. From outside it works too (**Pair...**),
   as long as somebody at the host gives you the code and approves the client, or with [Vouch](#vouch-let-a-client-in-from-elsewhere).
2. Press **Internet...** there and tick **Open the port on my router while I host**. Many routers can be asked to
   (UPnP or NAT-PMP). The port is closed again when hosting stops, and by itself within the hour if
   the computer is cut off, unless your router doesn't know time limits. Only the host's own port is opened.
3. On the client, use the public address shown there. Try it from a network that isn't yours,
   such as your phone's hotspot.

If your router can't be set up like that, the window says why, and lists **the steps to do it by hand** with your
own details filled in: this computer's address, the router's, the port, and the firewall. It also notices a
second router, a VPN, and providers that share one address between customers (then no port can be opened).
**Look up my public address** asks the website api.ipify.org, only when you press it.

To go back to your own network only, untick it: open connections from outside end, and your password is kept for next time.

In a terminal: `host internet --allow on` / `off`, `host internet` (the steps), `host internet --look-up`, `host internet --open on` / `off`.

**Safer still: a private VPN** between host and clients, such as Tailscale or WireGuard. It needs no open port, and
nobody else can even try to log in. Add the host by its VPN address. With Tailscale, clients count as outside
your network: tick **Let devices in from the internet too**, and they give the internet password as well, unless you turned that off.

## Hosting without a window

For a home server, a NAS or a small PC with no screen. Everything the window does for hosting has a command, and
Python needs no window toolkit (`tkinter`) for it. In `tools/roms/python`, on the server, as the user that will host:

```sh
python3 romtools.py remote get-rclone                              # once: rclone does the serving
python3 romtools.py host start --target "/srv/Curated ROMs"        # try it; Ctrl+C stops it
python3 romtools.py host pair                                      # in a second terminal: shows a code for a new client
python3 romtools.py host approve                                   # let that client in, once it has used the code
python3 romtools.py host vouch Laptop                              # from now on Laptop can let new clients in, so nobody has to be here
```

`ssh-keygen` (package `openssh-client`) is needed once. Then set what you want:

```sh
python3 romtools.py host internet --allow on      # let clients in from outside your network
python3 romtools.py host internet-password        # needed for clients outside your network
python3 romtools.py host delete-password          # only if clients may delete
python3 romtools.py host accept --other-versions on --my-rules off
python3 romtools.py host internet --open on       # open the port on the router while hosting
python3 romtools.py host list                     # passwords set, paired clients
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

- The service must run as the user whose settings, clients and passwords it uses: they are in that user's own folder
  (see [Your own files](getting-started.md#your-own-files)).
- That user needs to be able to write next to the collection: what clients send waits in a folder beside it.
- To build or update the collection there too, run `python3 romtools.py update --help`, by hand or from cron.
- The Linux and macOS setups are written to those systems' rules but were not run on them yet. Please report
  anything that doesn't work.

---

← [Devices](devices.md) · [Guide](../README.md) · [Systems](systems.md) →
