#Requires -Version 7.4
# Offline fixture regression: no network, GPU probe, model or service mutation.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
. (Join-Path $root 'tools/aiw-llama-update.ps1')
function Assert-Equal($Actual,$Expected,[string]$Message) {
    if ($Actual -cne $Expected) { throw "$Message (actual: $Actual, expected: $Expected)" }
}
function Assert-Throws([scriptblock]$Action,[string]$Pattern) {
    try { & $Action; throw '[TEST] expected refusal' }
    catch { if ($_.Exception.Message -notmatch $Pattern) { throw } }
}
$script:MappingBytes = [Text.Encoding]::UTF8.GetBytes("b12345`n")
$script:MappingDigest = Get-BytesSha256 $script:MappingBytes
$script:FakeMode = 'normal'
$script:RequestedTags = [Collections.Generic.List[string]]::new()
function New-FakeAsset([string]$Tag,[string]$Name,[long]$Size,[string]$Hash) {
    [pscustomobject]@{name=$Name; size=$Size; digest="sha256:$Hash"; browser_download_url="$script:LlamaDownloads/$Tag/$Name"}
}
function Get-LlamaRelease([string]$Version) {
    $script:RequestedTags.Add($Version)
    if (!$Version -or $Version -eq 'v1.2.3') {
        $hash = if ($script:FakeMode -eq 'bad-hash') { '0'*64 } else { $script:MappingDigest }
        return [pscustomobject]@{tag_name='v1.2.3'; draft=$false; prerelease=$false; assets=@((New-FakeAsset 'v1.2.3' 'nightly-tag.txt' $script:MappingBytes.Length $hash))}
    }
    $tag = if ($script:FakeMode -eq 'wrong-tag') { 'b99999' } else { $Version }
    $bin = New-FakeAsset $tag "llama-$tag-bin-win-cuda-12.4-x64.zip" 100 ('1'*64)
    $dll = New-FakeAsset $tag 'cudart-llama-bin-win-cuda-12.4-x64.zip' 200 ('2'*64)
    if ($script:FakeMode -eq 'no-digest') { $dll.digest=$null }
    [pscustomobject]@{tag_name=$tag; draft=$false; prerelease=$true; assets=@($bin,$dll)}
}
function Get-LlamaAssetBytes([string]$Uri) {
    Assert-Equal $Uri "$script:LlamaDownloads/v1.2.3/nightly-tag.txt" 'Unexpected mapping URL'
    return ,$script:MappingBytes
}
$plan=Resolve-LlamaPlan '' '12.4'
Assert-Equal $plan.selected_release 'v1.2.3' 'Stable release selection'
Assert-Equal $plan.build 'b12345' 'Exact stable-to-build mapping'
Assert-Equal ($script:RequestedTags -join ',') ',b12345' 'No latest-prerelease query'
Assert-Equal $plan.assets.Count 2 'Binary/DLL pair'
Assert-Equal $plan.assets[1].sha256 ('2'*64) 'Official digest retained'
$script:RequestedTags.Clear()
$explicit=Resolve-LlamaPlan 'b12345' '12.4'
Assert-Equal ($script:RequestedTags -join ',') 'b12345' 'Explicit build requires no stable discovery'
Assert-Equal $explicit.build 'b12345' 'Explicit build'
$script:FakeMode='bad-hash'
Assert-Throws { Resolve-LlamaPlan '' '12.4' } 'mapping digest mismatch'
$script:FakeMode='wrong-tag'
Assert-Throws { Resolve-LlamaPlan '' '12.4' } 'tag mismatch'
$script:FakeMode='no-digest'
Assert-Throws { Resolve-LlamaPlan '' '12.4' } 'invalid official asset identity'
$script:FakeMode='normal'
Assert-Throws { Resolve-LlamaPlan '' '13.5' } 'No unique Windows CUDA'
$work=Join-Path ([IO.Path]::GetTempPath()) ('aiw-llama-test-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $work | Out-Null
function New-TestZip([string]$Path,[string[]]$Names) {
    $zip=[IO.Compression.ZipFile]::Open($Path,[IO.Compression.ZipArchiveMode]::Create)
    try { foreach ($name in $Names) { $entry=$zip.CreateEntry($name); $stream=$entry.Open(); try { $stream.WriteByte(65) } finally { $stream.Dispose() } } }
    finally { $zip.Dispose() }
}
try {
    New-Item -ItemType Directory (Join-Path $work 'server_02_CUDA_12_4_b10000') | Out-Null
    Assert-Equal (Split-Path -Leaf (Get-LlamaDestination $work $plan)) 'server_03_CUDA_12_4_b12345' 'Numbered side-by-side destination'
    if (Find-LlamaSlot $plan $work) { throw 'Unexpected matching slot.' }
    New-Item -ItemType Directory (Join-Path $work 'server_03_CUDA_12_4_b12345') | Out-Null
    if (!(Find-LlamaSlot $plan $work)) { throw 'Existing matching slot was not detected.' }
    Remove-Item -LiteralPath (Join-Path $work 'server_03_CUDA_12_4_b12345')
    function Read-Host { 'n' }
    Install-LlamaPlan $plan $work
    if (Test-Path -LiteralPath (Join-Path $work '.aiw-llama-update.lock')) { throw 'Cancelled stage created a lock.' }
    if (@(Get-ChildItem -LiteralPath $work -Filter '.upstream-stage-*' -Force).Count) { throw 'Cancelled stage created a staging folder.' }
    $payload=Join-Path $work 'payload'; New-Item -ItemType Directory $payload | Out-Null
    $good=Join-Path $work 'good.zip'; New-TestZip $good @('llama-server.exe','lib/a.dll')
    $other=Join-Path $work 'other.zip'; New-TestZip $other @('cudart.dll')
    Assert-Equal (Get-SafeZipEntries @($good,$other) $payload) 3 'Valid archives'
    $traversal=Join-Path $work 'traversal.zip'; New-TestZip $traversal @('../escaped.exe')
    Assert-Throws { Get-SafeZipEntries @($traversal) $payload } 'Unsafe ZIP path'
    $collision=Join-Path $work 'collision.zip'; New-TestZip $collision @('LLAMA-SERVER.EXE')
    Assert-Throws { Get-SafeZipEntries @($good,$collision) $payload } 'Duplicate or conflicting ZIP file'
    $device=Join-Path $work 'device.zip'; New-TestZip $device @('NUL.txt')
    Assert-Throws { Get-SafeZipEntries @($device) $payload } 'Unsafe ZIP path'
    if (@(Get-ChildItem -LiteralPath $payload -Force).Count) { throw 'Archive validation wrote files.' }
    Write-Host '[PASS] Native llama.cpp release mapping, asset integrity gates, slot selection and archive preflight.'
} finally { Remove-Item -LiteralPath $work -Recurse -Force }
