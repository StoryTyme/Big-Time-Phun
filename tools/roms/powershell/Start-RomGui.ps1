#Requires -PSEdition Desktop

<#
.SYNOPSIS
    A window for the ROM tools: pick the folders to scan, the target for the
    finished collection, every rule and step with check boxes, then Plan or Run.

.DESCRIPTION
    The window shows the picture in tools\roms\assets\kc_1.jpg (any image of
    that name works; the window takes its shape) with the menu beside it.

    To open it without a terminal: double-click Start-RomGui.cmd, or run this
    script once with -CreateShortcut for a desktop shortcut.

    A front end for Update-Collection.ps1 (and Remove-Collection.ps1 for
    wiping). Everything it does can also be done by running the scripts
    yourself; the Log tab shows the exact command it runs.

    Collection tab
      Sources to scan   Folders of games of any systems, in any layout. They
                        are sorted into <first folder>\_rom-workspace (hard
                        links to your files, no extra space) and remembered as
                        sources (Sort-Sources.ps1).
      Target            Where the finished collection goes. If it already holds
                        a collection made by these scripts it is added to;
                        otherwise a new one is built there.
      Systems           Which systems to do.
    Rules tab           Every -Drop switch, -NoZip and your -KeepTitle
                        exceptions, as check boxes.
    Regions tab         Tick the regions you want and order them: the first is
                        preferred, and left out of names (-RegionOrder).
    Steps tab           Which steps run (build, homebrew, art, missing lists),
                        export to a device, database refresh.
    Missing tab         Your acquired-games folder, a quick "add acquired
                        games" run, and progress since your first missing list.
    Log tab             The output of the run.

    Plan     Dry run: shows what would happen, changes nothing.
    Run      Does it. First asks whether to check for updates (git pull in the
             folder you opened the tools from); if that fails, the log says why
             and the run carries on.
    Stop     Stops the run.
    Wipe     Removes the collection in the target, only what these scripts
             made (Remove-Collection.ps1), after showing what would go and
             asking you.

    Your choices are saved in tools\roms\gui-settings.json for next time.

.PARAMETER CreateShortcut
    Put a shortcut to the window on your desktop (with Kid's face as its
    icon, assets\kc_1.ico, made from the poster if missing), then exit.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1
    Open the window. (Or double-click Start-RomGui.cmd.)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Start-RomGui.ps1 -CreateShortcut
    Add a desktop shortcut that opens the window.
#>
param([switch]$CreateShortcut)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\RomDats.ps1"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
# Opened from the shortcut or Start-RomGui.cmd there is no console: show a problem in a box
if (-not $CreateShortcut -and -not $env:ROMGUI_SNAPSHOT) {
    trap { [void][Windows.Forms.MessageBox]::Show("The window could not open:`n`n$($_.Exception.Message)`n`n(at line $($_.InvocationInfo.ScriptLineNumber) of Start-RomGui.ps1)", "Kid-Boffo's ROM Utilities", 'OK', 'Error'); exit 1 }
}

# -CreateShortcut: the icon (Kid's face from the poster) and a desktop shortcut
if ($CreateShortcut) {
    $ico = Join-Path $ToolsRoot 'assets\kc_1.ico'
    if (-not (Test-Path -LiteralPath $ico)) {
        $img = [Drawing.Image]::FromFile((Join-Path $ToolsRoot 'assets\kc_1.jpg'))
        $face = New-Object Drawing.Rectangle(285, 505, 210, 210)   # Kid, in the 793x1200 poster
        $pngs = foreach ($size in 256, 48, 32, 16) {
            $b = New-Object Drawing.Bitmap($size, $size); $g = [Drawing.Graphics]::FromImage($b)
            $g.InterpolationMode = 'HighQualityBicubic'; $g.PixelOffsetMode = 'HighQuality'
            $g.DrawImage($img, (New-Object Drawing.Rectangle(0, 0, $size, $size)), $face, 'Pixel'); $g.Dispose()
            $ms = New-Object IO.MemoryStream; $b.Save($ms, [Drawing.Imaging.ImageFormat]::Png); $b.Dispose()
            ,@($size, $ms.ToArray())
        }
        $img.Dispose()
        # an .ico file: a header, one entry per size, then the PNG pictures
        $fs = [IO.File]::Create($ico); $w = New-Object IO.BinaryWriter($fs)
        $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$pngs.Count)
        $offset = 6 + 16 * $pngs.Count
        foreach ($p in $pngs) {
            $dim = if ($p[0] -ge 256) { 0 } else { $p[0] }
            $w.Write([byte]$dim); $w.Write([byte]$dim); $w.Write([byte]0); $w.Write([byte]0)
            $w.Write([uint16]1); $w.Write([uint16]32); $w.Write([uint32]$p[1].Length); $w.Write([uint32]$offset)
            $offset += $p[1].Length
        }
        foreach ($p in $pngs) { $w.Write([byte[]]$p[1]) }
        $w.Close()
    }
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "Kid-Boffo's ROM Utilities.lnk"
    $sc = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $sc.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $sc.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`""
    $sc.WorkingDirectory = $PSScriptRoot; $sc.IconLocation = "$ico,0"; $sc.WindowStyle = 7
    $sc.Description = "Kid-Boffo's ROM Utilities: build and update your ROM collection"
    $sc.Save()
    Write-Host "Shortcut added: $lnk" -ForegroundColor Green
    exit 0
}

if (-not ('RomGuiRunner' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Collections.Concurrent;
public class RomGuiRunner {
    public Process P;
    public ConcurrentQueue<string> Lines = new ConcurrentQueue<string>();
    public void Start(string exe, string args) {
        P = new Process();
        P.StartInfo = new ProcessStartInfo(exe, args);
        P.StartInfo.UseShellExecute = false;
        P.StartInfo.RedirectStandardOutput = true;
        P.StartInfo.RedirectStandardError = true;
        P.StartInfo.CreateNoWindow = true;
        P.OutputDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue(e.Data); };
        P.ErrorDataReceived += (s, e) => { if (e.Data != null) Lines.Enqueue(e.Data); };
        P.Start();
        P.BeginOutputReadLine();
        P.BeginErrorReadLine();
    }
    public bool Running { get { return P != null && !P.HasExited; } }
    public int ExitCode { get { return (P != null && P.HasExited) ? P.ExitCode : -1; } }
    public void Kill() {
        if (!Running) return;
        Process k = Process.Start(new ProcessStartInfo("taskkill", "/T /F /PID " + P.Id) { CreateNoWindow = true, UseShellExecute = false });
        k.WaitForExit();
    }
}
'@
}

$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$SettingsPath = Join-Path $ToolsRoot 'gui-settings.json'
$CoverPath = Join-Path $ToolsRoot 'assets\kc_1.jpg'
$SystemList = [ordered]@{ NES = 'Nintendo Entertainment System'; SNES = 'Super Nintendo Entertainment System'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive / Genesis / 32X'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color / WonderSwan'; NDS = 'Nintendo DS'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast' }
$SystemFolders = @{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast' }
$CategorySwitches = [ordered]@{
    DropBoard = 'Board, card and casino games'; DropPuzzle = 'Puzzle games'; DropQuiz = 'Quiz and trivia games'
    DropRacing = 'Racing games (kart and combat racers stay)'; DropEducational = 'Learning games'
    DropSports = 'Sports games (arcade and character sports stay)'; DropMultiPacks = 'Multi-game carts when you have each game'
}
$OtherSwitches = [ordered]@{
    DropHacks = 'Fan hacks'; DropTranslations = 'Fan translations (keep the original game)'; DropPrototypes = 'Prototypes, betas, preproduction discs'
    DropUnlicensed = 'Unlicensed games'; DropHomebrew = 'Homebrew (also skips homebrew downloads)'
}

# ------------------------------------------------------------------ settings
$settings = @{}
if (Test-Path -LiteralPath $SettingsPath) {
    try { $o = Get-Content -LiteralPath $SettingsPath -Raw | ConvertFrom-Json; foreach ($p in $o.PSObject.Properties) { $settings[$p.Name] = $p.Value } } catch { }
}
function Get-Setting ([string]$Name, $Default) { if ($settings.ContainsKey($Name) -and $null -ne $settings[$Name]) { return $settings[$Name] } else { return $Default } }

# ------------------------------------------------------------------ colours (to match the poster)
$Theme = @{
    Back    = [Drawing.Color]::FromArgb(14, 17, 30)     # night sky
    Surface = [Drawing.Color]::FromArgb(22, 27, 45)
    Input   = [Drawing.Color]::FromArgb(30, 37, 60)
    Border  = [Drawing.Color]::FromArgb(58, 66, 98)
    Text    = [Drawing.Color]::FromArgb(232, 234, 242)
    Muted   = [Drawing.Color]::FromArgb(160, 168, 195)
    Gold    = [Drawing.Color]::FromArgb(214, 178, 106)  # the poster's frame
    Blue    = [Drawing.Color]::FromArgb(84, 180, 255)   # the title
    Info    = [Drawing.Color]::FromArgb(120, 196, 255)
    Good    = [Drawing.Color]::FromArgb(140, 220, 150)
    Danger  = [Drawing.Color]::FromArgb(255, 120, 110)
}

# ------------------------------------------------------------------ window
$font = New-Object Drawing.Font('Segoe UI', 9)
$form = New-Object Windows.Forms.Form
$form.Text = 'Kid-Boffo''s ROM Utilities'
$IconPath = Join-Path $ToolsRoot 'assets\kc_1.ico'   # made by -CreateShortcut
if (Test-Path -LiteralPath $IconPath) { $form.Icon = New-Object Drawing.Icon($IconPath) }
$form.Font = $font
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedSingle'
$form.MaximizeBox = $false
# the picture keeps its own shape at the window's height; the menu sits beside it
$cover = if (Test-Path -LiteralPath $CoverPath) { [Drawing.Image]::FromFile($CoverPath) } else { $null }
$picWidth = if ($cover) { [int][Math]::Round(600 * $cover.Width / $cover.Height) } else { 400 }
$form.ClientSize = New-Object Drawing.Size(($picWidth + 574), 600)
$form.BackColor = [Drawing.Color]::FromArgb(24, 24, 32)
$tips = New-Object Windows.Forms.ToolTip
$tips.AutoPopDelay = 15000

# the cover, with the menu attached to its side
$pic = New-Object Windows.Forms.PictureBox
$pic.Location = New-Object Drawing.Point(0, 0)
$pic.Size = New-Object Drawing.Size($picWidth, 600)
$pic.SizeMode = 'Zoom'
$pic.BackColor = [Drawing.Color]::Black
if ($cover) { $pic.Image = $cover }
$form.Controls.Add($pic)

$panel = New-Object Windows.Forms.Panel
$panel.Location = New-Object Drawing.Point($picWidth, 0)
$panel.Size = New-Object Drawing.Size(574, 600)
$panel.BackColor = [Drawing.SystemColors]::Control
$form.Controls.Add($panel)

$title = New-Object Windows.Forms.Label
$title.Text = 'Kid-Boffo''s ROM Utilities'
$title.Font = New-Object Drawing.Font('Segoe UI', 14, [Drawing.FontStyle]::Bold)
$title.Location = New-Object Drawing.Point(12, 8); $title.AutoSize = $true
$panel.Controls.Add($title)

$tabs = New-Object Windows.Forms.TabControl
# inside a frame that clips the control's light border
$tabHost = New-Object Windows.Forms.Panel; $tabHost.Location = New-Object Drawing.Point(10, 78); $tabHost.Size = New-Object Drawing.Size(554, 438)
$tabs.Location = New-Object Drawing.Point(-4, -5); $tabs.Size = New-Object Drawing.Size(562, 448)
$tabs.Appearance = 'FlatButtons'; $tabs.ItemSize = New-Object Drawing.Size(0, 1); $tabs.SizeMode = 'Fixed'
$tabHost.Controls.Add($tabs); $panel.Controls.Add($tabHost)
function New-Tab ([string]$Text) { $t = New-Object Windows.Forms.TabPage; $t.Text = $Text; $t.Padding = New-Object Windows.Forms.Padding(8); $tabs.TabPages.Add($t); return $t }
function Add-Label ($Parent, [string]$Text, [int]$X, [int]$Y, [int]$W = 520, [switch]$Bold) {
    $l = New-Object Windows.Forms.Label; $l.Text = $Text; $l.Location = New-Object Drawing.Point($X, $Y); $l.Size = New-Object Drawing.Size($W, 18)
    if ($Bold) { $l.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold) }
    $Parent.Controls.Add($l); return $l
}
function Add-Button ($Parent, [string]$Text, [int]$X, [int]$Y, [int]$W = 90, [int]$H = 26) {
    $b = New-Object Windows.Forms.Button; $b.Text = $Text; $b.Location = New-Object Drawing.Point($X, $Y); $b.Size = New-Object Drawing.Size($W, $H); $Parent.Controls.Add($b); return $b
}
function Add-Check ($Parent, [string]$Text, [int]$X, [int]$Y, [bool]$Checked, [string]$Tip, [int]$W = 250) {
    $c = New-Object Windows.Forms.CheckBox; $c.Text = $Text; $c.Location = New-Object Drawing.Point($X, $Y); $c.Size = New-Object Drawing.Size($W, 22); $c.Checked = $Checked
    if ($Tip) { $tips.SetToolTip($c, $Tip) }
    $Parent.Controls.Add($c); return $c
}
function Select-Folder ([string]$Description, [string]$Start) {
    $d = New-Object Windows.Forms.FolderBrowserDialog; $d.Description = $Description; $d.ShowNewFolderButton = $true
    if ($Start -and (Test-Path -LiteralPath $Start)) { $d.SelectedPath = $Start }
    if ($d.ShowDialog($form) -eq 'OK') { return $d.SelectedPath } else { return $null }
}

# ---- Collection tab
$pgColl = New-Tab 'Collection'
Add-Label $pgColl 'Sources to scan' 8 8 -Bold | Out-Null
Add-Label $pgColl 'Games of any systems, any layout; sorted into <first folder>\_rom-workspace (no extra space).' 8 26 | Out-Null
$lstSrc = New-Object Windows.Forms.ListBox; $lstSrc.Location = New-Object Drawing.Point(8, 48); $lstSrc.Size = New-Object Drawing.Size(420, 82); $lstSrc.HorizontalScrollbar = $true
foreach ($s in @(Get-Setting 'Sources' @())) { if ($s) { [void]$lstSrc.Items.Add($s) } }
$pgColl.Controls.Add($lstSrc)
$btnAddSrc = Add-Button $pgColl 'Add folder...' 436 48
$btnDelSrc = Add-Button $pgColl 'Remove' 436 80
$tips.SetToolTip($lstSrc, 'Leave empty to use only the sources already set up (your ROM sets, D:\Acquired ROMs and earlier scans).')

Add-Label $pgColl 'Target (the finished collection)' 8 142 -Bold | Out-Null
$txtTarget = New-Object Windows.Forms.TextBox; $txtTarget.Location = New-Object Drawing.Point(8, 162); $txtTarget.Size = New-Object Drawing.Size(420, 23)
$txtTarget.Text = Get-Setting 'Target' $CuratedRoot
$pgColl.Controls.Add($txtTarget)
$btnTarget = Add-Button $pgColl 'Browse...' 436 160
$lblTarget = Add-Label $pgColl '' 8 190
$lblTarget.Size = New-Object Drawing.Size(520, 34)

Add-Label $pgColl 'Systems' 8 232 -Bold | Out-Null
$lstSys = New-Object Windows.Forms.CheckedListBox; $lstSys.Location = New-Object Drawing.Point(8, 252); $lstSys.Size = New-Object Drawing.Size(546, 148)
$lstSys.MultiColumn = $true; $lstSys.ColumnWidth = 272; $lstSys.CheckOnClick = $true
$savedSys = @(Get-Setting 'Systems' @($SystemList.Keys))
foreach ($k in $SystemList.Keys) { $i = $lstSys.Items.Add("$k - $($SystemList[$k])"); $lstSys.SetItemChecked($i, $savedSys -contains $k) }
$pgColl.Controls.Add($lstSys)
$btnAll = Add-Button $pgColl 'All' 380 226 70 24
$btnNone = Add-Button $pgColl 'None' 456 226 70 24
$chkWipeWs = Add-Check $pgColl 'Wipe also removes scan workspaces (and forgets them as sources)' 8 408 ([bool](Get-Setting 'WipeWorkspaces' $false)) 'Remove-Collection.ps1 -Workspaces: deletes the _rom-workspace folders (links to your files, not the files).' 520

# ---- Rules tab
$pgRules = New-Tab 'Rules'
Add-Label $pgRules 'Leave out these kinds of games (nothing is left out unless ticked)' 8 8 -Bold | Out-Null
$chkAll = Add-Check $pgRules 'All categories (-DropAll)' 8 30 $false 'Ticks every category below, as -DropAll. Your collection on D:\ is built with this.' 300
$catChecks = [ordered]@{}; $y = 56
$savedSw = @(Get-Setting 'Switches' @('DropBoard', 'DropPuzzle', 'DropQuiz', 'DropRacing', 'DropEducational', 'DropSports', 'DropMultiPacks'))
foreach ($k in $CategorySwitches.Keys) { $catChecks[$k] = Add-Check $pgRules "$($CategorySwitches[$k])  (-$k)" 24 $y ($savedSw -contains $k) "-$k" 500; $y += 22 }
Add-Label $pgRules 'Also leave out' 8 ($y + 6) -Bold | Out-Null; $y += 28
$otherChecks = [ordered]@{}
foreach ($k in $OtherSwitches.Keys) { $otherChecks[$k] = Add-Check $pgRules "$($OtherSwitches[$k])  (-$k)" 24 $y ($savedSw -contains $k) "-$k" 500; $y += 22 }
$chkNoZip = Add-Check $pgRules "Don't zip cartridge ROMs (-NoZip)" 8 ($y + 6) ($savedSw -contains 'NoZip') 'Copy unzipped ROMs as they are. Disc games are always zipped.' 400; $y += 34
Add-Label $pgRules 'Always keep these games (comma-separated; added to your exceptions file):' 8 $y | Out-Null
$txtKeep = New-Object Windows.Forms.TextBox; $txtKeep.Location = New-Object Drawing.Point(8, ($y + 20)); $txtKeep.Size = New-Object Drawing.Size(420, 23); $pgRules.Controls.Add($txtKeep)
$tips.SetToolTip($txtKeep, '-KeepTitle: whole words, case ignored. "Tetris" also keeps Tetris 2.')
$btnKeepFile = Add-Button $pgRules 'Open file' 436 ($y + 18)
$tips.SetToolTip($btnKeepFile, "Open your exceptions file ($KeepTitleFile)")
$syncing = $false
$chkAll.Checked = @($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0
$chkAll.Add_CheckedChanged({ if ($script:syncing) { return }; $script:syncing = $true; foreach ($c in $catChecks.Values) { $c.Checked = $chkAll.Checked }; $script:syncing = $false })
foreach ($c in $catChecks.Values) { $c.Add_CheckedChanged({ if ($script:syncing) { return }; $script:syncing = $true; $chkAll.Checked = @($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0; $script:syncing = $false }) }

# ---- Regions tab
$pgRegions = New-Tab 'Regions'
Add-Label $pgRegions 'Which release to keep when a game has several' 8 8 -Bold | Out-Null
$l = Add-Label $pgRegions 'Tick the regions you want, best first (Up/Down to reorder). The first one is preferred and is not written in game names.' 8 26; $l.Size = New-Object Drawing.Size(520, 34)
$lstReg = New-Object Windows.Forms.CheckedListBox; $lstReg.Location = New-Object Drawing.Point(8, 62); $lstReg.Size = New-Object Drawing.Size(300, 350); $lstReg.CheckOnClick = $true
$savedOrder = @(Get-Setting 'RegionOrder' @('USA', 'Japan', 'Europe'))
foreach ($r in $savedOrder) { if ($KnownRegions -contains $r) { $i = $lstReg.Items.Add($r); $lstReg.SetItemChecked($i, $true) } }
foreach ($r in $KnownRegions) { if ($savedOrder -notcontains $r) { [void]$lstReg.Items.Add($r) } }
$pgRegions.Controls.Add($lstReg)
$btnUp = Add-Button $pgRegions 'Up' 318 62; $btnDown = Add-Button $pgRegions 'Down' 318 94; $btnRegReset = Add-Button $pgRegions 'Default' 318 140
Add-Label $pgRegions 'USA includes World and Canada; Europe (PAL) includes every European country.' 318 180 220 | Out-Null
$pgRegions.Controls[$pgRegions.Controls.Count - 1].Size = New-Object Drawing.Size(220, 60)

# ---- Steps tab
$pgSteps = New-Tab 'Steps'
Add-Label $pgSteps 'Steps to run' 8 8 -Bold | Out-Null
$savedSteps = @(Get-Setting 'Steps' @('Build', 'Homebrew', 'Art', 'Missing'))
$chkBuild = Add-Check $pgSteps 'Build systems not built yet, add new games (Clean-Roms / Clean-Discs)' 24 30 ($savedSteps -contains 'Build') '' 500
$chkHomebrew = Add-Check $pgSteps 'Download free homebrew from Homebrew Hub (GB, GBC, GBA, NES)' 24 54 ($savedSteps -contains 'Homebrew') 'Get-FreeHomebrew.ps1: games their authors share for free.' 500
$chkArt = Add-Check $pgSteps 'Cover art (Get-CoverArt)' 24 78 ($savedSteps -contains 'Art') '' 500
$chkMissing = Add-Check $pgSteps 'Missing-games lists, and add the games you marked X (Find-MissingGames)' 24 102 ($savedSteps -contains 'Missing') '' 500
Add-Label $pgSteps 'Copy to a device afterwards' 8 136 -Bold | Out-Null
$chkExport = Add-Check $pgSteps 'Export to:' 24 158 ([bool](Get-Setting 'Export' $false)) 'Export-Roms.ps1: copies the collection in the folders the device expects. Never deletes anything on the card.' 90
$cmbDevice = New-Object Windows.Forms.ComboBox; $cmbDevice.DropDownStyle = 'DropDownList'; [void]$cmbDevice.Items.AddRange(@('Onion', 'Pocket', 'RetroArch', 'RetroPie', 'Batocera'))
$cmbDevice.Location = New-Object Drawing.Point(116, 158); $cmbDevice.Size = New-Object Drawing.Size(90, 23); $cmbDevice.SelectedItem = Get-Setting 'Device' 'Onion'; $pgSteps.Controls.Add($cmbDevice)
$tips.SetToolTip($cmbDevice, 'Onion: Onion OS on Miyoo Mini (Roms\FC, SFC, GB, GBC, GBA, MD, THIRTYTWOX, PCE, SGFX, PS). Pocket: Analogue Pocket (Assets\<core>\common).')
$txtExport = New-Object Windows.Forms.TextBox; $txtExport.Location = New-Object Drawing.Point(214, 158); $txtExport.Size = New-Object Drawing.Size(220, 23); $txtExport.Text = Get-Setting 'ExportTo' ''; $pgSteps.Controls.Add($txtExport)
$btnExport = Add-Button $pgSteps 'Browse...' 440 156
$chkNoHacks = Add-Check $pgSteps 'Leave out the Hacks folders when exporting (-NoHacks)' 24 186 ([bool](Get-Setting 'NoHacks' $false)) '' 500
Add-Label $pgSteps 'Game databases' 8 222 -Bold | Out-Null
$chkRefresh = Add-Check $pgSteps 'Download all databases again now (-RefreshDats)' 24 244 $false 'Otherwise they are downloaded again when older than the days below.' 400
Add-Label $pgSteps 'Refresh databases older than (days):' 24 274 230 | Out-Null
$numAge = New-Object Windows.Forms.NumericUpDown; $numAge.Location = New-Object Drawing.Point(256, 271); $numAge.Size = New-Object Drawing.Size(60, 23); $numAge.Minimum = 1; $numAge.Maximum = 365; $numAge.Value = [int](Get-Setting 'MaxAgeDays' 30); $pgSteps.Controls.Add($numAge)
Add-Label $pgSteps 'Temporary folder for unpacking (blank = default):' 8 310 -Bold | Out-Null
$txtWork = New-Object Windows.Forms.TextBox; $txtWork.Location = New-Object Drawing.Point(24, 332); $txtWork.Size = New-Object Drawing.Size(410, 23); $txtWork.Text = Get-Setting 'Workspace' ''; $pgSteps.Controls.Add($txtWork)
$tips.SetToolTip($txtWork, "Default: $WorkRoot. Needs room for your biggest archive unpacked.")
$btnWork = Add-Button $pgSteps 'Browse...' 440 330

# ---- Missing tab: games acquired from the missing lists, and progress
$pgMiss = New-Tab 'Missing'
Add-Label $pgMiss 'Games you acquire from the missing lists' 8 8 -Bold | Out-Null
Add-Label $pgMiss 'Put them in this folder (or several: separate with ;), in a folder named after the system' 8 30 530 | Out-Null
Add-Label $pgMiss '("Game Boy"...) or loose for cartridge games. Added without rescanning your full sets, X or not.' 8 48 530 | Out-Null
$txtAcq = New-Object Windows.Forms.TextBox; $txtAcq.Location = New-Object Drawing.Point(8, 74); $txtAcq.Size = New-Object Drawing.Size(340, 23); $txtAcq.Text = Get-Setting 'Acquired' ($AcquiredRoots -join '; '); $pgMiss.Controls.Add($txtAcq)
$btnAcq = Add-Button $pgMiss 'Add folder...' 354 72
$btnAcqOpen = Add-Button $pgMiss 'Open' 450 72 80
$chkSearchAll = Add-Check $pgMiss 'Also look in the full sets for games marked X that aren''t in it (slow)' 8 104 ([bool](Get-Setting 'SearchAll' $false)) 'Reads every source again, like a full run, to find the games you marked X in a missing list.' 520
$btnAddAcq = Add-Button $pgMiss 'Add acquired games now' 8 134 190 30
$tips.SetToolTip($btnAddAcq, 'Only this: add what is in the folder and what you marked X, then update the missing lists and their cover art. No build, homebrew or export.')
Add-Label $pgMiss 'Progress since your first missing list' 8 180 -Bold | Out-Null
$txtProgress = New-Object Windows.Forms.TextBox; $txtProgress.Multiline = $true; $txtProgress.ReadOnly = $true; $txtProgress.ScrollBars = 'Vertical'; $txtProgress.WordWrap = $false
$txtProgress.Font = New-Object Drawing.Font('Consolas', 8.5); $txtProgress.Location = New-Object Drawing.Point(8, 202); $txtProgress.Size = New-Object Drawing.Size(530, 196); $pgMiss.Controls.Add($txtProgress)
$btnOpenLists = Add-Button $pgMiss 'Open a missing list...' 8 404 160
$tips.SetToolTip($btnOpenLists, 'Open a system''s "_missing games.csv" (put an X in "Manually Acquired" for games you got).')

# One line per system: from "_missing games history.csv", "_acquired games.csv" and the list's X marks
function Update-MissingProgress {
    $t = $txtTarget.Text.Trim()
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add(('{0,-20} {1,5} {2,7} {3,-20} {4,5}  {5}' -f 'System', 'Have', 'Missing', 'Since first list', 'Got', 'Marked X'))
    $any = $false
    if ($t -and (Test-Path -LiteralPath $t)) {
        foreach ($d in @(Get-ChildItem -LiteralPath $t -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName '_cleanup report.csv') } | Sort-Object Name)) {
            $any = $true
            $hp = Join-Path $d.FullName '_missing games history.csv'
            if (-not (Test-Path -LiteralPath $hp)) { $lines.Add(('{0,-20} {1}' -f $d.Name, $(if (Test-Path -LiteralPath (Join-Path $d.FullName '_missing games.csv')) { '(tracked from the next run with the Missing step)' } else { '(no missing list yet: run with the Missing step)' }))); continue }
            try {
                $h = @(Import-Csv -LiteralPath $hp); $first = $h[0]; $last = $h[-1]
                $gain = [int]$last.Have - [int]$first.Have
                $since = '{0:+#;-#;0} since {1}' -f $gain, $first.Date.Substring(0, 10)
                $ap = Join-Path $d.FullName '_acquired games.csv'; $acq = if (Test-Path -LiteralPath $ap) { @(Import-Csv -LiteralPath $ap).Count } else { 0 }
                $mk = "$($last.Marked)"
                $lp = Join-Path $d.FullName '_missing games.csv'
                if ([int]$last.Marked -and (Test-Path -LiteralPath $lp)) {
                    $oldest = @((Import-AnyCsv $lp).Rows | ForEach-Object { "$($_.'Marked on')" } | Where-Object { $_ } | Sort-Object)[0]
                    if ($oldest) { $mk += " (since $oldest)" }
                }
                $lines.Add(('{0,-20} {1,5} {2,7} {3,-20} {4,5}  {5}' -f $d.Name, $last.Have, $last.Missing, $since, $acq, $mk))
            } catch { $lines.Add(('{0,-20} {1}' -f $d.Name, "(could not read its history: $($_.Exception.Message))")) }
        }
    }
    if (-not $any) { $lines.Add(''); $lines.Add('No collection in the target yet.') }
    else { $lines.Add(''); $lines.Add("Got: games acquired since the first list. Each system folder has the details:"); $lines.Add("_missing games history.csv (every run) and _acquired games.csv (each game).") }
    $txtProgress.Text = $lines -join "`r`n"
}

# ---- Log tab
$pgLog = New-Tab 'Log'
$txtLog = New-Object Windows.Forms.TextBox; $txtLog.Multiline = $true; $txtLog.ScrollBars = 'Both'; $txtLog.WordWrap = $false; $txtLog.ReadOnly = $true
$txtLog.Font = New-Object Drawing.Font('Consolas', 8.5); $txtLog.Location = New-Object Drawing.Point(4, 4); $txtLog.Size = New-Object Drawing.Size(538, 432)
$txtLog.BackColor = [Drawing.Color]::FromArgb(16, 16, 20); $txtLog.ForeColor = [Drawing.Color]::Gainsboro
$pgLog.Controls.Add($txtLog)

# ---- buttons
$btnPlan = Add-Button $panel 'Plan' 10 524 100 34; $tips.SetToolTip($btnPlan, 'Dry run: show what would happen, change nothing.')
$btnRun = Add-Button $panel 'Run' 116 524 100 34; $btnRun.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Bold); $btnRun.Tag = 'primary'
$btnStop = Add-Button $panel 'Stop' 222 524 80 34; $btnStop.Enabled = $false
$btnWipe = Add-Button $panel 'Wipe target...' 330 524 110 34; $btnWipe.Tag = 'danger'
$tips.SetToolTip($btnWipe, 'Remove the collection in the target: only files these scripts made. Shows what would go and asks first.')
$btnOpen = Add-Button $panel 'Open target' 446 524 118 34
$btnUpdate = Add-Button $panel 'Check for updates' 436 10 128 28
# Background music: assets\music.mp3 on a loop, through Windows' own media player; Mute is remembered
$MusicPath = Join-Path $ToolsRoot 'assets\music.mp3'
$script:musicMuted = [bool](Get-Setting 'MusicMuted' $false)
$script:music = $null
if (Test-Path -LiteralPath $MusicPath) {
    try {
        Add-Type -AssemblyName PresentationCore
        $script:music = New-Object Windows.Media.MediaPlayer
        $script:music.Open([Uri]$MusicPath)
        $script:music.Add_MediaEnded({ $script:music.Position = [TimeSpan]::Zero; $script:music.Play() })
    } catch { $script:music = $null }
}
$btnMusic = Add-Button $panel 'Mute' 360 10 70 28
function Show-Music {
    if (-not $script:music) { $btnMusic.Text = 'No music'; $btnMusic.Enabled = $false }
    elseif ($script:musicMuted) { $btnMusic.Text = 'Unmute' } else { $btnMusic.Text = 'Mute' }
}
$btnMusic.Add_Click({
    $script:musicMuted = -not $script:musicMuted
    if ($script:music) { if ($script:musicMuted) { $script:music.Stop() } else { $script:music.Play() } }
    Show-Music
})
$tips.SetToolTip($btnMusic, 'Turn the background music off or on. Remembered for next time.')
Show-Music
$tips.SetToolTip($btnUpdate, 'Get the newest version of these tools from GitHub (git pull). Asks you to sign in if needed.')
# progress: a thin bar (filled when the work can be counted, a moving block when not) over the status line
$prog = New-Object Windows.Forms.Panel; $prog.Location = New-Object Drawing.Point(12, 565); $prog.Size = New-Object Drawing.Size(552, 6); $prog.Visible = $false
$progFill = New-Object Windows.Forms.Panel; $progFill.Location = New-Object Drawing.Point(0, 0); $progFill.Size = New-Object Drawing.Size(0, 6)
$prog.Controls.Add($progFill); $panel.Controls.Add($prog)
$status = Add-Label $panel 'Ready.' 12 574 552; $status.AutoEllipsis = $true

# ------------------------------------------------------------------ dark theme
$tabButtons = @()
$x = 10
foreach ($page in $tabs.TabPages) {
    $b = New-Object Windows.Forms.Button; $b.Text = $page.Text; $b.Tag = $page
    $b.Location = New-Object Drawing.Point($x, 44); $b.Size = New-Object Drawing.Size(88, 30)
    $b.FlatStyle = 'Flat'; $b.FlatAppearance.BorderSize = 0; $b.Cursor = 'Hand'
    $b.Add_Click({ $tabs.SelectedTab = $this.Tag })
    $panel.Controls.Add($b); $tabButtons += $b; $x += 92
}
function Update-TabButtons {
    foreach ($b in $tabButtons) {
        $on = $tabs.SelectedTab -eq $b.Tag
        $b.BackColor = if ($on) { $Theme.Input } else { $Theme.Back }
        $b.ForeColor = if ($on) { $Theme.Gold } else { $Theme.Muted }
        $b.Font = New-Object Drawing.Font('Segoe UI', 9.5, $(if ($on) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }))
    }
}
$tabs.Add_SelectedIndexChanged({ Update-TabButtons })

function Set-Dark ($Control) {
    foreach ($c in $Control.Controls) {
        switch ($c.GetType().Name) {
            'TabPage'   { $c.BackColor = $Theme.Surface; $c.ForeColor = $Theme.Text }
            'Label'     { if ($c.Font.Bold) { $c.ForeColor = $Theme.Gold } elseif ($c.ForeColor -ne $Theme.Info -and $c.ForeColor -ne $Theme.Good) { $c.ForeColor = $Theme.Muted } }
            'CheckBox'  { $c.ForeColor = $Theme.Text; $c.BackColor = [Drawing.Color]::Transparent }
            'TextBox'   { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'ListBox'   { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'CheckedListBox' { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'NumericUpDown' { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.BorderStyle = 'FixedSingle' }
            'ComboBox'  { $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.FlatStyle = 'Flat' }
            'Button'    {
                if ($tabButtons -contains $c) { break }
                $c.FlatStyle = 'Flat'; $c.FlatAppearance.BorderSize = 1; $c.Cursor = 'Hand'
                $c.BackColor = $Theme.Input; $c.ForeColor = $Theme.Text; $c.FlatAppearance.BorderColor = $Theme.Border
                $c.FlatAppearance.MouseOverBackColor = $Theme.Border
                if ($c.Tag -eq 'primary') { $c.BackColor = $Theme.Gold; $c.ForeColor = $Theme.Back; $c.FlatAppearance.BorderColor = $Theme.Gold; $c.FlatAppearance.MouseOverBackColor = [Drawing.Color]::FromArgb(235, 200, 130) }
                if ($c.Tag -eq 'danger') { $c.ForeColor = $Theme.Danger; $c.FlatAppearance.BorderColor = [Drawing.Color]::FromArgb(120, 60, 60) }
            }
        }
        if ($c.Controls.Count -and $c.GetType().Name -notin 'NumericUpDown', 'ComboBox') { Set-Dark $c }
    }
}
$panel.BackColor = $Theme.Back
$tabs.BackColor = $Theme.Back; $tabHost.BackColor = $Theme.Surface
Set-Dark $panel
$title.ForeColor = $Theme.Blue
$form.Add_Shown({ Update-TabButtons })
$txtLog.BackColor = [Drawing.Color]::FromArgb(8, 10, 18); $txtLog.ForeColor = [Drawing.Color]::FromArgb(205, 214, 235)
$status.ForeColor = $Theme.Muted; $prog.BackColor = $Theme.Border; $progFill.BackColor = $Theme.Gold
Update-TabButtons
$tips.BackColor = $Theme.Surface; $tips.ForeColor = $Theme.Text

# ------------------------------------------------------------------ behaviour
function Get-SelectedSystems { @(for ($i = 0; $i -lt $lstSys.Items.Count; $i++) { if ($lstSys.GetItemChecked($i)) { ($lstSys.Items[$i] -split '\s+')[0] } }) }
function Get-RegionOrder { @(for ($i = 0; $i -lt $lstReg.Items.Count; $i++) { if ($lstReg.GetItemChecked($i)) { $lstReg.Items[$i] } }) }

function Update-TargetStatus {
    $t = $txtTarget.Text.Trim()
    if (-not $t) { $lblTarget.Text = 'Choose a target folder.'; return }
    if (-not (Test-Path -LiteralPath $t)) { $lblTarget.Text = 'New folder: a new collection will be built there.'; $lblTarget.ForeColor = $Theme.Good; return }
    $ours = @(Get-ChildItem -LiteralPath $t -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName '_cleanup report.csv') })
    if ($ours.Count) { $lblTarget.Text = "Collection found ($($ours.Count) systems: $(($ours | ForEach-Object { $_.Name }) -join ', ')). New games are added; missing systems are built."; $lblTarget.ForeColor = $Theme.Info }
    else { $lblTarget.Text = 'No collection made by these scripts here yet: one will be built (other files are left alone).'; $lblTarget.ForeColor = $Theme.Good }
}

function Save-Settings {
    $sw = @($catChecks.Keys | Where-Object { $catChecks[$_].Checked }) + @($otherChecks.Keys | Where-Object { $otherChecks[$_].Checked }) + @(if ($chkNoZip.Checked) { 'NoZip' })
    $steps = @(if ($chkBuild.Checked) { 'Build' }) + @(if ($chkHomebrew.Checked) { 'Homebrew' }) + @(if ($chkArt.Checked) { 'Art' }) + @(if ($chkMissing.Checked) { 'Missing' })
    $o = [ordered]@{ Sources = @($lstSrc.Items); Target = $txtTarget.Text.Trim(); Systems = @(Get-SelectedSystems); Switches = $sw; RegionOrder = @(Get-RegionOrder)
        Steps = $steps; Export = $chkExport.Checked; Device = "$($cmbDevice.SelectedItem)"; ExportTo = $txtExport.Text.Trim(); NoHacks = $chkNoHacks.Checked
        MaxAgeDays = [int]$numAge.Value; Workspace = $txtWork.Text.Trim(); WipeWorkspaces = $chkWipeWs.Checked
        Acquired = $txtAcq.Text.Trim(); SearchAll = $chkSearchAll.Checked; MusicMuted = $script:musicMuted }
    try { [IO.File]::WriteAllText($SettingsPath, ($o | ConvertTo-Json -Depth 4)) } catch { }
}

# Quotes one argument for a Windows command line
function ConvertTo-Arg ([string]$A) {
    if ($A -notmatch '[\s"]' -and $A) { return $A }
    $q = $A -replace '(\\*)"', '$1$1\"'
    if ($q.EndsWith('\')) { $q = $q -replace '(\\+)$', '$1$1' }
    return '"' + $q + '"'
}

function Get-RunArgs ([switch]$Plan) {
    $a = New-Object System.Collections.Generic.List[string]
    $sys = @(Get-SelectedSystems)
    if (-not $sys.Count) { throw 'Tick at least one system (Collection tab).' }
    if ($sys.Count -lt $SystemList.Count) { $a.Add('-Only'); $a.Add($sys -join ',') }
    if ($Plan) { $a.Add('-Plan') }
    $t = $txtTarget.Text.Trim(); if (-not $t) { throw 'Choose a target folder (Collection tab).' }
    $a.Add('-Target'); $a.Add($t)
    if ($txtWork.Text.Trim()) { $a.Add('-Workspace'); $a.Add($txtWork.Text.Trim()) }
    if ($lstSrc.Items.Count) { $a.Add('-Scan'); $a.Add((@($lstSrc.Items) -join ';')) }
    if (@($catChecks.Values | Where-Object { -not $_.Checked }).Count -eq 0) { $a.Add('-DropAll') }
    else { foreach ($k in $catChecks.Keys) { if ($catChecks[$k].Checked) { $a.Add("-$k") } } }
    foreach ($k in $otherChecks.Keys) { if ($otherChecks[$k].Checked) { $a.Add("-$k") } }
    if ($chkNoZip.Checked) { $a.Add('-NoZip') }
    if ($txtKeep.Text.Trim()) { $a.Add('-KeepTitle'); $a.Add($txtKeep.Text.Trim()) }
    $order = @(Get-RegionOrder); if (-not $order.Count) { throw 'Tick at least one region (Regions tab).' }
    $a.Add('-RegionOrder'); $a.Add($order -join ',')
    if (-not $chkBuild.Checked) { $a.Add('-NoBuild') }
    if (-not $chkHomebrew.Checked) { $a.Add('-NoHomebrew') }
    if (-not $chkArt.Checked) { $a.Add('-NoArt') }
    if (-not $chkMissing.Checked) { $a.Add('-NoMissing') }
    if ($chkExport.Checked) {
        if (-not $txtExport.Text.Trim()) { throw 'Choose where to export to (Steps tab), or untick Export.' }
        $a.Add('-ExportTo'); $a.Add($txtExport.Text.Trim()); $a.Add('-Device'); $a.Add("$($cmbDevice.SelectedItem)")
        if ($chkNoHacks.Checked) { $a.Add('-NoHacks') }
    }
    if ($chkRefresh.Checked) { $a.Add('-RefreshDats') }
    $a.Add('-MaxAgeDays'); $a.Add("$([int]$numAge.Value)")
    if ($txtAcq.Text.Trim()) { $a.Add('-AcquiredPath'); $a.Add($txtAcq.Text.Trim()) }
    if ($chkSearchAll.Checked) { $a.Add('-SearchAllSources') }
    return @($a)
}

$runner = $null
$timer = New-Object Windows.Forms.Timer; $timer.Interval = 200
function Add-Log ([string]$Line) { $txtLog.AppendText($Line + "`r`n") }
function Set-Busy ([bool]$Busy) { $btnUpdate.Enabled = -not $Busy; $btnAddAcq.Enabled = -not $Busy; $btnPlan.Enabled = -not $Busy; $btnRun.Enabled = -not $Busy; $btnWipe.Enabled = -not $Busy; $btnStop.Enabled = $Busy; $btnStop.ForeColor = if ($Busy) { $Theme.Danger } else { $Theme.Muted } }

# ---- what a run is doing, read from its output
$progress = @{}
function Reset-Progress { $script:progress = @{ Start = Get-Date; Last = Get-Date; Step = 0; StepName = ''; Sys = ''; Detail = ''; Total = 0; Done = -1; Phase = 0 } }
function Read-ProgressLine ([string]$Line) {
    $t = $Line.Trim(); if (-not $t -or $t.StartsWith('> ')) { return }
    $p = $script:progress; $p.Last = Get-Date
    if ($t -match '^#####\s+(.+)$') { $p.Step++; $p.StepName = $Matches[1]; $p.Sys = ''; $p.Detail = ''; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^===\s+(\S+)') { $p.Sys = $Matches[1]; $p.Detail = 'starting'; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^unpacking (.+?)(\s+\(.*\))?$') { $p.Detail = "unpacking $(Split-Path $Matches[1] -Leaf) (big archives take minutes)"; $p.Total = 0; $p.Done = -1; return }
    if ($t -match '^(\d+) files$') { $p.Total = [int]$Matches[1]; $p.Done = 0; $p.Detail = "identifying $($p.Total) files"; return }
    if ($t -match '^identified (\d+)$' -and $p.Total) { $p.Done = [int]$Matches[1]; $p.Detail = "identified $($p.Done) of $($p.Total) files"; return }
    if ($p.Done -ge 0 -and $p.Done -lt $p.Total) { return }   # keep the count while identifying
    $p.Total = 0; $p.Done = -1
    $p.Detail = if ($t.Length -gt 80) { $t.Substring(0, 77) + '...' } else { $t }
}
function Update-Progress {
    $p = $script:progress; if (-not $p.Start) { return }
    $w = $prog.Width
    if ($p.Total -gt 0 -and $p.Done -ge 0) { $progFill.Left = 0; $progFill.Width = [int]($w * [Math]::Min([double]1, [double]$p.Done / $p.Total)) }
    else { $p.Phase = ($p.Phase + 10) % ($w + 120); $progFill.Width = 120; $progFill.Left = $p.Phase - 120 }
    $parts = @($script:runWhat)
    if ($p.StepName) { $sn = $p.StepName; if ($sn.Length -gt 34) { $sn = $sn.Substring(0, 31) + '...' }; $parts += "step $($p.Step): $sn" }
    $d = if ($p.Sys) { "$($p.Sys): $($p.Detail)" } else { $p.Detail }
    if ($d) { $parts += $d }
    $quiet = [int]((Get-Date) - $p.Last).TotalSeconds
    $txt = ("[{0:h\:mm\:ss}] " -f ((Get-Date) - $p.Start)) + ($parts -join ' - ')
    if ($quiet -ge 20) { $txt += " - still working ($quiet s since its last message)" }
    $status.Text = $txt
}

# ---- a small "working" window for the few things the window itself waits on
$busy = $null
function Open-Busy ([string]$Text) {
    if ($script:busy) { $script:busy.Msg.Text = $Text; [Windows.Forms.Application]::DoEvents(); return }
    $f = New-Object Windows.Forms.Form
    $f.FormBorderStyle = 'None'; $f.ShowInTaskbar = $false; $f.StartPosition = 'Manual'; $f.Size = New-Object Drawing.Size(380, 92)
    $f.BackColor = $Theme.Gold; $f.Padding = New-Object Windows.Forms.Padding(1)
    $at = $panel.PointToScreen((New-Object Drawing.Point(0, 0))); $f.Location = New-Object Drawing.Point(($at.X + [int](($panel.Width - 380) / 2)), ($at.Y + [int](($panel.Height - 92) / 2)))
    $in = New-Object Windows.Forms.Panel; $in.Dock = 'Fill'; $in.BackColor = $Theme.Surface; $f.Controls.Add($in)
    $h = New-Object Windows.Forms.Label; $h.Text = 'Working...'; $h.Font = New-Object Drawing.Font('Segoe UI', 10, [Drawing.FontStyle]::Bold); $h.ForeColor = $Theme.Gold; $h.Location = New-Object Drawing.Point(16, 12); $h.AutoSize = $true; $in.Controls.Add($h)
    $m = New-Object Windows.Forms.Label; $m.Text = $Text; $m.ForeColor = $Theme.Text; $m.Location = New-Object Drawing.Point(16, 36); $m.Size = New-Object Drawing.Size(346, 18); $m.AutoEllipsis = $true; $in.Controls.Add($m)
    $bar = New-Object Windows.Forms.Panel; $bar.BackColor = $Theme.Border; $bar.Location = New-Object Drawing.Point(16, 64); $bar.Size = New-Object Drawing.Size(346, 6); $in.Controls.Add($bar)
    $fill = New-Object Windows.Forms.Panel; $fill.BackColor = $Theme.Gold; $fill.Size = New-Object Drawing.Size(90, 6); $fill.Left = -90; $bar.Controls.Add($fill)
    $t = New-Object Windows.Forms.Timer; $t.Interval = 30
    $t.Add_Tick({ $fill.Left = (($fill.Left + 90 + 6) % ($bar.Width + 90)) - 90 }.GetNewClosure())
    $f.Show($form); $t.Start(); $form.Cursor = 'WaitCursor'
    $script:busy = @{ Form = $f; Msg = $m; Timer = $t }
    [Windows.Forms.Application]::DoEvents()
}
function Close-Busy { if ($script:busy) { $script:busy.Timer.Stop(); $script:busy.Form.Close(); $script:busy.Form.Dispose(); $script:busy = $null }; $form.Cursor = 'Default' }
# runs a program without freezing the window; returns its output
function Invoke-Quiet ([string]$Exe, [string[]]$Arguments) {
    $psi = New-Object Diagnostics.ProcessStartInfo($Exe, (($Arguments | ForEach-Object { ConvertTo-Arg $_ }) -join ' '))
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    $proc = [Diagnostics.Process]::Start($psi)
    $o = $proc.StandardOutput.ReadToEndAsync(); $e = $proc.StandardError.ReadToEndAsync()
    while (-not $proc.HasExited) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 40 }
    ($o.Result + "`n" + $e.Result).Trim()
}

function Start-Script ([string]$Script, [string[]]$Arguments, [string]$What) {
    Save-Settings
    $cmd = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot $Script)) + $Arguments
    $line = ($cmd | ForEach-Object { ConvertTo-Arg $_ }) -join ' '
    $txtLog.Clear()
    Add-Log "> powershell.exe $line"; Add-Log ''
    $tabs.SelectedTab = $pgLog
    $script:runner = New-Object RomGuiRunner
    $script:runner.Start($PS51, $line)
    $script:runWhat = $What; Reset-Progress; $prog.Visible = $true
    Set-Busy $true; $status.Text = "$What..."
    $timer.Start()
}

$timer.Add_Tick({
    $l = $null; $n = 0; $sb = New-Object Text.StringBuilder
    while ($n -lt 500 -and $script:runner.Lines.TryDequeue([ref]$l)) { [void]$sb.AppendLine($l); Read-ProgressLine $l; $n++ }
    if ($sb.Length) { $txtLog.AppendText($sb.ToString()) }
    if (-not $script:runner.Running -and $script:runner.Lines.IsEmpty) {
        $timer.Stop(); Set-Busy $false; $prog.Visible = $false
        $took = ' (took {0:h\:mm\:ss})' -f ((Get-Date) - $script:progress.Start)
        $code = $script:runner.ExitCode
        $status.Text = if ($code -eq 0) { "$($script:runWhat): finished$took." } else { "$($script:runWhat): finished with problems (exit code $code)$took; see the log." }
        Add-Log ''; Add-Log "[$($status.Text)]"
        Update-TargetStatus; Update-MissingProgress
    } else { Update-Progress }
})

$btnAddSrc.Add_Click({ $f = Select-Folder 'A folder of games to scan (any systems, any layout)' ''; if ($f -and -not $lstSrc.Items.Contains($f)) { [void]$lstSrc.Items.Add($f) } })
$btnDelSrc.Add_Click({ if ($lstSrc.SelectedIndex -ge 0) { $lstSrc.Items.RemoveAt($lstSrc.SelectedIndex) } })
$btnTarget.Add_Click({ $f = Select-Folder 'Where the finished collection goes' $txtTarget.Text; if ($f) { $txtTarget.Text = $f } })
$txtTarget.Add_TextChanged({ Update-TargetStatus })
$btnAll.Add_Click({ for ($i = 0; $i -lt $lstSys.Items.Count; $i++) { $lstSys.SetItemChecked($i, $true) } })
$btnNone.Add_Click({ for ($i = 0; $i -lt $lstSys.Items.Count; $i++) { $lstSys.SetItemChecked($i, $false) } })
$btnKeepFile.Add_Click({ if (Test-Path -LiteralPath $KeepTitleFile) { Start-Process notepad.exe -ArgumentList "`"$KeepTitleFile`"" } else { [void][Windows.Forms.MessageBox]::Show("Your exceptions file doesn't exist yet; it is created on the first run.", 'Exceptions') } })
$moveReg = { param($d)
    $i = $lstReg.SelectedIndex; $j = $i + $d
    if ($i -lt 0 -or $j -lt 0 -or $j -ge $lstReg.Items.Count) { return }
    $item = $lstReg.Items[$i]; $chk = $lstReg.GetItemChecked($i)
    $lstReg.Items.RemoveAt($i); $lstReg.Items.Insert($j, $item); $lstReg.SetItemChecked($j, $chk); $lstReg.SelectedIndex = $j
}
$btnUp.Add_Click({ & $moveReg -1 })
$btnDown.Add_Click({ & $moveReg 1 })
$btnRegReset.Add_Click({
    $lstReg.Items.Clear()
    foreach ($r in $DefaultRegionOrder) { $i = $lstReg.Items.Add($r); $lstReg.SetItemChecked($i, $true) }
    foreach ($r in $KnownRegions) { if ($DefaultRegionOrder -notcontains $r) { [void]$lstReg.Items.Add($r) } }
})
$btnExport.Add_Click({ $f = Select-Folder 'The SD card or drive to copy to' $txtExport.Text; if ($f) { $txtExport.Text = $f; $chkExport.Checked = $true } })
$btnWork.Add_Click({ $f = Select-Folder 'Temporary folder for unpacking archives' $txtWork.Text; if ($f) { $txtWork.Text = $f } })
$btnOpen.Add_Click({ $t = $txtTarget.Text.Trim(); if ($t -and (Test-Path -LiteralPath $t)) { Start-Process explorer.exe -ArgumentList "`"$t`"" } })

# ---- updates: git pull in the folder these tools were opened from; never fatal
function Invoke-Git ([string]$Arguments, [int]$TimeoutSec = 60) {
    $git = (Get-Command git.exe -ErrorAction SilentlyContinue).Source
    $psi = New-Object Diagnostics.ProcessStartInfo($git, $Arguments)
    $psi.UseShellExecute = $false; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.CreateNoWindow = $true
    # no hidden password prompts: they would hang the window
    $psi.EnvironmentVariables['GIT_TERMINAL_PROMPT'] = '0'; $psi.EnvironmentVariables['GCM_INTERACTIVE'] = 'Never'
    $proc = [Diagnostics.Process]::Start($psi)
    $o = $proc.StandardOutput.ReadToEndAsync(); $e = $proc.StandardError.ReadToEndAsync()
    $until = (Get-Date).AddSeconds($TimeoutSec)
    while (-not $proc.HasExited -and (Get-Date) -lt $until) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
    if (-not $proc.HasExited) { try { $proc.Kill() } catch { }; return [pscustomobject]@{ Code = -1; Text = 'timed out' } }
    [pscustomobject]@{ Code = $proc.ExitCode; Text = ($o.Result + "`n" + $e.Result).Trim() }
}
function Get-GitProblem ([string]$Text) {
    switch -Regex ($Text) {
        'timed out' { 'GitHub did not answer in time (no network?)'; break }
        'Authentication failed|could not read Username|terminal prompts disabled|Permission denied|Repository not found|403|401' { 'signin'; break }
        'Could not resolve host|unable to access|Connection (timed out|refused)|Failed to connect' { 'GitHub could not be reached (no network?)'; break }
        'no tracking information|No remote repository|does not appear to be a git repository|No such remote|no upstream' { 'this copy of the tools has no GitHub remote to pull from'; break }
        'no such ref was fetched|couldn''t find remote ref' { 'the branch you track does not exist on GitHub (nothing pushed yet?)'; break }
        'would be overwritten|local changes|Not possible to fast-forward|divergent' { 'you have local changes that conflict with the update (commit or stash them, then try again)'; break }
        default { 'git could not update' }
    }
}
# Returns $true to carry on, $false if the user cancelled. -ForRun: the question comes before a run.
function Invoke-UpdateCheck ([switch]$ForRun) {
    $after = if ($ForRun) { "`n`nThe run carries on with the version you have." } else { '' }
    $warn = { param($m) Close-Busy; [void][Windows.Forms.MessageBox]::Show("Could not check for updates: $m.$after", 'Check for updates', 'OK', 'Warning') }
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) { & $warn 'git is not installed (get it from https://git-scm.com)'; return $true }
    Open-Busy 'Checking for updates on GitHub...'; $status.Text = 'Checking for updates...'
    try {
        $top = Invoke-Git "-C `"$PSScriptRoot`" rev-parse --show-toplevel" 15
        if ($top.Code) { & $warn "$PSScriptRoot is not in a git clone"; return $true }
        $root = ($top.Text -split "`n")[0].Trim()
        $remote = (Invoke-Git "-C `"$root`" config --get remote.origin.url" 15).Text.Trim()
        if (-not $remote) { & $warn 'this copy of the tools has no GitHub remote to pull from'; return $true }
        # 1. can we reach the repository without a prompt? (signed in, or it is public)
        while ($true) {
            $probe = Invoke-Git "-C `"$root`" ls-remote --heads origin" 45
            if ($probe.Code -eq 0) { break }
            $why = Get-GitProblem $probe.Text
            if ($why -ne 'signin') { & $warn $why; return $true }
            Close-Busy
            $skip = if ($ForRun) { 'No = skip the update and run with the version you have' } else { 'No = skip for now' }
            $ans = [Windows.Forms.MessageBox]::Show("You are not signed in to GitHub, or your account has no access to:`n$remote`n`nSign in now?`n`nYes = open the GitHub sign-in`n$skip`nCancel = stop", 'Sign in to GitHub', 'YesNoCancel', 'Question')
            if ($ans -eq 'Cancel') { $status.Text = 'Cancelled.'; return $false }
            if ($ans -eq 'No') { $status.Text = 'Update skipped.'; return $true }
            # sign in: the same check with prompts allowed, in a window the user can type into
            # (Git Credential Manager opens its own browser sign-in)
            $status.Text = 'Waiting for the GitHub sign-in...'
            $cmd = "/c echo Signing in to GitHub for $remote ... & git -C `"$root`" ls-remote --heads origin >nul && (echo. & echo Signed in. This window closes in a moment. & timeout /t 3 >nul) || (echo. & echo Sign-in failed. & pause)"
            $si = Start-Process cmd.exe -ArgumentList $cmd -PassThru
            while (-not $si.HasExited) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 100 }
            Open-Busy 'Checking the GitHub sign-in...'
        }
        # 2. pull
        $status.Text = 'Getting updates...'; Open-Busy 'Getting the newest version (git pull)...'
        $pull = Invoke-Git "-C `"$root`" pull --ff-only" 120
        Close-Busy
        if ($pull.Code -eq 0) {
            $txt = if ($pull.Text -match 'Already up to date') { 'You already have the newest version.' }
                   else { "Updated:`n`n$(@($pull.Text -split "`n" | Select-Object -Last 12) -join "`n")`n`nClose and reopen this window to use the new version of the window itself." }
            [void][Windows.Forms.MessageBox]::Show($txt, 'Check for updates', 'OK', 'Information')
            $status.Text = 'Up to date.'
        } else {
            $first = @($pull.Text -split "`n" | Where-Object { $_.Trim() } | Select-Object -First 2) -join "`n"
            & $warn "$(Get-GitProblem $pull.Text)`n`ngit said: $first"
            $status.Text = 'Update failed; see the message.'
        }
        return $true
    } finally { Close-Busy }
}
$btnUpdate.Add_Click({ [void](Invoke-UpdateCheck) })
# several acquired folders are separated by ;
$btnAcq.Add_Click({
    $have = @(Split-Paths $txtAcq.Text)
    $f = Select-Folder 'A folder where you put games you acquire' $(if ($have.Count) { $have[0] } else { '' })
    if ($f -and @($have | ForEach-Object { $_.ToLower() }) -notcontains $f.TrimEnd('\').ToLower()) { $txtAcq.Text = (@($have) + $f.TrimEnd('\')) -join '; ' }
})
$btnAcqOpen.Add_Click({
    $paths = @(Split-Paths $txtAcq.Text)
    for ($i = 0; $i -lt $paths.Count; $i++) {
        if ($i -eq 0) { $null = [IO.Directory]::CreateDirectory($paths[0]) }   # the first is made if missing; the others must exist
        if (Test-Path -LiteralPath $paths[$i]) { Start-Process explorer.exe -ArgumentList "`"$($paths[$i])`"" }
    }
})
$btnAddAcq.Add_Click({ try {
    if (-not $txtAcq.Text.Trim()) { throw 'Choose your acquired-games folder first.' }
    Start-Script 'Update-Collection.ps1' (@(Get-RunArgs) + '-AddAcquired' + '-NoUpdateCheck') 'Add acquired games' } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Add acquired games') } })
$btnOpenLists.Add_Click({
    $t = $txtTarget.Text.Trim()
    $d = New-Object Windows.Forms.OpenFileDialog; $d.Title = 'Open a missing-games list'; $d.Filter = 'Missing-games lists|_missing games.csv|All CSV files|*.csv'
    if ($t -and (Test-Path -LiteralPath $t)) { $d.InitialDirectory = $t }
    if ($d.ShowDialog() -eq 'OK') { Start-Process -FilePath $d.FileName }
})
$tabs.Add_SelectedIndexChanged({ if ($tabs.SelectedTab -eq $pgMiss) { Update-MissingProgress } })

$btnPlan.Add_Click({ try { Start-Script 'Update-Collection.ps1' (@(Get-RunArgs -Plan) + '-NoUpdateCheck') 'Plan' } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Plan') } })
$btnRun.Add_Click({ try {
    $runArgs = @(Get-RunArgs)
    $ask = [Windows.Forms.MessageBox]::Show("Check for updates to these tools first?`n`nThis gets the newest version from GitHub (git pull in $PSScriptRoot). If you aren't signed in you'll be asked to sign in or skip.", 'Check for updates', 'YesNoCancel', 'Question')
    if ($ask -eq 'Cancel') { return }
    if ($ask -eq 'Yes' -and -not (Invoke-UpdateCheck -ForRun)) { return }
    $runArgs += '-NoUpdateCheck'
    Start-Script 'Update-Collection.ps1' $runArgs 'Run' } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Run') } })
$btnStop.Add_Click({ if ($script:runner) { $script:runner.Kill(); Add-Log '[stopped]' } })

$btnWipe.Add_Click({
    $t = $txtTarget.Text.Trim()
    if (-not $t -or -not (Test-Path -LiteralPath $t)) { [void][Windows.Forms.MessageBox]::Show('The target folder does not exist; there is nothing to wipe.', 'Wipe'); return }
    $sys = @(Get-SelectedSystems)
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'Remove-Collection.ps1'), '-Target', $t, '-Plan')
    if ($sys.Count -lt $SystemList.Count) { $a += '-Only'; $a += ($sys -join ',') }
    if ($chkWipeWs.Checked) { $a += '-Workspaces' }
    Open-Busy "Looking at what a wipe of $t would remove..."
    try { $preview = Invoke-Quiet $PS51 $a } finally { Close-Busy }
    if ($preview -match '^Nothing to wipe') { [void][Windows.Forms.MessageBox]::Show($preview, 'Wipe'); return }
    $msg = $preview -replace "`r?`n-Plan: nothing was deleted\.", ''
    $msg += "`r`n`r`nOnly files these scripts made are deleted; anything else stays. This cannot be undone. Delete them?"
    if ([Windows.Forms.MessageBox]::Show($msg, 'Wipe the collection', 'YesNo', 'Warning', 'Button2') -ne 'Yes') { return }
    $args2 = @('-Target', $t, '-Force') + @(if ($sys.Count -lt $SystemList.Count) { '-Only'; ($sys -join ',') }) + @(if ($chkWipeWs.Checked) { '-Workspaces' })
    Start-Script 'Remove-Collection.ps1' $args2 'Wipe'
})

$form.Add_FormClosing({
    if ($script:runner -and $script:runner.Running) {
        if ([Windows.Forms.MessageBox]::Show('A run is still going. Stop it and close?', 'Close', 'YesNo', 'Question') -ne 'Yes') { $_.Cancel = $true; return }
        $script:runner.Kill()
    }
    Save-Settings
    if ($script:music) { $script:music.Stop(); $script:music.Close() }
})

Update-TargetStatus
# For testing: ROMGUI_SNAPSHOT=<file.png>[|<tab number>[|plan:<seconds>|busy]] saves a picture of the window and
# closes it; plan:N presses Plan and takes the picture N seconds in (stopping the plan), busy shows the working popup
if ($env:ROMGUI_SNAPSHOT) {
    $form.Add_Shown({
        $parts = $env:ROMGUI_SNAPSHOT -split '\|'
        $shot = { $form.Refresh(); $bmp = New-Object Drawing.Bitmap($form.Width, $form.Height)
            $form.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
            if ($script:busy) { $bf = $script:busy.Form; $g = [Drawing.Graphics]::FromImage($bmp); $bb = New-Object Drawing.Bitmap($bf.Width, $bf.Height); $bf.DrawToBitmap($bb, (New-Object Drawing.Rectangle(0, 0, $bf.Width, $bf.Height))); $g.DrawImage($bb, $bf.Left - $form.Left, $bf.Top - $form.Top); $g.Dispose() }
            $bmp.Save($parts[0]) }
        if ($parts.Count -gt 2 -and $parts[2] -match '^plan:(\d+)') {
            $btnPlan.PerformClick(); $until = (Get-Date).AddSeconds([int]$Matches[1])
            while ((Get-Date) -lt $until) { [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
            if ($parts.Count -gt 1) { $tabs.SelectedIndex = [int]$parts[1] }
            & $shot; if ($script:runner) { $script:runner.Kill() }; $timer.Stop(); $form.Close(); return
        }
        if ($parts.Count -gt 1) { $tabs.SelectedIndex = [int]$parts[1] }
        if ($parts.Count -gt 2 -and $parts[2] -eq 'busy') { Open-Busy 'Looking at what a wipe of D:\Curated ROMs would remove...'; Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents() }
        & $shot; Close-Busy; $form.Close()
    })
}
if ($script:music -and -not $script:musicMuted -and -not $env:ROMGUI_SNAPSHOT) { $form.Add_Shown({ $script:music.Play() }) }
[void]$form.ShowDialog()
