#requires -Version 7.4
# Two named NemoClaw penguins per explicit WSL distro. Never touch legacy links.
[CmdletBinding()]
param(
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')][string]$DistroName = 'AIW-Nemo',
    [ValidatePattern('^[a-z_][a-z0-9_-]*$')][string]$LinuxUser = 'moresunlight',
    [switch]$IndependentLinuxProject,
    [string]$DesktopDirectory = [Environment]::GetFolderPath('Desktop'),
    [string]$StartMenuDirectory = (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'),
    [string]$LauncherDirectory = (Join-Path $env:LOCALAPPDATA 'AiWorkstationBootstrap\launchers')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$linuxWorkdir = 'ai-workstation-linux'
if ($IndependentLinuxProject) {
    if ($DistroName -cne 'AIW-Linux') { throw 'Only AIW-Linux is authorized.' }
    $manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../../config/linux-project.json') -Raw | ConvertFrom-Json
    if ($manifest.schemaVersion -ne 2 -or $manifest.distro -cne 'AIW-Linux' -or
        $manifest.contract -cne 'aiw-linux-greenfield-v1' -or $manifest.workdir -cne 'ai-workstation-linux') {
        throw 'Invalid greenfield manifest.'
    }
    $shell = New-Object -ComObject WScript.Shell
    $pwshExe = Join-Path $PSHOME 'pwsh.exe'
    $launcher = Join-Path $LauncherDirectory 'AIW-Linux.ps1'
    $shortcutPath = Join-Path $DesktopDirectory 'AI Workstation Linux.lnk'
    $description = 'AIW greenfield Linux: AIW-Linux'
    $arguments = '-NoLogo -NoProfile -File "{0}" -LinuxUser "{1}"' -f $launcher, $LinuxUser
    if (Test-Path -LiteralPath $shortcutPath) {
        $existing = $shell.CreateShortcut($shortcutPath)
        if ($existing.Description -cne $description -or $existing.TargetPath -ine $pwshExe -or $existing.Arguments -cne $arguments) {
            throw "Refusing to overwrite unrelated or customized shortcut: $shortcutPath"
        }
    }
    New-Item -ItemType Directory -Path $LauncherDirectory,$DesktopDirectory -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Launch-AiwLinux.ps1') -Destination $launcher -Force
    $icon = Join-Path $LauncherDirectory 'aiw-linux.ico'
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'nemoclaw-hermes.ico') -Destination $icon -Force
    $shortcut = $shell.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = $pwshExe
    $shortcut.Arguments = $arguments
    $shortcut.Description = $description
    $shortcut.IconLocation = "$icon,0"
    $shortcut.WorkingDirectory = $env:USERPROFILE
    $shortcut.Save()
    Write-Host "Ready: $shortcutPath"
    return
}
$wslExe = Join-Path $env:WINDIR 'System32\wsl.exe'
$pwshExe = Join-Path $PSHOME 'pwsh.exe'
$shell = New-Object -ComObject WScript.Shell
$targets = @(
    @{ Label = "NemoClaw Hermes ($DistroName)"; Mode = 'Workbench'; Description = "AIW NemoClaw profile: $DistroName" },
    @{ Label = "NemoClaw Linux Home ($DistroName)"; Mode = 'Home'; Description = "AIW NemoClaw home profile: $DistroName" }
)

New-Item -ItemType Directory -Path $LauncherDirectory -Force | Out-Null
$launcher = Join-Path $LauncherDirectory ("NemoClaw-" + $DistroName + ".ps1")
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Launch-NemoClaw.ps1') -Destination $launcher -Force
$iconSource = Join-Path $PSScriptRoot 'nemoclaw-hermes.ico'
$iconPath = Join-Path $LauncherDirectory 'nemoclaw-hermes.ico'
if (Test-Path -LiteralPath $iconSource -PathType Leaf) {
    Copy-Item -LiteralPath $iconSource -Destination $iconPath -Force
}
$iconLocation = if (Test-Path -LiteralPath $iconPath -PathType Leaf) { "$iconPath,0" } else { "$wslExe,0" }

# Preflight *both* shortcut names in *both* locations before any rewrite.
# Unowned/custom user links must never be overwritten or removed.
foreach ($directory in @($DesktopDirectory, $StartMenuDirectory)) {
    foreach ($target in $targets) {
        $shortcutPath = Join-Path $directory "$($target.Label).lnk"
        if (Test-Path -LiteralPath $shortcutPath -PathType Leaf) {
            $existing = $shell.CreateShortcut($shortcutPath)
            if ($existing.Description -cne $target.Description -or
                $existing.TargetPath -ine $pwshExe) {
                throw "Refusing to overwrite an unrelated or customized shortcut: $shortcutPath"
            }
        }
    }
}

foreach ($directory in @($DesktopDirectory, $StartMenuDirectory)) {
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    foreach ($target in $targets) {
        $shortcutPath = Join-Path $directory "$($target.Label).lnk"
        $expectedArgs = '-NoLogo -NoProfile -File "{0}" -DistroName "{1}" -LinuxUser "{2}" -Mode "{3}" -LinuxWorkdir "{4}"' -f $launcher, $DistroName, $LinuxUser, $target.Mode, $linuxWorkdir
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $shortcut.TargetPath = $pwshExe
        $shortcut.Arguments = $expectedArgs
        $shortcut.WorkingDirectory = $env:USERPROFILE
        $shortcut.IconLocation = $iconLocation
        $shortcut.Description = $target.Description
        $shortcut.Save()
        Write-Host "Ready: $shortcutPath"
    }
}
