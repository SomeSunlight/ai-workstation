#requires -Version 7.4
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$work = (New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) "backup test $([guid]::NewGuid())")).FullName
$tool = Join-Path $work 'AiwLinuxBackup.ps1'
$source = "$PSScriptRoot/../../bootstrap/windows"
function Reject($Operation, $Pattern) {
    try { & $Operation } catch {
        if ($_.Exception.Message -match $Pattern) { return }
        throw
    }
    throw "Expected refusal matching $Pattern"
}
try {
    Copy-Item "$source/AiwLinuxBackup.ps1" $tool
    # Replace the entire Windows boundary before running any action.
    @'
function Get-AiwNames([switch]$Running) {
    if (!$Running) { return $fixture.names }
    if ($fixture.running) { $fixture.running = $false; 'AIW-Linux' }
}
function Get-AiwDisk { Get-Item -LiteralPath $tool }
function Get-AiwSpace($Directory) { $fixture.space }
function Test-AiwDiskReleased($File) {
    $fixture.probes++
    return $fixture.probes -gt $fixture.locked
}
function Start-Sleep($Seconds) { $fixture.sleeps++ }
function Invoke-AiwTransfer([string[]]$Arguments) {
    $fixture.calls++
    if ($Arguments[0] -eq '--export') {
        if ($Arguments[1] -cne 'AIW-Linux' -or $Arguments[3] -ne '--vhd') { throw 'Unsafe export' }
        $data = [byte[]]::new(1MB)
        [Text.Encoding]::ASCII.GetBytes('vhdxfile').CopyTo($data,0)
        [IO.File]::WriteAllBytes($Arguments[2],$data)
        if ($fixture.fail) { throw 'Interrupted export' }
    } elseif (($Arguments -join '|') -cne "--import|$name|$targetPath|$diskPath|--vhd|--version|2") {
        throw 'Unexpected operation'
    }
}
'@ | Set-Content -LiteralPath (Join-Path $work 'AiwBackupHost.ps1')
    $fixture = @{ names = @('Ubuntu-24.04'); running = $true; space = 0; locked = 0; probes = 0; sleeps = 0; calls = 0; fail = $true }
    Reject { & $tool Backup $work } 'not registered'
    $fixture.names += 'AIW-Linux'
    Reject { & $tool Backup $work } 'is running'
    Reject { & $tool Backup $work } 'Insufficient'
    $fixture.space = 10GB
    $fixture.locked = 100
    Reject { & $tool Backup $work } 'still in use'
    if ($fixture.sleeps -ne 30 -or (Get-ChildItem $work -Directory)) { throw 'Unexpected timeout behavior' }
    $fixture.probes = 0
    $fixture.locked = 2
    Reject { & $tool Backup $work } 'Interrupted export'
    $partial = (Get-ChildItem $work -Directory).FullName
    Reject { & $tool Test $partial } 'completed timestamped'
    $fixture.fail = $false
    if ($fixture.probes -ne 3) { throw 'Did not wait for release' }
    & $tool Backup $work
    $backup = (Get-ChildItem $work -Directory | Where-Object Name -NotLike '*.incomplete').FullName
    & $tool Test $backup
    $diskPath = Join-Path $backup 'disk.vhdx'
    $manifest = Join-Path $backup 'manifest.json'
    $original = [IO.File]::ReadAllText($manifest)
    $legacy = $original.Replace('"schema": 2','"schema": 1').Replace('WSL2-registration','aiw-linux-greenfield-v1')
    [IO.File]::WriteAllText($manifest,$legacy)
    & $tool Test $backup
    foreach ($bad in @($original.Replace('WSL2-registration','aiw-linux-greenfield-v1'), '{', $original.Replace('true','false'), $original.Replace('AIW-Linux','Ubuntu-24.04'),
                       $original.Replace('WSL2-VHDX','tar'), $original.Replace('1048576','1'))) {
        [IO.File]::WriteAllText($manifest,$bad)
        Reject { & $tool Test $backup } 'Invalid or incomplete'
    }
    [IO.File]::WriteAllText($manifest,$original)
    $targetPath = Join-Path $work 'Restore'
    $name = 'AIW-Linux-Recovery-Test'
    $options = @{ Action='Restore'; Path=$backup; Name=$name; InstallLocation=$targetPath; OriginalOffline=$true }
    $bytes = [IO.File]::ReadAllBytes($diskPath)
    $bytes[99] = 1
    [IO.File]::WriteAllBytes($diskPath,$bytes)
    Reject { & $tool @options } 'SHA-256 mismatch'
    $bytes[99] = 0
    [IO.File]::WriteAllBytes($diskPath,$bytes)
    Reject { & $tool @options } 'Existing workstation'
    $fixture.names = @('Ubuntu-24.04')
    Reject { & $tool @options -Name Ubuntu-24.04 } 'OriginalOffline'
    Reject { & $tool @options -OriginalOffline:$false } 'OriginalOffline'
    Reject { & $tool @options -InstallLocation $work } 'new absolute'
    Reject { & $tool @options -InstallLocation (Join-Path $backup 'child') } 'outside'
    if ($fixture.calls -ne 2 -or (Test-Path $targetPath)) { throw 'Unexpected transfer or directory' }
    & $tool @options
    Reject { & $tool @options } 'new absolute'
    & $tool Test $backup
    if ($fixture.calls -ne 3 -or !(Test-Path $partial) -or [IO.File]::ReadAllText($manifest) -cne $original) {
        throw 'Backup preservation or call count failed'
    }
    Write-Host 'Offline recovery checks passed.'
} finally { Remove-Item -LiteralPath $work -Recurse -Force }

# Exercise the real adapter with the executable replaced in memory.
$code = Get-Content -LiteralPath "$source/AiwBackupHost.ps1" -Raw
$mocked = $code.Replace('"$env:WINDIR\System32\wsl.exe"', 'Invoke-FixtureWsl')
if ($mocked -match 'wsl\.exe') { throw 'Unexpected executable reference' }
. ([scriptblock]::Create($mocked))
function Invoke-FixtureWsl {
    $script:LASTEXITCODE = 0
    switch ($args[0]) {
        '--list' {
            if (($args -join ' ') -ne '--list --quiet --running') { throw 'Unsafe list' }
            'Ubuntu-24.04'
            'AIW-Linux'
        }
        '--export' { $script:LASTEXITCODE = 1 }
        default { throw 'Unexpected command' }
    }
}
if (@(Get-AiwNames -Running) -cnotcontains 'AIW-Linux') { throw 'Running guest missed' }
Reject { Invoke-AiwTransfer @('--export','AIW-Linux','unused','--vhd') } 'export failed'
if (!(Test-AiwDiskReleased $PSCommandPath)) { throw 'Expected readable fixture' }
if ($IsWindows) {
    $temp = [IO.Path]::GetTempFileName()
    $lock = [IO.File]::Open($temp, 'Open', 'ReadWrite', 'None')
    try {
        if (Test-AiwDiskReleased $temp) { throw 'Missed a real sharing violation' }
    } finally { $lock.Dispose(); [IO.File]::Delete($temp) }
}
$global:LASTEXITCODE = 0
