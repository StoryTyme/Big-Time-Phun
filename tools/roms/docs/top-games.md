[Guide](../README.md) › **Top games**

# Top games

A separate collection of only the best-rated games.

**On this page:** [Top games (experimental)](#top-games-experimental) · [Rating keys (optional)](#rating-keys-optional)

## Top games (experimental)

> **Experimental. Needs internet.** Use it **only on a folder you don't mind
> having cleared completely and built again**: never your main collection, not a
> micro SD card you play from, and not a collection you have put work into.
> Every top-games build deletes what the previous one wrote in its folder.

Top games builds a separate collection of only the best-rated games of each
system, from the sets you already have. It never downloads games; it downloads
*ratings*.

**In the window:** the **Top games** tab. Choose a new or empty folder, type
how many games of each system, choose whether your rules apply, and press
**Plan top games** (changes nothing) or **Build top games**. The systems are
the ones ticked on the **Collection** tab.

**Per system...** takes a number for each system, such as 100 for the SNES and
25 for PlayStation, next to how many rated games each one has. On the command
line: `--top 50,SNES=100,PS1=25`, or `--top 100,discs=25` for every disc
system; systems without a number of their own get the first one. (Python only
for now; the PowerShell version has one number for all of them: 25, 50, 100,
250 or 500 in its window, any number on its command line.)

For a handheld you don't need this separate collection: the **Devices** tab
takes only the best-rated games along, with [your own number for each
system](devices.md#systems-and-rules-for-a-device).

**On the command line:**

```sh
py romtools.py top-games --target "C:\Top games" --top 50 --drop-all --plan
py romtools.py top-games --target "C:\Top games" --top 50 --drop-all
py romtools.py top-games --keys-help
```

```powershell
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll -Plan    # rankings and what would be kept
.\Get-TopGames.ps1 -Target "C:\Top games" -Top 50 -DropAll          # build
.\Get-TopGames.ps1 -KeysHelp                                        # how to get the optional keys
```

When a system has fewer rated games than that, it
says so and keeps every rated game you have.

**How games are ranked.**

- **Where the ratings come from:**
  - [LaunchBox Games Database](https://gamesdb.launchbox-app.com) community
    ratings: always used, no key needed. It's a download of about 110 MB,
    refreshed every `-MaxAgeDays`. A copy of its ratings ships with the tools
    (`dat-seed`, refreshed by `Update-DatSeed.ps1`), so a first run doesn't
    need the download, and a run without internet uses the ratings it has.
  - [IGDB](https://www.igdb.com) critic and user ratings, and
    [RAWG](https://rawg.io) user ratings: used too when you have added their
    free keys. Their ratings are not shipped: their terms don't allow passing
    them on.
  - Arcade games: [Progetto-SNAPS](https://www.progettosnaps.net/bestgames/)'
    `bestgames.ini`, AntoPISA's scores (0 to 100) of about 3,500 arcade
    games. No key needed. It is one person's opinion, so it counts as 10
    votes in the score: it nudges the ranking, but doesn't count towards
    the votes a game needs to be ranked (those are people's). It comes with
    no license, so it is downloaded to `dat\ratings`, never shipped. The
    arcade genres (`catver.ini`, the one the arcade step uses) also decide
    the kinds `-LeaveOut` leaves out (casino, quiz, mahjong and other
    tabletop games), and its "MultiGame / Compilation" sets count as packs.
  - [RetroAchievements](https://retroachievements.org): how many people play
    a game there. Used when you have added its free key. It doesn't rate
    games: it vouches for them. A game rated by too few people, but above
    the system's quality cut, is ranked anyway when 1,000 or more
    people play it on RetroAchievements. Only those games are looked up (one
    request each, then saved for `-MaxAgeDays`). Its hack, homebrew and
    unlicensed sets never count.
  - Three more vouchers, which work the same way (only the games rated by
    too few people but above the quality cut are looked up, and saved for
    `-MaxAgeDays`). Any one of them is enough:
    - [IGDB](https://www.igdb.com) popularity: the game's share of IGDB's
      "played" marks, at least 10 in a million (more than most ranked
      games have). Needs the IGDB keys.
    - [speedrun.com](https://www.speedrun.com): 10 or more people with a
      verified speedrun of it. No key needed.
    - [Wikipedia](https://en.wikipedia.org) page views: 20 or more people a
      day read its English article (averaged over 60 days). The articles
      are found through [Wikidata](https://www.wikidata.org) (games listed
      on that system). No key needed.

    They catch classics with few votes: on the NES, DuckTales and Akumajou
    Densetsu; on the Mega Drive, Bare Knuckle III and King's Bounty; on the
    Saturn, Tactics Ogre and Gensou Suikoden; on the C64, Gauntlet, Pang and
    Pitfall II. A game picked up this way still has to be in your sets and
    score above the quality cut. `_top games.csv` says which voucher picked
    it.
- **Caching:** every source's ratings are saved in `dat\ratings` and reused
  for `-MaxAgeDays` (30 days), so runs in between ask IGDB and RAWG nothing.
- **When a source runs out of requests** (IGDB allows 4 a second; RAWG's free
  plan has a monthly allowance), the run waits briefly and retries. If it is
  still refused, it carries on with what it has: the ratings fetched before it
  stopped, else the saved copy, else none for that system. That source is not
  asked again in that run, and the end of the run lists the systems it
  affected. A source that can't be reached at all is skipped the same way.
  Run top-games again later to fill them in.
- **Each system's own version:** IGDB and RAWG rate a *game*, not one
  system's version of it, so their ratings only count on the system a game
  first came out on (or within about six months of it; Famicom and Super
  Famicom releases count as NES and SNES). A port doesn't borrow the
  original's rating: DOOM's PC rating doesn't rank the SNES or Game Boy Advance
  version. Nor does a version made alongside others: when a game came out on
  other systems within those six months too (Call of Duty 4 on the DS and on
  consoles), IGDB's rating is of the big version, so it doesn't count. IGDB
  has separate entries for some ports, rated on their own, and those count.
  RAWG has no dates per system, so it only counts for games on one family of
  systems (Nintendo, Sega, Sony...) that LaunchBox or IGDB rate on that
  system, and never for a port or shared release IGDB knows of. LaunchBox
  rates each system's version separately anyway.
- **Not ranked** (so never kept; their games' `_top games.csv` line says why):
  - packs and compilations (2-in-1 carts, "Collection", "2 Pak Special",
    "Super Mario Bros. / Duck Hunt", the bundles IGDB lists and the games
    LaunchBox files as compilations), and the console games of multi-game
    arcade boards (PlayChoice-10, Nintendo Super System, Mega Play,
    Mega-Tech), which are rated as the console games. Their games count on
    their own. These are one game each, so they are ranked: Kirby Super Star,
    Super Mario Advance 4, Bubble Bobble also featuring Rainbow Islands,
    Sonic 3 & Knuckles (and the two Sonic & Knuckles lock-on pairings);
  - kinds of games, by the LaunchBox genres: educational and casino games
    (pachinko, slots, poker...) by default; `-LeaveOut` (window: **Leave
    out...**) chooses among education, casino, quiz and board. Only
    LaunchBox's genres are used: IGDB's and RAWG's are too loose (IGDB files
    Banjo-Kazooie as a quiz game);
  - with `-DropHomebrew` / `-DropUnlicensed`, homebrew and unlicensed games
    (by LaunchBox's release type on that system). Assembloids (C64) stays
    either way;
  - games rated by too few people. The bar is set per system: the votes of
    its 300th most-voted game, at least 3 and at most 20 (so about 20 on big
    systems, 3 on small ones like the WonderSwan). The C64 needs 30: its
    LaunchBox ratings were stuffed (dozens of obscure games, most starting
    with a digit, rated near 5 by 20 to 29 people). A C64 game IGDB also
    knows needs only 20: IGDB lists the real classics with that few votes
    (Wizard of Wor, Defender of the Crown) and none of the stuffed ones.
    Without an IGDB key every C64 game needs 30. `-MinVotes` sets the bar
    yourself (0: no minimum).
- **Votes count:** a rating is weighed by how many people gave it. A game
  rated 5 stars by ten people doesn't beat a classic rated 4.7 by a thousand.
  Where several sources rate a game, their votes are pooled.
- **Quality cut:** the bottom-rated third of each system's ranked games is
  left out. That is where the shovelware is; the okay-to-good games stay. So
  a small system can get fewer than the top *N* rather than filling up with
  weak games: the run names the systems that come up short and why, and the
  **Per system...** window (PowerShell: **Rated games...**) shows it before you build. `-Fill` fills up to
  *N* anyway, still only with ranked games (never packs, the left-out kinds,
  or games rated by too few people).
- **Which version:** the usual rules choose it (your region order, plain
  names, zipped). Then the best-rated *N* games of each system **that you
  have** are kept.

**Your rules.** By default the rule switches you give apply. For example,
`-DropAll` leaves out a top-rated puzzle game such as Tetris. `-IgnoreRules`
(window: untick **Apply my rules**) lets the ratings alone decide.

Hacks are left out unless you add `-IncludeHacks`. Even then, a hack only
counts when it is rated under its own name. In the window, **Leave out...**
holds the other choices of what is left out: kinds of games, homebrew,
unlicensed games (bootlegs, unofficial carts and arcade bootlegs), the vote
minimum and the quality cut. The line under it sums them up.

**What you get.** One folder per system, as in your main collection, with
cover art and a `_cleanup report.csv`. You can export it to a device with
`Export-Roms.ps1 -Source <folder>`.

Each system folder also gets `_top games.csv`. It lists the ranking down to
the last game kept, with each source's rating and number of votes, and what
became of each game:

- in the collection (the file name);
- not in your sets;
- left out by a rule (which one);
- not ranked (why: a pack, an educational game, too few votes...);
- vouched for (in the "Vouched by" column): which of RetroAchievements,
  IGDB, speedrun.com and Wikipedia vouched for a game rated by too few
  people, and their numbers;
- rated in the system's bottom third (the quality cut);
- in your sets, not kept (another version, or below the cut).

The best-rated games you don't have are a good shopping list.

**The folder.** It must be new, empty, or one top-games made before, which is
marked by `_top games collection.txt`. That file lists what the build wrote,
and the next build deletes exactly that first. Top games refuses:

- your main collection, a folder inside it, or a folder that holds it;
- a whole drive (`E:\`);
- any other folder that already has files in it.

## Rating keys (optional)

Nothing stops without them; a run says which sources it used. All are free.
speedrun.com and Wikipedia need no key: they are always used.

- **IGDB** (run by Twitch):
  1. Sign in at [dev.twitch.tv](https://dev.twitch.tv/login). Twitch asks you
     to turn on two-factor authentication first.
  2. In [your applications](https://dev.twitch.tv/console/apps), press
     **Register Your Application**: any name, OAuth Redirect URL
     `http://localhost`, category *Application Integration*, client type
     *Confidential*.
  3. Open the app (**Manage**). Copy the **Client ID**, then press **New
     Secret** and copy the **Client Secret**.
  4. More help: [IGDB: getting started](https://api-docs.igdb.com/#account-creation).
- **RAWG:**
  1. Make an account at [rawg.io](https://rawg.io/signup).
  2. Press **Get API Key** on the [API page](https://rawg.io/apidocs).
- **RetroAchievements:**
  1. Make an account at [retroachievements.org](https://retroachievements.org)
     (**Sign up**) and confirm your email.
  2. Open your settings ([control panel](https://retroachievements.org/controlpanel.php))
     and copy the **Web API Key**.

Where to put them: in the window's **Top games** tab, **Rating keys...** (it
has the same steps and links). Or set them as user environment variables:

```powershell
setx IGDB_CLIENT_ID "your client id"
setx IGDB_CLIENT_SECRET "your client secret"
setx RAWG_API_KEY "your key"
setx RA_API_KEY "your web API key"
```

(Linux / macOS: `export` the same names in your shell profile.) They are your
own: never put them in the tools folder or share them.

| Option (PowerShell / Python) | What it does |
|---|---|
| `-Target` / `--target` | The folder for the top games (see above). The window remembers its choice. |
| `-Top` / `--top` | How many games of each system. Default 50. Python also takes numbers per system: `--top 50,PS1=25`, or `--top 100,discs=25` for every disc system. |
| `-Only` / `--only` | These systems only. |
| `-Plan` / `--plan` | Show the rankings and what would be kept; write nothing in the folder (the plans go to `reports\top games plan`). |
| `-IgnoreRules` / `--ignore-rules` | No category, multi-pack or exception rules: the ratings alone decide. |
| `-IncludeHacks` / `--include-hacks` | Hacks rated under their own name can make the list. |
| `-DropUnlicensed` / `--drop-unlicensed` | Leave out unlicensed games (bootlegs, unofficial carts): neither ranked nor kept. |
| `-DropHomebrew` / `--drop-homebrew` | Leave out homebrew (games made by fans or small makers, often long after the system): neither ranked nor kept. |
| `-LeaveOut` / `--leave-out` | Kinds of games never ranked, by LaunchBox's genres: any of `education`, `casino`, `quiz`, `board`, or `none`. Default `education,casino`. `-IgnoreRules` makes it `none`. |
| `-MinVotes` / `--min-votes` | Games rated by fewer people are not ranked. Default: set per system (3 to 20; C64 30, or 20 for games IGDB knows). 0: no minimum. |
| `-Fill` / `--fill` | Fill up to `-Top` with each system's bottom-rated third too. |
| `-NoArt` / `--no-art` | No cover art. |
| `-KeysHelp` / `--keys-help` | How to get the keys, and where to put them. |

It also takes the usual rule, region and database switches.

---

← [ROM hacks](rom-hacks.md) · [Guide](../README.md) · [Speed](speed.md) →
