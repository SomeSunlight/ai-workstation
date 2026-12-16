#requires -Version 7.4
# Offline safety contract only: no WSL, Windows setup, downloads or Git network.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$entry = Get-Content -LiteralPath (Join-Path $root 'install-linux-workstation.ps1') -Raw
$public = Get-Content -LiteralPath (Join-Path $root 'install-nemoclaw.ps1') -Raw
$elevated = Get-Content -LiteralPath (Join-Path $root 'install.ps1') -Raw
$engine = Get-Content -LiteralPath (Join-Path $root 'bootstrap/windows/Install-AiWorkstation.ps1') -Raw
$pin = Get-Content -LiteralPath (Join-Path $root 'config/linux-project.json') -Raw | ConvertFrom-Json
function Require([bool]$ok, [string]$message) {
    if (-not $ok) { throw $message }
}
Require ($pin.commit -cmatch '^[a-f0-9]{40}$') 'Immutable Linux candidate missing'
Require ($pin.schemaVersion -eq 2 -and $pin.distro -ceq 'AIW-Linux') 'Greenfield target missing'
Require ($null -eq $pin.PSObject.Properties['resumeFromCommit']) 'No migration pin allowed'
Require ($entry.Contains("DistroName = 'AIW-Linux'")) 'Fixed greenfield distro missing'
Require ($entry.Contains('-IndependentLinuxProject')) 'Independent mode missing'
Require ($entry.Contains('-SkipOnboarding')) 'Windows must not onboard agents'
Require ($public.Contains('IndependentLinuxProject = $IndependentLinuxProject')) 'Nemo wrapper did not forward mode'
Require ($elevated.Contains('[switch]$IndependentLinuxProject')) 'Elevation entrypoint drops mode'
Require ($engine.Contains('if ($DistroName -cne ''AIW-Linux'')')) 'Fixed target guard absent'
Require ($engine.Contains('aiw-linux-greenfield-v1')) 'Identity guard absent'
Require ($engine.Contains('Assert-IndependentLinuxGuestRelease')) 'Guest release check absent'
Require ($engine.Contains('git clone --no-checkout "$url" "$stage/repo"')) 'Staged clone absent'
Require ($engine.Contains('git -C "$stage/repo" checkout --detach "$commit"')) 'Immutable pin missing'
Require ($engine.Contains('Immutable pin mismatch; no migration or upgrade attempted')) 'Migration refusal absent'
Require ($engine.Contains('Linux checkout is dirty; no update attempted')) 'Dirty checkout refusal absent'
Require ($engine.Contains("'./install.sh', 'install', '--yes'")) 'Linux installer not delegated'
Require ($engine.Contains("Invoke-LinuxWorkstation.ps1') -Action Verify")) 'Read-only verification absent'
Require ($engine.Contains('if ($Profile -eq ''NemoPodman'' -and -not $IndependentLinuxProject) { Invoke-NemoOnboarding }')) 'Windows onboarding guard absent'
Require ($engine.Contains('no transcript')) 'Credential-safe logging absent'
Require ($engine.Contains('no global installation or restart attempted')) 'Missing WSL must not change host'
Require ($engine.Contains('if ($IndependentLinuxProject) { Ensure-WindowsShortcuts }')) 'Launcher must follow verification'
Require ($engine.Contains('Preserving global .wslconfig')) 'Global WSL config not protected'
# Exercise the actual early identity guard with a mocked WSL, including the
# second invocation of a previously created deployment.
$identityGuard = [regex]::Match($engine, '(?ms)^function Assert-IndependentLinuxTarget \{\r?\n.*?^\}')
Require ($identityGuard.Success) 'Independent identity guard missing'
Invoke-Expression $identityGuard.Value
Require ($engine.Contains("printf '%s' "+'$($settings.contract)'+" > /etc/aiw-linux-project-install")) 'Creator must use the validated manifest identity'
$Profile = 'NemoPodman'
$DistroName = 'AIW-Linux'
$script:MockRegistered = $false
$script:MockMarker = $pin.contract
$script:MockMarkerExit = 0
$script:MockMarkerReads = 0
function Get-IndependentLinuxSettings { return $pin }
function Get-Distros {
    if ($script:MockRegistered) { 'AIW-Linux' }
    'Ubuntu-24.04'
}
function wsl.exe {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$NativeArgs)
    if (($NativeArgs -join ' ') -cne '--distribution AIW-Linux --user root --exec /bin/cat /etc/aiw-linux-project-install') {
        throw 'Unexpected or effectful WSL invocation in identity guard'
    }
    $script:MockMarkerReads++
    if ($null -ne $script:MockMarker) { Write-Output $script:MockMarker }
    $global:LASTEXITCODE = $script:MockMarkerExit
}
Assert-IndependentLinuxTarget
Require ($script:MockMarkerReads -eq 0) 'Fresh target should not probe an absent distro'
$script:MockRegistered = $true
Assert-IndependentLinuxTarget
Require ($script:MockMarkerReads -eq 1) 'Own existing target should pass'
$script:MockMarker = 'foreign-marker'
$refused = $false
try { Assert-IndependentLinuxTarget } catch { $refused = $_.Exception.Message.Contains('No adoption performed') }
Require $refused 'Foreign marker accepted'
$script:MockMarker = $null
$script:MockMarkerExit = 1
$refused = $false
try { Assert-IndependentLinuxTarget } catch { $refused = $_.Exception.Message.Contains('No adoption performed') }
Require $refused 'Missing marker accepted'
$DistroName = 'Ubuntu-24.04'
$before = $script:MockMarkerReads
$refused = $false
try { Assert-IndependentLinuxTarget } catch { $refused = $_.Exception.Message.Contains('protected WSL distribution') }
Require ($refused -and $script:MockMarkerReads -eq $before) 'Protected distro was not refused before WSL access'
Remove-Item Function:wsl.exe -ErrorAction SilentlyContinue
$global:LASTEXITCODE = 0
Write-Host '[OK] WSL identity guard: fresh and own existing targets pass; foreign, missing and protected targets refused.'

# Execute just the no-side-effect WSL helper in isolation, with a PowerShell
# mock (never call native wsl.exe in this regression).
$functionMatch = [regex]::Match($engine, '(?ms)^function Invoke-Wsl \{\r?\n.*?^\}')
Require ($functionMatch.Success) 'WSL helper not found for direct exit-code regression'
Invoke-Expression $functionMatch.Value
$script:MockWslExitCode = 0
function wsl.exe {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$NativeArgs)
    Write-Output 'Linux verifier says: success'
    $global:LASTEXITCODE = $script:MockWslExitCode
}
$result = @(Invoke-Wsl -AllowFailure -Arguments @('--offline-mock'))
Require ($result.Count -eq 1) 'Linux stdout polluted scalar WSL return value'
Require ($result[0] -is [int] -and $result[0] -eq 0) 'Successful WSL stdout falsely flagged as failed'
$script:MockWslExitCode = 17
$result = @(Invoke-Wsl -AllowFailure -Arguments @('--offline-mock'))
Require ($result.Count -eq 1 -and $result[0] -is [int] -and $result[0] -eq 17) 'Failed WSL returned something other than its exit code'
$threw = $false
try {
    Invoke-Wsl -Arguments @('--offline-mock')
}
catch {
    $threw = $_.Exception.Message.Contains('exit code 17')
}
Require $threw 'Failed WSL command without AllowFailure was not rejected'
Remove-Item Function:wsl.exe -ErrorAction SilentlyContinue
# The mock intentionally set the session-native exit code to 17. Reset the
# test harness state so pwsh does not itself finish with the mocked failure.
$global:LASTEXITCODE = 0
Write-Host '[OK] Mocked WSL: native stdout visible, only numeric exit code returned; real failure rejected.'

Write-Host '[OK] Windows fresh WSL installer: isolated target, immutable Linux handoff, verified install, no destructive operations.'

# Exercise recovery against the same greenfield identity without live WSL.
& (Join-Path $PSScriptRoot "aiw-linux-backup.ps1")
