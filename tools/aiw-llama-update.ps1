#Requires -Version 7.4
<#
Native Windows llama.cpp release staging. Adapted from the existing
Llama_Dispatcher scripts/integrity/Install-Upstream.ps1 (PR #46,
1416f14d814adad890a3c1903ed17689f6ab7585). Keep the numbered installation
layout, explicit official asset hashes and isolated CUDA smoke check.
This action never edits a LaunchPlan, starts a server, or removes an old slot.
#>
[CmdletBinding()]
param(
    [string]$Root,
    [ValidatePattern('^\d+\.\d+$')][string]$Cuda = '12.4',
    [ValidatePattern('^(v\d+\.\d+\.\d+|b\d+)$')][string]$Tag,
    [switch]$Preview
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$script:LlamaApi = 'https://api.github.com/repos/ggml-org/llama.cpp/releases'
$script:LlamaDownloads = 'https://github.com/ggml-org/llama.cpp/releases/download'

function Get-LlamaRelease([string]$Version) {
    $uri = if ($Version) { "$script:LlamaApi/tags/$Version" } else { "$script:LlamaApi/latest" }
    Invoke-RestMethod -Uri $uri -TimeoutSec 30 -Headers @{'Accept'='application/vnd.github+json'}
}
function Get-LlamaAssetBytes([string]$Uri) {
    $response = Invoke-WebRequest -Uri $Uri -TimeoutSec 30 -MaximumRedirection 5
    return ,([byte[]]$response.RawContentStream.ToArray())
}
function Get-BytesSha256([byte[]]$Bytes) {
    [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($Bytes)).ToLowerInvariant()
}
function Get-LlamaAsset($Release, [string]$Name) {
    $matches = @($Release.assets | Where-Object name -CEQ $Name)
    if ($matches.Count -ne 1) { throw "No unique official asset: $Name" }
    $a = $matches[0]
    $expected = "$script:LlamaDownloads/$($Release.tag_name)/$Name"
    if ($a.browser_download_url -cne $expected -or $a.digest -cnotmatch '^sha256:[0-9a-f]{64}$' -or [long]$a.size -le 0) {
        throw "Missing or invalid official asset identity: $Name"
    }
    [pscustomobject]@{name=$Name; url=$expected; sha256=$a.digest.Substring(7); bytes=[long]$a.size}
}
function Assert-LlamaRelease($Release, [string]$Requested) {
    if ($Release.tag_name -cnotmatch '^(v\d+\.\d+\.\d+|b\d+)$' -or $Release.draft -ne $false) {
        throw 'Unsupported or draft release.'
    }
    if ($Requested -and $Release.tag_name -cne $Requested) { throw 'Release tag mismatch.' }
    if ((!$Requested -or $Requested.StartsWith('v')) -and $Release.prerelease -ne $false) {
        throw 'Expected an official stable release; select a build explicitly if intended.'
    }
}
function Resolve-LlamaPlan([string]$Version, [string]$CudaVersion) {
    Write-Host '[..] Checking official llama.cpp release metadata.'
    $release = Get-LlamaRelease $Version
    Assert-LlamaRelease $release $Version
    $selected = [string]$release.tag_name
    $mapping = $null
    $refs = @($release.assets | Where-Object name -CEQ 'nightly-tag.txt')
    if ($refs.Count) {
        if ($selected -cnotmatch '^v\d+\.\d+\.\d+$') { throw 'Unexpected build-to-build indirection.' }
        $mapping = Get-LlamaAsset $release 'nightly-tag.txt'
        if ($mapping.bytes -gt 4096) { throw 'Unexpected release mapping size.' }
        $bytes = Get-LlamaAssetBytes $mapping.url
        if ($bytes.Length -ne $mapping.bytes -or (Get-BytesSha256 $bytes) -cne $mapping.sha256) {
            throw 'Official stable-to-build mapping digest mismatch.'
        }
        $build = [Text.Encoding]::UTF8.GetString($bytes).Trim()
        if ($build -cnotmatch '^b\d+$') { throw 'Unexpected stable-to-build mapping content.' }
        $release = Get-LlamaRelease $build
        Assert-LlamaRelease $release $build
    }
    $version = [string]$release.tag_name
    $cudaPattern = [regex]::Escape($CudaVersion)
    $bins = @($release.assets | Where-Object name -CMatch "^llama-[A-Za-z0-9_.-]+-bin-win-cuda-$cudaPattern-x64\.zip$")
    $dlls = @($release.assets | Where-Object name -CEQ "cudart-llama-bin-win-cuda-$CudaVersion-x64.zip")
    if ($bins.Count -ne 1 -or $dlls.Count -ne 1) { throw "No unique Windows CUDA $CudaVersion x64 binary/DLL pair in $version." }
    [pscustomobject]@{
        selected_release=$selected; build=$version; cuda=$CudaVersion; mapping=$mapping
        assets=@((Get-LlamaAsset $release $bins[0].name), (Get-LlamaAsset $release $dlls[0].name))
    }
}
function Get-OrdinaryRoot([string]$Path) {
    if (!$Path -or $Path -notmatch '^[A-Za-z]:[\\/]') { throw 'Specify an absolute local Windows installation directory.' }
    $full = [IO.Path]::GetFullPath($Path)
    $item = Get-Item -LiteralPath $full -Force
    if (!$item.PSIsContainer -or $null -eq $item.Parent) { throw 'Use an existing non-volume-root installation directory.' }
    for ($p=$item; $null -ne $p; $p=$p.Parent) {
        if ($p.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked installation root or parent is not supported.' }
    }
    return $item.FullName
}
function Get-LlamaDestination([string]$Path, $Plan) {
    $numbers = @(Get-ChildItem -LiteralPath $Path -Force | ForEach-Object {
        if ($_.Name -match '^server_(\d+)(?:_|$)') { [int]$Matches[1] }
    })
    [int]$next = if ($numbers.Count) { 1 + ($numbers | Measure-Object -Maximum).Maximum } else { 1 }
    if ($next -gt 99) { throw 'Two-digit sequence exhausted; select a new root explicitly.' }
    Join-Path $Path ('server_{0:D2}_CUDA_{1}_{2}' -f $next, $Plan.cuda.Replace('.', '_'), $Plan.build)
}
function Assert-FreeBytes([string]$Path, [long]$Bytes) {
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Path))
    if ($drive.AvailableFreeSpace -lt $Bytes) { throw "Insufficient free space on $($drive.Name) (need $Bytes bytes)." }
}
function Get-FileSha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Get-SafeZipEntries([string[]]$Archives, [string]$Payload) {
    # Preflight both archives before extracting either; no overwrite, traversal,
    # Windows alternate streams, links, device names, or case aliases.
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $files = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $root = [IO.Path]::GetFullPath($Payload).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    [long]$total=0
    foreach ($archive in $Archives) {
        $zip = [IO.Compression.ZipFile]::OpenRead($archive)
        try {
            foreach ($entry in $zip.Entries) {
                $name = $entry.FullName.Replace('\','/')
                $directory = $name.EndsWith('/')
                $relative = $name.TrimEnd('/')
                if (!$relative -or $name.StartsWith('/') -or $relative -match '[:\x00-\x1f<>"|?*]') { throw 'Unsafe ZIP entry name.' }
                $parts = $relative.Split('/')
                foreach ($part in $parts) {
                    if (!$part -or $part -in @('.','..') -or $part -match '[. ]$' -or $part -match '^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)') { throw 'Unsafe ZIP path component.' }
                }
                $type = ($entry.ExternalAttributes -shr 16) -band 0xF000
                if ($type -notin @(0,0x4000,0x8000) -or ($entry.ExternalAttributes -band 0x400)) { throw 'Linked or special ZIP entry refused.' }
                $dest = [IO.Path]::GetFullPath((Join-Path $Payload $relative))
                if (!$dest.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)) { throw 'ZIP path escapes stage.' }
                if (!$directory) {
                    if (!$files.Add($dest) -or $seen.Contains($dest)) { throw 'Duplicate or conflicting ZIP file.' }
                    $total += [long]$entry.Length
                } elseif ($files.Contains($dest)) { throw 'ZIP file/directory conflict.' }
                [void]$seen.Add($dest)
                $parent = [IO.Path]::GetDirectoryName($dest)
                while ($parent.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)) {
                    if ($files.Contains($parent)) { throw 'ZIP file/directory conflict.' }
                    [void]$seen.Add($parent)
                    $parent = [IO.Path]::GetDirectoryName($parent)
                }
                # installation.json is reserved for our own evidence.
                if ($relative -ieq 'installation.json') { throw 'ZIP contains reserved receipt name.' }
            }
        } finally { $zip.Dispose() }
    }
    return $total
}
function Invoke-LlamaProbe([string]$Exe, [string]$Argument, [int]$TimeoutSeconds=60) {
    $info=[Diagnostics.ProcessStartInfo]::new()
    $info.FileName=$Exe; $info.WorkingDirectory=[IO.Path]::GetDirectoryName($Exe)
    $info.UseShellExecute=$false; $info.RedirectStandardOutput=$true; $info.RedirectStandardError=$true
    [void]$info.ArgumentList.Add($Argument)
    # The probe needs no service credentials. Keep only ordinary Windows runtime variables.
    $keep=@('SystemRoot','WINDIR','PATH','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','ProgramFiles','ProgramFiles(x86)','CUDA_PATH','CUDA_VISIBLE_DEVICES')
    foreach ($key in @($info.Environment.Keys)) { if ($key -notin $keep) { [void]$info.Environment.Remove($key) } }
    $process=[Diagnostics.Process]::new(); $process.StartInfo=$info
    try {
        if (!$process.Start()) { throw 'Could not start staged probe.' }
        $stdout=$process.StandardOutput.ReadToEndAsync(); $stderr=$process.StandardError.ReadToEndAsync()
        if (!$process.WaitForExit($TimeoutSeconds*1000)) {
            # Only the process created by this invocation, never an existing service.
            $process.Kill($true); [void]$process.WaitForExit(5000)
            throw "Staged probe timed out: $Argument"
        }
        if (!$stdout.Wait(5000) -or !$stderr.Wait(5000)) { throw "Staged probe output did not close: $Argument" }
        $output=$stdout.Result + "`n" + $stderr.Result
        if ($process.ExitCode -ne 0) { throw "Staged probe failed ($($process.ExitCode)): $Argument" }
        return $output.Trim()
    } finally { $process.Dispose() }
}
function Show-LlamaPlan($Plan, [string]$Destination) {
    Write-Host "Official release: $($Plan.selected_release) -> build $($Plan.build), CUDA $($Plan.cuda)"
    if ($Plan.mapping) { Write-Host "Verified release mapping SHA-256: $($Plan.mapping.sha256)" }
    foreach ($asset in $Plan.assets) { Write-Host "  $($asset.name) | $($asset.bytes) bytes`n    SHA-256 $($asset.sha256)" }
    Write-Host "Destination: $Destination"
    Write-Host 'Stage only: no current executable, service, model, or LaunchPlan is changed.'
}
function Find-LlamaSlot($Plan, [string]$Path) {
    $suffix = '_CUDA_' + $Plan.cuda.Replace('.', '_') + '_' + $Plan.build
    $slots = @(Get-ChildItem -LiteralPath $Path -Directory -Force | Where-Object {
        $_.Name -match '^server_\d+_' -and $_.Name.EndsWith($suffix,[StringComparison]::OrdinalIgnoreCase)
    })
    if ($slots.Count) {
        # A repeated request must not create another copy or trust an old receipt
        # as current executable approval. Leave existing slots for explicit review.
        $slots | ForEach-Object { Write-Host "Existing slot (not reverified): $($_.FullName)" }
        return $true
    }
    return $false
}
function Install-LlamaPlan($Plan, [string]$Path) {
    if (Find-LlamaSlot $Plan $Path) { Write-Host 'No duplicate installation created.'; return }
    $dest=Get-LlamaDestination $Path $Plan
    Show-LlamaPlan $Plan $dest
    if ((Read-Host 'Download, verify and stage this exact build? [y/N]').Trim() -notin @('y','yes')) { Write-Host 'Cancelled.'; return }
    $lockPath = Join-Path $Path '.aiw-llama-update.lock'
    if (Test-Path -LiteralPath $lockPath) {
        if ((Get-Item -LiteralPath $lockPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked update lock refused.' }
    }
    $lock = [IO.File]::Open($lockPath,'OpenOrCreate','ReadWrite','None')
    $stage=$null
    try {
        if (Find-LlamaSlot $Plan $Path) { throw 'Matching slot appeared after review; inspect it.' }
        if ((Get-LlamaDestination $Path $Plan) -cne $dest) { throw 'Destination changed after review; re-plan.' }
        [long]$downloadBytes=($Plan.assets | Measure-Object -Property bytes -Sum).Sum
        Assert-FreeBytes $Path ($downloadBytes+1GB)
        $stage=Join-Path $Path ('.upstream-stage-'+[guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $stage | Out-Null
        $payload=Join-Path $stage 'payload'; New-Item -ItemType Directory -Path $payload | Out-Null
        $archives=@()
        foreach ($asset in $Plan.assets) {
            $zip=Join-Path $stage $asset.name
            Write-Host "[..] Downloading $($asset.name)"
            & curl.exe --fail --location --retry 2 --connect-timeout 15 --proto '=https' --proto-redir '=https' --progress-bar --output $zip $asset.url
            Write-Host "[..] Verifying $($asset.name)"
            if ((Get-Item -LiteralPath $zip).Length -ne $asset.bytes -or (Get-FileSha256 $zip) -cne $asset.sha256) { throw "Official archive size/hash mismatch: $($asset.name)" }
            $archives += $zip
        }
        Write-Host '[..] Checking archive paths and uncompressed size.'
        $expanded=Get-SafeZipEntries $archives $payload
        Assert-FreeBytes $Path ($expanded+1GB)
        foreach ($zip in $archives) {
            Write-Host "[..] Extracting $([IO.Path]::GetFileName($zip))"
            [IO.Compression.ZipFile]::ExtractToDirectory($zip,$payload,$false)
        }
        $server=Join-Path $payload 'llama-server.exe'
        if (!(Test-Path -LiteralPath $server -PathType Leaf)) { throw 'llama-server.exe missing.' }
        Write-Host '[..] Checking staged executable version and CUDA devices (no model load).'
        $version=Invoke-LlamaProbe $server '--version'
        $devices=Invoke-LlamaProbe $server '--list-devices'
        Write-Host $version; Write-Host $devices
        if ($devices -notmatch '(?im)^\s*CUDA\d+\s*:') { throw 'No CUDA device reported; inspect driver/backend.' }
        Write-Host '[..] Recording staged file identities.'
        $files=@(Get-ChildItem -LiteralPath $payload -Recurse -File | ForEach-Object {
            @{path=[IO.Path]::GetRelativePath($payload,$_.FullName); sha256=(Get-FileSha256 $_.FullName)}
        })
        @{schema_version=1; plan=$Plan; server_version=$version; devices=$devices; files=$files} |
            ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $payload 'installation.json') -Encoding utf8NoBOM
        # Atomic same-volume publication; never replace an existing slot.
        [IO.Directory]::Move($payload,$dest)
        Write-Host "[OK] Installed, NOT activated: $(Join-Path $dest 'llama-server.exe')"
        # Keep verified downloads and any failed stage for evidence; no implicit cleanup.
        Write-Host "Verified archives retained at $stage"
    } catch {
        if ($stage) { Write-Warning "No activation performed. Preserved stage: $stage" }
        throw
    } finally { $lock.Dispose() }
}
if ($MyInvocation.InvocationName -ne '.') {
    $rootPath=Get-OrdinaryRoot $Root
    $plan=Resolve-LlamaPlan $Tag $Cuda
    if ($Preview) {
        if (!(Find-LlamaSlot $plan $rootPath)) { Show-LlamaPlan $plan (Get-LlamaDestination $rootPath $plan) }
        return
    }
    Install-LlamaPlan $plan $rootPath
}
