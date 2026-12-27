# Shared by Update-Collection, Find-MissingGames, Add-Arrivals, Host-Collection and Sync-Remote (loaded after RomDats.ps1): the systems, their
# folders, and running one of the other scripts as a step.
$PS51 = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$Cart = [ordered]@{ NES = 'NES'; SNES = 'SNES'; GB = 'Game Boy'; GBC = 'Game Boy Color'; GBA = 'Game Boy Advance'; MD = 'Mega Drive'; N64 = 'Nintendo 64'; PCE = 'TurboGrafx-16'; WSC = 'WonderSwan Color'; NDS = 'Nintendo DS'; '3DS' = 'Nintendo 3DS'; LYNX = 'Atari Lynx'; A2600 = 'Atari 2600'; A5200 = 'Atari 5200'; GG = 'Game Gear'; SMS = 'Master System'; SG1000 = 'SG-1000'; A7800 = 'Atari 7800'; COLECO = 'ColecoVision'; INTV = 'Intellivision'; VECTREX = 'Vectrex'; CHANF = 'Channel F'; POKEMINI = 'Pokemon Mini'; C64 = 'Commodore 64'; VB = 'Virtual Boy'; NGP = 'Neo Geo Pocket' }
$Disc = [ordered]@{ PS1 = 'PlayStation'; PS2 = 'PlayStation 2'; PSP = 'PlayStation Portable'; SAT = 'Saturn'; DC = 'Dreamcast'; PCECD = 'TurboGrafx-CD'; SCD = 'Sega CD' }
$AllSystems = @($Cart.Keys) + @($Disc.Keys) + @('ARCADE')   # ARCADE: built by Clean-Arcade.ps1 into Arcade\FBNeo and Arcade\MAME 2003-Plus

function Get-Folder ([string]$Sys) {
    if ($Cart.Contains($Sys)) { Join-Path $CuratedRoot $Cart[$Sys] } elseif ($Disc.Contains($Sys)) { Join-Path $CuratedRoot $Disc[$Sys] } else { Join-Path $CuratedRoot 'Arcade' }
}
function Test-Built ([string]$Sys) { Test-Path -LiteralPath (Join-Path (Get-Folder $Sys) '_cleanup report.csv') }

# What each system's games are listed from (Find-MissingGames.ps1 and PullGames.ps1): its databases and genre lists
$ListSystems = @(
    @{ Name = 'NES'; Dats = @('Nintendo Entertainment System (Headerless)'); Genres = @('Nintendo - Nintendo Entertainment System') }
    @{ Name = 'SNES'; Dats = @('Super Nintendo Entertainment System (Parent'); Genres = @('Nintendo - Super Nintendo Entertainment System') }
    @{ Name = 'GB'; Dats = @('Game Boy (Parent'); Genres = @('Nintendo - Game Boy') }
    @{ Name = 'GBC'; Dats = @('Game Boy Color (Parent'); Genres = @('Nintendo - Game Boy Color') }
    @{ Name = 'GBA'; Dats = @('Game Boy Advance (Parent'); Genres = @('Nintendo - Game Boy Advance') }
    @{ Name = 'MD'; Dats = @('Mega Drive - Genesis (Parent', '32X (Parent'); Genres = @('Sega - Mega Drive - Genesis', 'Sega - 32X') }
    @{ Name = 'N64'; Dats = @('Nintendo 64 (BigEndian) (Parent'); Genres = @('Nintendo - Nintendo 64') }
    @{ Name = 'PCE'; Dats = @('PC Engine - TurboGrafx-16 (Parent', 'PC Engine SuperGrafx (Parent'); Genres = @('NEC - PC Engine - TurboGrafx 16', 'NEC - PC Engine SuperGrafx') }
    @{ Name = 'WSC'; Dats = @('WonderSwan Color (Parent', 'WonderSwan (Parent'); Genres = @('Bandai - WonderSwan Color', 'Bandai - WonderSwan') }
    @{ Name = 'NDS'; Dats = @('Nintendo DS (Decrypted) (Parent'); Genres = @('Nintendo - Nintendo DS') }
    @{ Name = '3DS'; Dats = @('Nintendo - Nintendo 3DS (Decrypted) (Parent', 'Nintendo - New Nintendo 3DS (Decrypted) (Parent'); Genres = @('Nintendo - Nintendo 3DS') }
    @{ Name = 'LYNX'; Dats = @('Atari Lynx (LYX) (Parent'); Genres = @('Atari - Lynx') }
    @{ Name = 'A2600'; Dats = @('Atari - Atari 2600 (Parent'); Genres = @('Atari - 2600') }
    @{ Name = 'A5200'; Dats = @('Atari - Atari 5200 (Parent'); Genres = @('Atari - 5200') }
    @{ Name = 'GG'; Dats = @('Sega - Game Gear (Parent'); Genres = @('Sega - Game Gear') }
    @{ Name = 'SMS'; Dats = @('Sega - Master System - Mark III (Parent'); Genres = @('Sega - Master System - Mark III') }
    @{ Name = 'SG1000'; Dats = @('Sega - SG-1000 - SC-3000 (Parent'); Genres = @('Sega - SG-1000') }
    @{ Name = 'A7800'; Dats = @('Atari - Atari 7800 (BIN) (Parent'); Genres = @('Atari - 7800') }
    @{ Name = 'COLECO'; Dats = @('Coleco - ColecoVision (Parent'); Genres = @('Coleco - ColecoVision') }
    @{ Name = 'INTV'; Dats = @('Mattel - Intellivision (Parent'); Genres = @('Mattel - Intellivision') }
    @{ Name = 'VECTREX'; Dats = @('GCE - Vectrex (Parent'); Genres = @('GCE - Vectrex') }
    @{ Name = 'CHANF'; Dats = @('Fairchild - Channel F (Parent'); Genres = @('Fairchild - Channel F') }
    @{ Name = 'POKEMINI'; Dats = @('Nintendo - Pokemon Mini (Parent'); Genres = @() }
    @{ Name = 'VB'; Dats = @('Nintendo - Virtual Boy (Parent'); Genres = @('Nintendo - Virtual Boy') }
    @{ Name = 'NGP'; Dats = @('SNK - NeoGeo Pocket Color (Parent', 'SNK - NeoGeo Pocket (Parent'); Genres = @('SNK - Neo Geo Pocket Color', 'SNK - Neo Geo Pocket') }
    @{ Name = 'C64'; Dats = @('Commodore - Commodore 64 (Parent'); Genres = @() }
    @{ Name = 'PS1'; Dats = @('PlayStation (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PS2'; Dats = @('PlayStation 2 (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PSP'; Dats = @('PlayStation Portable (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'SAT'; Dats = @('Saturn (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'PCECD'; Dats = @('PC Engine CD & TurboGrafx CD (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'SCD'; Dats = @('Mega CD & Sega CD (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
    @{ Name = 'DC'; Dats = @('Dreamcast (Redump)'); Genres = @(); Tool = 'Clean-Discs.ps1' }
)

# The rule and database switches a run was given, as every step may take them
function Get-RuleSwitches ($Bound, [string[]]$Order) {
    @(Get-KeepArgs $Bound) + @(Get-DatArgs) + @('-RegionOrder', ($Order -join ',')) | ForEach-Object { [string]$_ }
    foreach ($s in 'DropHacks', 'DropTranslations', 'DropPrototypes', 'DropUnlicensed', 'DropHomebrew', 'NoZip') { if ($Bound[$s]) { "-$s" } }
}
$common = @()
$refreshPending = $false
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
