#Requires -PSEdition Desktop

<#
.SYNOPSIS
    Runs the whole ROM collection workflow in one go: import links, build or
    update every system, fetch free homebrew, cover art and missing-games lists,
    and copy the result to a device.

.DESCRIPTION
    Update-Collection.ps1 calls the other scripts in this folder in the right
    order, with the same rules, so they never disagree about what belongs in
    the collection. Every one of those scripts still works on its own; this one
    only saves you running them one by one.

    The steps, in order (each can be skipped):

      0. Scan      Sort-Sources.ps1, only when you give -Scan: sorts folders of
                   games of any system into a workspace used as sources.
      1. Import    Import-Links.ps1, only when you give -Url or -UrlFile.
      2. Build     For each system:
                   - not built yet: Clean-Roms.ps1 (cartridges) or
                     Clean-Discs.ps1 (PlayStation, PS2, PSP, Saturn,
                     Dreamcast, TurboGrafx-CD) -Mode Copy.
                     A system with no games in its sources is skipped, so no
                     empty folders are made.
                   - already built: disc systems get -Mode Add (new discs in
                     their sources are added). Cartridge systems are left as
                     they are; games you mark with an X are added in step 5.
                   Skip with -NoBuild.
      3. Homebrew  Get-FreeHomebrew.ps1 (GB, GBC, GBA, NES): free homebrew its
                   authors share on Homebrew Hub. Skip with -NoHomebrew (also
                   skipped with -DropHomebrew).
      4. Art       Get-CoverArt.ps1: box art for every built system. Skip with
                   -NoArt.
      5. Missing   Find-MissingGames.ps1: the "_missing games.csv" lists, and
                   adds the games you marked X in them. Skip with -NoMissing.
      6. Export    Export-Roms.ps1, only when you give -ExportTo and -Device, or -DeviceProfile.
      7. Push      Sync-Remote.ps1: sends new games to your own servers over
                   SFTP (what they have is "already on the server"; nothing there is
                   deleted or overwritten): the remotes saved with -AutoPush,
                   and any given with -Push NAME. Skip with -NoPush.

    With -Plan nothing is copied, downloaded or changed: the build step writes
    its dry-run reports (tools\roms\reports\<system>.csv), Import-Links,
    Get-FreeHomebrew and Export-Roms show what they would do, and the art and
    missing-list steps are skipped.

    The rule switches (-Region, -RegionOrder, the -Drop switches, -KeepTitle,
    -NoZip) and the database switches (-DatPath, -MaxAgeDays, -RefreshDats,
    -ExtraDat, -ExtraDatFile) mean the same as in the other scripts and are
    passed to every step that takes them. See Get-Help .\Clean-Roms.ps1 -Full
    for what each one does. Use the same ones every time (if your collection
    is built with -DropAll, pass it on every run).

    A step that fails is reported at the end; the others still run.

.PARAMETER Only
    Systems to do, e.g. -Only N64,PCE. Default: all.
    Cartridges: NES, SNES, GB, GBC, GBA, MD (Mega Drive / Genesis and 32X), N64, PCE
    (TurboGrafx-16 / PC Engine and SuperGrafx), WSC (WonderSwan Color), NDS, 3DS,
    LYNX (Atari Lynx), A2600 (Atari 2600), GG (Game Gear), SMS (Master System), SG1000 (SG-1000), A7800 (Atari 7800), COLECO (ColecoVision), INTV (Intellivision), CHANF (Channel F), POKEMINI (Pokemon Mini), C64 (Commodore 64 cartridges), VB (Virtual Boy), NGP (Neo Geo Pocket), ARCADE
    (built by Clean-Arcade.ps1: FinalBurn Neo and MAME 2003-Plus).
    Discs: PS1, PS2, PSP, SAT (Saturn), DC, PCECD (TurboGrafx-CD).

.PARAMETER Plan
    Dry run: show and report what would happen, change nothing.

.PARAMETER CheckUpdates
    Check for updates first without asking: git pull in the folder these
    scripts were opened from. If that fails (git not installed, not signed in
    to GitHub, no network, local changes in the way) you get a warning saying
    why, and the run carries on with the version you have.

.PARAMETER NoUpdateCheck
    Don't ask about updates. (Without either switch, an interactive run asks
    first; a run from another program, such as the GUI, does not.)

.PARAMETER Target
    Where the finished collection is written: one folder per system. There is
    no default drive: give a folder (not a whole drive; E:\ is refused), or
    choose one in the window, which remembers it, or set ROM_TARGET. Without
    one nothing is done. Each run starts by naming the target and its drive
    (removable or internal, label, free space). A folder that
    already holds a collection made by these scripts is updated; systems not
    in it yet are built there.

.PARAMETER Workspace
    Temporary folder for unpacking archives. Default: the window's Workspace,
    else ROM_WORKSPACE, else romtools\workspace in %LOCALAPPDATA%. Put it on a drive with room for your biggest archive
    unpacked (the N64 set needs about 8 GB).

.PARAMETER Scan
    Folders to scan first (Sort-Sources.ps1): games of any systems, in any
    layout. They are sorted into <first folder>\_rom-workspace\<system> (hard
    links, no extra space) and recorded as sources; then built systems get the
    new games added, and systems not built yet are built from them.

.PARAMETER Url
    Links to import first (Import-Links.ps1 -Url). Only for files you have the
    right to download.

.PARAMETER UrlFile
    A text file of links to import first, one per line (Import-Links.ps1 -UrlFile).

.PARAMETER ExportTo
    Copy the collection to this SD card or drive afterwards, e.g. -ExportTo E:\.
    Needs -Device.

.PARAMETER Device
    The device for -ExportTo: Onion (OnionOS), Pocket (Analogue
    Pocket), RetroArch (its folder: games, playlists and box art), RetroPie,
    Batocera, or Generic (fits the folders already there; asks the first time,
    see -ProfileName and -NoPrompt). See Get-Help .\Export-Roms.ps1.

.PARAMETER ProfileName
    With -Device Generic: export with this saved profile, without asking.

.PARAMETER SaveProfile
    With -Device Generic: save what it finds under this name, without asking.

.PARAMETER NoPrompt
    With -Device Generic: don't ask, go ahead with the best guess (or the
    profile saved for -ExportTo).

.PARAMETER RetroArchPath
    With -Device RetroArch: where RetroArch will see -ExportTo, if not at the
    same path (written into its playlists), e.g. /storage/emulated/0/RetroArch.

.PARAMETER DeviceProfile
    Export to this saved device (see Export-Roms.ps1 -SaveDevice, or Save as...
    in the window): its destination, kind, hacks and cover art settings, and
    its own game picks. -ExportTo and -Device are then not needed.

.PARAMETER NoHacks
    Export: leave out the "Hacks" folders.

.PARAMETER NoDeviceArt
    Export: copy no cover art to the device. It is still fetched for the
    collection (unlike -NoArt).

.PARAMETER Push
    At the end, push the systems done to these saved remotes (see
    Sync-Remote.ps1); remotes saved with -AutoPush are pushed anyway.

.PARAMETER NoPush
    Don't push to remotes this run, not even the auto-push ones.

.PARAMETER NoBuild
    Skip the build step.

.PARAMETER NoHomebrew
    Skip the free homebrew downloads.

.PARAMETER NoArt
    No cover art at all, to save space or when your front end doesn't show it:
    none downloaded (not even for games added from the acquired folder) and
    none copied to the device.

.PARAMETER NoMissing
    Skip the missing-games lists (games marked X are then not added either).

.PARAMETER AddAcquired
    Quick run: only add the games you acquired (what is in your acquired
    folder, and games marked X) and refresh the missing lists, with their cover
    art. No scanning, building, homebrew or export: takes seconds to minutes
    instead of a full run.

.PARAMETER AcquiredPath
    Your acquired folder: where you put games you get from the missing lists,
    in a folder named after each system ("Game Boy", "PlayStation 2"...) or,
    for cartridge games, loose at the top. Only this folder is read when adding
    them. Remembered (user environment variable ROM_ACQUIRED). Default:
    Acquired ROMs in your game sets folder, if you have one. Only read, never
    created.

.PARAMETER SearchAllSources
    Games marked X that aren't in the acquired folder: look for them in the
    full sets too (slow: every source is read again).

.PARAMETER Region
    Your preferred region. Default: USA. Any No-Intro region works
    (Japan, Europe or PAL, Germany, France...).

.PARAMETER RegionOrder
    The whole order of preference, e.g. -RegionOrder Europe,USA,Japan.

.PARAMETER DropHacks
    Leave out fan hacks.

.PARAMETER DropTranslations
    Leave out fan translations (keep the original game instead).

.PARAMETER DropPrototypes
    Leave out prototypes, betas and preproduction discs.

.PARAMETER DropUnlicensed
    Leave out unlicensed games.

.PARAMETER DropHomebrew
    Leave out homebrew (and skip the homebrew downloads).

.PARAMETER DropBoard
    Leave out board, card and casino games. The other category switches work
    the same way: -DropPuzzle, -DropQuiz, -DropRacing, -DropEducational,
    -DropSports, -DropHardware. -DropAll is all of them plus -DropMultiPacks.

.PARAMETER DropPuzzle
    Leave out puzzle games.

.PARAMETER DropQuiz
    Leave out quiz and trivia games.

.PARAMETER DropRacing
    Leave out racing games (kart and combat racers stay).

.PARAMETER DropEducational
    Leave out learning games.

.PARAMETER DropSports
    Leave out sports games (arcade and character sports stay).

.PARAMETER DropHardware
    Leave out games that need an accessory to play: a light gun (Zapper, Super
    Scope, Menacer), Power Pad, R.O.B., microphone, camera, buzzers, piano
    keyboard or guitar grip. Light-gun games that also play with a controller
    (Operation Wolf, T2 - The Arcade Game) stay.

.PARAMETER DropMultiPacks
    Leave out multi-game carts when you have each game on its own.

.PARAMETER DropAll
    All the category switches and -DropMultiPacks.

.PARAMETER KeepTitle
    Games never left out for their kind, e.g. -KeepTitle "Tetris","NBA Jam".
    Added to your exceptions file for every later run.

.PARAMETER KeepTitleFile
    Your exceptions file (default tools\roms\keep-titles.txt; a path you give is
    remembered).

.PARAMETER NoZip
    Cartridges: copy unzipped ROMs as they are instead of zipping them.

.PARAMETER DeleteLeftOut
    Also delete games in the collection that the rules now leave out (a category or
    exclusion you added, or a better version found); a game replaced by a better version
    gets it. With -Plan: lists them. Off unless given: games already there are never
    deleted otherwise.

.PARAMETER DatPath
    Where the game databases are kept (remembered).

.PARAMETER MaxAgeDays
    Download the databases again once older than this. Default: 30.

.PARAMETER RefreshDats
    Download all the databases again now.

.PARAMETER ExtraDat
    Another database to use too, as "SYS=link-or-path" (remembered).

.PARAMETER ExtraDatFile
    Your list of extra databases (default tools\roms\extra-dats.txt).

.EXAMPLE
    .\Update-Collection.ps1 -AddAcquired -AcquiredPath "E:\Got these"
    Add the games in E:\Got these and update the missing lists. Nothing else.
.EXAMPLE
    .\Update-Collection.ps1 -DropAll -Plan
    See what a full run would do, changing nothing.

.EXAMPLE
    .\Update-Collection.ps1 -DropAll
    Build any system not built yet, then refresh homebrew, art and the
    missing lists, and add the games you marked X.

.EXAMPLE
    .\Update-Collection.ps1 -DropAll -Only N64,PCE
    The same for Nintendo 64 and TurboGrafx-16 only.

.EXAMPLE
    .\Update-Collection.ps1 -DropAll -NoHomebrew -ExportTo E:\ -Device Onion
    Update everything and copy it to the OnionOS SD card in E:\.

.EXAMPLE
    .\Update-Collection.ps1 -DropAll -Scan "E:\Old ROM dump" -Target "E:\Collection"
    Sort a folder of mixed games and build (or update) a collection in E:\Collection.

.EXAMPLE
    .\Update-Collection.ps1 -DropAll -UrlFile .\my-links.txt
    Import your links, then update the systems they belong to and the rest.

.NOTES
    Each step runs as its own powershell.exe, like running the scripts by hand.
    Full help for any step: Get-Help .\<script>.ps1 -Full
#>
param(
    [string[]]$Only = @(),
    [switch]$Plan,
    [string]$Target, [string]$Workspace, [string[]]$Scan = @(),
    [switch]$CheckUpdates, [switch]$NoUpdateCheck,
    [string[]]$Url = @(), [string]$UrlFile,
    [string]$ExportTo, [ValidateSet('', 'Onion', 'Pocket', 'RetroArch', 'RetroPie', 'Batocera', 'Generic')][string]$Device = '',
    [string]$ProfileName, [string]$SaveProfile, [switch]$NoPrompt, [string]$RetroArchPath, [switch]$NoHacks, [string]$DeviceProfile, [switch]$NoDeviceArt,
    [switch]$NoBuild, [switch]$NoHomebrew, [switch]$NoArt, [switch]$NoMissing,
    [string[]]$Push = @(), [switch]$NoPush,
    [switch]$AddAcquired, [string[]]$AcquiredPath, [switch]$SearchAllSources,
    [string]$Region, [string[]]$RegionOrder = @(),
    [switch]$DropHacks, [switch]$DropTranslations, [switch]$DropPrototypes, [switch]$DropUnlicensed, [switch]$DropHomebrew,
    [switch]$DropBoard, [switch]$DropPuzzle, [switch]$DropQuiz, [switch]$DropRacing, [switch]$DropEducational, [switch]$DropSports, [switch]$DropHardware,
    [switch]$DropMultiPacks, [switch]$DropAll,
    [string[]]$KeepTitle = @(), [string]$KeepTitleFile,
    [switch]$NoZip, [switch]$DeleteLeftOut,
    [string]$DatPath, [int]$MaxAgeDays = 30, [switch]$RefreshDats,
    [string[]]$ExtraDat = @(), [string]$ExtraDatFile
)
$ErrorActionPreference = 'Stop'
# For this run and every step it starts (the steps read these)
if ($Target) { $env:ROM_TARGET = [IO.Path]::GetFullPath($Target) }
if ($Workspace) { $env:ROM_WORKSPACE = [IO.Path]::GetFullPath($Workspace) }
. "$PSScriptRoot\RomDats.ps1"
$null = Assert-Target   # sets ROM_TARGET for the steps; stops when no collection folder is chosen (no default drive)
# Check the options once here (this also saves -KeepTitle and -ExtraDat to their files)
Set-KeepOptions $PSBoundParameters
Set-DatOptions $PSBoundParameters
Set-AcquiredOption $PSBoundParameters   # the steps read it too
$order = Resolve-RegionOrder $PSBoundParameters
# -AddAcquired: only the missing-games step, which adds what you acquired
$UserNoArt = $NoArt   # -AddAcquired turns the art step off, but the added games still get art unless asked not to
if ($AddAcquired) {
    if ($Plan) { throw '-AddAcquired adds games; there is no plan for it (try Find-MissingGames.ps1 -NoAdd to just see the lists)' }
    $NoBuild = $true; $NoHomebrew = $true; $NoArt = $true; $NoMissing = $false
    $Scan = @(); $Url = @(); $UrlFile = $null; $ExportTo = $null; $Device = ''; $DeviceProfile = ''
    Write-Host "Adding the games you acquired (from $(Get-AcquiredWhere)$(if ($SearchAllSources) { ' and, for games marked X, your full sets' })) and updating the missing lists" -ForegroundColor Cyan
}
if ($DeviceProfile) {
    $dev = Get-Device $DeviceProfile
    if (-not $dev) {
        $names = @(Read-Devices | ForEach-Object { $_.Name }) -join ', '
        throw "-DeviceProfile: no saved device named '$DeviceProfile'. Saved devices: $(if ($names) { $names } else { 'none yet' })"
    }
    $DeviceProfile = $dev.Name
    if (-not $ExportTo) { $ExportTo = $dev.Destination }
    if (-not $Device) { $Device = $dev.Device }
}
if ($ExportTo -and -not $Device) { throw '-ExportTo needs -Device (Onion, Pocket, RetroArch, RetroPie, Batocera or Generic)' }
if ($Device -and -not $ExportTo) { throw '-Device needs -ExportTo <drive or folder>' }

$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$Cart = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket' }
$Disc = [ordered]@{ PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD' }
$all = @($Cart.Keys) + @($Disc.Keys) + @('ARCADE')   # ARCADE: built by Clean-Arcade.ps1 into Arcade\FBNeo and Arcade\MAME 2003-Plus
$Only = @($Only -split ',' | ForEach-Object { $_.Trim().ToUpper() } | Where-Object { $_ })
foreach ($o in $Only) { if ($all -notcontains $o) { throw "-Only: unknown system '$o'. Use: $($all -join ', ')" } }
$selected = if ($Only) { @($all | Where-Object { $Only -contains $_ }) } else { $all }

function Get-Folder ([string]$Sys) {
    if ($Cart.Contains($Sys)) { Join-Path $CuratedRoot $Cart[$Sys] } elseif ($Disc.Contains($Sys)) { Join-Path $CuratedRoot $Disc[$Sys] } else { Join-Path $CuratedRoot 'Arcade' }
}
function Test-Built ([string]$Sys) { Test-Path -LiteralPath (Join-Path (Get-Folder $Sys) '_cleanup report.csv') }

# The options every step may take; each step gets the ones its script accepts
$common = New-Object System.Collections.Generic.List[string]
foreach ($a in @(Get-KeepArgs $PSBoundParameters) + @(Get-DatArgs) + @('-RegionOrder', ($order -join ','))) { $common.Add([string]$a) }
foreach ($s in 'DropHacks', 'DropTranslations', 'DropPrototypes', 'DropUnlicensed', 'DropHomebrew', 'NoZip') { if ($PSBoundParameters[$s]) { $common.Add("-$s") } }
$refreshPending = [bool]$RefreshDats
$failures = New-Object System.Collections.Generic.List[string]
$paramCache = @{}

function Get-ScriptParams ([string]$Script) {
    if (-not $paramCache.ContainsKey($Script)) {
        $ast = [Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $Script), [ref]$null, [ref]$null)
        $paramCache[$Script] = @($ast.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath })
    }
    return $paramCache[$Script]
}

# Runs one script with its own arguments plus the common options it accepts
function Invoke-Step ([string]$Title, [string]$Script, [string[]]$Arguments = @()) {
    Write-Host "`n##### $Title" -ForegroundColor Magenta
    $accepts = Get-ScriptParams $Script
    $list = New-Object System.Collections.Generic.List[string]
    foreach ($a in $Arguments) { $list.Add($a) }
    $extra = @($common)
    if ($script:refreshPending) { $extra += '-RefreshDats' }
    for ($i = 0; $i -lt $extra.Count; $i++) {
        $name = $extra[$i]
        $value = if ($i + 1 -lt $extra.Count -and -not $extra[$i + 1].StartsWith('-')) { $i++; $extra[$i] } else { $null }
        if ($accepts -notcontains $name.TrimStart('-')) { continue }
        if ($list -contains $name) { continue }
        $list.Add($name); if ($null -ne $value) { $list.Add($value) }
        if ($name -eq '-RefreshDats') { $script:refreshPending = $false }
    }
    & $PS51 -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot $Script) @list
    if ($LASTEXITCODE) { $failures.Add("$Title (exit code $LASTEXITCODE)"); Write-Warning "$Title failed; carrying on with the next step" }
}

$planArg = if ($Plan) { @('-Plan') } else { @() }
$prune = if ($DeleteLeftOut) { @('-DeleteLeftOut') } else { @() }

# The version of these tools, in tools/roms/VERSION
function Get-ToolsVer {
    $f = Join-Path (Split-Path $PSScriptRoot -Parent) 'VERSION'
    if (Test-Path -LiteralPath $f) { $v = @(Get-Content -LiteralPath $f -TotalCount 1); if ($v -and $v[0].Trim()) { return $v[0].Trim() } }
    return '0.0.0'
}
# Updates: git pull in the folder these scripts were opened from. Never fatal.
function Update-Tools {
    Write-Host "`n##### Checking for updates" -ForegroundColor Magenta
    $git = Get-Command git.exe -ErrorAction SilentlyContinue
    if (-not $git) { Write-Warning 'Could not check for updates: git is not installed (https://git-scm.com). Carrying on with the version you have.'; return }
    $top = @(& $git.Source -C $PSScriptRoot rev-parse --show-toplevel 2>$null)[0]
    if ($LASTEXITCODE -or -not $top) { Write-Warning "Could not check for updates: this copy ($(Get-ToolsVer)) came from a zip, so it cannot update itself. Newer versions: https://github.com/StoryTyme/Big-Time-Phun/releases (needs access to the project). Carrying on with the version you have."; return }
    $old = Get-ToolsVer
    # no password prompts: a run must not hang waiting for a sign-in
    $psi = New-Object Diagnostics.ProcessStartInfo($git.Source, "-C `"$top`" pull --ff-only")
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    $psi.EnvironmentVariables['GIT_TERMINAL_PROMPT'] = '0'; $psi.EnvironmentVariables['GCM_INTERACTIVE'] = 'Never'
    $proc = [Diagnostics.Process]::Start($psi)
    $outTask = $proc.StandardOutput.ReadToEndAsync(); $errTask = $proc.StandardError.ReadToEndAsync()
    if (-not $proc.WaitForExit(90000)) { try { $proc.Kill() } catch { }; Write-Warning 'Could not check for updates: git pull took too long (no network?). Carrying on with the version you have.'; return }
    $out = ($outTask.Result + "`n" + $errTask.Result).Trim()
    if ($proc.ExitCode -eq 0) {
        Write-Host "  $($out -replace "`n", "`n  ")"
        $new = Get-ToolsVer
        if ($out -match 'Already up to date') { Write-Host "  You have the newest version ($old)." }
        elseif ($new -ne $old) { Write-Host "  Updated from $old to $new (CHANGELOG.md says what is new)." }
        else { Write-Host "  Updated (still ${new}: changes made since that version, not released yet)." }
        return
    }
    $why = switch -Regex ($out) {
        'Authentication failed|could not read Username|terminal prompts disabled|Permission denied|403|401' { 'you are not signed in to GitHub, or have no access to the repository'; break }
        'Could not resolve host|unable to access|Connection (timed out|refused)|Failed to connect' { 'GitHub could not be reached (no network?)'; break }
        'no tracking information|No remote repository|does not appear to be a git repository|No such remote' { 'this clone has no remote to pull from'; break }
        'no such ref was fetched|couldn''t find remote ref' { 'the branch you track does not exist on GitHub (nothing pushed yet?)'; break }
        'would be overwritten|local changes|Not possible to fast-forward|divergent' { 'you have local changes that conflict with the update (commit or stash them, then pull)'; break }
        default { 'git pull failed' }
    }
    Write-Warning "Could not update: $why. Carrying on with the version you have."
    $first = @($out -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 2) -join ' / '
    if ($first) { Write-Host "  Git said: $first" -ForegroundColor DarkGray }
}
$doUpdate = $false
if ($CheckUpdates) { $doUpdate = $true }
elseif (-not $NoUpdateCheck -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected) {
    $answer = Read-Host 'Check for updates to these tools first (git pull)? [y/N]'
    $doUpdate = $answer -match '^\s*y'
}
if ($doUpdate) { Update-Tools }

# 0. Sort the folders given with -Scan into a workspace, recorded as sources
$scanDirs = @{}
if ($Scan.Count) {
    $paths = @(foreach ($s in $Scan) { if (Test-Path -LiteralPath $s) { $s } else { $s -split '[;,]' | ForEach-Object { $_.Trim() } | Where-Object { $_ } } })
    $a = @('-Path', ($paths -join ';')); if ($Only.Count) { $a += '-Only'; $a += ($Only -join ',') }
    Invoke-Step "Sort $($paths -join ', ')" 'Sort-Sources.ps1' (@($a) + $planArg)
    $ws = Join-Path ([IO.Path]::GetFullPath($paths[0]).TrimEnd('\')) '_rom-workspace'
    foreach ($sys in $all) { $d = Join-Path $ws (Split-Path (Get-Folder $sys) -Leaf); if (Test-Path -LiteralPath $d) { $scanDirs[$sys] = $d } }
}

# 1. Import
if ($Url.Count -or $UrlFile) {
    $a = @(); if ($Url.Count) { $a += '-Url'; $a += ($Url -join ',') }; if ($UrlFile) { $a += '-UrlFile'; $a += $UrlFile }
    if ($Only.Count -eq 1) { $a += '-Only'; $a += $Only[0] }
    Invoke-Step 'Import links' 'Import-Links.ps1' (@($a) + $planArg)
}

# 2. Build
if (-not $NoBuild) {
    foreach ($kind in 'Cart', 'Disc') {
        $tool = if ($kind -eq 'Cart') { 'Clean-Roms.ps1' } else { 'Clean-Discs.ps1' }
        $systems = @($selected | Where-Object { (Get-Variable $kind -ValueOnly).Contains($_) })
        if (-not $systems.Count) { continue }
        if ($Plan) { Invoke-Step "Plan: $($systems -join ', ')" $tool (@('-Mode', 'Plan', '-Only', ($systems -join ',')) + $prune); continue }
        foreach ($sys in $systems) {
            $folder = Get-Folder $sys
            if (Test-Built $sys) {
                if ($kind -eq 'Disc') { Invoke-Step "Add new discs: $sys" $tool (@('-Mode', 'Add', '-Only', $sys) + $prune) }
                elseif ($scanDirs.ContainsKey($sys)) { Invoke-Step "Add scanned games: $sys" $tool (@('-Mode', 'Add', '-Only', $sys, '-AddSource', $scanDirs[$sys]) + $prune) }
                elseif ($DeleteLeftOut) { Invoke-Step "Delete games now left out: $sys" $tool (@('-Mode', 'Add', '-Only', $sys) + $prune) }
            } elseif (Test-Path -LiteralPath $folder) {
                Write-Host "`n##### Build $sys" -ForegroundColor Magenta
                Write-Warning "$folder exists but has no _cleanup report.csv, so it was not made by these scripts. Rename it, then run again to build $sys."
            } else {
                Invoke-Step "Build $sys" $tool @('-Mode', 'Copy', '-Only', $sys)
            }
        }
    }
    if ($selected -contains 'ARCADE') {
        if ($Plan) { Invoke-Step 'Plan: ARCADE' 'Clean-Arcade.ps1' (@('-Mode', 'Plan') + $prune) }
        elseif (Test-Built 'ARCADE') { Invoke-Step 'Add new arcade games' 'Clean-Arcade.ps1' (@('-Mode', 'Add') + $prune) }
        elseif (Test-Path -LiteralPath (Get-Folder 'ARCADE')) {
            Write-Host "`n##### Build ARCADE" -ForegroundColor Magenta
            Write-Warning "$(Get-Folder 'ARCADE') exists but has no _cleanup report.csv, so it was not made by these scripts. Rename it, then run again to build ARCADE."
        } else { Invoke-Step 'Build ARCADE' 'Clean-Arcade.ps1' @('-Mode', 'Copy') }
    }
}

# 3. Homebrew
$hb = @($selected | Where-Object { $_ -in 'GB', 'GBC', 'GBA', 'NES' })
if (-not $NoHomebrew -and -not $DropHomebrew -and $hb.Count) {
    Invoke-Step "Free homebrew: $($hb -join ', ')" 'Get-FreeHomebrew.ps1' (@('-Only', ($hb -join ',')) + $planArg)
}

$built = @($selected | Where-Object { Test-Built $_ })
# 4. Art
$art = @(foreach ($s in $built) { if ($s -eq 'ARCADE') { 'FBNEO'; 'MAME' } else { $s } })
if (-not $Plan -and -not $NoArt -and $built.Count) { Invoke-Step "Cover art: $($built -join ', ')" 'Get-CoverArt.ps1' @('-Only', ($art -join ',')) }

# 5. Missing lists (and games marked X)
# (the arcade's are written by Clean-Arcade.ps1)
$listed = @($built | Where-Object { $_ -ne 'ARCADE' })
if (-not $Plan -and -not $NoMissing -and $listed.Count) { Invoke-Step "Missing games: $($listed -join ', ')" 'Find-MissingGames.ps1' (@('-Only', ($listed -join ',')) + @(if ($SearchAllSources) { '-SearchAllSources' }) + @(if ($UserNoArt) { '-NoArt' })) }

# 6. Export
if ($ExportTo) {
    $ex = @(foreach ($s in $built) { switch ($s) { 'MD' { 'MD'; '32X' } 'PCE' { 'PCE'; 'SGX' } 'ARCADE' { 'FBNEO'; 'MAME' } default { $s } } })
    if ($ex.Count) {
        $a = @('-Destination', $ExportTo, '-Device', $Device, '-Only', ($ex -join ','))
        if ($NoHacks) { $a += '-NoHacks' }; if ($NoArt -or $NoDeviceArt) { $a += '-NoArt' }
        if ($DeviceProfile) { $a += @('-DeviceProfile', $DeviceProfile) }
        if ($Device -eq 'RetroArch' -and $RetroArchPath) { $a += @('-RetroArchPath', $RetroArchPath) }
        if ($Device -eq 'Generic') {
            if ($ProfileName) { $a += @('-ProfileName', $ProfileName) }; if ($SaveProfile) { $a += @('-SaveProfile', $SaveProfile) }
            if ($NoPrompt) { $a += '-NoPrompt' }
        }
        Invoke-Step "Export to $ExportTo ($(if ($DeviceProfile) { "$DeviceProfile, " })$Device)" 'Export-Roms.ps1' (@($a) + $planArg)
    }
}

# 7. Push to your own remotes
if (-not $Plan -and -not $NoPush -and $built.Count) {
    $named = @($Push -split ',' | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
    $saved = @()
    $rf = Join-Path $UserDir 'remotes.json'
    if (Test-Path -LiteralPath $rf) { try { $saved = @(([IO.File]::ReadAllText($rf) | ConvertFrom-Json).Remotes | Where-Object { $_ -and $_.Name }) } catch { Write-Warning "Could not read $($rf): $($_.Exception.Message)" } }
    $unknown = @($named | Where-Object { $n = $_; -not @($saved | Where-Object { $_.Name.ToLower() -eq $n }).Count })
    if ($unknown.Count) { Write-Warning "-Push: no saved remote named $($unknown -join ', ') (.\Sync-Remote.ps1 List)" }
    foreach ($r in $saved) {
        if (-not ($r.AutoPush -or $named -contains $r.Name.ToLower())) { continue }
        $want = @($r.Systems | Where-Object { $_ })
        $systems = @($built | Where-Object { -not $want.Count -or $want -contains $_ })
        if ($systems.Count) { Invoke-Step "Push to $($r.Name) ($($r.Host))" 'Sync-Remote.ps1' @('Push', $r.Name, '-Only', ($systems -join ',')) }
    }
}

Write-Host "`n##### Done" -ForegroundColor Magenta
if ($failures.Count) { Write-Warning "These steps failed (see their messages above):"; foreach ($f in $failures) { Write-Host "  - $f" -ForegroundColor Yellow }; exit 1 }
Write-Host "All steps finished$(if ($Plan) { ' (plan only: nothing was changed)' })." -ForegroundColor Green
