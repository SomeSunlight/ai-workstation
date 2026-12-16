#requires -Version 7.4
# Windows boundary. Only list output is UTF-16 when redirected by WSL.
function Get-AiwNames([switch]$Running) {
    $options = @('--list', '--quiet')
    if ($Running) { $options += '--running' }
    $previous = [Console]::OutputEncoding
    try {
        [Console]::OutputEncoding = [Text.Encoding]::Unicode
        $lines = @(& "$env:WINDIR\System32\wsl.exe" @options 2>$null)
        if ($LASTEXITCODE) { throw 'Cannot enumerate WSL distributions.' }
        foreach ($line in $lines) {
            if ($line.Trim()) { $line.Trim() }
        }
    } finally { [Console]::OutputEncoding = $previous }
}

function Get-AiwDisk {
    $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
    $entries = @(Get-ChildItem -LiteralPath $key | Get-ItemProperty |
        Where-Object DistributionName -CEQ 'AIW-Linux')
    if ($entries.Count -ne 1 -or $entries[0].Version -ne 2) {
        throw 'Expected one AIW-Linux WSL2 registration.'
    }
    Get-Item -LiteralPath (Join-Path $entries[0].BasePath 'ext4.vhdx') -Force
}

function Get-AiwProbe {
    # Only fixed flags leave the guest. Never print command lines or mount options.
    $probe = @'
set -eu
test "$(cat /etc/aiw-linux-project-install)" = aiw-linux-greenfield-v1
echo verified
if ps -eo comm= | grep -Eiq 'codex|openshell|podman|conmon|node|code-server|tmux|python'; then
    echo workloads
fi
if findmnt -rn -o FSTYPE | grep -Eq '^(9p|drvfs|cifs|nfs|nfs4|virtiofs)$'; then
    echo external
fi
'@
    $flags = @(& "$env:WINDIR\System32\wsl.exe" -d AIW-Linux -u root --exec /bin/sh -c ($probe.Replace("`r", '')) 2>$null)
    if ($LASTEXITCODE -or $flags -cnotcontains 'verified') { throw 'Unrecognized AIW-Linux identity or failed probe.' }
    $flags
}

function Get-AiwSpace($Directory) {
    $drive = [IO.DriveInfo]::new($Directory.Root.FullName)
    if ($drive.DriveType -notin 'Fixed','Removable' -or $drive.DriveFormat -ne 'NTFS') {
        throw 'Choose a local NTFS volume.'
    }
    $drive.AvailableFreeSpace
}

function Invoke-AiwTransfer([string[]]$Arguments) {
    # Keep native progress and stdin attached to the terminal.
    & "$env:WINDIR\System32\wsl.exe" @Arguments
    if ($LASTEXITCODE) { throw "WSL transfer failed ($LASTEXITCODE). Inspect partial output before retrying." }
}
