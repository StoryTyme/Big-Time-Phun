"""What the buttons and ticks of the smaller windows do, as notes under the mouse. The tabs' own notes are with the tabs (gui.py);
these are given to every window the moment it opens, to whatever has no note of its own yet. Browse, OK, Cancel and Close need none."""

TIPS = {   # by the text on it; (the start of the window's title, the text) where one text means two things
    # hosting and letting devices in
    'Act Boffo': 'Starts hosting: your devices can pull games from this collection and push new ones to it.',
    'Open arrivals': 'Opens the folder where games your devices sent wait until they are checked and added.',
    'Open trash': 'Opens the folder with the games a device deleted here (Mirror). They stay in it until you empty it.',
    'Add device...': 'Lets a device in by its public key, pasted or from a file. Pair a device... is easier: a code does it.',
    'Look up my public address': "Asks the internet which address your home has: the one your devices need from outside.",
    'Copy these steps': 'Copies the steps above as text, to have them at hand at your router.',
    'Let it in': 'Its key is kept: it can log in here from now on. Revoke takes that back.',
    'Turn it down': 'It is not let in, and nothing of it is kept.',
    'Let them in': 'It can log in from now on at the hosts named above. Revoke on a host takes that back.',
    'No': 'It is not let in, and the code is worth nothing any more.',
    'Later': 'Closes this and lets it wait. Vouch... on the Servers tab asks you again (Answer...).',
    'Pull only: it can copy games from there, and send or delete nothing': 'Ticked: it can only take games. Unticked, it can send new ones too.',
    'Make a code': 'Makes a code for the hosts ticked above. It works once, within 24 hours.',
    'Answer...': 'Opens the question again for the computer that is waiting: let it in or not.',
    'Look now': 'Asks the hosts right away whether somebody knocked. It also looks by itself every so often.',
    'Knock': 'Sends the code to the host, with the public key of this computer. Then it is up to the other side.',
    # keys and servers
    'SSH key file': 'Logs in with a key: a file on this computer. The safest, and nothing to type.',
    'SSH agent': 'Logs in with a key that a program on this computer keeps (ssh-agent, 1Password...).',
    'Password (asked, never saved)': 'Asks for the password when it is needed, and forgets it when you disconnect or close this program.',
    'Make a key for me': 'Makes a pair of keys on this computer: a private one that stays here, and a public one to give to servers.',
    'Copy public key': 'Copies the public key, to paste on the server or at the host. That one is safe to share.',
    'Pull only (safest)': 'With this key only files can be read there.',
    'Pull and push': 'With this key files can also be written, changed and deleted there.',
    'Send my key': 'Asks for the password once, and adds the key there.',
    'Servers tab': 'Closes this and goes to the Servers tab, to add the device there.',
    # devices
    ('Device rules', 'All'): 'Ticks every system.',
    ('Device rules', 'None'): 'Unticks every system, to tick just the few this device gets.',
    ('Device rules', 'Disc systems'): 'Puts that number at every system with games on disc, which take the most room.',
    ('Device rules', 'Cartridge systems'): 'Puts that number at every system with games on cartridge.',
    ('Device rules', 'Every system'): 'Puts that number at every system.',
    ('Device rules', 'Every game'): 'Empties all the numbers: each ticked system gives all of its games.',
    'Hacks I added': 'Ticked: the ROM hacks you patched yourself with Patch my games... go along. The same tick is on the Devices tab.',
    'The whole Hacks folder': "Ticked: the fan hacks that came in the folders you build from go along. There can be thousands. The same tick is on the Devices tab.",
    'Go ahead': 'Saves these choices under the name above, and copies.',
    'Save': 'Keeps your ticks. Nothing is copied, added or deleted by it.',
    ('Edit server', 'Save'): 'Keeps this server in your list.',
    ('Add a server', 'Save'): 'Adds this server to your list. Press Test next.',
    'Tick shown': 'Ticks every game in the list now. What a search or filter hides stays as it is.',
    'Untick shown': 'Unticks every game in the list now. What a search or filter hides stays as it is.',
    'x': 'Clears the search, and shows the whole list again.',
    'Remove games...': 'Shows the games on the device that no longer go there, to tick which to remove. Your collection keeps them.',
    'Look again': 'Reads the device once more, for what changed on it.',
    'Remove ticked': 'Deletes the ticked games from the device. Your collection keeps them.',
    'Remove and copy': 'Deletes the ticked games from the device, then copies what it does not have yet. Your collection keeps them.',
    'Copy without removing': 'Only copies what the device does not have yet.',
    # servers' games
    'Get ticked games': 'Fetches the ticked games and adds them to your collection, whatever your rules say.',
    'Fetch again': 'Asks the server once more what it has.',
    'Pull now': 'Fetches the games your collection is missing, and adds them.',
    'Only show what would be fetched': 'Lists the games in the log. Nothing is fetched.',
    'Choose...': 'Picks the genres to pull. Without a choice, every genre is pulled.',
    'Try all servers': 'Ticks every server below that can be reached.',
    ('Genres to pull', 'All'): 'Ticks every genre.',
    ('Genres to pull', 'None'): 'Unticks every genre.',
    # message boards
    'This server': 'The message board of this server alone.',
    'This board': 'The message board of this computer alone.',
    'Leave message': 'Puts it on the board, for the ones chosen beside it.',
    'Disconnect': 'Leaves the server and closes this window. Runs, pushes and pulls work without being connected.',
    'Disconnect all': 'Leaves every server and closes this window.',
    'Send': 'Sends it.',
    'Copy all': 'Copies the whole log as text.',
    'Save as...': 'Keeps the log as a file, where you choose.',
    # ROM hacks
    'Zip the patched games': 'Each patched game goes in a zip, like the rest of your collection.',
    'Make a hack again when it is already in the collection': 'Ticked: makes it anew and replaces the one you have, for a newer patch or another base. Unticked, those are skipped.',
    'Choose base ROM...': 'Picks the original game this patch is for, when it was not found or is the wrong one.',
    'Edit title...': 'Changes the name the patched game gets.',
    'Edit version...': 'Changes the version in its name.',
    'Add ticked': 'Makes the ticked hacks and adds them to your collection. Your own games stay as they are.',
    # top games
    ('Top games', 'Disc systems'): 'Puts that number at every system with games on disc.',
    ('Top games', 'Cartridge systems'): 'Puts that number at every system with games on cartridge.',
    ('Top games', 'Every system'): 'Puts that number at every system.',
    'Educational games (learning, typing, drawing...)': 'Ticked: they never count as top games.',
    'Casino games (pachinko, slots, poker, blackjack...)': 'Ticked: they never count as top games.',
    'Quiz and trivia games': 'Ticked: they never count as top games.',
    'Board games (chess, mahjong, shogi, Monopoly...)': 'Ticked: they never count as top games.',
    'Homebrew (made by fans or small makers, often long after the system)': 'Ticked: it never counts as a top game.',
    'Unlicensed games (bootlegs, unofficial carts, arcade bootlegs)': 'Ticked: they never count as top games.',
    "Fill up to the top N with each system's bottom-rated third too": 'Ticked: a system reaches its number when it can, also with games that are rated poorly.',
    # cold storage and .boffo files
    'Which one?...': 'What each type of archive is good at.',
    'Show it...': 'Lists those files, and why each has no game in your collection.',
    'Store identical files once (a list in the archive tells their other names)': 'Files that are the same inside are packed once, to save room. No name is lost.',
    'Delete the originals, once every file has been read back from the archive and matches': 'Frees their room at the very end. When a single file does not match, nothing is deleted.',
    'Ask this every time I add games': 'Unticked, this only opens with Cold storage... on the Add games tab.',
    'Archive': 'Packs them now. Your collection is not touched.',
    'Good habits...': 'How to keep archives safe for years.',
    'Tidy up': 'Starts it. Your archives stay as they were until the new one is ready.',
    'Get them out': 'Unpacks the games, each file just as it was. The .boffo stays.',
    # wipe and rewind
    'Delete them': 'Deletes what is listed above, now.',
    'Files...': 'Which files the picked run added, replaced and deleted.',
    'Set': 'Keeps that much room for Rewind. The oldest runs make way when it is full.',
    'Rewind to before this': 'Takes back the picked run and all after it. Redo puts them back.',
    'Redo': 'Puts back what the last rewind took away.',
    'Clear rewind data': 'Really deletes the files kept for Rewind, and frees their room. Your collection stays; the runs so far cannot be taken back any more.',
    '?!': 'Why Rewind may not be able to bring everything back.',
    # the rest
    'Safety notes...': 'What sending your key means, and how to do it safely.',
    'Beam me another': 'Picks another game.',
    'Grab again': 'Another try, for other games.',
    ('Add a device', 'Add'): 'Lets the device with this key log in here from now on.',
    'Add...': 'Chooses one more archive to merge in.',
    'Copy details': 'Copies the details as text, to paste in a mail or an issue.',
    'Open a GitHub issue': 'Opens the page in your browser, with what you wrote filled in. Nothing is sent until you press the button there.',
    'Open log folder': 'Opens the folder with the logs, to add one to your report.',
    'Update now': 'Downloads the new version, puts it in place and opens the window again.',
    'Download page': 'Opens the page in your browser, to do it by hand.',
    'Run without updating': 'Goes on with the version you have.',
    'Open its folder': 'Shows the file of this game in its folder.',
    'Play a tune': 'A short tune for each new badge.',
}
STARTS = {'Email ': 'Opens your mail program, with the details filled in. Nothing is sent until you send it.',
          'Clear rewind data': TIPS['Clear rewind data']}   # (what follows on it changes)


def find(title, text):
    """The note for something with this text on it in a window with this title, or ''."""
    text = ' '.join(str(text).split())
    for k, tip in TIPS.items():
        if isinstance(k, tuple) and k[1] == text and title.startswith(k[0]):
            return tip
    return TIPS.get(text) or next((tip for k, tip in STARTS.items() if text.startswith(k)), '')


def give(w):
    """Gives a window its notes."""
    from .gui import Tooltip
    title = str(w.title())

    def go(p):
        for c in p.winfo_children():
            kind = c.winfo_class()
            if kind in ('Button', 'Checkbutton', 'Radiobutton') and not getattr(c, 'has_tip', False):
                tip = find(title, c.cget('text'))
                if tip:
                    Tooltip(c, tip)
            if kind != 'Toplevel':
                go(c)
    go(w)


def watch(root):
    """Every window that opens from here on gets them."""
    def opened(e):
        w = e.widget
        if isinstance(w, str) or w.winfo_class() != 'Toplevel' or getattr(w, 'tips_given', False):
            return
        w.tips_given = True
        root.after(50, lambda: w.winfo_exists() and give(w))
    root.bind_class('Toplevel', '<Map>', opened, add='+')
