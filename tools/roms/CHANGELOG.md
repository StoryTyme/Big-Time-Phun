# Changelog

Kid-Boffo's ROM Utilities. The version is in the `VERSION` file; the window title, `--version` and bug
reports show it. Each release has a git tag named `roms-v<version>`.

Numbering: the last number goes up for fixes, the middle one for new features, the first one for
changes that need you to redo something (renamed options, files in a new format).

## 2.40.0 (2027-01-02)

- **Boffo Will Watcho watches more than one folder.** Click his eyes, **Folders he watches...**: add the folders where your downloads arrive, and choose for each whether he moves the games out or copies them
  and leaves the originals. [More about it](docs/building.md#folders-he-watches).
- **He looks inside new folders too**, once nothing in them has changed for a minute. Folders that were there already stay as they are, and so does one with a program in it.
- **What came while the tools were closed:** he tells you when you open them, and takes it in when you say so.
- **Packs with games of several systems, or with archives in them, are taken in as well**, and opened when their games are added.
- **Famicom Disk System games have a database.** Disks were files without a name before. Now they are told by their contents, get `(FDS)` in their name, and the ones you don't have are on your missing list.
  A game on a disk and the one on a cartridge are two games: you get both. Your NES list will show more missing games than before. [More about it](docs/systems.md#cartridge-systems-and-computers).

## 2.39.0 (2027-01-02)

- **Packs are opened by themselves.** An archive with archives in it, with games of several systems, or with several disc games was left alone, or taken for one game. Adding games now unpacks it in the work
  folder and adds the games in it that the databases know. The pack stays as it is, and goes to cold storage once all its games are in your collection.
  [More about it](docs/building.md#packs).
- **No arcade game twice.** FinalBurn Neo and MAME 2003-Plus often have other names for the same game, so some were built for both (*Dynasty Wars*, *Street Fighter*...). Now one is kept. The same game on other
  hardware still stays.
- **Boffo Will Watcho adds only what he moved**, so it is quick. **Add these games** is for everything else in that folder.
- **Fixed: a better version was refused when you had two old copies of the game** ("another game has its name"). Now it takes the place of both. They go to the folder with replaced versions.
- **Fixed: an archive with many disc games ended up as one big "game"** in the collection. If you have one, it has the archive's name.

## 2.38.0 (2027-01-02)

- **Seven badges for Boffo Will Watcho**, on a side of their own of the bottom shelf in the trophy case: from *Behold!*, for the first game he takes in by himself, to *Clean Plate*, for the last one a
  system was missing. They are a bonus: nobody has to let him look to fill the case or wear the crown.

## 2.37.0 (2027-01-02)

- **Boffo Will Watcho.** Tick him on the Add games tab and he watches your Downloads folder while the tools are open. A game you download goes to your folder for games you got and is added to your collection, by
  your rules; a patch goes to your patches folder, and is used when it proves which game it was made for. He asks nothing, and a small note says what came of it. Only what is surely a game moves, nothing is
  overwritten or deleted, and **What he did...** puts a file back. Click his eyes for that. [More about it](docs/building.md#boffo-will-watcho).
- **He waits for the whole download**, and for every part of an archive in parts. A broken one is told at once.
- **The note says which games you were missing**, and how many you had already.
- **Do this for the next 30 minutes**, a tick on the note about downloads for when he is off: your answer counts for everything that comes in that time, so you aren't asked each time. You can change the number.
- **Don't show this again** on both notes. Click the eyes to have them back.
- **Fixed: a `.zip` with several games in it gave you only one.** Adding games took the biggest file in it and left the others, and cold storage could then pack the archive as done. Now every game in it is
  added, as was already so for `.7z` and `.rar`. If you added such zips before, put them in your folder for games you got again.
- **`add-hacks --sure`** makes only the patches that prove which game they were made for.

## 2.36.1 (2027-01-02)

- **Fixed: Patch now... stayed grey** in the note about patches you downloaded, once something had run since you opened the tools.

## 2.36.0 (2027-01-02)

- **Keep both.** You get one version of each game, and the game databases say which ones belong together. Sometimes those are different games: *Osu! Tatakae! Ouendan* was left out for *Elite Beat Agents*,
  which has other songs and stories. Eight games like that now stay beside the other one by themselves. For the rest there is **Other versions...** on the Rules tab: games in your folders that were left
  out for one you have by another name. Tick the ones you want as well. In the list of files Add games found, the button **Keep both** does the same. [More about it](docs/building.md#keep-both).
- **Also keep games that got a different look elsewhere**, a new switch on the Rules tab, off at first: *Panel de Pon* beside *Tetris Attack*, *Dragon Ball* beside *Dragon Power*. About 75 games that are
  the same underneath, with other characters.
- **Find strays...**, a new button on the Rules tab, looks through your collection for files that don't belong there: a game you have twice, homebrew, test pictures. It shows a list first. What you tick moves
  to a folder next to the collection, and Rewind puts it back. Nothing is deleted. [More about it](docs/building.md#strays).
- **Strays stay out when you add games.** Homebrew that the databases don't know is told by its name (a date long after the console was sold, *Indie*, *Homebrew*) and left out if you leave out homebrew.
  Pictures and test cartridges are never added. *0031 - Konami Krazy Racers* is *Konami Krazy Racers*, so it isn't added beside the one you have.
- **More Game Boy Advance games are recognised**: many old dumps have leftovers of another game behind their end, and no database knew them.
- **Look on...**, in the window that finds hacks, searches romhacking.net in your browser for the game you picked, or for any game whose name you type.
  On the cover wall, a game you opened has **Hacks...**, which does that for games of every system. For Mario games it offers SMW Central too.
  [More about it](docs/rom-hacks.md#looking-on-other-sites).
- **Patches you download are caught.** After you open a hack page from the tools, a note appears when a patch arrives in your Downloads folder: patch now, or keep it for later and patch them all at once.
  The tools remember which game you were looking for, so a patch that doesn't say what it is for has its game filled in. Nothing moves before you say so, and you can turn it off.
  [More about it](docs/rom-hacks.md#patches-you-download).
- **PICO-8 games of several carts** are taken in now: as one game, with all its carts. An export puts them in a folder of their own, and **Test this game** starts the right one. If a part is missing, the
  report says which. [More about it](docs/systems.md).
- **Game Boy Color games in a `.7z` or `.rar` in a Game Boy folder** go to Game Boy Color, and the other way round. An archive with games of both is sorted game by game.
- **Add games says which game was left out for another one**, by both names. Its report called such a game one you have already.
- **Get it**: when your RetroArch has no core for a system, **Test this game** now offers to get the one that plays it, from RetroArch's own server.
- **Pulls understand the usual folder names.** A server or handheld doesn't need folders named like your collection any more: `gb` is the Game Boy, `sfc` the Super Nintendo, `megadrive` and `sega32x` are
  both Mega Drive, also inside a `roms` folder. Arcade games still need a folder laid out like your collection. [More about it](docs/servers.md#other-folder-names).

## 2.35.0 (2027-01-02)

- **A game's other names.** Your collection often has the Japanese version of a game, under its Japanese name. Rest the mouse on a game in a list and a note says what else it is called: *Lolo no Daibouken* is
  also known as *Adventures of Lolo*. A ≈ after the name marks the games that have an English name elsewhere. File names stay as they are, so the databases still know them.
- **Searches find a game by any of its names**, in the lists of games, in the Files window and on the cover wall. What is known of a game has a line *Also called*. The names come from the game
  databases you have already: nothing is looked up online. [More about it](docs/window.md#a-games-other-names).
- **Fixed: the Files window sometimes opened without the game picked** that you came for, in a folder of arcade games.

## 2.34.1 (2027-01-02)

- **Fixed: Game Boy Color games in a folder called GAMEBOY were added to Game Boy.** Folders like that often hold games of both. Each game now goes to its own system, also when it is zipped, and also the
  other way round: Game Boy games in a Game Boy Color folder. The table before Add games counts them that way too.
- **Fixed: the same game could be added twice under another name** when the databases don't know it, such as *0644 - Army Men - Turf Wars* beside *Army Men - Turf Wars*. Such a game is now compared with
  your collection by what is in it, not only by its name.

## 2.34.0 (2027-01-02)

- **Add games shows what it found as a table** before it asks: a row for each system, with the number of files and whether the system is new in your collection.
  Untick a system there to leave it out this time. Click its name or **Show...** for a list of its files: which game each one is, and whether you have it already or why it is left out.
- **Cold storage has a log worth looking at**: a fridge at the start, each system going into the freezer, and a table at the end with how small everything became. Reasons for staying in the folder
  that are alike are counted together.
- **Fixed**: a game you got could be left out because of a copy of it that the databases don't know and that lies outside a system's folder. That copy isn't added by itself, so you got neither. The known one
  is added now.
- **Packing away after adding games keeps to the same systems.** A system that wasn't ticked could still have games packed that were added earlier, and their originals deleted if you asked for that. Its
  files now stay where they are. On the command line: `cold-storage --only GB,GBA`.

## 2.33.0 (2027-01-01)

- **The cover wall glides.** Shelves and the wall move smoothly instead of jumping, and so does the big picture of a game when you go to the next one. Untick **Movement** at the bottom of the wall to turn
  it off. It starts off when Windows is set to show no animations, and turns itself off on a computer that is too slow for it. [More about it](docs/window.md#the-cover-wall).
- **The cover wall remembers** how you had it: shelves or a wall, its order and the size of the boxes.
- **What a wish list is, where you meet it**: a list of games you want to remember. Nothing is downloaded, and a game goes off by itself once you have it.
- **Music that poses as a game stays out.** Some sets for the NES and the TurboGrafx-16 hold the music of a game under the name of a game (*After Burner II Sounds.pce*). The tools now look inside and leave
  it out.
- **Exports from an SSD to an SSD are 4 to 8 times faster** for cartridge games and pictures: many small files go at the same time. Measured on Windows: 2,000 files in 1.3 seconds instead of 11. Big disc
  games, hard disks, memory cards and Wi-Fi go as before. Packing for cold storage and adding arcade games read many files at once from an SSD, too.

## 2.32.1 (2027-01-01)

- **"Leave out" now also goes for games you add.** With **Fan hacks**, **Fan translations** or **Prototypes** ticked under what to leave out, a build left them out, but **Add games** still put the ones it
  found among your games in the collection. Nothing is taken out of a collection that already has them: untick and tick as you like, it only changes what is added from now on.
- **Homebrew marked `(PD)` counts as homebrew**, as older sets name it (for "public domain"). **Homebrew** under what to leave out now leaves it out too.
- **The Atomiswave's `awbios.zip` is recognized.** The tools expected the wrong size, so they said the BIOS was missing when it was there, and games were added without it. Run **Add games** again with
  the file among the games you got, and it is put beside them.

## 2.32.0 (2027-01-01)

- **Try a game out.** In the big window of a game, **Test this game** starts it in your RetroArch. **Does it start?** runs the first 15 seconds on its own and shows you a picture of the screen: made
  for a hack you just patched. Your own saves and settings are not touched. You can choose another core, or another program for a system. No emulators come with these tools, so you need RetroArch or
  another one of your own. [More about it](docs/window.md#trying-a-game-out).
- **Take a box off the shelf.** Press a box on the cover wall twice to see the game big, in a window of its own: its box art, all that is known of it, and which of your devices have it. Go along the
  shelf with the arrow keys. (Pressing twice used to open its folder: **Show the file** does that.)
- **Two choices for a game, right on the cover wall.** Press a box, and tick **Always keep** to put the game on your always-keep list, or press **Always send to...** to choose which of your saved
  devices always get it. [More about it](docs/window.md#the-cover-wall).
- **Names on the cartridges are as big as fits**, and a word is no longer cut in two.
- **Left-out games... shows every title on your always-keep list as ticked.** Those written with a `=` in front, as a pull does, looked unticked, and could not be taken off there.

## 2.31.0 (2027-01-01)

- **A cover wall.** **Cover wall...** on the Collection tab shows your collection by its box art: wooden shelves as in a video shop, one for each system or genre. Press a shelf's
  number of games to see all of them as a wall of boxes. Choose the best rated, the oldest or by name, make the boxes bigger or smaller, or let it pick a game for you. Games without
  box art are shown as a cartridge with their name on it. [More about it](docs/window.md#the-cover-wall).
- **Systems are in one order everywhere**: by maker, the oldest first. Nintendo, Sega, Sony, Atari, NEC, SNK, other consoles, computers, and arcade last. Before, most lists were in the order
  the systems were added to these tools, and some went by alphabet. This goes for the windows, the lists, the log, a run, an export and the guides.
- **Sharper pictures in the Windows and Linux downloads.** They now come with Pillow, a small free library for pictures, so box art is shown smoothly and at the right size. You can also pick a
  JPG or WebP as the window's own picture.
- **Arcade games by their full title in the Files window**, in your collection and on a card: *Metal Slug 6 (mslug6.zip)*. Find looks at both, and the list goes by title.
- **Top games is no longer called experimental.** It still builds in a folder of its own, which it clears each time.
- **Check for updates says when to try again** if GitHub has had too many questions from you this hour. It only said that GitHub did not answer.

## 2.30.0 (2027-01-01)

- **Arcade games are counted in the table on the Add games tab.** It only said "no list yet", as if there were none. There is no missing list for arcade,
  as nobody keeps a list of every arcade game that was released; the table now says so.
- **Games you picked for a device no longer stay home without a word** when their system is turned off for it. Saving your ticks in **Pick games...** now asks
  whether to turn the system on for that device, and **Preview export** names every system that is off but has picked games.
- **A window before every export.** **Preview export** and **Export now** now show a table of your systems: what the device has, what is new, what stays off, and the room it takes.
  Untick a system, tick one that was off, or press **Show...** to choose its games, right there. What you change counts for that export only, unless you tick **Also save these choices**.
  [More about it](docs/devices.md#the-window-before-an-export).
- **Smaller disc games.** That window offers to get `chdman`, a small free program from MAME that packs each disc into one `.chd` file. Disc games already on a device unpacked are not copied
  again. New command: `get-chdman`.
- **Looking at a device is much faster**, and so is anything else that checks many games against your always-keep list.
- **Send themes along.** Tick **Themes** on the Devices tab and choose the folder with the themes you downloaded: an export then also sends those that fit the device's own menu, for OnionOS,
  MustardOS, BananaOS, Knulli, Batocera, AmberELEC and a Steam Deck. A theme that is there is never replaced. [How it works](docs/devices.md#themes).
- **Send your manuals along.** Tick **Manuals** on the Devices tab and choose the folder with your own instruction manuals (`.pdf`): each goes with the game it is for, named the way the device
  looks for it, so you can read it there. For OnionOS, MustardOS, Knulli, Batocera, AmberELEC, Android with ES-DE, and a Steam Deck. When the tools are not sure which game one is for, they ask
  once. Nothing is downloaded, and your files stay as they are. New command: `manuals`. [How it works](docs/devices.md#manuals).
- **New system: Atomiswave.** Metal Slug 6, The King of Fighters XI, Dolphin Blue and the other games of this arcade system are now built from your MAME sets, with cover art, into
  `Arcade\Atomiswave`. They go to MustardOS, Knulli, AmberELEC, Batocera, Android, a Steam Deck, RetroArch and RetroPie. On a device they have a row of their own, so a small handheld can do
  without. They need `awbios.zip`. [More about it](docs/systems.md#atomiswave).
- **New systems: Naomi and Naomi 2.** Marvel vs. Capcom 2, Ikaruga, Crazy Taxi, Virtua Fighter 4 and about 160 other arcade games by Sega and its friends, built from your MAME sets with cover art.
  Games that came on a disc work too: the disc goes wherever its game goes. They need `naomi.zip` and `naomi2.zip`, and a device strong enough for Dreamcast games.
  [More about them](docs/systems.md#naomi-and-naomi-2).
- **New systems: PICO-8 and TIC-80.** Small games by their own players, for two consoles that never existed. Put your `.p8`, `.p8.png` and `.tic` files with the games you got. A PICO-8 game
  hidden in a picture is taken out of it, and the picture becomes its cover art. Games that no list knows are added too. They go to every kind of device (TIC-80 not to the Pocket), and have
  no missing list or top 50. [More about them](docs/systems.md#cartridge-systems-and-computers).
- **Find hacks for the games you have.** **Patch my games...** > **Find hacks for my games...** lists thousands of ROM hacks, translations and improvements for SNES, Nintendo 64 and Game Boy
  Advance, and shows the ones made for the exact version in your collection. **Open page** takes you to the hack's own page. The tools download no hacks. New command: `find-hacks`. The list is
  the open [romhack-catalogue](https://github.com/adamPlusPlus/romhack-catalogue). [How it works](docs/rom-hacks.md#finding-hacks-for-your-games).
- **Tidy up sorts out what isn't a game.** When you tidy up a cold storage archive, its emulators, manuals, pictures and notes now go in a folder `Not games`, so the folders of your systems hold
  games. What the tools aren't sure about stays where it is. New tick, off by default: **Leave out junk** (`Thumbs.db`, web links, temporary files).
  [How it works](docs/building.md#tidying-up-a-cold-storage).
- **Add ROM hacks... is now called Patch my games...**, which says better what it does. It remembers the folder with your patches: put new ones there and press **My patches folder**. The table now
  says how many patches fit your games and shows those first. Hacks you added before are no longer ticked, also when you gave them another title.
- **Lines around the cells** of every table, like a spreadsheet, and numbers stand in the middle of their column.
- **See the box art of the game you click** in **Pick games...**, **On this device...**, **Remove games...** and the window before an export. **What should I play?** shows the box of the game
  it picked. Widen a window if you don't see it.
- **A missing arcade BIOS is no longer easy to miss.** You are told which BIOS file is in none of your folders and which games can't start without it. One that you add later, on its own, is
  now added; before, it was skipped as not needed.
- A direct message that you read the moment it came is no longer counted as unread on the **Message board** button.
- `cover-art --only ARCADE` fetches the arcade games' art again, as the guide says. It did nothing, without a word.
- **The size of an export with disc games is right now.** It was guessed at three times the size of the zips, which could say "Not enough space" for games that fit.

## 2.29.0 (2027-01-01)

- **Link two hosts from a third computer.** Two of your hosts can now pull from each other without anybody going there: **Link two hosts...** in the **Vouch...** window puts each on the
  other's list of servers and lets it in, pull only. Nothing is copied by itself, servers you added are never changed, and **Take back** undoes both halves. Each host has to allow it first, with
  **May add servers here**, which is off until you tick it. [How it works](docs/servers.md#link-two-hosts-from-a-third-computer).
- **A Files window.** Every **Open folder** now opens one of the tools' own, in your look. Pick a game and you see its box art, region, genre, year and rating, which of your devices have it,
  and which cold storage archive it is in. In your folder with games you got, it says for each file whether it is in your collection, and if not, why. On a card, it says which games you
  have at home. **Open in Windows** is always a button away. [More about it](docs/window.md#the-files-window).
- **Copy, move, rename and delete** in the Files window, with buttons, the right mouse button, or Ctrl+C, Ctrl+X, Ctrl+V, F2 and Del. What you change in your collection can be taken back with
  **Rewind...**. Elsewhere, what you delete goes to the Recycle Bin. A card has none: then it says that it will be gone for good, and asks. Nothing is overwritten unless you choose so, and your
  collection can't be changed there while a run is going on.
- **Amiga floppy images no longer pass as games.** One in a zip, under a name that didn't say so, was added as a WHDLoad game (`.lha`) that can't start. What a file is, is now read from
  the file itself. Look for games in your `Amiga` folder of exactly 880 KB (901,120 bytes): those are floppy images, and can go.
- **A new way to choose a folder or a file.** Every **Browse...** now opens a window of the tools' own, in your look. On the left: your collection and the other folders these tools use, your
  devices, folders you pinned, and your drives. It tells you what a folder is, for example that it holds a collection, and how much room is free. Rather have the one you know?
  **Windows' own...** (**System's own...** on Linux and a Mac) opens it. [More about it](docs/window.md#choosing-a-folder-or-a-file).
- **A key beside the gem** shows which devices may vouch at your host. **May vouch...** now opens a small window that explains what you allow.
- **A host could stop by itself** with "Permission denied" when its settings were saved at the very moment it read them. It tries again now.
- **Rewind on Linux** could not note down a run with a file whose name isn't proper text, as some old zips leave behind. It can now.

## 2.28.0 (2027-01-01)

- **Steam Deck.** Two new kinds of device on the Devices tab: **EmuDeck** and **RetroDECK**. Games, box art and disc games go where ES-DE looks for them, over Wi-Fi, with the card in the Deck. Its folder is found for you, on the card or on the Deck itself. The [guide](docs/devices.md#steam-deck-emudeck-and-retrodeck) has the few steps to do on the Deck once. Not tried on a real Deck yet: press **Preview export** first, and tell us how it went.
- **An export shows what it does.** Its log has the new look too: one table with what the device had of each system, what is new and what stays off, a heading for each system as it is copied, and one line that counts. The box at the end tells what each system got, with the games' names when there are 24 or fewer, and which BIOS files are missing.
- **Your folders on the Deck are respected.** If your Mega Drive games are in `genesis` and not in `megadrive`, the new ones go to `genesis` too.
- **Adding games from a device** also looks in the folders of systems that are split there, such as `fds` beside `nes` on Knulli, AmberELEC, BananaOS and Android.
- **Find handhelds...** knocks twice, so one that was half asleep isn't missed the first time. A device that doesn't say what it is, as with Knulli, is listed as *a handheld, by the look of it*, and the kind you chose under **What is it?** stays chosen. It fills in the user and folder.
- **Small box art on Knulli**: the guide and the export no longer promise that one setting makes it bigger. It depends on the theme.

## 2.27.0 (2027-01-01)

- **Find handhelds...** looks on your own network for handhelds that let games in over Wi-Fi, and fills in what each needs: address, port, user and folder. It is in **Over Wi-Fi...** on the Devices tab and in **Add...** on the Servers tab. It also finds a handheld of yours that got another address from your router, by its key. It only looks when you press it, only on your own network, and never logs in.
- **The first copy over Wi-Fi goes in one go.** If the handheld is new to this computer, its key is shown for you to agree to, and its folder is filled in, right when you press **Export now**. Before, you had to add, test and set it up on the Servers tab first.
- **See how far a copy over Wi-Fi is**: how much was sent, how many files, and about how long it still takes, on one line of the log.
- **A push to a handheld goes the right way.** Pushing from the Servers tab made your collection's own folders there, which the handheld's menu may not show. It now offers to export instead, with the rules of your saved device. **Push to all...** leaves handhelds out.
- **Make an archive Boffo...** (Add games tab, **Cold storage...**) makes a [.boffo](docs/building.md#the-boffo-file) of a zip or 7z you already have, of several, or of a whole cold storage folder. It tells you first whether that is worth it. The old one is kept unless you tick otherwise, and then goes only once every file has been read back.
- **Replaced versions no longer pile up.** When a better version takes the place of a game, the old one moves to `<collection> replaced`. It is deleted there after 30 days now, as with Rewind. What is there already stays for 30 days from your first run with this version. Rather keep them all? Tick **Keep replaced versions for good** on the Settings tab.
- **Small box art on Knulli**: its theme draws box art small to leave room for a description. The export and the [guide](docs/devices.md#knulli) now tell which setting makes it bigger. Box art also shows when the theme's artwork is set to *Boxart*.
- **Different games with the same name** are pointed out on your missing list. *Bomberman 64 (Japan)* is on it although you have *Bomberman 64 (USA)*, because it is another game: the list and the log now say so.
- **Fewer questions to GitHub for cover art.** The list of covers is kept for a day, so several runs in a row no longer end with "too many requests". If it still happens, the log says when to try again.

## 2.26.0 (2027-01-01)

- **What changed, at a glance.** Every run that adds, replaces, packs or sends games now ends with one box: how many games were added, replaced and put in cold storage, for each system, with their names, and anything that needs a look. It is always the last thing in the log.
- **Past runs...**, a new button on the **Log** tab, lists your last 30 runs in plain words: what each did, when, how long it took and how it ended. Read each one as its summary with what went wrong, as the Log tab showed it, or with everything. You can search it and copy it.
- **An easier log to read.** Counts such as "Packing 3 of 100 %" stay on one line instead of filling the screen, and problems, steps and added games have their own colours.
- **Numbers that add up.** When you add games you got, each system says how many it found and what became of them: added, you have already, left out by your rules, can't be used, each with the reasons. The box at the end adds the systems up. Each system's heading has a small picture beside it.
- **"You have it already, as..."** A game that isn't in the database is compared with your collection by what is in it, so a copy under another name is recognized.
- **Cold storage by system.** Games you got are packed into one archive for each system, in a folder for each month: `Cold-Storage-2026\2026-12\SNES.7z`. Adding a few SNES games only touches the SNES archive, so it takes seconds or minutes where one big archive took half an hour, and a damaged archive costs you one system of one month. Your older archives go on working: **Tidy up an archive...** sorts one by system, and **Wrap up a year...** makes one archive for each system of a whole year. Everything in one archive is still possible.
- **Archives with many games in them are packed away too**, once some of their games are in your collection and none still has to be added. They always stayed behind, with the wrong reason.
- **What isn't a game is left alone.** Programs, notes and pictures in your folder with games you got are never packed and never deleted. The window and the log say how many there are.
- **Adding games is faster when little changed.** A system with no new files, and the same rules, databases and collection, is skipped. Zips that were opened once aren't opened again, which saves minutes on a card with thousands of them. Tick **Full scan** to look at everything again.
- **Games that could never be completed.** Of a few games only a bad dump is known, such as *MACS Basic Rifle Marksmanship*. They were on your missing list for good, also when you had them. That dump counts now, until there is a better one.
- **Amiga floppy images** are called that, with the reason they aren't added, instead of "not a ROM file".
- **Copy from any list**: Ctrl+C or the right mouse button copies names or whole rows, and F2 lets you pick letters in a cell.
- **Top games** tells you once what free rating keys would add, and **Rating keys...** is easier to read. In questions, a folder has a line of its own.
- **A quieter list of servers.** Each server on the Servers tab is one short line now: its name, and what it is doing. Press the arrow before the name to see the address, login and systems, and again to hide them.
- **It no longer says "(is Boffo)" for a server that is off.** The line says *hosting now* only when it is. A computer that is connected to you without hosting gets an amber gem and *connected to you, not hosting*, and counts as online.
- **The right version beside a server's name.** It could show an old one, although that computer had been connected to yours with a newer version since.
- **Unread messages on the Message board button**: *Message board (3)...*, for messages to everybody too, also after a restart. Opening the board clears it.
- **Unfinished downloads are named.** A *.zip*, *.7z* or *.rar* that didn't finish downloading is often as large as it should be, but partly empty. The log, the question before adding and the reports now say so, and how many parts of a split archive are empty or missing. Before, it said "not a game". One such file also no longer stops the other games of its system from being added.
- **Split archives stay together in cold storage.** Only the first part of a split *.rar* was packed and deleted; the others stayed behind. Now they all go, or all stay.
- **Another folder just once.** When you press **Add these games** with another folder than usual, the window asks: only this time, or from now on?
- **More folder names are recognized**, as some handhelds use them: `PS`, `MDCD`, `SS`, `N3DS` and a few more.
- More room in the **Always-keep list** button.
- **One damaged archive** no longer stops its whole system when it is built: the other
  games go in, and the box at the end names it.
- **`ROM_USER_DIR` set for one session** (Windows): what is remembered stays in that
  folder, and your account's own settings are left alone.
- **Clearer words.** "Game sets" are now the **folders you build from**, and the lists of missing games say *In your folders*. On the Devices tab, **Open device** opens the card. "3 game(s)" is now "3 games" everywhere.
- **A pull can be taken back.** Rewind never recorded the games a pull from a server added, although the guide said so. It does now.
- **Tidier windows.** Boxes and buttons line up on the Devices, Add games, Top games, Servers and Settings tabs. Headings and **Close** buttons look the same in every window. **What should I play?** and **What should I get?** are in pixel letters all over.

## 2.25.2 (2026-12-30)

- **The window no longer looks stuck when disc games are added or built.** At the first disc game after the files were identified, the progress bar and the log could stop for good, although the run went on and finished. The window then never said that it was done, and **Check for updates** stayed grey. A mistake in the progress bar can't stop the window from following a run any more.

## 2.25.1 (2026-12-30)

- **Arcade works again.** MAME 2003-Plus put its game list in a zip on December 30, 2026, so building or adding arcade games stopped with "No MAME 2003-Plus game list" for everyone without a recent copy. The tools now read the zip, and look for an older list if the newest one can't be used.
- **Manuals are no longer added as games.** A PDF named after a game on your always-keep list ("Bomberman-manual.pdf") went into the collection. Documents, pictures, music and saves are now never taken for a cartridge game. Neither are the TurboGrafx-16's `syscard` BIOS files.
- **Fewer games twice when you add games you got.** A copy the game database doesn't know is left out when you have the game under the same title, also when only "2" and "II", "The" or the punctuation differ: *Casino Kid 2* and *Casino Kid II*. When it only looks like a game you have (*Moonwalker* and *Michael Jackson's Moonwalker*), it is added, and the log names both so you can check.
- **A failed system is no longer hidden.** When adding games failed for one system, the run still ended with "All steps finished". It now says which system failed.
- **Missing games...** is no longer on the Devices tab. It lists what your *collection* is missing, not the device, and it's still on the Collection, Rules, Regions and Add games tabs. For what a device doesn't have yet, press **On this device...**.

## 2.25.0 (2026-12-30)

- **Plainer words everywhere**: in the window, its messages, the log, the guides and the command line's help. The options themselves keep their names, so your own scripts go on working ([which is which](docs/commands.md#the-words-in-the-options)).

  | Was | Now |
  | --- | --- |
  | Target | Your collection |
  | Sources, full sets | Your game sets |
  | Acquired games | Games you got |
  | Plan | Preview |
  | Exceptions | Always-keep list |
  | Skipped games... | Left-out games... |
  | Open target, Wipe target... | Open collection, Wipe collection... |
  | Top games... and Systems and rules... (Devices tab) | Device rules... |
  | Delete (a saved device), Remove (a server) | Forget |
- **A note on the buttons and ticks**, in the other windows too. Rest the mouse on one and it says what it does, and what it leaves alone.
- **Hacks: a tick means the same everywhere.** In the device's rules a ticked hack switch meant *left out*, on the Devices tab *sent*. Now ticked is sent in both.
- **Fewer buttons on the Servers tab**: **Key help...** and **Mirror password...** are in the server's own window (**Add...**, **Edit...**).
- **Open collection** and the **Open folder** buttons say so when the folder isn't there. They did nothing then.
- The window is a little wider, so the buttons have more room.

## 2.24.0 (2026-12-29)

- **Hacks on a handheld, the right way round.** The Devices tab said "Leave out: Hacks", where a tick meant they were *not* sent, and it was all or nothing. It now says **Also send:**, with a tick each for **Hacks I added**, **The whole Hacks folder** and **Cover art**. So the hacks you patched yourself can go along without the thousands that came with your sets. Handhelds you saved before keep sending what they did; on a new install the Hacks folder starts unticked.
- The two hack switches are also in **Systems and rules...** and in **Pick games...**, which now says when hacks you ticked would stay home.
- **Pick games...** lists the ROM hacks you added yourself under **Hack** too, not only the ones in the `Hacks` folder.
- **Search in the game lists finds what you mean.** The nearest titles come first, and one or two letters only count at the start of a word: "super c" gives Super C, then Super Contra, not every game with a c in it. Accents and apostrophes don't matter.
- **A Hacks genre**, in every list of games and for pulls (`--genre hacks`). A hack keeps its game's own genres too.
- `export --hacks added|folder|all|none`; `--no-hacks` still works.

## 2.23.1 (2026-12-29)

- **Fixed: a window that stayed minimized.** When a run ended while the window was minimized, the question or table it opened stayed out of sight, and a click in the taskbar did nothing. Now both come back.
- **Add ROM hacks... finds the games much faster**: seconds instead of minutes for a folder of patches, because it looks each game up in the databases first instead of opening your games one by one. Adding them is quicker too, and it says which patch it is at.
- **The poster:** the BOFFO logo at the bottom left is drawn anew, with evenly spaced lines, and the night sky behind it is no longer a flat patch.
- **Which one?...** (cold storage) says which games its packing times are about.

## 2.23.0 (2026-12-29)

- The button that builds your collection is called **Make it Boffo!** now, with *(run)* below it.
- **.boffo: the smallest cold storage, for disc games.** A third choice beside zip and 7z: **Make it Boffo?** It leaves out the bytes of a disc image that can be worked out again (error correction), and packs
  music tracks better. In our test, Dreamcast games got 18% smaller than the 7z they came in, PlayStation 11%, Saturn 4%. Your files come back just as they were: **Cold storage... > Get games out of a .boffo...**, or `cold-storage --unpack`. It needs nothing more than a 7z does, and every .boffo
  has its own small unpacker in it. [How it works](docs/building.md#the-boffo-file).

## 2.22.0 (2026-12-29)

- **Add games tab: a Missing column.** It says how many games each system still misses. Click a system to see which ones; a system with nothing missing gets a little crown. The date of your first list is
  now shown when you rest the mouse on **Gained**.
- **The list of missing games** shows the **year** and **rating** of each game, best first. **Add to wish list** puts the games you picked on your wish list, and **Ask my servers** shows which of them your
  own servers have, to pull them from there. Region has a new choice, **Your regions**, when the list has games from others too.
- **Download from several servers** now has its box on the **Servers** tab: one choice for every pull. Every window that pulls has a small lightning bolt beside its button, which is the same switch.
- **Games you pick come from as many servers as it takes.** The claw machine, the wish list and the list of missing games only pulled from the server that had the most of them, and left the rest. Now the button says
  *Pull 12 from 2 servers*, and gets them all. The command is `remote pull --all --pick FILE`.
- **Messages and questions** are in the window's own colours and letters now, instead of the plain boxes of Windows or Linux; so are the ones that ask for a password or a code. File names and folders stay in plain
  letters. A question about removing something starts on No.
- The pixel letter **G** no longer looks like a 6.

## 2.21.0 (2026-12-29)

- **The poster's old gold border** now frames the windows that put on a show: **What should I play next?**, **What should I get next?**, the trophy case, the coffee note and somebody at the door (**Vouch**).
  It is worn like the one on the poster, and each has its own little plate. On a screen that is too low for it, the window goes without.
- **When a window says something to you, it says it in pixel letters.** Folders, lists, keys and addresses stay in plain letters, and so does everything in the **Original** look.

## 2.20.1 (2026-12-28)

- The sounds of **What should I play next?** and **What should I get next?** no longer need the music to be on. Each has its own switch: **Sound** in those windows, the music button in the main one.

## 2.20.0 (2026-12-28)

- **What should I play next?** A flying saucer beams a game up from your own shelf, with its system, genre, year and rating. Lean towards the best rated or leave it to pure chance,
  for all systems or one. **Never this one** keeps a game from coming up again. ([more](docs/window.md#what-should-i-play-next))
- **What should I get next?** A claw machine full of the games your collection is missing. Tick the ones you want and they go on your **wish list**. If one of your own servers has them, pull
  them from there. Nothing comes from the internet. ([more](docs/window.md#what-should-i-get-next))
- Both have sounds of their own, made by the tools as an old console would. Untick **Sound** or **Movement** to do without; both are remembered. In a terminal: `romtools next`.
- The ratings that ship with the tools have the year each game came out.

## 2.19.0 (2026-12-28)

- **Faster pushes and pulls of small games**: 16 at a time to and from a computer with these tools, instead of 4 and 8. Measured with 300 small games over a line as to a host
  elsewhere (20 to 40 ms): 1.5 times as fast for a pull, 2.6 times for a push. On one PC, a pull of 1,900 games went from 21 to 17 seconds.
- **Faster builds from sets with one zip per game**: about a quarter, when they are on an SSD. Most of that time was the virus scanner looking at each file, so more are opened at once.

## 2.18.0 (2026-12-28)

- **A shortcut with the Kid on it**: **Add to desktop** on the Settings tab (Linux: **Add to menu**). The window offers it when it opens for the very first time on a computer.
- **Pull only at the door**: when you let a new computer in with Vouch, tick **Pull only** and it can copy games from those hosts, but send or delete nothing. The hosts
  need this version too; if one is older, you are told before anybody is let in. (`vouch yes --pull-only`)
- Shorter lines in your list of servers: *(is Boffo)* marks each one that runs these tools, instead of "ROM tools host", and the **shades** show who is hosting right now.
- A copy made with git has starters at the top now: `Start ROM Utilities.cmd` and `Start ROM Utilities.sh`.

## 2.17.0 (2026-12-28)

- **Vouch**: a computer you trust lets new ones in at your hosts, from wherever it is ([how](docs/servers.md#vouch-let-a-client-in-from-elsewhere)). Allow it
  once on each host (**May vouch**), then **Vouch...** on the Servers tab makes one code for as many hosts as you tick. The new computer types it, you press
  **Let them in**, and it is paired with all of them. Nobody has to be at the hosts. Off until you allow it, and for your own devices. Commands: `vouch`, `host vouch`.
- The list of devices on a host says who may vouch, and who vouched for whom.
- **Seven new badges** for Vouch, on a shelf of their own: click **At the door** at the bottom of the trophy case. A bonus: they count for no crown, so nobody loses one.
- All tooltips have the colours and lettering of the window, stay on the screen, and show the gem or colour they explain instead of naming it.

## 2.16.0 (2026-12-28)

- **All folders...** (Settings tab): every folder these tools use in one window, to change or open. The boxes are the same ones as on the tabs, so a
  change counts everywhere right away. A folder that isn't there now is red.
- **A gem in between**: a client that isn't connected, but has its ROM Utilities open, is amber and half lit on the host instead of red
  ([how it works](docs/servers.md#hosting-your-collection)). Both need this version; **Tell my hosts when it is open** on the Settings tab turns it off.
- **Shades** and *(is Boffo)* beside each of your servers that is hosting right now.
- **Tidy up an archive** no longer keeps an outer folder whose name says nothing, such as `stuff` or `New folder`.
- Settings and lists are saved more safely: a virus scanner that has the file open for a moment no longer gets in the way, and systems built
  side by side no longer lose a line of what they know about your files.
- Fixed: a push or pull made the host forget that your computer wears the crown, until you connected again.

## 2.15.0 (2026-12-28)

- **A little gold mug** at the end of the bottom line opens a thank-you note, with a link to buy me a coffee if you feel like it. The software stays
  100 percent free: no paywalls, and no special feature will ever require a payment of any kind.
- The front page has a banner of its own, and its diagrams are dark for everyone.

## 2.14.0 (2026-12-28)

- **A cold storage that keeps itself in order**: one folder, with a folder for each year and an archive for each month, such as
  `Cold-Storage/Cold-Storage-2026/Cold-Storage-2026-12-28.7z`. What you archive goes in this month's; a new month gets a new one by itself. **Cold storage... >
  Choose the folder...** says where. Archives you have stay as they are, and you can still pick or name any other
  ([how it works](docs/building.md#archiving-to-cold-storage)).
- **Wrap up a year** (Cold storage...): the months of a year become one archive, with everything in it once.
- **Tidy up an archive** suggests where the tidy one goes, and you can give it a name of your own.
- New archives are 7z, unless you chose zip or don't have 7-Zip.

## 2.13.0 (2026-12-28)

- **Fixed: cold storage no longer opens a command prompt for every archive it looks into.** While tidying up, 2.12.0 opened hundreds of them.
- Pairing says clearly that the ten minutes are for using the code: a client that is paired stays paired, with no time limit.
- **Tidy up an old archive into a cold storage you have** (**Cold storage... > Tidy up an archive...**): only what isn't in it yet is added, and the
  messy one can be deleted once all of it has been read back ([how it works](docs/building.md#tidying-up-a-cold-storage)).
- The same window now says that the tidy archive else takes the place of the old one, under the same name.

## 2.12.0 (2026-12-28)

- **Tidy up a cold storage** (Add games tab, **Cold storage...**): an old, messy archive becomes one with everything once, in a folder for
  each system, and other archives can be merged in. Nothing is lost by it, and it says beforehand how long it takes and how much room it
  needs ([how it works](docs/building.md#tidying-up-a-cold-storage)). With a page of good habits.
- **Add and archive in one go**: tick **Then archive them to cold storage** on the Add games tab, and if you like, the originals are deleted
  once every file has been read back from the archive.
- The log no longer shows a system's heading twice in a row when **Missing games** adds games you acquired.
- Picking the best games of a system no longer looks stuck while the ratings sites are asked: the log and
  the window count the games asked about and say how long it still takes. What was asked is saved every 25
  games, so a run you stop goes on from there the next time.
- A ratings site that is busy no longer holds up an export for minutes: the log says that it is waited for,
  and after at most a minute for each site the export goes on without it.
- The progress bar of an export no longer jumps to 99 % when the last export to that device was over quickly:
  it goes by what there is to copy this time, and it is put right when it turns out to be far off.
- An export that worked now ends with the little handheld too, as a pull does. For a drawing of your own, make
  `export-art.txt` ([how](docs/window.md)).
- **Archive to cold storage** offers a dated archive in the folder of your last one, as long as it is a month old at most,
  and else a new one with today's date, so adding to it stays quick. You can still pick or name any archive you like.

## 2.11.0 (2026-12-27)

- **One big game from several servers at once** (experimental). With **Download from several servers** ticked, a game of 256 MB or more now comes in
  pieces from every server that has exactly the same zip, so a single big disc game gets faster too. In our test with three servers limited to 4, 6 and 10 MB/s, a
  48 MB game took 5 seconds instead of 14. The finished zip is tested before it is added.
- **One message board window.** On a computer that hosts and is connected to a server too, **Message board...** and **Connect** no longer open two windows:
  both boards are tabs of the same one, and either button brings it to the front.
- **More behind a full trophy case.** Fill all 28 places in **How Boffo are you?** and see. It is a surprise, and a bit harder, but what you do now already
  counts for it.

## 2.10.0 (2026-12-27)

- **How Boffo are you?** A trophy case with 35 badges, for what you do with the tools: your first system, a pull, a push, hosting, taking a run back
  with Rewind and more. The button is on the poster and sparkles when there is something new behind it. A new badge plays a short tune (it can be
  turned off in the case) and never opens a window by itself. **How to be Boffo** lists what is still to earn. ([more](docs/window.md#how-boffo-are-you))
- **A computer with a full case wears the crown** on every message board, in the lists of servers and clients, and before its name above a message.
  Both computers need this version to show it.
- **Act Boffo now is the button that starts hosting**, and the host's settings are under **How to act Boffo...**
- **Cold storage puts everything in the one `Acquired ROMs` folder** of the archive. With two acquired folders of that name, it made an `Acquired ROMs (2)`.
- **Split between servers** is now called **Download from several servers**, and easy to find: a framed box with a bigger lightning bolt and larger coloured letters. Press anywhere on it.

## 2.9.0 (2026-12-27)

- **The progress bar shows the whole run now**, with how much is done in percent, and it never goes back. The tools remember how long each step took,
  so from the second run on you also see about how long is left. It only reads what a run prints anyway, so nothing gets slower.
- **A pull that worked ends with a little Boffo handheld** in the log, with the numbers on its screen: added, had and refused. Put your own drawing
  in `pull-art.txt` to see that instead ([how](docs/window.md)).
- **Split between servers (experimental)** is always shown now. With fewer than two saved servers it is greyed out and says why.
- Each system in the log starts with a box around its name, all the same size.
- The front page says it now: **Check for updates** also updates a copy from a zip by itself (since 1.30.0).
- The poster has a Boffo logo, credits line and badge.
- During a pull, the line at the bottom shows how much has come and how fast.

## 2.8.0 (2026-12-27)

- **Arcade games through Add acquired games now.** Folders called CPS1, CPS2, NeoGeo, FBNeo, MAME and so on are recognised, and loose arcade sets by
  their files. What an emulator can use is added in seconds to a minute, better versions are swapped in, and what can't be used is named. Until
  now they were "Not recognized", and only a full run added arcade games. [More](docs/systems.md#adding-arcade-sets)
- **Says why CPS-2 games don't work**: many older sets only lack a small .key file that the emulators of today need.
- An arcade run counts the zips already in your collection, so games stay on its list when the set they came from is gone.
- **Host my collection is now called Act Boffo (host collection)**. It works the same; the `romtools host` commands keep their names.
- The text under Target no longer runs out of its two lines when the collection has many systems.

## 2.7.0 (2026-12-27)

- **A pull says how far the cover art is**, in the log and in the progress bar: how many pictures it fetches, how many are there, and about how long it
  still takes. It first looks at which pictures the host has and only asks for those. Before, it was silent, and tried one for every game.
- **When the internet password is changed on the host during a pull**, the pull now stops fetching right away and says why. The games that came are still
  added. Before, it kept trying with the old password. The host's log says more clearly why it refuses such a computer.
- **A computer can have a name of its own** for message boards and pairing: *Host my collection*, Name (or `romtools host name NAME`). Until now a host always
  showed its Windows or Linux name, while the other end had saved it under another one, so the same computer had two names.
- **Computers that host for each other are one**, whoever connected to whom: listed once, shown as connected when either connection is there, and with one
  thread of direct messages in every window. Both ends need this version. [More](docs/servers.md)
- **Clearer and fairer missing games numbers.** Every system now says how complete it is: the licensed games from your regions, such as *1,366 of 1,395 (97%)*,
  in the log and on the Add games tab. Unlicensed games, homebrew and other regions are on a line of their own. Until now "have" also counted demos,
  prototypes and pirate carts, and "missing" counted every version of a homebrew game, and carts that are no games. [More](docs/building.md#progress)
- Adding a server asks **Is it Boffo?** instead of "It is a ROM tools host": tick it for a computer that runs these tools and hosts its collection.
- A target folder with a collection in it says so: **It's Boffo! (collection detected)**.
- Adding many hacks or arcade games shows a count too.
- Pulls no longer fetch unlicensed N-in-1 multicarts that the No-Intro database does not know, only to turn them down when they arrive.
- All boards: the names in the list of servers and devices line up.

## 2.6.0 (2026-12-27)

- **Android handhelds.** A new kind of device, **Android**, for the handhelds of Retroid, Konkr, AYN and Anbernic, and for phones. Games and box art go where the front
  end ES-DE looks for them, and other launchers can use the same folders. By SD card, or over Wi-Fi with an SFTP app. [More](docs/devices.md#android)
- **GameCube.** Built, added to, exported, rated and given cover art like the other systems. It takes `.iso` and `.gcm`, and keeps `.rvz`, `.gcz`, `.ciso`
  and `.wia` as they are. Even those are recognised whatever they are called, by the ID on the disc itself. Exports to RetroArch, RetroPie, Batocera,
  Knulli and Android. [More](docs/systems.md#cartridge-systems-and-computers)
- **Every direct message thread has its own colour** on the message board, in *All boards*, in its own window and in the lists of devices, so threads that
  run through each other are easy to follow. A thread keeps its colour. Messages for everyone stay gold.
  The little heart on the arrow has the colour of its thread now too.
- **The "Working..." box shows that it is alive**: moving dots, a turning circle, and after five seconds how long it has been.
- The front page draws its own badges, so they no longer go missing when another website is down.
- The progress bar at the bottom also counts the games while disc games are built.

## 2.5.0 (2026-12-27)

- **Batteries included, on Windows and Linux.** Everything is in the download: Python, 7-Zip, rclone and the game databases. Nothing to install, nothing
  to fetch first.
  - **Linux has a download of its own**, `-linux`, for 64-bit PCs (x86-64). Unzip it and run `Start ROM Utilities.sh`; with `--menu` it goes into your applications menu.
    Not for ARM boards such as a Raspberry Pi: take the plain zip there.
  - **Windows** (`-windows`) now brings rclone too, the program that hosting, pushing and pulling need.
  - If you got rclone before, the tools keep using that one. The **Get rclone** button is only there when it isn't included.
  - **macOS** can't have this: Apple wants a paid developer account for apps that open without warnings, and we have no Mac to test on. It still
    takes only [a few steps](python/README.md#macos).
- **The window looks the same on Linux and macOS as on Windows**: it brings plain letters of the same width (Selawik), so nothing is cut off.
- Fixed on Linux: the entry in the applications menu did not work when the folder's name had a space in it.
- **A script can't flood the message board**: what one device leaves in a rush is taken in bit by bit, and never pushes out the messages of the others. To share a script's output, send it as a log (`--log`).
- **Direct messages in their own window**: *Direct...* on the message board (a list of your devices), or a double click on a direct message, opens the messages between this computer and that one apart, with a box to answer in. Move it, resize it, close it: a new message between the two, sent or received, opens it again. Rather not? Untick *Open a window for new direct messages* (Settings): *Direct...* then shows how many are waiting, and lists them by device. They stay on the board and in *All boards* too.
- **Direct messages show which way they go.** Your own name comes first: `You ♥─► Attic` is one you sent, `You ◄─♥ Attic` one you got. The arrow is shorter,
  and its heart sits on the shaft.
- The **M** and the **t** of the pixel lettering are redrawn.

## 2.4.0 (2026-12-27)

- **Split a pull between your servers (experimental).** When several of your servers have the same games, they can now all send at once: each one
  sends different games, and a fast server sends more of them. Tick **Split between servers (experimental)** in **Pull new games...**, **Pull from all...**
  or **Choose games...** (`--split`). It is off until you tick it. In our test, 114 MB from three servers limited to 4, 6 and 10 MB/s took 12 seconds,
  against 34 seconds from the first one alone.
  - Only the exact same version of a game counts, and what another server sent is tested before it is added.
  - It works with every server you have saved, a NAS too, and they need nothing new.
  - If a server drops out, the others take over its games. If the splitting itself fails, the pull says so and goes on the usual way, with the details in the log.
  - [How it works](docs/servers.md#split-a-pull-between-servers)
- **Try all servers**: one tick box in **Push to all...** and **Pull from all...** that ticks every server that is ready.
- **A lightning bolt and a fireball.** The bolt lights up when you split pulls between servers. The fireball marks what deletes games: **Wipe target...**,
  **Mirror...**, the **Remove** buttons, deleting left-out games, and **Exact copy**. Beside a tick box it only burns while the box is ticked.
- The **B** and the **f** of the pixel lettering are redrawn, so the title reads better.
- For developers: `dat-seed` no longer replaces a shipped database with an older one.

## 2.3.0 (2026-12-27)

- **Three new systems: Neo Geo CD, Atari Jaguar and Amiga.** Build them, add to them, see what is missing, get box art, use Top games and genres, and
  copy them to your devices (not every device runs all three; the export says which BIOS files are missing). Tick them on the **Collection** tab to include them.
  Jaguar means cartridges, not Jaguar CD. Amiga means WHDLoad games (`.lha`), which need no disk swapping; floppy images are left out. More in
  [the guide](docs/systems.md#cartridge-systems-and-computers).
- The list of systems on the Collection tab has five columns, so all 39 fit in the same window.
- The small "e" in the pixel letters of the window has a full bar now, so it no longer looks like a Greek letter.
- **Versions of hosts and clients.** Every host shows its version after its name, in the list of servers, Push to all, Pull from all and the
  message boards. A host shows the version of each client, on its message board and in Host my collection, and marks the ones that are older
  or newer than its own. Clients with 2.2.1 or older show as "old version".
- **Direct messages** now read `Attic ♥──► Handheld (Thinks you're cute)`, with the names of both devices.

## 2.2.1 (2026-12-27)

- **Your first game for a system.** **Add acquired games now** can start a system your collection doesn't have yet, when it is ticked and you have no sets
  for it. Before, it told you to build the system first, and that found nothing to build.
- **Loose `.chd` files** in your acquired folders are recognised by the disc inside them, for every disc system. Nothing else to install.
- Floppy disk and tape images, such as MSX `.dsk`, are now named as not supported instead of not recognized.

## 2.2.0 (2026-12-27)

- **MSX and MSX2.** Both share one folder, with MSX2 games tagged `(MSX2)`, and go to the right place on every device that plays
  them. Cartridge games only: disk and tape images are not read.
- **3DO.** A new disc system, checked against Redump. The emulator needs a 3DO BIOS from you, except on the Analogue Pocket.
- Both come with their game databases, box art, missing lists, genres and ratings. BananaOS has no emulator for either.
- **Loose `.rom` files** in your acquired folders are now recognised as games when they are not in a folder named after a system.

## 2.1.1 (2026-12-27)

- The **Rewind...** button has its left edge back.
- On the Regions tab, the list and its scroll bar no longer overlap.

## 2.1.0 (2026-12-27)

- **Send a log to the other side.** **Send log...** on the message board sends the log of your last run, or a file you choose. The other side can read,
  copy and save it.
- **Longer messages.** 4,000 letters instead of 1,000, on several lines (Shift+Enter), with a counter near the limit. A message that is too long is no longer
  cut without a word: it isn't sent, and you are told.
- **Nintendo 3DS `.cia` and `.cxi` files** are made into `.3ds` games, which emulators open without installing. Encrypted ones, updates and DLC are left
  out, with the reason in the report.
- **Disc images with several sessions** (`.nrg`, `.mds`, `.ccd`), such as Dreamcast games made for a CD-R, become a `.cue` that keeps them.
- **Message board:** the newest message stays in view when you make the window narrower, and a long line about the connection wraps
  instead of being cut off.

### Wi-Fi sync, now both ways

You could already copy games to a handheld over Wi-Fi. Now you can also **add the games on it to your collection**, and the card never leaves the device.

- Turn on SSH or SFTP on the handheld, and save it as a server on the **Servers** tab (**Add**, then **Test**).
- On the **Devices** tab, press **Over Wi-Fi...** and choose it.
- **Export now** sends it what it doesn't have yet. **Add games from this device...** goes the other way.

Adding shows what's new and asks first. Only games your collection doesn't have by name are fetched, then checked by your rules like any other game. Nothing on the
device is changed. In a terminal: `update --from-device server:NAME --device Onion`. [More about it](docs/devices.md#adding-games-from-a-device)

### Want to help?

**We're looking for macOS testers**, as we have no Mac to try things on. Linux and handheld reports are welcome too: [how to help](../../README.md#-want-to-help).

## 2.0.0 (2026-12-27)

- **A new look: Chameleon.** Purple, orange and lizard green, straight from Kid's poster, with 16-bit lettering on the title, tabs, buttons and
  headings. Lists and longer texts keep plain letters, so they stay easy to read. The scroll bars match now too.
  - Liked it better before? **Settings > Colours and lettering > Original** brings the blue one back. Boring, but it's all yours.
  - The letters come with the tools, and nothing is installed on your computer. They are based on
    [Pixelify Sans](https://github.com/eifetx/Pixelify-Sans) (SIL Open Font License), with some of them drawn anew.
- **Tidier resizing.** Make a window bigger, and buttons that stand in line stay in line. **Close** is always in the right-hand corner.
- **One version of the tools, in Python.** The PowerShell scripts are gone, as announced in 1.31.0. The Python version does everything they
  did and more, and on Windows the `-windows` download needs nothing installed.
  - **You used them?** Your collection, settings, saved devices and servers carry over: open the window and go on. If a shortcut or a scheduled
    task of yours starts a script, change it: the [legacy PowerShell guide](docs/legacy-powershell.md) has the new command for each one. It also
    keeps their instructions, for version 1.31.0, the last one with them.
  - A copy from a zip that updates itself takes the old scripts away. A script you changed, or a file of your own in that folder, stays.
- **The guide is shorter**: every option is written the one way you type it, and the pictures show the new look.

## 1.31.0 (2026-12-27)

- **Pull only the genres you like.** **Pull new games...** and **Pull from all...** have a **Genres** choice: tick Puzzle and Role-playing,
  say, and only those are fetched. Your rules, regions and systems count as well, and the choice is kept until you close the program.
  In a terminal: `remote pull NAME --genre "Puzzle,Role-playing"`, also with `--all` and `--plan`.
- **Filter by genre in every list of games**: missing games, skipped games, the games for a device, what is on a device, and the games of a
  server. The names are now the same for every system.
- **Many more games have a genre**, on Nintendo DS, 3DS, Commodore 64 and Pokemon Mini above all, where hardly any did. This is for
  the lists and for pulling: what your rules leave out of a build doesn't change.
- **Pull new games...** asks in a window of its own, with **Pull now** and **Only show what would be fetched**.
- **Check for updates shows what's new first**: the notes of every version since yours, with **Update now** and **Not now**. Copies made
  with git ask as well now, instead of updating right away. **What's new...** on the Settings tab shows the notes again.
- **Big jobs say how far they are.** Unpacking a PlayStation 2 disc could look stuck for many minutes. Now anything that takes longer than
  about 10 seconds shows its progress, in the log and on the bar: unpacking, packing, checking, reading, copying, converting and
  downloading. An export and other copies also say about how long is left. Quick jobs stay quiet.
- **The PowerShell version is retired.** 1.31 is the last version with its scripts: 2.0.0 removes them. The Windows download
  runs without installing anything, so it is no longer needed. Open the Python window instead: it reads the same settings, reports and
  collection. If you run the `.ps1` scripts yourself or on a schedule, switch to the [Python commands](docs/commands.md) before 2.0.0.

## 1.30.0 (2026-12-27)

- **Check for updates now installs the update** in a copy that came from a zip. Say yes, and it downloads the new version of the same kind
  of zip, checks that it arrived intact, puts the new files in place and opens the window again. Nothing else to install, no git.
  - Your settings, paired devices and collection stay as they are. If anything goes wrong, or it is cut off, the old version comes back.
  - Say no, and the download page opens, to update by hand as before. The PowerShell window still opens that page.
  - Coming from 1.29.0 or older? Unzip this version over your copy once more; from then on the button does it.
- **⏪ Rewind...** is bigger, and stands beside what a run does.

## 1.29.0 (2026-12-27)

- **Rewind: undo for your whole collection**. A bad pull, a bad build, a rule that threw out too much, even a wipe: take it back.
  The games a run added go, the ones it deleted or replaced come back, and the cover art, reports and lists with them. Go back over as many
  runs as you like, and **Redo**.
  - Nothing to switch on: every run that changes the collection is recorded. **⏪ Rewind...** is on the Collection tab; `rewind` in a terminal.
  - What a run deletes is moved to `<collection> rewind` instead, up to a limit you choose (10% of the free space unless you change it).
    A red **?!** box says when a run may delete more than that, and what couldn't come back.
  - A run, or a rewind, that was cut off halfway can still be taken back. Files you changed yourself since are left alone.
  - **Wipe target...** asks whether to keep the games for Rewind. See [the guide](docs/rewind.md).

- **Your rules now know what kind of game a disc game is**. Puzzle, racing, sports, quiz, board and learning games on PlayStation,
  PlayStation 2, PSP, Saturn, Dreamcast, TurboGrafx-CD and Sega CD were only recognised by words in their title; now by their genres, for
  about nine in ten of them. A game that is also something else stays, and so do kart and combat racers and arcade sports games.
  **If you leave out racing or sports games, your next build leaves out more disc games than before**, and with *Also delete left-out games*
  ticked it deletes them from the collection. Press **Plan** first to see which; **Rewind** takes it back.

- **Windows: nothing to install any more.** A new download, ending in `-windows`, brings its own Python and 7-Zip: unzip it and double-click
  `Start ROM Utilities.cmd`. The other zips stay as they were, for macOS, Linux and your own Python.
- **Portable, with one tick**: **Keep my settings with these tools** on the Settings tab moves your settings, exceptions, saved devices
  and servers into the tools' folder, for a USB drive you use on several computers. No more `portable.txt` to make by hand.
- **A drive with another letter is found again**: when the drive with your collection or your games gets another letter, or is plugged into
  another computer along with the tools, the saved folders follow it.

- **The PowerShell version has caught up.** It now does everything the Python version does, in its window and on its command line: all of the
  above, and what was marked "Python only" in the releases since 1.20.0. That is Sega CD, Vectrex, Atari 5200 and `.pbp` files; better versions
  swapped in, cold storage and games added from a device; exact copies and top games per system; hosting over the internet with its password,
  **Kick** and **Pull only**; **All boards**, **Push to all...** and **Pull from all...**.
  - Python only, still: building several games and systems at once, and the add-on for faster zipping. A big build is several times faster there.
- **Fixed: a cold storage zip could be left without its older games** if a run that added to it was cut off (a power cut, or **Stop**) right
  after it stored a game that is a `.zip` itself. The next run now notices, and puts the archive back as it was. Runs that finished are fine.
- Fixed: Top games in the PowerShell version stopped with "Argument types do not match" when multi-game carts were kept.

## 1.28.0 (2026-12-26)

- **Kick** (Python only): disconnects a client from your hosted collection now, without taking its key away. It is turned away for five
  minutes, is told so, and can then connect again. In **Host my collection...** and the host's **Message board...**, or `host kick NAME`.
- **Strangers who keep trying are blocked** (Python only): an address on the internet with ten refused logins isn't looked at any more until
  it has been quiet for ten minutes, and the log says so once. Clients with a key you let in are never blocked by it.
- A direct message on the message board is marked **(Thinks you're cute)** instead of "only" (Python only).
- Messages on the message board are always in the order they reached the host, to a fraction of a second, also when several devices write
  at once and on the **All boards** tab. Times are shown as 9:07pm (Python only).
- The Collection tab's list of folders is taller, with its four buttons evenly spaced beside it (Python window).
- The front page and [Getting started](docs/getting-started.md#carrying-it-with-you) say how to carry the tools and your collection on one drive.

## 1.27.0 (2026-12-26)

- Fixed: **Pull new games...** and **Pull from all...** fetched games for every system, also those not ticked on the Collection tab
  (Python window). They now fetch only for the ticked ones, and the question names the systems, regions and rules a pull goes by.
- **Passwords of your servers are asked once** (Python window), also the internet password: again only after you disconnect from that
  server, close the program, or the server refuses the password.
- **Region in every list of games** (Python window: Choose games..., missing, skipped, export and device lists): a region filter, and sorting
  by Region puts your own regions first, in your order. An arrow shows which column a list is sorted by.
- **Direct messages have their own colour** on the message boards (Python window).
- **Quicker pulls of small games** from a ROM tools host far away (Python only): 8 at once instead of 4. Big disc games stay at 4.
- `remote push --all` and `remote pull --all` with `--only` keep to each server's own systems.

## 1.26.0 (2026-12-26)

- **All boards** (Python only): a second tab in the connection window shows the message boards of all your servers in one list, each
  message with its board's name. Click a message to answer on its board. **Connect to all** connects to every paired host at once.
- **Push to all... and Pull from all...** (Python only): the servers you tick, one after the other. Those that are off, or refuse pushes
  from this computer, are skipped. In a terminal: `remote push --all` and `remote pull --all`, with `--except NAME` to leave one out.
- **Tidier windows** (Python window): every tab and box was measured again, so rows are evenly spaced, texts line up with their buttons, and
  gaps are the same everywhere. The Servers tab names the server you picked, which its buttons work on.
- Fixed: **Systems and rules...** for a device didn't show Arcade: it was past the edge of the box (Python window).
- The Add games tab says which systems it adds games for: those ticked on the Collection tab (Python window).
- Fixed: a host setting changed in the first seconds of a host's very first start, such as **Pull only**, could be lost.

## 1.25.0 (2026-12-26)

- **Several systems at once on an SSD** (Python only). New cartridge systems are built up to four side by side when your sets, your
  collection and the temporary folder are all on an SSD. On other drives it stays one at a time. `update --systems-at-once 1` turns it
  off. See [speed](docs/speed.md).
- **Archive to cold storage: Show them...** lists the acquired files whose games aren't in your collection, and why (Python only).
- **Your missing games, from more tabs** (Python only). **Missing games...** is now on the Collection, Rules, Regions and Devices tabs too;
  on Add games it was called **Choose games to add...** On the Servers tab, **Missing here...** is your own list and **Missing on
  server...** the server's, and each list says at the top whose it is.
- The front page and guide say that the internet password for hosting is optional.

## 1.24.0 (2026-12-26)

- **Adding acquired games swaps in better versions** (Python only). An acquired file that is a newer revision, a region you prefer, or a
  copy the game database knows takes the place of the one in your collection. The old file isn't deleted: it moves to a folder next to
  your collection, such as `Curated ROMs replaced`. On by default; untick it on the Add games tab, or use `--no-swap`.
- **Archive to cold storage** (Python only). After adding acquired games, pack them into a new or existing zip or 7z. Every file is read
  back and compared before the originals are deleted. The window shows how zip and 7z compare, and warns before adding to a big 7z.
- **Add games from a device** (Python only): **Add games from this device...** on the Devices tab adds the games on a card that your
  collection doesn't have. It knows the folders of each kind of device, and only reads the card.
- **Host on your own network only, or on the internet too.** One tick box in **Host my collection...**, **Let devices in from the
  internet too** (`host internet --allow on` / `off`). Unticked, the host refuses every login and pairing from outside your network, even
  with the right key and password, and leaves your router alone. It starts unticked unless you had set up internet hosting already. The
  box is in the Python window; a PowerShell host follows it too.
- **Fixed: on the Add games tab the folder field ran under the Add folder... button** (Python window).
- **Fixed: the progress bar ran across the Stop button** on the tabs without Run, such as Log (Python window).
- **Clearer report after adding games** (Python only): a file that wasn't added says **not added** and why, instead of **kept**.
- **Top games: your own number for each system** (Python only). The Top games tab takes any number instead of five fixed ones, and
  **Per system...** a number for each system, as the Devices tab does. In a terminal: `top-games --top 50,PS1=25` or `--top 100,discs=25`.
- The front page and guide say so too.

## 1.23.0 (2026-12-26)

- **Security: Send my key gives the key as little as possible** (both versions). It is limited to file transfer, with no command line,
  programs or tunnels, and it can only read unless you choose **Pull and push**. If the server can't limit it, it is taken out again.
  The first time, the window shows what sending a key means; **Safety notes...** opens that again. **If you sent a key with 1.22.0 or
  older, send it again**: it has no limits, and this replaces it. For a computer that hosts with these tools, use **Pair...** instead.
- **Fixed: the log stayed empty while a step ran** (Python window on Windows, since 1.15.0). A build, or **Add acquired games now**, showed
  only the headings, so a long run looked stuck; it did its work, and the saved log had every line. The lines show as they come again.
- **Host my collection: no empty arrivals folder** (Python only). The folder next to your collection is made when a client sends a game,
  and taken away once nothing is waiting in it.
- **Clearer progress** (Python only): **Identified 1210 of 2920** with about how long is left, on every tab. Adding games no longer warns
  about missing source folders it doesn't read.
- **New systems: Vectrex and Atari 5200** (Python only), for the collection, cover art, missing lists, top games and every device; the
  Analogue Pocket's cores need `vectrex.bin` and `5200.rom`. If you chose your systems before, tick them on the Collection tab.
- **PlayStation `.pbp` files** (Python only): a disc packed for the PSP is turned back into a `.cue` with its tracks, and found in the
  database by its contents. Several discs in one file work. Games bought from Sony's store are encrypted and stay left out.
- **Pull only, for one client** (set in the Python version only for now): in **Host my collection**, pick a paired client and press
  **Pull only**. It can copy games from the host, and send or delete nothing; your other clients still can. In a terminal:
  `host pull-only NAME`. A PowerShell host follows it too.
- **Much faster zipping of disc games, with an optional add-on** (Python only): **Get faster zipping...** on the Settings tab, or
  `fast-zip get`, fetches a 300 KB add-on into your own folder with one click. Measured: a disc track is zipped about 8 times faster, for a
  zip 1 to 2% bigger. Nothing needs it: without it, Python's own library does the work. A build in a terminal offers it once.
- **Cartridge games are zipped two to three times faster** (Python only), for zips up to 1% bigger. Zips you have stay as they are.
- Collection tab: a little more room between **What a run does** and the **All** and **None** buttons.
- **Plan, Run and Wipe target...** are now only on the Collection, Rules and Regions tabs, which decide what a build does. On Add games,
  Settings and Log they looked like buttons of that tab, but started a full build. Those tabs use the room, and **Stop** shows on every
  tab while something is running.
- **Add games** tab: shows which collection the games are added to (the target of the Collection tab).

## 1.22.0 (2026-12-26)

- **Sega CD / Mega-CD** (Python only for now), from your sets to every device: identified against Redump or by the mark on the disc,
  with cover art, a missing list, ratings for the top games, ROM hacks, and export to OnionOS, the Analogue Pocket, MustardOS,
  BananaOS, AmberELEC, Knulli, RetroArch, RetroPie and Batocera. The versions that need a 32X as well are kept apart, tagged (32X).
- **Exact copy of what a device should have** (Python only for now): tick **Exact copy** on the Devices tab, and Export now first
  shows the games on the device that you have since unticked or left out. You choose which to remove; saves stay, and your
  collection keeps every game. **On this device...** has a **Remove games...** button for the same without copying. In a terminal:
  `export --exact`. It is off unless you turn it on.
- **Faster exports to Knulli, AmberELEC and BananaOS** (Python only for now): the tools remember which NES games are Famicom Disk
  System ones (and which are WonderSwan or Neo Geo Pocket without Color), so only new and changed files are opened.
- **Refuse all pushes** (set in the Python version only for now): a tick in **Host my collection**, for pull-only clients, such as a computer the
  kids use. Clients can still pull, and send or delete nothing. The host itself refuses, whatever the client is set to. In a terminal: `host accept --pushes off`. A PowerShell host follows the setting too.
- **Front page and guide**: a new picture of how hosting works, shorter texts, and host and client as the words for the two ends.
- **Fixed: only one disc was kept of games whose discs have names of their own** (Python only for now), such as Command & Conquer
  (GDI and NOD), Gran Turismo 2 (Arcade and Simulation) and Metal Gear Solid 3 - Subsistence, or a revision of just one disc. To
  complete a collection, run it again with those sets among your sources: the game's zip is made again with all its discs. The same
  goes for a second disc you find later.

## 1.21.1 (2026-12-26)

- **On this device...** no longer seems to hang with a big collection on a slow disk (Python only for now). For BananaOS,
  AmberELEC and Knulli it opened every NES game, hacks included, to find the Famicom Disk System ones, which could take many
  minutes. It now lists whole folders at a time, shows what it is looking at, and has a **Cancel** button.
- Fixed: several programs of one device connecting to a host over the internet at the same moment could be refused, though the
  internet password was right (Python only, as that password is).
- **A new front page, and the guide in pages**: the long README is split into a page per subject (the `docs` folder), with
  pictures of the window, Python examples first, and a list of where to find what. Old links still lead to the right place.

## 1.21.0 (2026-12-26)

- **Only the best games, per system** (Python only for now): **Top games...** on the Devices tab takes a number for
  each system, so a handheld can get every cartridge game and the best 50 of each disc system. `--top` takes `discs=50` or
  `PS1=50,SAT=25`. The PowerShell version doesn't export to a device set up like that.
- **Hosting: an internet password** (Python only for now). A device outside your network now needs its key *and* the internet
  password you set on the host, so a lost device or a copied key opens nothing. On by default: **if your devices reach your host
  over the internet today, set that password** (Host my collection), or untick it there to go on with keys alone. On your own
  network nothing changes. A PowerShell host lets nobody in from outside while it is on.
- **Hosting over the internet, set up for you** (Python only for now): **Internet...** in Host my collection asks your router
  to open the port while you host, and closes it afterwards. If that can't be done it says why, and lists the steps to do it
  by hand with your own network's details filled in (`host internet`).
- **Hosting without a window** has a guide in the README, and `host service` prints a ready-made setup that starts the host
  with the computer, on Linux, macOS or Windows (Python only for now).
- Host my collection says more clearly that its three ticks are about what devices may **send** to your collection. What they
  copy from it follows their own rules.
- A new device no longer hears "Test it first" about a computer it isn't paired with (Python only for now). Connect, Push, Pull
  and, from outside your network, Test now offer to pair, and the messages say that pairing is what is missing.

## 1.20.0 (2026-12-26)

**From now on, Python comes first.** In this release the Python and PowerShell versions still have the same features
(only Python's faster builds are its own). After it, new features come to the Python version, and the PowerShell version
catches up at major milestones only. It isn't going away, and these still come to both right away: fixes for anything
that could lose or damage files, security fixes, and changes to the files both versions share. Each release says which
features are Python only for now. If you use the PowerShell version, you can switch any time: Python uses the same
collection, settings and saved devices. [How to start it](README.md#use-the-python-version-if-you-can).

- **Using the tools from several PCs** (opened from a shared folder): each PC now keeps its own reports, in its user folder
  beside the logs, so one PC's plan no longer replaces another's. The first run copies the ones you have.
- **One PC at a time changes a collection.** While a run does, a run on another PC stops and says which PC is working on it.
  Games that devices send to a hosted collection wait their turn.
- The list on the **Regions** tab has a scroll bar in the Python version too, so it shows that there are more regions below.

## 1.19.0 (2026-12-26)

- **Export to Knulli**: a kind of device of its own on the Devices tab, instead of using Batocera's. Box art shows on the
  handheld, Famicom Disk System, WonderSwan and Neo Geo Pocket games go to their own folders, and the export names missing
  BIOS files and systems the handheld has no folder for. Works on the card and over Wi-Fi (see the README).

## 1.18.0 (2026-12-26)

- **Export to MustardOS (muOS)**: a new kind of device on the Devices tab. Games go into the folders muOS knows, or the
  ones already on the card, with box art where muOS shows it. The export names missing BIOS files, and also works over
  Wi-Fi (see the README).
- **Export to BananaOS and AmberELEC**: two more kinds of device, with games in their own folders, box art where they
  show it, and missing BIOS files named. Famicom Disk System games go to the folder both keep for them. On AmberELEC the
  box art is added to each system's `gamelist.xml`; everything already in that file stays. Both also work over Wi-Fi.
- **On this device...** on the Devices tab lists every game for a device: on it, not copied yet, or left out and why, and
  the games only the device has. Tick a left-out game to make it an exception of that device; the next export copies it.
  Works for a card and over Wi-Fi. Command line: `--games-list` / `-GamesList`.
- **Leave out games from regions I didn't tick**, on the Regions tab (`--only-regions` / `-OnlyRegions`). Off unless you
  tick it: the regions then only say which release you prefer. For one device only, tick **Other regions** under
  **Systems and rules...** (`--leave-out regions` / `-LeaveOut regions`). Your exceptions always stay.
- Fixed: adding a source folder could add a game you already have a second time under another name ("Baseball (2)"), and
  skip a different game with the same title. A run with **Also delete left-out games** removes such doubles.
- Fixed: Russia counted as part of Europe, so Russian releases were taken as European ones. It is a region of its own now.
- When a game exists in none of your regions, or only in single European countries, a version in English is preferred.
- Fixed: arcade games unticked in **Pick games...** were exported all the same.
- Fixed: a device saved by the PowerShell version without systems of its own could end in "Nothing to export".
- Fixed: on some Windows PCs, opening `romtools-gui.pyw` also opened a command prompt.
- **Four more systems on the Analogue Pocket**: Nintendo 64, Nintendo DS, PlayStation and TurboGrafx-CD now export
  to it. Nintendo 64 games are converted to the byte order its core reads, and each disc gets a folder with its
  `.cue` and `.bin` files. The export names the BIOS files still missing from the card. PlayStation then needs its
  game files, made with Pocket Sync or pupdate (see the README).

## 1.17.0 (2026-12-25)

- **Choices per device**: **Systems and rules...** on the Devices tab gives a device its own systems, kinds of
  games to leave out, and only the best-rated N games of each system. Saved with the device; your collection
  never changes. Command line: `--device-only`, `--leave-out`, `--top` / `-DeviceOnly`, `-LeaveOut`, `-Top`.
- **Export over Wi-Fi**: **Over Wi-Fi...** copies to a handheld, phone or computer over SFTP, in the folders it
  expects (`--destination server:NAME` / `-Destination server:NAME`). Add it on the Servers tab first.
- **Direct messages**: on the message board, pick a device beside **To:** and only that device sees the message.
  The server needs this version too.
- **Acquired games anywhere**: the acquired folder is searched in all its subfolders, whatever they are called. Each
  game's system is worked out from the file (discs included), and **Add acquired games now** shows what it found, by
  system, and asks before adding. `--list-acquired` / `-ListAcquired` only shows it.
- Fixed: two runs at the same moment could stop one of them ("used by another process", the fingerprints file).
- Fixed: Generic export profiles made by the PowerShell version were saved in the tools folder, and moved to your
  own files only on the next start.

## 1.16.1 (2026-12-25)

- Fixed: the desktop shortcut of the PowerShell window showed a console window for a moment. Run
  `Start-RomGui.ps1 -CreateShortcut` again to renew yours. (`Start-RomGui.cmd` still shows its own, briefly;
  PowerShell's no longer follows it.)
- Fixed: closing the PowerShell window forgot the Python window's **Work on at once**, **Keep unpacked sets** and
  **Faster disc zips**.

## 1.16.0 (2026-12-25)

- **New tabs in the window**: Collection, Rules, Regions, Add games, Devices, Top games, Servers, Settings, Log.
  The Steps tab is gone: what a run does is on Collection, the rest on Devices and Settings. Your choices are kept.
- **Devices** tab: **Plan export** and **Export now** copy to a device without a full run. Choosing a saved
  device or a folder no longer makes every run copy to it: tick **Also copy to this device at the end of every run**.
- **Settings** tab: folders, zipping, game databases, the update question and **Reset window settings...**.
- **Add games** tab (was Missing): **Choose games to add...** comes first, the games you got below it.
- Collection also lists the folders of your `sources.txt`, and marks the ones that are not there now.
- Regions: the ticked ones move to the top, in your order.
- Rules: command-line names are in the tooltips; the tick that deletes left-out games is on its own line, in red.
- **Wipe target...** asks about the scan workspaces when it shows what would go, not on the Collection tab.
- The update question before a run comes once a day at most, and can be switched off. In a copy from a zip,
  **Check for updates** says when there is a newer version and opens its page.
- Plan, Run and Wipe are hidden on tabs with buttons of their own (Devices, Top games, Servers).

## 1.15.0 (2026-12-25)

- **Online gems**: every saved server on the Servers tab has a gem, green when it answers and red and
  hollow when it doesn't. On the computer that hosts, a row of gems shows which of your devices are
  connected; the host's settings box, the connection window and the message board show them too. The device lists now
  also name the devices with a key that haven't been here since hosting started.
- **Spinner**: a small turning ring beside the status line while something runs, and while
  hosting starts or a connection is being made.
- **Wrap lines**: a tick box on the Log tab and in the host's box folds long lines in every log window, and is
  remembered. The Python window's logs also have a scrollbar along the bottom now, and no longer jump sideways.
- Fixed: the Python window opened a black console window for every program it used (rclone, 7-Zip, git...)
  during pushes, pulls and builds. `Start-RomGui.cmd` starts its console minimised.

## 1.14.0 (2026-12-25)

- **Your own servers (SFTP)**: `remote` / `Sync-Remote.ps1`, and the new **Servers** tab
  in the window. Pushes the collection to your own server, NAS or handheld with rclone (Windows, macOS,
  Linux; **Get rclone** downloads it and checks its checksum). A push sends only the games the server
  doesn't have and lists the rest as "already on the server"; it never deletes or overwrites anything there.
  **Mirror** also deletes there what the collection no longer has: never saved, never automatic, and
  only after you give the mirror password you set (only a salted hash is kept). That password guards
  against deleting by accident from this computer; it doesn't protect the server. Log in with an SSH key
  (recommended), ssh-agent or a password (never saved, masked in logs). The server's key is checked
  on every connection, and a push stops if it changes (read with `ssh` when Windows' own `ssh-keyscan`
  can't, as with the newest OpenSSH servers). A mirror leaves a host's own version
  of a game alone when the host turned yours down. Cover pictures go only with their game. **Auto push** is off unless you
  tick it while connected, and asks "Proceed with auto push?" after a run before it sends anything
  (`--push NAME` / `-Push NAME` pushes for one run, `--no-push` / `-NoPush` skips it).
- **Pull new games...** (`remote pull` / `Sync-Remote.ps1 Pull`): fetches what your collection is missing
  from your server, as this computer's own rules and regions want it, and adds it like a build does.
  Games that can't be added yet (their system isn't built here) wait in a `<collection> pulled` folder; it says so at the end.
- **Choose games...** (`remote games`, `pull --pick` / `Games`, `Pull -Pick`): the full list of a server, with a
  search and filters for system, genre, type and your rules. Ticked games are fetched whatever your rules
  say and go on your exceptions (`=Title`: only the game with exactly that name).
- **Connect** (`remote connect`, `remote message` / `Connect`, `Message`): a window of its own showing which of your
  devices are connected to a host, and a message board they share. Closing it only disconnects.
- **Host my collection...** on the Servers tab (`host` / `Host-Collection.ps1`): this computer as the
  server for your own devices, with nothing to set up on it but rclone. Off until you start it, and it
  stops when the window closes. Devices read the collection and can't change or overwrite
  anything in it. A game they send is added when the collection is missing it, checked, renamed and
  cleaned up like in a build; otherwise it is rejected and the device is told why. They log in with a key (from anywhere; **Revoke** takes it away and cuts the connection) or with the home
  password (on your own network only; only a salted hash is kept, and guessing is blocked). The window
  shows the address, the key fingerprint, who connected and what arrived. On the other device, add a
  remote and tick **It is a ROM tools host** (`--tools-host` / `-ToolsHost`).
- Every window that opens from the main one can be resized and maximised: lists and text grow with it, and it never
  gets smaller than what it holds.
- **Collection to host**: a folder of its own to host, apart from the Collection tab's target, so you can host
  one collection while you work on another. Blank: the same one.
- **What to take from your devices** (`host accept` / `Host-Collection.ps1 Accept`): the host decides whether to
  take only the regions it ticked (on), reject other versions of a game it has (on), and apply its other
  rules too (off).
- **Pair a device...** on the host, **Pair...** on the device (`host pair` and `remote pair NAME` /
  `Host-Collection.ps1 Pair` and `Sync-Remote.ps1 Pair NAME`): lets a device in with its key without copying
  it by hand. The host shows a one-time code for ten minutes; the device sends its public key with it, and the
  host shows its name, address and key fingerprint for you to let it in or turn it down.
- **Deletes on a host need its delete password**: set on the hosting computer, which checks it itself
  (`host delete-password` / `Host-Collection.ps1 DeletePassword`); off until you set one. **Mirror...** on
  the other device asks for it. It is never sent (only proof of it is), guessing is blocked, and the games go to
  a trash folder next to the collection, where they stay until you delete them.
- **Nicknames for your servers**: a name to show instead of the short one, such as "Living room PC"
  (`remote add NAME --nickname` / `-Nickname`). Commands take either.
- **Missing games...** on the Servers tab: fetches the games a server doesn't have and shows
  them in a window with a search and filters for system, type and where to get them (`remote missing NAME` /
  `Sync-Remote.ps1 Missing NAME`).
- **Key help...**: how to make an SSH key and add it to your server as an authorized key (Linux, NAS,
  macOS, handhelds, and Windows' OpenSSH Server, administrators included). **Make a key for me**
  (`remote make-key` / `Sync-Remote.ps1 MakeKey`) makes `romtools_ed25519` in your `.ssh` folder (an
  existing one is kept) and fills it in; **Copy public key** puts the line for the server on the clipboard.
  **Send my key to a server...** (`remote send-key NAME` / `Sync-Remote.ps1 SendKey NAME`) adds your key
  to a password remote's `~/.ssh/authorized_keys` (labelled with the remote's name, this computer and
  the date; the old file is kept), then switches the remote to the key once logging in with it works.
- Names with accents show correctly in pushes, and in the PowerShell version count as already on the
  server instead of new.
- Pushes and mirrors started in the window always use the target folder it shows, even when `ROM_TARGET`
  names another.
- The game list windows of the Python version no longer fail when you switch systems with a search on.
- Every window was checked for text and buttons that didn't fit: clipped buttons and labels, squeezed
  scrollbars in the Python game lists and overlaps are fixed in both versions.
- **Pick games...** no longer lists arcade cover pictures as games.
- Logs mask any setting whose name holds PASSWORD.
- Messages, buttons and labels follow one style in both versions: the first word starts with a capital.

- **Dreamcast `.cdi` images** (DiscJuggler), loose or in archives, in both versions: homebrew, prototypes,
  translations and games you have no other disc of. They are checked and go in the game's zip as they
  are, since Dreamcast emulators read them. An official disc of the same game always wins. Exporting, sorting
  and importing links know them too.
- **English fan translations of disc games** are kept as `Game (Translated)` when there is no official English
  version, as for cartridges, and are no longer mistaken for the official release. `--drop-translations` /
  `-DropTranslations` and the homebrew and prototype rules now work on disc games by the tags in their names.
- Disc builds no longer keep BIOS packs, emulators and tools found in a set as if they were games, and say
  so when an archive only holds other archives. A game Redump doesn't list keeps all its discs, not just the first.
- Your own files now live in your user profile instead of the tools folder, so a newer version unzipped
  into a new folder still has them: the window's settings, your sources file, exceptions, extra
  databases, saved devices, Generic profiles, the window's picture and the logs. Windows:
  `%LOCALAPPDATA%\romtools`; macOS: `~/Library/Application Support/romtools`; Linux:
  `~/.config/romtools` (logs in `~/.local/state/romtools/logs`). The first run moves them there once,
  copying and checking each before removing the old one. `ROM_USER_DIR` picks another folder; a
  `portable.txt` file in `tools/roms` keeps everything there, as before (for a copy on a USB stick).
- **Reset window settings...** on the Steps tab: every choice in the window back to its default. Your
  old choices are kept as `gui-settings.bak.json`; your sources, exceptions and saved devices stay.
- Faster disc builds (Python): a disc game's tracks are zipped straight from where they are, under
  their new names, instead of being copied to the temporary folder first. That is one less full write
  of every disc, which counts most on USB and other hard drives, and disc games need less temporary
  space, so more of them fit in the space budget at once. The zips hold the same files as before.
- Two new systems: **Master System** (`SMS`) and **SG-1000** (`SG1000`), in both versions and
  everywhere: building, sorting, missing lists, box art, top games, hacks and every export (Onion
  `Roms/MS` and `Roms/SEGASGONE`, the Pocket, RetroArch, RetroPie, Batocera). Their No-Intro
  databases and genre lists ship with the tools. A window that saved a list of systems shows them
  unticked: tick them on the Collection tab (or press All).
- Five more systems: **Atari 7800** (`A7800`), **ColecoVision** (`COLECO`), **Intellivision**
  (`INTV`), **Channel F** (`CHANF`) and **Pokemon Mini** (`POKEMINI`), the same way, with exports to
  Onion (`Roms/SEVENTYEIGHTHUNDRED`, `COLECO`, `INTELLIVISION`, `FAIRCHILD`, `POKE`), the Pocket
  (`Assets/7800`, `coleco`, `intv`, `channel_f`, `poke_mini`), RetroArch, RetroPie and Batocera.
  Atari 7800 games match whether or not they carry the 128-byte `.a78` header, and keep it; with
  both kinds of the same game, the headered `.a78` is kept, as every 7800 emulator reads it.
- Export leaves out games a device's emulator can't load, and names them in a warning (for now:
  SC-3000 `.sc` files on Onion and the Pocket). The collection itself keeps everything.
- Sort-Sources also recognises Lynx and 7800 files by their checksum without the header.
- The Collection tab shows the systems in four columns.
- Analogue Pocket export now covers the community cores for Atari Lynx, Atari 2600, Neo Geo Pocket,
  Virtual Boy, 32X and Commodore 64 cartridges (`Assets/lynx`, `2600`, `ngpc`, `virtualboy`, `32x`,
  `c64`), besides the new Master System and SG-1000 ones. The Lynx core needs `lynxboot.img`.
- The LaunchBox ratings shipped with the tools now include Nintendo 3DS, Master System, SG-1000 and
  the five systems above
  (the ratings file is read again from your last download once, as `launchbox-ratings-5.tsv`).

## 1.13.0 (2026-12-25)

- Sorted folders (`_rom-workspace`) explain themselves: each sort writes a `_READ ME.txt` (what the
  folder is, why it is worth keeping, how to record it again) and `_sources.txt` (a copy of its
  lines of your sources file), and ends by saying where the sources file is and why the workspace
  matters.
- New `sort-sources --reconnect` (`Sort-Sources.ps1 -Reconnect`; **Reconnect** next to *Sources to
  scan*): records a folder sorted before, in seconds and without sorting it again, after moving it to
  another drive or setting up a fresh copy of the tools. Entries that pointed to the folder's old
  place are moved to the new one. The warning about a source folder not found suggests it.
- PowerShell: Sort-Sources could fail at the very end, when recording the sorted folders ("Argument
  types do not match", a PowerShell 5.1 quirk with lists).

## 1.12.0 (2026-12-25)

- Every run keeps a log in `tools/roms/logs` (the newest 30 runs): everything it showed, with the
  version, system, command and settings at the top, and the full details of any error. Before, an
  error such as a file that could not be read showed only one line, and nothing was kept once the
  window closed. A failed run says where its log is; the window names it when a run finishes; Report
  a bug names it and has **Open log folder**. PowerShell keeps a transcript of each script in the
  same folder.
- A folder in your sources file that isn't there (moved, renamed, or on a drive that isn't plugged
  in) now gets a warning naming it. Before, it was skipped quietly, so a build after moving your
  sets could miss whole systems without saying why.

## 1.11.2 (2026-12-24)

- Docs: a new guide section, "A golden set: unpack the big packs once", on turning huge multi-game
  packs into a tidy one-zip-per-game collection to build and export from, with tips for speed. The
  front page lists the multi-core builds and links to the new section.

## 1.11.1 (2026-12-24)

- Docs, help and the window call the Onion device kind OnionOS, not "Miyoo Mini": OnionOS runs on
  more than one handheld. Examples name a saved device "Handheld".

## 1.11.0 (2026-12-24)

- Top games: three more sources vouch for games rated by too few people (they are ranked anyway when
  they score above the quality cut): IGDB popularity (a share of IGDB's "played" marks of 10 in a
  million or more; with the IGDB keys), speedrun.com (10 or more speedrunners; no key) and Wikipedia
  page views (20 or more readers a day; no key). Only the games under the vote bar are looked up, and
  the answers are saved in `dat\ratings` for `--max-age-days`.
- `_top games.csv`: the "RetroAchievements" column is now "Vouched by", naming each source that
  vouched for a game and its number.
- The Rating keys window is as tall as what it holds (Python).
- The repo's front page names every top games source, with credits.
- Top games: an answer cut off on the way (a dropped connection mid-download) is asked again, and no
  longer stops the run (Python).
- README: PowerShell's full-build time next to Python's (73 minutes against 22).

## 1.10.0 (2026-12-24)

- Disc games build faster (Python): as many at once as fit in 16 GB of temporary space (or half the
  free space, if less) instead of 4, biggest games first. PlayStation 2 DVDs still go a few at a
  time; Saturn, PlayStation and Dreamcast discs many more. The zips are the same as before. The six
  disc systems measured went from 11.4 to 6.0 minutes (Saturn 7.5 to 3.2).
- **Faster disc zips** (the window's Rules tab, `--fast-zip` with `clean-discs` and `update`,
  `ROM_FAST_DISC_ZIP=1`): disc zips at level 1 instead of 5. Measured: disc builds about 15% quicker
  (6.0 to 5.0 minutes), zips about 13% bigger (33.4 to 37.7 GB). Off unless you tick it. The games
  inside are the same.

## 1.9.0 (2026-12-24)

- Faster builds in the Python version (the PowerShell scripts are unchanged for now; they may get the
  same speed-ups later):
  - Cartridge games are identified and zipped a few at a time, disc games are unpacked and zipped
    four at a time, and arcade sets are read and zipped a few at a time. The files made are the same
    as before. A full build measured went from 61 to 27 minutes.
  - **Work on at once** on the window's Steps tab, or `--threads` with any command (`ROM_THREADS`):
    Automatic (up to 8), a number (1 = one at a time), or As many as possible (one per processor;
    disc games stay at 4).
  - `--keep-unpacked` (and a tick box on the window's Steps tab) keeps unpacked sets in the workspace
    after a build, so the next build skips unpacking them (that rebuild took 14 minutes). It uses as
    much disk space as the sets unpacked.
- Cover art: a dropped connection is retried, and one system's trouble no longer stops cover art for
  the others (Python and PowerShell).
- The window: the Pillow import no longer shows as a problem in code editors (Pillow is optional).

## 1.8.2 (2026-12-23)

- The project is public: Report a bug, START HERE and the README no longer ask you to request access
  before opening a GitHub issue (a free GitHub account is enough).
- A front page for the repository (README at its root).

## 1.8.1 (2026-12-23)

- MIT License for the tools; a Credits and licenses section in the README.
- The music button's tooltip credits the track: Sabrepulse - Famicom Connection (CC BY-NC 4.0).

## 1.8.0 (2026-12-23)

- `-DropMultiPacks` / `--drop-multipacks` (part of drop-all) also leaves out unlicensed and pirate N-in-1
  multicarts ("52-in-1", "Super 11-In-1"), and games split out of them; a dump No-Intro doesn't know counts
  when its name says pirate or unlicensed, or gives no region official carts were sold in. Official and
  homebrew compilations stay. The missing list counts them as "bootleg multicarts".

## 1.7.0 (2026-12-23)

- Names are full titles again: `The Legend of Zelda - A Link to the Past`, no longer
  `Legend of Zelda - A Link to the Past, The`. Games already in a collection keep their old names until
  that system is built again.

## 1.6.0 (2026-12-23)

- **Nintendo 3DS** (`3DS`, folder `Nintendo 3DS`): cartridge dumps (`.3ds` / `.cci`) identified against
  No-Intro's decrypted 3DS and New 3DS sets, kept unzipped as `<name>.3ds` (3DS emulators can't open
  zips). Games up to 4 GB are read a piece at a time; a trimmed dump is recognised by its padded checksum.
- Encrypted 3DS dumps are recognised (by No-Intro's encrypted sets, or the game's own header) and left out
  with "decrypt it first" in the report. `.cia` files are listed as not handled yet.
- Missing list, cover art, top games, wipe and export know the 3DS: RetroArch, RetroPie and Batocera
  (`3ds`); Onion and the Pocket skip it. Add ROM hacks leaves 3DS games out for now.
- Import-Links reads big loose files a piece at a time.

## 1.5.0 (2026-12-22)

- ROM hacks for **disc games**: PlayStation, PS2, PSP, Saturn, Dreamcast and TurboGrafx-CD games kept
  as zips are patched (PPF, xdelta, IPS, UPS, BPS...), file to file so big discs need no big memory.
  The hack is a new zip beside its base, its files and the names in its `.cue` / `.gdi` / `.m3u`
  renamed after the hack; a hack with a patch per disc becomes one zip. The base is found by the
  patch's own checks, the file name xdelta keeps, or the checksums and Redump names in the readme.
- **RUP** (NINJA 2.0) patches, found and checked by their MD5s, and **bsdiff** patches (unchecked: their
  base comes from the readme or your choice).
- **MSU-1** hacks: an SNES hack whose `.pcm` music is beside its patch gets its own folder,
  `SNES\<hack>\`, with the game unzipped and the `.msu` and `.pcm` files named like it. Wipe and an
  export with no hacks handle these folders.
- RetroArch soft-patching is not used: hacks are always patched copies, so they work everywhere.

## 1.4.0 (2026-12-22)

- ROM hacks: **xdelta** patches (`.xdelta`, `.vcdiff`), including the LZMA compression xdelta3 uses by
  default, with no program to install; the base is found by the file name xdelta keeps (or the
  readme), and the result is checked by xdelta's own checksums.
- **APS** patches for the Game Boy Advance (base found and checked by its size and block checksums)
  and the Nintendo 64 (by its cartridge id and header checksum, in any byte order).
- **PPF** 1.0, 2.0 and 3.0 patches (2.0 and 3.0 find and check their base by the piece of the game
  they keep). Cartridge games only: PPF and xdelta patches for disc games are not applied yet.
- A readme naming its base after other words ("Patch Super Mario World (USA).sfc") now finds it.

## 1.3.0 (2026-12-22)

- **ROM hacks**: `Add-RomHacks.ps1` / `romtools add-hacks`, and **Add ROM hacks...** on the window's
  Missing tab. Point it at a patch (IPS, IPS32, EBP, UPS, BPS), an archive of them or a folder; it
  finds each hack's base game (by the checksum in UPS and BPS patches, or the readme for IPS), patches
  a copy and puts it in the system's folder as `<hack title> (v<version>) (Hack)`. A table lets you
  tick, retitle and choose a base before anything is added. Each system folder's `_hacks.csv` lists
  the hacks added.
- Cover art gives a hack its base game's picture; an export with no hacks leaves added hacks out; a
  wipe removes them.

## 1.2.0 (2026-12-22)

- The pencil button in the poster's corner (or right-click the poster) puts your own picture on the
  window; **Kid-Boffo's poster (default)** brings the kid back. The icon is always the kid. The
  picture is copied to `custom-picture.png` (not in git), and both windows show the same one.
- The Python window uses Pillow for it when installed (every format, an exact fit); without it, PNG
  and GIF (and on Windows JPG and BMP), fitted in whole steps.

## 1.1.0 (2026-12-22)

- Check for updates (the window, and the update question before a run) says which version you had and
  which you have now ("Updated from 1.0.0 to 1.1.0"), or that you already have the newest one.
- A copy from a zip says it cannot update itself and points to the releases page.
- Releases are on GitHub: https://github.com/StoryTyme/Big-Time-Phun/releases (needs access to the
  project), with the full and lite zips attached.

## 1.0.0 (2026-12-22)

The first numbered release, covering everything so far:

- Build and update a curated collection from No-Intro, Redump and arcade sets: one best copy of
  each game (USA, then Japan, then Europe), with rules that leave out categories such as sports,
  hacks, betas, demos and unlicensed games.
- Systems: NES, Super Nintendo, Game Boy, Game Boy Color, Game Boy Advance, Genesis / Mega Drive /
  32X, Nintendo 64, TurboGrafx-16, WonderSwan (Color), Nintendo DS, Atari Lynx, Atari 2600, Game
  Gear, Commodore 64, Virtual Boy, Neo Geo Pocket (Color), PlayStation, PlayStation 2, PSP, Saturn,
  Dreamcast, TurboGrafx-CD and arcade (FinalBurn Neo, MAME 2003-Plus).
- Missing games lists, with progress tracking and the games you acquire added from your folders.
- Export to devices (RetroArch, RetroPie, Batocera and a generic layout), with saved devices and
  their own game picks.
- Cover art, fingerprints for faster repeat runs, importing from links, sorting any folder of games.
- The window (Python and PowerShell), with background music and a Report a bug button.
- Top games (experimental): a separate collection of the best-rated games per system, from
  LaunchBox, IGDB, RAWG, Progetto-SNAPS (arcade) and RetroAchievements ratings.
