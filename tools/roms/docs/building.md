[Guide](../README.md) › **Building and growing your collection**

# Building and growing your collection

What is kept and what is left out, and every way to get games in.

**On this page:** [What counts as part of the collection](#what-counts-as-part-of-the-collection) · [Sorting any folder of games](#sorting-any-folder-of-games) · [Adding games you got](#adding-games-you-got) · [Importing from links](#importing-from-links) · [A golden set: unpack the big packs once](#a-golden-set-unpack-the-big-packs-once) · [How games are identified and named](#how-games-are-identified-and-named)

## What counts as part of the collection

Nothing is left out for its kind unless you ask. Build the collection your way,
one kind at a time, with the `--drop-...` switches below. They work in `clean-roms`,
`find-missing` and `free-homebrew` (`--drop-multipacks`: not `free-homebrew`).

| Option | Leaves out |
|---|---|
| `--drop-board` | Board, card and casino games: chess, mahjong, shogi, poker, pachinko, solitaire... |
| `--drop-puzzle` | Puzzle games: Tetris-style, sudoku, picross, crosswords... |
| `--drop-quiz` | Quiz and trivia games: Jeopardy!, Wheel of Fortune... |
| `--drop-racing` | Racing games. Kart and combat racers (Mario Kart, F-Zero, Biker Mice from Mars, Rock n' Roll Racing, Road Rash...) stay even then. |
| `--drop-educational` | Learning games. Art tools (Mario Paint, Art Alive...), Rex Ronan and Bronkie stay even then. |
| `--drop-sports` | Sports games, fishing and hunting included. Arcade, fantasy and character sports stay even then: Mario Tennis and Golf, NFL Blitz, NBA Jam, Mutant League, Speedball 2, Punch-Out!!, the Kunio-kun games, Captain Tsubasa, Backyard Sports and the like. |
| `--drop-hardware` | Games that need an accessory to play: a light gun (Zapper, Super Scope, Menacer), Power Pad or Family Trainer mat, R.O.B., microphone (Hey You, Pikachu!, karaoke), camera (EyeToy), buzzers (Buzz!), the Miracle Piano or a DS guitar grip. Found by the Lightgun Shooter genre and a list of titles. Light-gun games that also play with a controller (Operation Wolf, T2 - The Arcade Game, and Super Mario Bros. + Duck Hunt for Mario) stay. Paddle, driving-controller, tilt and solar-sensor games stay too: emulators stand in for those with the controls you have. |
| `--drop-multipacks` | Multi-game carts ("2 Games in 1 - A + B") when you have A and B on their own, and unlicensed or pirate N-in-1 multicarts ("52-in-1", "Super 11-In-1", and games split out of them, such as "PowerJoy 84-in-1 Split Game 07"). A dump No-Intro doesn't know counts when its name marks it pirate or unlicensed, or gives no region official carts were sold in. Official compilations ("The Atari Collection", "6-Pak") and homebrew ones stay. |
| `--drop-all` | All of the above. |

Always left out, whatever the switches: programs that are not games, such as
cheat cartridges (Game Genie, Action Replay), utilities and test carts (No-Intro
marks them `(Program)`; an older dump with the same title as one counts too), and
BIOS files. Put a title in your always-keep list (below) to keep one.

And to keep particular games whatever the switches:

| Option | What it does |
|---|---|
| `--keep-title "A","B"` | Games to always keep: they are never left out for their kind (including multi-packs and sports). Matched as whole words, case ignored, so `"Tetris"` also keeps Tetris 2. Each title is added to your always-keep list, so it applies to every later run of every script. |
| `--keep-title-file <path>` | Your always-keep list. One title per line, `#` for notes. Created on the first run; edit it by hand or with `--keep-title`. Default: `keep-titles.txt` in [your own files](getting-started.md#your-own-files). A path you give is remembered (user environment variable `ROM_KEEP_TITLES`). |

The genres come from the [libretro database](https://github.com/libretro/libretro-database), and those of disc games from the
[LaunchBox Games Database](https://gamesdb.launchbox-app.com) ([how](systems.md)).
To keep a game the rules would drop, use `--keep-title` (above).

### Keep both

You get one version of each game. Which ones are versions of each other is what the game databases say, and they go by where a game came from. So now and then two are filed as one game while there is more
to it:

- **Different games.** *Osu! Tatakae! Ouendan* and *Elite Beat Agents* share their rules, not their songs or stories. The tools know eight like that, and always keep both.
- **The same game with another look**, such as *Panel de Pon* and *Tetris Attack*. The tools know about 75. You get one of them, unless you tick **Also keep games that got a different look elsewhere** on
  the Rules tab (`keep-both --looks on`).
- **Only another name**, such as *Super Probotector* and *Contra III*. You get one of them.

To keep a particular game beside the other one, press **Other versions...** on the Rules tab. It lists the games in your folders that were left out for one you have by another name, the different looks
first. Tick the ones you want, press **Save**, and add games again. In the list of files that **Add games** found, pick such a game and press **Keep both**. Unticking a game later doesn't delete it from your
collection. On the command line: `keep-both --add "Panel de Pon (Japan)"`, with the name the game has in the database, and `--remove` to undo it. Your choices are in `keep-both.txt` in
[your own files](getting-started.md#your-own-files).

This is for cartridge systems and handhelds. Disc games are only versions of each other when they have the same title, so those with another name are kept anyway.

### Strays

No game database knows every file. What they don't know is judged by its name, and now and then something slips in that doesn't belong in a curated collection. **Find strays...** on the Rules tab looks
through the whole collection for such files and shows them in a list:

| What it is | What that means | Ticked? |
|---|---|---|
| Same game twice | The databases don't know this file, and a good copy of the same game is there. | Yes |
| Maybe the same game | The same, but look first: the other copy is from a region you like less, is a prototype, or has another name. | No |
| Homebrew | Made by fans, often long after the console was sold. | Only when your rules leave out homebrew |
| Not a game | Pictures, sound tests, diagnostic cartridges. | Yes |
| Changed by somebody | It has an intro or cheats added, and it is the only copy you have. | No |

**Move ticked out** moves the ticked ones to a folder next to your collection (`Curated ROMs to review`), sorted by kind and system, with a list of where everything was. Nothing is deleted: look through it,
and throw it away yourself when you are sure. [Rewind](rewind.md) puts all of it back. Files that only *you* have, and that nothing is odd about, are not on the list.

Names on your always-keep list are left alone. On the command line: `strays` only looks, `strays --move-all` also moves what is ticked, and `--type "Homebrew"` picks one kind.

Adding games goes by the same signs, so strays stay out from now on: a second copy of a game you have, pictures and tests, and homebrew when you leave that out. A Game Boy Advance game with leftovers of
another behind its end is recognised by the part that counts, and a release number in front of a name (*0031 - Konami Krazy Racers*) goes off it.

## Sorting any folder of games

```sh
py romtools.py sort-sources --path "E:\Old ROM dump" --plan   # which system is each file?
py romtools.py sort-sources --path "E:\Old ROM dump"          # build the workspace, record it as a game set
py romtools.py update --drop-all                              # build / update the collection from it
```

Files are identified by checksum (No-Intro and Redump), else by file type.
The workspace holds hard links, so it takes no space and your files stay put
(on a drive without hard links, such as exFAT, they are copied). Archives
mixing systems, zips holding many games, and ROM packs burned to an `.iso`
(folders of zipped games rather than a game disc) are unpacked into it. Bad dumps,
overdumps, trainers, sound rips and emulators in GoodTools sets are skipped.
Files in a GoodTools *NonGood* set (`NonGoodNES` and the like: the files
GoodTools could not identify, mostly unlabelled hacks, translations and pirate
carts) are kept only when No-Intro knows them by checksum.
The recorded folders are in `sources.txt` (personal); `--forget` removes them.

**Keep the workspace.** It holds your sorted games, including every game
unpacked from a multi-game pack, so making it again means sorting (and
unpacking) everything again: hours, for big packs. On NTFS most of it is hard
links that take no extra space, but moving it to another drive turns the links
into copies. Each sort leaves a `_READ ME.txt` in it saying what it is, and a
`_sources.txt` with a copy of its lines of your list of folders to build from.

**Moved it, or set up a fresh copy of the tools?** Your list of folders to build from still
points at the old place (or is gone), and the builds would quietly miss those
games (they warn about each folder not found). Record the workspace again in
seconds, without sorting anything:

```sh
py romtools.py sort-sources --path "F:\ROM dump" --reconnect
```

or pick the folder in *Folders to build from* and press **Reconnect**. It records the
workspace's system folders, and moves any other entries that pointed to the old
place of that folder (`C:\Downloads\ROM dump\Nintendo DS` becomes
`F:\ROM dump\Nintendo DS` when that exists).

**After the first sort, you don't need to keep the folder in *Folders to build from*.**
Each run with it there sorts it again, which for big packs takes hours. Its
workspace stays recorded, so the builds keep using it; add the folder back only
when its contents change.

<a id="adding-games-you-acquire"></a>

## Adding games you got

1. Put the game in your **folder with games you got** (default `Acquired ROMs` in your game
   sets folder, if you have one; choose another with `--acquired-path` or on the
   window's **Add games** tab, and it is remembered). The tools only read it, so
   make the folder yourself. Games can be anywhere in it, in any subfolders and
   under any names: the tools work out each game's system from the file itself.

   - **Cartridge games** are told by checksum, **discs** by what their first
     sectors say, so sorting them takes seconds, however big they are.
   - Games found this way are added only when the game databases know them. The
     log names the ones they don't.
   - **A folder named after a system** (`SNES`, `Super Nintendo`, `PSX`, `Sega
     Genesis`..., at any depth) holds that system's games. Those are also added
     when no database knows them (translations, homebrew, prototypes), by your
     rules. Use one for a disc of an unusual kind too.
     A game no database knows is left out when you have one with the same title (*Casino Kid 2* is your *Casino Kid II*). When the
     name is only partly the same, it is added, and the log says which game of yours it may be.
   - A **`.chd`** is told by the disc inside it. It has no checksum to compare, so outside a system's folder it is added only
     when its name is exactly the one in the database, such as `Gex (USA).chd`.
   - **A system you don't have yet** starts with the games found for it, if it is ticked and you have no sets listed for it. With sets
     listed, build it with a normal run first.
   - **Arcade games** (`Arcade`, `CPS1`, `CPS2`, `NeoGeo`, `FBNeo`, `MAME`... or loose zips) are told by the files in them, and the ones an
     emulator can use are added. See [Adding arcade sets](systems.md#adding-arcade-sets).
   - <a id="packs"></a>**Packs** are opened by themselves: an archive with archives in it, with games of several systems, or with several disc games. It is
     unpacked in the work folder, and what is in it is looked at like any other game; that can take minutes for a big one. Out of a pack only games the
     databases know are added (disc games also by their name, when the pack is in their system's folder), so hacks and bad copies in it stay out.
     The pack itself stays as it is, and is opened again only when there may be something to add. For cold storage it is done when every game of it is.
   - Floppy disk and tape images of computers (`.dsk`, `.d64`...) are not supported. They are counted and left where they are.
   - Choosing a system's own folder works as well.
   - Of a whole drive only the top is searched: choose a folder on it.

   `find-missing --list-acquired` shows what
   is there, by system, and adds nothing. **Add these games** in the window
   shows the same as a table and asks before it adds anything. Untick a system there to
   leave it out this time: nothing of it is added, packed away or deleted. Click its name
   for a list of its files, with what the last look at them found out.

   **More than one such folder** (another drive, a download folder) work too:
   repeat `--acquired-path`, or give one string separated by `;`. On the Add games tab,
   **Add folder...** adds one to the list. All of them are read; the first is
   where imported links go. A folder on a drive that
   isn't plugged in is skipped with a warning.
2. Press **Add these games** in the window, or run
   `py romtools.py update --drop-all --add-acquired` (only this, nothing else). Only
   the folder with games you got is read, not the folders you build from, so this takes seconds. Each
   game you have no version of is identified by checksum and named and copied
   with the same rules (`clean-roms` / `clean-discs --mode add
   --quick-add`). Its cover art is fetched and it comes off the list. Your
   files in that folder stay where they are.

   <a id="better-versions-of-games-you-have"></a>**Better versions of games you have**: when a
   file in it is a better version of a game in your collection, it takes that
   game's place. Better means what a full build would pick:

   - a copy the game database knows, over one it doesn't
   - the released game, over a prototype
   - a region higher in your region order
   - a newer revision
   - an English translation, over a game that is only in another language

   When you have several copies of it that no database knows, all of them make room.

   The old file isn't deleted: it moves to a folder next to your collection
   (`Curated ROMs replaced`), and is deleted there after 30 days; tick **Keep replaced versions for good** on the Settings tab to keep them all. The new file
   is made and checked before the old one is moved. Hacks, versions kept on
   purpose, and disc games with fewer discs than you have now are left alone. To add only new games, untick **Swap in better versions of games you
   have** on the Add games tab, or use `--no-swap`.
3. Optionally, put an `X` in a game's **Manually Acquired** column in
   `_missing games.csv` to say you're after it. **Marked on** records when. A
   marked game that isn't in the folder keeps its X and gets a warning;
   `--search-all-sources` (or the tick box on the Add games tab) also looks for it in
   the folders you build from, which is slow.

   A game can be on the list although you have one of that name: *Bomberman 64 (Japan)* is another game than *Bomberman 64 (USA)*. The
   column **Not the same as** then names the one you have, and so does the list in the window.

   That search also fills the list's **Where** column (cartridge systems), so
   you know which games you can add right away:

   - **In your folders**: a version of the game is in the folders you build from but not in the
     folder (you deleted it, or the build left that version out).
     Mark it X and run the search again to add it.
   - **Get a copy first**: none of your folders has it. Put a copy in your folder with games you got.

   The games found go in `_found games.csv` in the system folder. The tags
   stay as they are until the next search. The window's **Where** filter
   shows one kind at a time. Games already in the folder with games you got never need
   a tag, because they are added on every run.

**Only what changed**: a system is skipped when nothing changed since the last time: no new or changed files for it, the same rules, regions and
databases, and the same games in your collection. The log says so, with the date. Tick **Full scan** (or `--full-scan`) to look at every file again.
Files that can't be opened, such as unfinished downloads, are looked at and named each time.

### Boffo Will Watcho

Tick **Boffo Will Watcho** on the **Add games** tab, and he watches your Downloads folder while the tools are open. His eyes open beside the
tick, and at the bottom of the window on every tab. Download a game the way you always do, and it ends up in your collection:

1. He waits until the file is whole. Of an archive in parts he waits for every part, and says so at once when one can't be opened.
2. A game moves to your folder for games you got, in a folder of its system. A [pack](#packs) goes in a folder `Packs` there, and is opened when its games are added. A patch moves to your
   patches folder.
3. When no download has arrived or is still coming in for about a minute, the games are added, by your rules and regions, as **Add these games**
   does, but only what he moved: whatever else waits in that folder is for **Add these games**. A patch is used when it proves which of your games it was made for. Other patches wait in the patches folder for **Patch my games...**, and
   so do all of them while your rules leave out hacks.
4. A small note says what came of it, and which games you were missing. It goes away by itself. **Don't show this again** on it
   ends these notes: a line at the bottom of the window tells it then.

**Only what is surely a game moves:** one the databases know by its contents, or a kind of file only one system has. Your pictures, programs
and documents stay where they are, and so does an archive with a program in it. So does what was there before you ticked him, until you
choose **Look through my Downloads folder now**. Nothing is overwritten and nothing is deleted.

Click the eyes for:

- **What he did...**: every file he moved, newest first, and what he waits for or left alone. **Put back** moves a file to Downloads again.
  A game that was added stays in your collection: [Rewind](rewind.md) takes that back.
- **Look through my Downloads folder now**: for what is there already. He asks first.
- **Folders he watches...**: if your downloads arrive somewhere else, or in several places. See below.
- **Three ticks for his notes**: the one when he is done, the one about what came while the tools were closed, and the one that asks when he is off. Here you get back what you ended with **Don't show this
  again**.

Golden eyes need you: a download is broken, or a system has never been built. Click them to read it.

**Not ticked, he only asks.** After you open [a page with hacks](rom-hacks.md#patches-you-download) from the tools, he looks for half an hour and
shows a note when something comes. Tick **Do this for the next 30 minutes** on that note to have your answer count for everything
that comes in that time. You can change the number, and it is remembered.

#### Folders he watches

He starts with your Downloads folder. Add others with **Folders he watches...**, and choose for each what he does there:

- **Moves the games out**: the usual choice, and the folder stays tidy.
- **Copies them, leaves the originals**: for a folder where another program still needs the files. He reads an archive there from end to end before he takes it, so
  one that isn't whole yet waits. **Put back** takes the copy away again.

**New folders in them** count too, and everything inside. He waits until nothing in a new folder has changed for a minute. Folders that were there before you added the folder stay as they are, and so does
a folder with a program in it, or one with your collection in it.

**While the tools are closed** he sees nothing. When you open them he says what came since, and you choose: add it, keep it for later, or leave it there.

### Archiving to cold storage

Once the games you got are in your collection, you may not need the loose files any more.
**Cold storage... > Pack games I got...** on the **Add games** tab packs them, one zip, 7z or [.boffo](#the-boffo-file) for each system. The same window opens by itself
after **Add these games**, unless you untick **Ask this every time I add games**.

- **What goes in**: the files whose game is in your collection, other versions and repeats of it included. The rest stay in
  the folder, and the window says why; tick a box to pack those too.
- **A new archive or one you have**: files are added to it. What is in it is never replaced: a file whose name is taken
  there by a different file stays in your folder.
- **An archive that holds many games** goes in whole, once some of its games are in your collection and none still has to be added.
- **What isn't a game stays**: programs, notes, pictures. They are never packed and never deleted, also not with the box ticked.
- **One archive for each system**: your cold storage is one folder, with a folder for each year, one for each month, and in that an archive for each system:

  ```
  Cold-Storage
      Cold-Storage-2026
          2026-11
              SNES.7z
          2026-12
              Nintendo 64.7z
              SNES.7z                       this month's: added to until the month is over
          PlayStation.7z                    a whole year, when you wrap it up
  ```

  Adding a few SNES games only touches the SNES archive, and a damaged one costs you one system of one month. The folders are made by themselves.
  **Cold storage... > Choose the folder...** says where it all goes; without that it is beside your last archive, or beside your folder with games you got.
  Any other folder is fine too: type it, or press **Browse...**.
- **Everything in one archive?** That can be done too: press **One archive instead...**, or type a name that ends in *.zip*, *.7z* or *.boffo*.
- **Your archives from before version 2.26.0**, with all systems together, stay as they are and go on working. [Tidy them up](#tidying-up-a-cold-storage)
  into this month's folder to sort them by system.
- **One folder in the archive**: your games go in the `Acquired ROMs` folder that is there, also when you have several such folders,
  or yours is called something else. No `Acquired ROMs (2)` beside it.
- **Identical files once** (a tick box, on): a ROM that is there under several names is stored once. A list in the archive
  tells the other names.
- **The originals are deleted last**: every file is read back from the archive and compared first. If one doesn't match, or you press
  Stop, nothing is deleted. Untick the box to keep them.

**Which archive?** Both at their highest setting, in our own tests:

| Games | Size | Zip | 7z |
| --- | --- | --- | --- |
| 45 N64 games, each there 2 to 4 times | 2.1 GB | 76% | 32% |
| The same, identical files stored once | 2.1 GB | 29% | 25% |
| N64, each game once | 0.6 GB | 65% | 60% |
| Game Boy Advance | 0.5 GB | 51% | 44% |
| SNES | 0.2 GB | 59% | 53% |
| PlayStation discs | 1.3 GB | 69% | 60% |
| *Packing 2.1 GB of N64 games, identical files once* | | 3 s | 45 s |
| *Adding 50 MB to an archive of 2 GB* | | 0.1 s | 10 s |

The percentage is what is left. A zip gets new games at its end. **A 7z is written anew as a whole each time you add
to it**: with a big one that takes hours, and as much free space as the archive. Make a new 7z beside it, or use a zip.
A 7z needs [7-Zip](https://www.7-zip.org), and so does a [.boffo](#the-boffo-file), which is written anew in the same way; a zip needs nothing.

```sh
py romtools.py cold-storage --plan
py romtools.py cold-storage --archive "D:\Cold-Storage\Cold-Storage-2026\2026-12" --repeats-once --delete-originals
py romtools.py cold-storage --archive "D:\Cold storage\N64.zip" --repeats-once --delete-originals
```

**Add and archive in one go**: tick **Then pack them into cold storage** on the **Add games** tab, and **Add these games** does both,
without asking. The question before it starts names the folder. With **and delete the originals that are in it** ticked, they go once every
file has been read back from the archive. Files whose game isn't in your collection stay in the folder. If adding a game fails, nothing is archived.

```sh
py romtools.py update --add-acquired --then-archive --delete-originals
```

With `--only GB,GBA`, only the games of those systems are added, and only those are archived: the files of the others stay where they are.

### The .boffo file

The smallest cold storage there is here, made for disc games. It is optional: choose **Make it Boffo? (.boffo)** in the cold storage window, or give the
archive a name that ends in `.boffo`.

- **What it does**: a disc image is full of bytes that follow from the others: error correction, for scratched discs. They look like noise, so no
  packer can make them smaller. A .boffo leaves them out, and works them out again when you want the game back. Music tracks are written in a way
  that packs better too. The rest is an ordinary 7z.
- **Nothing is lost**: bytes are only left out where working them out gives exactly the same ones. Every image is put together again and compared
  before it is packed, and read back from the archive before an original is deleted.
- **What you gain**: in our test with nine real disc games, against the 7z or rar they came in: five for Dreamcast 18% smaller (from nothing to 25%), two for PlayStation 11%, two for Saturn 4%. Cartridge games gain nothing: a 7z does as well there.
- **Packed disc games are opened first**: a `Game.7z` with a disc image in it becomes a folder `Game` with the same files, where that makes it
  smaller. A list in the archive names them. The packed file itself is not kept.
- **It takes longer** than a 7z, and needs free space to work in: about as much as the disc games take unpacked.

**Of an archive you have already**: **Cold storage... > Make an archive Boffo...** Choose one or more zips or 7z files, or a whole cold storage folder. It tells
first whether it is worth it: only disc images get much smaller. The .boffo gets the same name and the same files, beside the old one. The old one is kept,
or deleted once every file has been read back, if you tick that. One that wouldn't get smaller is left as it is.

**Getting games out**: **Cold storage... > Get games out of a .boffo...** Type a part of a name, or leave it empty for all of them. The files come out
just as they were, each one checked, and nothing that is there is replaced.

```sh
py romtools.py cold-storage --archive "D:\Cold storage\Discs.boffo" --delete-originals
py romtools.py cold-storage --make-boffo "D:\Cold storage" --plan
py romtools.py cold-storage --unpack "D:\Cold storage\Discs.boffo" --to "D:\Games" --find "Crazy Taxi"
```

**Without these tools**: it is a 7z inside. Rename it to `.7z`, unpack it with 7-Zip, and run `python _boffo/unboffo.py` in that folder. The
unpacker is in every .boffo, needs nothing but Python, and tells at its top how the file is made. So your games never depend on us.

### Tidying up a cold storage

Does an old archive hold the same games many times over, in folders from everywhere? **Cold storage... > Tidy up an archive...**
makes one tidy archive of it, and of any others you want to merge in, such as your monthly ones.

- **Everything once**: a file goes only when its exact content is still there, loose or inside another archive that stays. Archives inside
  the archive are looked into as well. A list in the new archive tells where every file went.
- **A folder for each system**: a pack or a set that is all of one system stays together, under that system. The rest goes in `Other`.
  An outer folder with several systems in it keeps its name (`Hacks`), unless that says nothing (`stuff`, `New folder`).
- **What isn't a game goes in `Not games`**: *Emulators and programs*, *Manuals and pictures*, *Lists and notes*. Below that, each file keeps the path it had.
  This only happens when it is certain. These stay with the games: a program the tools don't know (it may be the game), BIOS files, saves, patches and hacks, sets, and the covers
  in a disc game's own folder. An emulator moves with all its files, or not at all: one with saves or games in its folder stays.
- **Leave out junk**, if you tick it: `Thumbs.db` and the like, links to web pages and temporary files. The list names each one. Nothing else is ever left out.
- **What stays whole**: disc games of several files, programs, arcade zips, and sets (folders named *Complete*, *1G1R*, *[95 ROMs]* and the like).
- **Checked before anything changes**: the new archive is read back in full before it takes the old one's place. The old one stays beside it, with
  *(before tidying up)* in its name, unless you tick the box to delete it. Press Stop, and your archives are as they were.

**Where it goes**: this month's folder is filled in, where each system gets an archive of its own; change it as you like. An archive that is there gets only
what it doesn't have yet, and what is in it stays as it is: files that look the same are taken out and compared byte for byte first. The name of a *.zip*, *.7z* or
*.boffo* puts everything in that one. Leave it empty, and the tidy one takes the old one's place. What you tidied up is kept, or deleted once all of it has
been read back. Good to know:

- A **zip** gets the new games at its end, which is quick. A **7z** or **.boffo** is written anew as a whole, so a big one takes long and needs that much free space.
- It doesn't look inside the zips and 7z files that are in the cold storage. A game that is only there in such a pack can end up in it twice.
  Tidying up the cold storage itself, once or twice a year, puts that right.

**Wrap up a year**: **Cold storage... > Wrap up a year...** puts the months of a year together: one archive for each system, in the folder of the year.
A game that came in twice is stored once. Archives of that year with all systems together are sorted first. The months stay, or go once everything has been read back: you choose.

**It can take long, and needs room**: the window says how much before it starts. Count on an hour for every 50 GB on a USB hard disk. It needs as much
free space as everything in the archive takes unpacked, and room for the new archive beside the old one. Do a big one overnight.

```sh
py romtools.py cold-storage --tidy --archive "D:\Cold storage\All.7z" --plan
py romtools.py cold-storage --tidy --archive "D:\Cold storage\All.7z" --leave-junk
py romtools.py cold-storage --tidy --archive "D:\Old mess.7z" --into "D:\Cold-Storage\Cold-Storage-2026\2026-12"
py romtools.py cold-storage --tidy --archive "D:\Old mess.7z" --into "D:\Cold storage\All.zip"
py romtools.py cold-storage --wrap-up "D:\Cold-Storage\Cold-Storage-2026"
py romtools.py cold-storage --tidy --archive "D:\Cold storage\All.7z" --merge "D:\Cold storage\Cold storage 2027-01-05.7z"
```

**Good habits** (also in the window, under **Good habits...**): a folder a month with an archive for each system, wrapped up once a year and then left alone; a second copy on another
drive; and disc games and arcade zips left as they are.

### Progress

A missing-games run tells how complete each system is: the licensed games from the
regions you ticked, for example *1,366 of 1,395 (97%), 29 missing*. Below it, on a line of
their own: unlicensed games, homebrew, and games that only came out in other regions.
Demos, prototypes, pirate carts and things that are no game (menu carts, competition
carts, consoles' built-in games) are not counted, whether you have them or not, and a homebrew
game with several versions counts once. What your rules leave out isn't counted as missing.
For discs, a game that was sold under another title in another country counts as
another game: the Redump database doesn't say that they are the same.

Every run adds a line to `_missing games history.csv` in each
system folder: these counts,
skipped, marked, and added since the last run. Games that leave the list
because you now have them go into `_acquired games.csv` with the date. The run
then says how far you've come, e.g. *+13 games since your first list on
2026-12-10; 2 this run; still to find: 3 marked X, the oldest since
2026-12-12*. The **Add games** tab shows the same for every system, so you can
pick up where you left off.

## Importing from links

```sh
py romtools.py import-links --url "https://example.com/game.zip" --plan   # see where it would go
py romtools.py import-links --url-file my-links.txt --drop-all
```

For files you have the right to download (your own backups, free homebrew). For
each link it downloads the file, unpacks it, identifies each ROM by checksum
(else by file type) and puts it in `<games you got>\<system>\Links <date>`. Your folder with games you got must already exist (it is never created).
Then it adds the new games to the curated folder with `clean-roms` (or
`clean-discs`), fetches their art and updates the missing list. Disc games stay
whole (a zip of the game, or a `.chd`/`.iso`/`.gdi`); a disc image whose system
can't be told needs `--only PS2`, `--only SAT`, `--only DC`, `--only PCECD`, `--only SCD`, `--only 3DO`, `--only NGCD` or `--only GC`. Files it can't place go to
`<games you got>\_unsorted`. Links already imported are skipped (log:
`reports\link-imports.csv`) unless you add `--force`. It takes the same rule
switches as `clean-roms`.

## A golden set: unpack the big packs once

Games often come as a few huge archives: a whole system in one 4 GB
`.7z`, a flash-cart "pack" of thousands of games, a multi-part `.rar`. They
are packed that way to be as small as possible to share, but they are slow
to work from. To read one game, the tools have to unpack the whole archive,
and they do that every time you build from it. On a USB hard drive, a first
build from a few hundred such packs can take hours.

The answer is to unpack them **once**, into a **golden set**: a full,
tidy collection of every game you have, one zip per game, that you build
everything else from.

### Making one

1. Keep your original packs where they are, as a fallback. You never need to
   touch them again unless you want to rebuild everything from scratch.
2. Build a collection of **everything**, with no category rules, to its own
   folder, ideally on a drive with room to spare:

   ```sh
   py romtools.py update --target "F:\Golden set" --scan "F:\ROM dump" --region-order USA,Japan,Europe --delete-left-out
   ```

   (or in the window: add the folder of packs under *Folders to build from* on the
   **Collection** tab, choose the folder for the golden set, leave every category on the Rules
   tab unticked, and press **Make it Boffo!**). You still get one version per game, in your
   region order, with clean names, box art and missing-games lists.
3. Let the first run take as long as it needs. It is the only slow one.
4. From then on, add new games through your [folder with games you got](#adding-games-you-got)
   (**Add these games**). That reads only the folder with games you got, so it
   takes seconds, and works through your missing-games lists.
5. Export to your devices from the golden set: in
   the window, with the golden set as your collection, use **Export now** on the
   **Devices** tab (`py romtools.py export --source "F:\Golden set"`). Choose what goes on each
   device with a [saved device](devices.md#saved-devices),
   **[Device rules...](devices.md#device-rules)** and
   **[Pick games...](devices.md#picking-the-games-for-a-device)**, so the golden set
   stays complete. For a smaller "best of" folder, build
   [top games](top-games.md#building-a-top-games-collection) from it.

Why it pays off:

- **No more unpacking.** One zip per game means a later build or export
  reads only the games it needs.
- **Small, quick updates.** New games go in a few at a time, not by
  rebuilding from the packs.
- **One source for every device.** Each device gets its own selection without
  you keeping several collections up to date.
- **Easy to back up**: one folder, already free of duplicates.

## How games are identified and named

- Games are identified by checksum, not by name, against the No-Intro
  parent/clone databases.
- Files stored under chip names (`.u1`, `binary`, as in MAME-style SNES sets)
  that No-Intro doesn't know are kept when their internal header shows they are
  a real ROM (SNES, NES, Mega Drive, N64). They are named after another version
  in the same zip, else after the title in that header (`Star Fox 2`), and join
  that game like any other version. Files without such a header are left out as
  "not a ROM file"; so are joined chip sets that No-Intro doesn't know, whose
  extra chips can be a co-processor's program.
- Sets in archives (zip, rar, 7z holding ROMs) are unpacked to a temporary
  folder with 7-Zip, which must be installed, and removed afterwards.
- Box art comes from [libretro-thumbnails](https://github.com/libretro-thumbnails),
  the collection RetroArch uses.
- Emulators and zips: Onion OS reads zipped ROMs for every cartridge system,
  but not PlayStation. Analogue Pocket cores need unzipped ROMs, which
  Export-Roms takes care of.
- Names: plain, full titles, with an article No-Intro moves to the end put
  back in front (`The Legend of Zelda - A Link to the Past.zip`). The region is added when it is not your first choice (`--region`).
- Every curated game is a `.zip`, PlayStation included: few emulators read
  `.7z`. Export-Roms unpacks what a device needs unpacked.

---

← [The window](window.md) · [Guide](../README.md) · [Devices](devices.md) →
