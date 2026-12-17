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

# WSL can report Stopped before the virtual disk handle has closed.
function Test-AiwDiskReleased($File) {
    try {
        $handle = [IO.File]::Open($File, 'Open', 'Read', 'None')
        $handle.Dispose()
        return $true
    } catch [IO.IOException] {
        if (($_.Exception.GetBaseException().HResult -band 0xffff) -notin 32,33) { throw }
        return $false
    }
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
    if ($LASTEXITCODE -and $Arguments[0] -eq '--export') {
        throw "WSL export failed ($LASTEXITCODE). Keep AIW-Linux stopped. For ERROR_SHARING_VIOLATION close disk tools and retry Backup. Do not use the incomplete folder."
    }
    if ($LASTEXITCODE) { throw "WSL transfer failed ($LASTEXITCODE). Inspect partial output before retrying." }
}
