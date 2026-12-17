#requires -Version 7.4
# See docs/aiw-linux-backup.md. Path is the destination parent or a completed backup.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Backup','Test','Restore')][string]$Action,
    [Parameter(Mandatory)][string]$Path,
    [string]$Name,
    [string]$InstallLocation,
    [switch]$OriginalOffline
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
. "$PSScriptRoot/AiwBackupHost.ps1"

function Get-LocalDirectory($Value) {
    $dir = Get-Item -LiteralPath $Value -Force
    if ($dir -isnot [IO.DirectoryInfo] -or $dir.FullName.StartsWith('\\')) {
        throw 'Choose a local directory.'
    }
    for ($p = $dir; $p; $p = $p.Parent) {
        if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Avoid linked paths.' }
    }
    $dir
}

function Assert-Space($Directory, $Bytes) {
    if ((Get-AiwSpace $Directory) -lt ($Bytes + 1GB)) {
        throw 'Insufficient space. Allow the disk file size plus at least 1 GiB.'
    }
}

function Get-ImageHash($File) {
    $stream = [IO.File]::OpenRead($File)
    $hash = [Security.Cryptography.IncrementalHash]::CreateHash('SHA256')
    try {
        $buffer = [byte[]]::new(4MB)
        $timer = [Diagnostics.Stopwatch]::StartNew()
        Write-Host 'Reading VHDX for SHA-256...'
        while (($count = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            if ($stream.Position -eq $count -and [Text.Encoding]::ASCII.GetString($buffer,0,8) -cne 'vhdxfile') {
                throw 'Invalid VHDX signature.'
            }
            $hash.AppendData($buffer,0,$count)
            if ($timer.Elapsed.TotalSeconds -ge 5) {
                Write-Host ('SHA-256 {0:P0}' -f ($stream.Position / $stream.Length))
                $timer.Restart()
            }
        }
        if ($stream.Length -lt 1MB) { throw 'Truncated VHDX.' }
        [Convert]::ToHexString($hash.GetHashAndReset())
    } finally { $stream.Dispose(); $hash.Dispose() }
}

function Test-Snapshot($Folder) {
    foreach ($leaf in 'disk.vhdx','manifest.json') {
        $item = Get-Item -LiteralPath (Join-Path $Folder $leaf) -Force
        if ($item.PSIsContainer -or $item.LinkType) { throw 'Expected regular backup files.' }
    }
    $image = Get-Item -LiteralPath (Join-Path $Folder 'disk.vhdx')
    if ($item.Length -gt 4096) { throw 'Oversized manifest.' }
    try {
        $doc = [System.Text.Json.JsonDocument]::Parse([IO.File]::ReadAllText($item.FullName))
        $m = $doc.RootElement
        $identity = switch ($m.GetProperty('schema').GetInt32()) {
            1 { 'aiw-linux-greenfield-v1' }
            2 { 'WSL2-registration' }
            default { throw 'Unknown schema.' }
        }
        if (@($m.EnumerateObject()).Count -ne 8 -or
            $m.GetProperty('distribution').GetString() -cne 'AIW-Linux' -or
            $m.GetProperty('identity').GetString() -cne $identity -or
            $m.GetProperty('format').GetString() -cne 'WSL2-VHDX' -or
            $m.GetProperty('complete').GetBoolean() -ne $true -or
            $m.GetProperty('createdUtc').GetDateTime().Kind -ne 'Utc' -or
            $m.GetProperty('bytes').GetInt64() -ne $image.Length) { throw 'Invalid fields.' }
        $expected = $m.GetProperty('sha256').GetString()
    } catch { throw 'Invalid or incomplete AIW-Linux manifest.' }
    finally { if (Test-Path variable:doc) { $doc.Dispose() } }
    if ((Get-ImageHash $image.FullName) -cne $expected) { throw 'SHA-256 mismatch.' }
    Write-Host 'Integrity verified. Recovery still needs a boot and workload check.'
    $image
}

$root = Get-LocalDirectory $Path
if ($Action -eq 'Backup') {
    if (@(Get-AiwNames) -cnotcontains 'AIW-Linux') { throw 'AIW-Linux is not registered for this account.' }
    if (@(Get-AiwNames -Running) -contains 'AIW-Linux') {
        throw 'AIW-Linux is running. Save work, stop agents and containers, close the guest and retry Backup.'
    }
    $disk = Get-AiwDisk
    Assert-Space $root $disk.Length
    Write-Host 'Backing up the AIW-Linux WSL2 disk only. External mounts are excluded.'
    for ($attempt = 0; !(Test-AiwDiskReleased $disk.FullName); $attempt++) {
        if ($attempt -ge 30) {
            throw 'AIW-Linux disk still in use after 60 seconds. Check WSL status and close disk tools. Retry Backup with the guest stopped.'
        }
        if ($attempt % 5 -eq 0) { Write-Host 'Waiting for Windows to release the AIW-Linux disk...' }
        Start-Sleep -Seconds 2
    }
    if (@(Get-AiwNames -Running) -contains 'AIW-Linux') { throw 'AIW-Linux restarted. No export attempted.' }
    $current = Get-AiwDisk
    if ($current.FullName -cne $disk.FullName) { throw 'Registration changed.' }
    Assert-Space $root $current.Length
    $stamp = [datetime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')
    $final = Join-Path $root.FullName "AIW-Linux-$stamp"
    $stage = "$final.incomplete"
    if (Test-Path -LiteralPath $final) { throw 'Backup already exists.' }
    $null = New-Item -ItemType Directory -Path $stage
    $file = Join-Path $stage 'disk.vhdx'
    Write-Host "Exporting to $stage. Keep AIW-Linux stopped."
    Invoke-AiwTransfer @('--export','AIW-Linux',$file,'--vhd')
    if (@(Get-AiwNames -Running) -contains 'AIW-Linux') { throw 'Guest restarted during export.' }
    $record = [ordered]@{
        schema = 2
        distribution = 'AIW-Linux'
        identity = 'WSL2-registration'
        format = 'WSL2-VHDX'
        createdUtc = [datetime]::UtcNow.ToString('o')
        bytes = (Get-Item -LiteralPath $file).Length
        sha256 = Get-ImageHash $file
        complete = $true
    }
    $record | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stage 'manifest.json')
    $null = Test-Snapshot $stage
    [IO.Directory]::Move($stage,$final)
    Write-Host "Backup complete: $final"
    return
}

if ($root.Name -notmatch '^AIW-Linux-\d{8}-\d{6}-\d{7}$') { throw 'Expected a completed timestamped backup directory.' }
$image = Test-Snapshot $root.FullName
if ($Action -eq 'Test') { return }

if (!$OriginalOffline -or $Name -cnotmatch '\AAIW-Linux(?:-Recovery-[A-Za-z0-9]{1,32})?\z') {
    throw 'Confirm -OriginalOffline and specify AIW-Linux or AIW-Linux-Recovery-<id>.'
}
if (![IO.Path]::IsPathFullyQualified($InstallLocation) -or (Test-Path -LiteralPath $InstallLocation)) {
    throw 'Specify a new absolute installation directory.'
}
$parent = Get-LocalDirectory (Split-Path -Parent $InstallLocation)
$leaf = Split-Path -Leaf $InstallLocation
if ($leaf -notmatch '\A[a-z0-9_-]+\z' -or
    ($parent.FullName + [IO.Path]::DirectorySeparatorChar).StartsWith(
        ($root.FullName + [IO.Path]::DirectorySeparatorChar), [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a simple installation folder outside the backup.'
}
Assert-Space $parent $image.Length
if (@(Get-AiwNames) -match '^AIW-Linux($|-)') { throw 'Existing workstation or recovery registration. Use an isolated host.' }
$target = New-Item -ItemType Directory -Path (Join-Path $parent.FullName $leaf)
Write-Host "Importing a separate copy into $target. Do not launch another workstation."
Invoke-AiwTransfer @('--import',$Name,$target.FullName,$image.FullName,'--vhd','--version','2')
Write-Host 'Import returned success. Verify registration and identity before enabling services.'
