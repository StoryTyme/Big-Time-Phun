[Guide](../README.md) › **The window**

# The window

What each tab does, and how to tick games in a list.

**On this page:** [The tabs](#the-tabs) · [Ticking games in a list](#ticking-games-in-a-list) · [A game's other names](#a-games-other-names)

## The tabs

Double-click `Start ROM Utilities.cmd` (Linux, macOS: `Start ROM Utilities.sh`), or the shortcut that **Add to desktop** on the **Settings** tab makes. As commands, in the `python` folder:

```sh
py romtools.py gui                     # Linux, macOS: "./Start ROM Utilities.sh", one folder up
py romtools.py gui --create-shortcut   # a desktop shortcut (Windows) or menu entry (Linux)
```

![The window, on the Collection tab](img/window.png)

| Rules | Devices | Servers |
|---|---|---|
| ![The Rules tab](img/rules.png) | ![The Devices tab](img/devices.png) | ![The Servers tab](img/servers.png) |

Background music (`assets\music.mp3`: "Famicom Connection" by Sabrepulse; swap
in any mp3 of that name) plays on a loop while the window is open. Rest the
mouse on the music button to see the track. **Music: on** (top right) turns it off, and the
window remembers that next time. On Windows it uses Windows' own player;
on macOS `afplay`, on Linux `ffplay`, `mpv`, `mpg123` or `cvlc` if one is
installed, else it stays quiet.

The Kid Chameleon poster (`assets\kc_1.jpg`; swap in any image of that name and the window takes its shape) is on the left, with the menu beside it. The tabs:

- **Collection**: *Folders to build from* (folders of games of any systems; sorted
  into `<first folder>\_rom-workspace` and remembered), with the folders of your
  `sources.txt` listed below them in grey (red: not there now; **Edit list...** opens it), *Your collection* (it tells you whether it found a collection
  there to add to, or will build a new one), *What a run does* (build, homebrew,
  cover art, missing lists) and the *Systems* to do. **⏪ Rewind...** [takes back a run](rewind.md) that went wrong.
  **What should I play?** and **What should I get?** [pick a game for you](#what-should-i-play-next).
- **Rules**: every `--drop-...` switch (rest the mouse on one for its command-line
  name), **Also delete them if they are in my collection already** (`--delete-left-out`, in red
  because it removes files; off by default; a red **?!** says when [Rewind couldn't bring them all back](rewind.md#the-red--box)) and the games to always keep (`--keep-title`).
  **Left-out games...** opens the [list window](#ticking-games-in-a-list) on the
  games left out for their kind, to pick what to keep.
- **Regions**: tick the regions you want; the ticked ones move to the top, where
  **Up** and **Down** order them. The first is preferred.
- **Add games**: how many games each system has and misses. Click a system to see [what is missing](#ticking-games-in-a-list) there; a little
  crown means nothing is. **Missing games...** opens the same [list window](#ticking-games-in-a-list) on a
  system's missing games. **Open as a spreadsheet...** opens the CSV itself.
  Below, for games you got (only for the systems ticked on the Collection tab; the *What a run does* boxes there don't matter
  here): your folder with games you got, **Add these games** (a quick run that only adds them; with **Swap in better versions of games I have** ticked, it also [replaces older or unknown copies](building.md#better-versions-of-games-you-have))
  and **Patch my games...**, which scans a
  patch, an archive or a folder of them and shows what it found, to tick and add
  (see [Adding ROM hacks](rom-hacks.md#adding-rom-hacks)), or [finds hacks for the games you have](rom-hacks.md#finding-hacks-for-your-games). **Cold storage...** packs games you got that are in your
  collection into a zip, 7z or [.boffo](building.md#the-boffo-file) ([how it works](building.md#archiving-to-cold-storage)), or [tidies up an archive](building.md#tidying-up-a-cold-storage) you have.
- **Devices**: copies your collection to a handheld's card or an emulator's
  folder (Onion, Pocket, MustardOS, BananaOS, AmberELEC, Knulli, Android, EmuDeck, RetroDECK, RetroArch, RetroPie, Batocera, or Generic and your saved
  [Generic profiles](devices.md#any-other-card-or-front-end-generic)), and
  [adds games from one](devices.md#adding-games-from-a-device) to your collection. **Preview export** shows what would be
  copied, **Export now** copies it without a full run, and a tick box does it at
  the end of every run. Your [saved devices](devices.md#saved-devices),
  **[Pick games...](devices.md#picking-the-games-for-a-device)**,
  **[Device rules...](devices.md#device-rules)** and
  **[Over Wi-Fi...](devices.md#exporting-over-wi-fi)** are here too.
- **Top games** (*needs internet*): a separate collection of
  only the best-rated games of each system, in a folder you don't mind having
  cleared and rebuilt. Type one number for all of them, or press **Per
  system...** for a number for each, next to its rated games and, from the last
  preview, how many were ranked and how many can be kept. **Leave out...** chooses what is never ranked
  (educational and casino games, homebrew...) and the vote minimum.
  **Rating keys...** explains the optional free keys (with links) and saves
  them. See [Top games](top-games.md#building-a-top-games-collection).
- **Servers**: push to, pull from and connect to SFTP servers, and host your
  collection for clients.
- **Settings**: **All folders...** (every folder these tools use in one window, with **Browse...** and **Open**; one that isn't there now is red),
  temporary folder, the main folder to build from, **Don't zip
  cartridge ROMs** (`--no-zip`), when to download the game databases again, the
  update question, and **Reset window settings...**, **Colours and lettering** (Chameleon, or the Original blue), **What's new...** and **Keep my settings with these tools
  (portable)**, for [a copy on a USB drive](getting-started.md#carrying-it-with-you). The Python window also has
  **Games worked on at once**, **Keep unpacked sets** and **Faster disc zips** (see
  [Faster builds](speed.md#faster-builds)).
- **Log**: the output of the run, with the exact command at the top. **Wrap lines** folds long
  lines in every log window; without it, scroll sideways with the bar at the bottom.

**The bar at the bottom** is for the whole run, not only for the step at hand. It only goes back, once, when it turns out to be far off. The tools remember how long each step took
for each system (`run-times.json` in [your own files](getting-started.md#your-own-files)), so from the second time on you also see about how long
is left. The first time it goes by a rough guess, and gives no time. For a job it knows nothing about yet, it slides back and forth.

**A pull or an export that worked ends with a little handheld** in the log, with the numbers on its screen. For a drawing of your own instead, put
a text file named `pull-art.txt` or `export-art.txt` in [your own files](getting-started.md#your-own-files). In the first, `{added}`, `{had}` and
`{refused}` become the numbers; in the second, `{copied}` and `{there}` (files) and `{games}` (all games the export looked after). Each
number ends where its closing brace is, so the rest of the line stays in place; put spaces before it to leave room for big ones.

The pencil button (**✎**, in the poster's bottom corner; or right-click the
poster) puts your own picture on that side of the window: **Choose a
picture...** takes a PNG, JPG, GIF, BMP or TIFF, fitted to the poster's space
with its own shape kept, so the menu never moves. A copy is kept as
`custom-picture.png` in [your own files](getting-started.md#your-own-files), so moving or
deleting the original doesn't matter. **Kid-Boffo's poster (default)** brings
the kid back. The window's icon is always the kid. The Windows and
Linux downloads read every usual format and fit it exactly. Other copies do so
with Pillow (`pip install pillow`); without it they read PNG and GIF (on Windows
also JPG and BMP), and fit them in whole steps.

While something runs, a bar and the line under the buttons show the elapsed
time, the step and what it is doing (for example `GBA: identified 400 of 946
files`). Anything that takes longer than about 10 seconds shows how far it is as well: unpacking,
packing, checking, copying, converting or downloading. It says "still working" if a step has been quiet for a while. Short waits (the wipe preview, the update check)
show a small Working window.

On the Collection, Rules and Regions tabs, **Preview** is a dry run, **Make it Boffo!** (run) does it (asking about updates first, once a day at most), **Stop**
stops it, **Wipe collection...** removes only what these scripts made in your collection
after showing you what would go; a tick box there also removes the scan workspaces.
The other tabs have their own buttons, and show **Stop** while something is running.
The Devices, Top games and Servers tabs have buttons of their own, so only **Stop** stays there. **Check for updates** (top right) shows
what's new, gets the newest version of the tools and opens the window again ([how that works](getting-started.md#versions-and-updates)). In a copy
made with git it uses git: if you aren't signed in to GitHub it asks whether to sign in (Git Credential Manager opens the sign-in)
or skip; other problems (no network, local changes) are explained and nothing
stops. Saying yes to the update question before a run goes through the same
steps. Your choices are saved in `gui-settings.json` in
[your own files](getting-started.md#your-own-files); **Reset window settings...** on the Settings tab
puts them all back to the defaults (keeping a copy).

## What should I play next?

**What should I play?**, on the Collection tab, picks a game from your own collection. Your cartridges roll by, and a flying saucer beams one up. Its box art shows beside it.

![A flying saucer beams a cartridge up from the shelf: R-Type](img/play-next.gif)

- **From** keeps it to one system. **Lean towards** has two settings: with *Best rated*, a game with better ratings comes up more often; with *Pure chance*, every game is as likely as any other.
- Not that one? **Beam me another**. The same game doesn't come back for a while.
- **Never this one** keeps a game from being suggested again. It stays in your collection. **Bring it back** undoes that, and so does `romtools next never --remove "part of its name"` later.
- **Open its folder** shows you the file.

## What should I get next?

**What should I get?**, on the Collection tab and on Add games, does the same with the games your collection is *missing*, in a claw machine. It needs your lists of missing games:
run with **List missing games** ticked once. Games you have in another version are left out.

![A claw machine takes three cartridges, and lists the games](img/get-next.gif)

- **Tick** a game to put it on your **wish list**. *In your folders* means one of the folders you build from has it: tick it in **Missing games...** and the next run adds it.
- **Wish list...** shows everything you want, to copy or take games off. It is only a list, so that you don't forget them: nothing is downloaded. **Ask my servers** shows which of your own servers has them, to pull them from there. A game goes off by itself once it is in your collection.
- **Ask my servers** asks each of your own [servers](servers.md#sftp-servers) what it has. When one has a game, the button changes to **Pull from** that server. It pulls the games you
  ticked, or all of them when none is ticked.
- Nothing is downloaded from the internet, and no game is looked for there.

In both windows the large button says **Skip** while things move. Untick **Sound** for silence (the music's own button makes no difference to it), and **Movement** to see the outcome right away. Ratings, years
and genres come from the [LaunchBox](https://gamesdb.launchbox-app.com) ratings that ship with the tools, so this works without internet. In a terminal: `romtools next play`, `next get` and `next wishes`.

## How Boffo are you?

**How Boffo are you?**, on the poster, opens your trophy case: 49 badges for what you did with the tools. Point at one to see what it is for, and
press **How to be Boffo** for the ones you don't have yet. Two of them are secret. A click on **At the door** or **Boffo Will Watcho** turns the bottom shelf.

![The trophy case](img/trophies.png)

- The button **sparkles** when there is something in the case you haven't seen. A new badge is also named at the bottom of the window or at the end of
  the log, with a short tune. Untick **Play a tune** in the case for silence. No window opens by itself.
- Badges for your collection are read from what is there, so one you built long ago counts. The others start counting from this version.
- The first four shelves (28 badges) fill the case. **A computer with a full case wears the crown** instead of a gem on every
  [message board](servers.md#hosting-your-collection), and wherever else servers and clients are listed. The bottom shelf is a bonus, on all its sides: **For show-offs**, **At the door** for
  [Vouch](servers.md#vouch-let-a-client-in-from-elsewhere), and **Boffo Will Watcho** for [what he takes in](building.md#boffo-will-watcho) while he is on.
- A full case is not the end of it. You will see.
- Each computer has a case of its own, in the `badges` folder in [your own files](getting-started.md#your-own-files). Nothing about it leaves
  that computer, except whether it wears the crown: your servers and clients are told that.

In a terminal: `romtools badges`.

## The little gold mug

At the right end of the bottom line. It opens a thank-you note with a link to [buy me a coffee](https://buymeacoffee.com/kid.boffo), if you feel like it.
It is not a payment for the software: that is 100 percent free and always will be, with no paywalls, and no special feature will ever
require a payment of any kind. Nothing opens by itself, and the mug is away while something runs.

## Ticking games in a list

Instead of editing the CSV files, the window can show a system's games as a
list to tick:

| Opened with | Shows | A tick means |
| --- | --- | --- |
| **On this device...** (Devices tab) | Every game for the device, on it or not, and those only there. | A left-out game is always sent to that device from then on. See [What is on a device](devices.md#what-is-on-a-device). |
| **Pick games...** (Devices tab) | The games in a system folder of your collection, the ones an export copies. | The game goes to the device when you export. See [Picking the games for a device](devices.md#picking-the-games-for-a-device). Click a game to see its box art. |
| **Missing games...** (on the Collection, Rules, Regions and Add games tabs; **Missing here...** on Servers) | The system's missing games (`_missing games.csv`). | The game is marked `X` in its **Manually Acquired** column, with today's date in **Marked on**. When its file is in a folder with games you got (or, with the tick box on the Add games tab, in the folders you build from), **Add these games** adds it. The **Where** column says whether your folders have it (*In your folders*) or you must find one (*Get a copy first*). After saving new ticks the window offers to run that straight away. |
| **Other versions...** (Rules tab) | Games in your folders that were left out for one you have by another name. | The game is kept beside the other one, and added the next time you add games. See [Keep both](building.md#keep-both). |
| **Find strays...** (Rules tab) | Files in your collection that may not belong there: a game you have twice, homebrew, test pictures. | **Move ticked out** moves it to a folder next to the collection. See [Strays](building.md#strays). |
| **Left-out games...** (Rules tab) | The games left out for their kind (board, puzzle, quiz, racing, learning, sports, multi-pack): the ones in your folders (from `_cleanup report.csv`) and the ones you don't have (`_missing games (skipped).csv`): the **You have it?** column says *In your folders* or *Get a copy first*. Other reasons (bad dumps, other versions, the `--drop-...` switches for hacks, unlicensed games and so on) are not listed: your always-keep list doesn't override them. A game on your always-keep list that you don't have yet stays listed (*on your always-keep list: get a copy to add it*), so you can untick it. Games no rule skips are in the Missing games list, not here. | The title goes into your always-keep list, the same as `--keep-title`, so it applies to every system. From the next run the game is kept: added to the folder if it is in your folders, listed as missing if not. Unticking takes the title back out. |

- **Search** narrows the list as you type, word by word, across the name,
  region, type and reason (`mario japan`), nearest first: `super c` puts
  Super C before Super Contra. One or two letters only count at the start of a
  word. Your ticks stay as they are while
  you search. The row you were on stays selected, and clearing the search
  (**x** or Esc) brings you back to it in the full list.
- **Genre** shows the games of one genre, in every list. A game can have several: a fan hack has its
  game's own and **Hacks**. Only genres that are in the list are offered. Lists of missing games never have
  **Hacks**: they come from the game databases, and those don't list fan hacks.
- The list of missing games also has the **year** and the **rating**, best first (click a heading to sort by it). Pick games in it and press **Add to wish list** to put them on your wish list (a star marks
  them; press it again to take them off), or **Ask my servers** to see which ones your own servers have. The button then pulls them.
  **Your regions**, at Region, leaves out games from the regions you didn't tick.
- The filters show one type (licensed, unlicensed, homebrew; or in your folders /
  missing) and ticked or unticked games. **Tick shown** / **Untick shown** act
  on what the search and filters show. Click a column heading to sort by it.
- Keys: Ctrl+F goes to the search box, Down or Enter from there into the list,
  Space ticks the selected rows.
- Nothing is written until you press **Save**. Switching system or closing
  with unsaved ticks asks first. If the file is open in a spreadsheet, close it
  there and save again.
- The always-keep list matches whole words in any name, so ticking a game called
  *Baseball* also keeps every other game with *Baseball* in its name. The
  window tells you when a tick does that. A game kept by a wider entry
  you wrote yourself shows ticked and greyed out; change that one in the file
  (**Always-keep list** on the Rules tab).

## A game's other names

Many games have another name in another country: *Lolo no Daibouken* in Japan is *Adventures of Lolo* in the USA.

- **Rest the mouse on a game** in a list, in [the Files window](#the-files-window) or on [the cover wall](#the-cover-wall), and a note says what else it is called, English names first.
- **A ≈ after a name** marks a game that has an English name elsewhere, but not here. Only the lists of games show it.
- **Search for any of the names**: *adventures of lolo* finds *Lolo no Daibouken*. That works in the lists of games, the Files window and on the cover wall.
- **Also called**, in what is known of a game, has the same names.

File names don't change: that is how the databases know your games. The other names come from those databases, which say what versions belong together. A game they have under one
name only, and most fan hacks and arcade games, have no note.

---

← [Getting started](getting-started.md) · [Guide](../README.md) · [Building and growing your collection](building.md) →

## The Files window

**Open folder**, **Open collection** and the other buttons that show a folder open this window.

- **The list on the left** has your collection, your other folders, the saved devices that are plugged in, folders you pinned, and your drives. It works like
  [the window to choose a folder](#choosing-a-folder-or-a-file), and so do the path at the top and **Find in this folder...**
- **Arcade games** have short file names, such as `mslug6.zip`, so their full title stands in front: *Metal Slug 6 (mslug6.zip)*. You can search for either, and the list goes by title.
- **The last column** depends on where you are:
  - In your collection: which of your devices have the game. Only devices that are plugged in now can be looked at, so not those over Wi-Fi.
  - On a card: whether the game is in your collection.
  - In your folder with games you got: whether the last run put it in your collection, and if not, why.
- **Below the list** is what is known of the game you picked: its box art, system, region, genre, year and rating, its name in the database, your devices that have it, the archive in
  your cold storage that has it, where it came from, and what is in the zip. You can select this text and copy it.
- **Cold storage** says *looking...* the first time, when all your archives are read. That can take a minute. After that, only archives that changed are read again.
- **A double click** opens a folder, or a file with the program your computer has for it. Programs and shortcuts are not started from here.
- **Open in Windows** (**Open in Finder** on a Mac) shows the same folder in your system's own window, with the same file picked.
- **Copy, move, rename and delete** what you picked with the buttons at the bottom, or press the right mouse button. Hold Ctrl or Shift to pick more than one. Ctrl+C, Ctrl+X, Ctrl+V, F2
  and Del work too. A line below the list says how far a copy is, and **Stop** ends it: nothing half-done is left behind.
- **In your collection**, Rewind keeps what you delete or replace, and remembers what you rename or move: **Rewind...** on the Collection tab takes it back. The box art goes along with its
  game. If Rewind has no room left, it goes to the Recycle Bin. While a run is going on, nothing in your collection can be changed here.
- **Elsewhere**, what you delete or replace goes to the Recycle Bin. A card, a stick and a network folder have none: you are told that it will be gone for good, and asked first.
- **When a name is there already**, you choose: keep both, replace, or skip.
- **Some things stay as they are**: whole drives, your collection as a whole and whole systems in it, the lists these tools need, and the folders of Windows and its programs.
- **Games put in your collection by hand** are not checked, renamed or listed. [Add games](building.md) does all that, so you are asked first.
- **F5** looks again. The window also does that by itself when you come back to it and something has changed.

## The cover wall

**Cover wall...** on the Collection tab shows your games by their box art. Nothing is downloaded, and no game is moved or deleted.

- **Shelves by system** and **Shelves by genre** are rows of boxes, as in a video shop. The arrow at the end of a shelf shows more of it, and so does the mouse wheel with Shift held down.
- **Press the label above a shelf** to see all of it as a wall of boxes. **Back to the shelves** or Esc takes you back.
- **Choose what you see** at the top: one system, one genre, the best rated first, the oldest first, or by name. **Find a game...** looks in the titles. **Size** makes the boxes bigger or
  smaller, and so does the mouse wheel with Ctrl held down.
- **Movement** makes the shelves and the wall glide instead of jump. It follows what Windows is set to (its animation effects), and turns itself off on a computer that is too slow for it. Tick or untick it as you like: the wall remembers that, its order and the size of the boxes.
- **Press a box** to read about the game: its region, genre, year, rating, and which of your devices that are plugged in have it. The arrow keys walk along the boxes.
- **Always keep**, beside what you read about a game, puts that title on your [always-keep list](building.md), so your rules never leave it out, whatever kind of game it is. Untick it to take it
  off again. It is grey when a wider name on your list keeps the game already (*Tetris* keeps every Tetris), and for hacks. **Wipe collection** still removes the game with the rest.
- **Always send to...** lists your saved devices. Tick one, and every export to it takes this game along, whatever its rules leave out. Is the system turned off for that device? Then you are
  asked whether to turn it on.
- **Press a box twice**, or press Enter, to take it off the shelf: a window with its box art, big, all that is known of the game, and a line for each of your devices that says whether it is on
  there. The two choices above are here too. **Next** and **Previous**, or the arrow keys, go along the shelf. **Put it back** or Esc closes it. You can [try the game out](#trying-a-game-out) from here too.
- **Show the file** opens its folder in [the Files window](#the-files-window).
- **Pick one for me** takes one of the boxes you see, most likely one that is rated well.
- **A cartridge with a name on it** is a game without box art. **Only with box art** leaves those out. **Get cover art** on the Collection tab fetches what can be found.

The first time takes a little longer, as the size of every picture is looked up. That is remembered.

### Trying a game out

The big window of a game (press its box twice) has three buttons for this. They use the emulator you already have: these tools have none with them.

- **Test this game** starts it right away, in a window of its own. Close that window when you have seen enough.
- **Does it start?** runs the first 15 seconds as fast as it goes, which often takes only a few seconds, and shows a picture of the screen in place of the box. It is made for hacks: you see right
  away whether your new patch gives a game that runs. It can't tell you whether the whole game works. An empty screen is said too; some games are just slow to begin, so look for yourself then.
- **With...** is what the game is played with. It lists the cores your RetroArch has for the system; a core is the part that plays one kind of system. **Another program...** takes any other emulator
  instead, for that system only. Such a program can be used to play, not for the check.

[RetroArch](https://www.retroarch.com/) is found by itself in the usual places, and from Steam, EmuDeck or Flatpak. Is yours elsewhere? Then press **Test this game** and show where it is. Has it nothing
for a system yet? The same button offers to get the core that suits it best: **Get it**. It comes from RetroArch's own server (buildbot.libretro.com) and goes in its folder for cores, just as when you get it
in RetroArch itself. It is their newest test build, and a few cores are free for your own use only, which the question says. The one from Steam gets its cores in Steam, and on Linux some come with your
system's packages: then it tells you where to look.

**Your own saves and settings are not touched.** The game is unpacked into the temporary folder, and RetroArch gets a copy of its settings there, so your keys and your controller work, while
everything it saves goes into that folder too. It is removed when the game is closed, so a save you make in a test is gone as well. Another program than RetroArch uses its own settings and saves, as it
always does.

Some systems need BIOS files, such as the PlayStation. Those come from the system folder of your RetroArch; these tools can't give you them. Arcade games are started from your collection as they are, so
the BIOS files they need must be in RetroArch's system folder, or beside the game.

## Choosing a folder or a file

Every **Browse...** opens the same window. What it does for you:

- **On the left** are the places you use most: your collection, the folder for games you got and the others the tools know, your saved devices, the folders you pinned, and your
  drives with the cards in them. **Pin** keeps the folder you are in on that list.
- **At the top** you see where you are. Press a part of it to go there, or press the empty space beside it (or Ctrl+L) to type or paste a folder.
- **Find...** shortens the list to what has those letters in its name.
- **Under the list** is what the tools make of the folder, such as that it holds a collection, and how much room is free.
- **Use this folder** takes the folder you are in. When you have picked one in the list, the button says **Use picked folder** and takes that one. A double click opens a folder.
- **When you choose a file**, only the kind that fits is shown. Tick **All files** to see the rest.
- **Windows' own...** (**System's own...** on Linux and a Mac) opens the window of your system instead, in the same folder.

It changes nothing on your disk, except when you press **New folder**.
