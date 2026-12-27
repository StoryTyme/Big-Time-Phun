[Guide](../README.md) › **Rewind**

# Rewind

Pulled the wrong games? Changed a rule and a build threw out half your favourites? Take it back. Rewind puts your
collection back the way it was before a run: the games, the box art, and the reports and lists that go with them. Changed
your mind again? **Redo**.

There is nothing to switch on. Every run that changes your collection is recorded by itself.

**On this page:** [Going back](#going-back) · [What it covers](#what-it-covers) · [The space it takes](#the-space-it-takes) · [The red ?! box](#the-red--box) · [In a terminal](#in-a-terminal) · [How it works](#how-it-works)

![The Rewind window: the runs, what each did, and the buttons to rewind, redo and clear](img/rewind.png)

## Going back

1. On the **Collection** tab, press **⏪ Rewind...**
2. Pick a run. **Files...** shows exactly what it added, took out, replaced or renamed.
3. Press **Rewind to before this**.

Runs are taken back newest first, so going back to an older run also takes back the ones after it. The window says how many,
and asks before it does anything.

After a rewind:

- games the run added are gone from the collection;
- games it deleted, or swapped for a better version, are back where they were;
- the cover art, reports, playlists and missing-games lists are as they were then.

**Redo** puts all of it back again, until the next run changes the collection. You can go back and forth as often as you like.

**Archived the originals after adding games?** Rewind still takes the added games back out of your collection. The archive and your
acquired folder stay as they are: the originals are in the archive, and do not return to the acquired folder.

**Files you changed yourself are left alone.** If a game was changed, moved or deleted since the run, Rewind doesn't touch
it, and the log names it.

## What it covers

Builds, pulls, games your other devices sent you, acquired games and better versions swapped in, free homebrew, ROM hacks,
imported links, cover art, and wipes. A big pull that comes in parts is one entry, and goes back as one.

It doesn't cover what is outside the collection: your own ROM sets (the tools never change those anyway), the cards of your
devices, folders you sorted, cold storage, and [Top games](top-games.md) collections. Games deleted on a host by a client's
**Mirror** go to the host's own [trash folder](servers.md).

A run that was stopped halfway, or cut short by a power cut, can be taken back as well. So can a rewind: it goes on where it was.

## The space it takes

Added games take no extra space. What a run deletes is moved into a folder next to your collection, `<collection> rewind`,
instead of being deleted. It is a move on the same drive, so it is instant.

- **Limit:** 10% of the free space on the drive. Change it in the Rewind window (**Keep up to**): a share such as `20%`, or a size
  such as `50 GB`.
- When the limit is reached, the oldest runs make room for new ones. Runs older than 30 days go too.
- **Clear rewind data** deletes all of it now. Your collection stays as it is; you just can't go back any more.
- What a rewind takes away is kept for **Redo** until the next run. To free that space right away, clear it.

**Wiping a collection** asks: *Keep the games for Rewind* is ticked, so a wipe can be taken back, but frees no space until
you clear it. Untick it to really delete the files.

## The red ?! box

**Also delete left-out games** (Rules tab) can delete more than Rewind has room for. While that is possible, a red **?!** box is
shown next to it and next to the Rewind button. Click it for the details. Press **Plan** to find out: when everything the run
would delete fits, the box goes away.

If you run it anyway, what doesn't fit is really deleted. The log says so, and the run gets a **?!** in the Rewind window:
click it for the list. Rewinding that run brings back everything but those files.

## In a terminal

```sh
py romtools.py rewind                         # the runs, newest first, and the space in use
py romtools.py rewind --last                  # take back the last run (asks first)
py romtools.py rewind --to "2026-12-26 231204"   # go back to before this run
py romtools.py rewind --redo                  # put back what was rewound last
py romtools.py rewind --space 50GB            # how much may be kept (or 10%)
py romtools.py rewind --clear                 # delete what is kept
```

`--plan` only says what would be done; `--force` doesn't ask. `wipe --no-rewind` really deletes the files. The PowerShell
version has the same: `.\Rewind-Collection.ps1 -Last`, `-To`, `-Redo`, `-Space`, `-Clear`. Either version can take back the other's runs.

## How it works

Before a run changes anything, Rewind notes every file in the system folders (name, size and date) and copies the reports and
lists. Whatever the run then deletes is moved aside, and written down before it is moved. When the run ends, Rewind compares
the folders and keeps only the difference. Only one run at a time can change a collection, also over the network, so the
difference is exactly what that run did.
