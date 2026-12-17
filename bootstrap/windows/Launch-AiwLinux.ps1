#requires -Version 7.4
[CmdletBinding()]
param(
    [ValidatePattern('^[a-z_][a-z0-9_-]*$')][string]$LinuxUser = 'aiw',
    [string]$WslExecutable = (Join-Path $env:WINDIR 'System32\wsl.exe')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$marker = @(& $WslExecutable --distribution AIW-Linux --user root --exec /bin/cat /etc/aiw-linux-project-install 2>$null)
if ($LASTEXITCODE -ne 0 -or ($marker -join '').Trim() -cne 'aiw-linux-greenfield-v1') {
    throw 'AIW-Linux is absent or has an unknown identity. No other distribution is opened.'
}
Write-Host 'AI Workstation Linux — run aiw for the operator menu.'
& $WslExecutable --distribution AIW-Linux --user $LinuxUser --cd "/home/$LinuxUser/ai-workstation-linux" --exec /bin/bash -il
exit $LASTEXITCODE
