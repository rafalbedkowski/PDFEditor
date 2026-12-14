[CmdletBinding(DefaultParameterSetName='Store')]
param(
    [Parameter(Mandatory, ParameterSetName='Store')][ValidatePattern('^[A-Za-z0-9.-]{3,50}$')][string]$IdentityName,
    [Parameter(Mandatory, ParameterSetName='Store')][string]$Publisher,
    [Parameter(Mandatory, ParameterSetName='Store')][string]$PublisherDisplayName,
    [Parameter(Mandatory, ParameterSetName='Store')][string]$SourceUrl,
    [Parameter(Mandatory, ParameterSetName='Validation')][switch]$ValidateOnly,
    [ValidatePattern('^\d+\.\d+\.\d+\.0$')][string]$Version = '0.2.4.0',
    [Parameter(Mandatory)][string]$AppDirectory,
    [string]$Sdk
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$python = Join-Path $root '.venv/Scripts/python.exe'
$application = (Resolve-Path $AppDirectory).Path
if (-not (Test-Path -LiteralPath (Join-Path $application 'PDF Editor.exe'))) {
    throw "Nie znaleziono PDF Editor.exe w katalogu $application."
}
if ($Sdk) {
    $makeAppx = Join-Path $Sdk 'makeappx.exe'
} else {
    $sdkRoot = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10/bin'
    $makeAppx = Get-ChildItem "$sdkRoot/*/x64/makeappx.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $makeAppx -or -not (Test-Path -LiteralPath $makeAppx)) { throw 'Wskaż katalog Windows SDK przez -Sdk.' }
if ($ValidateOnly) {
    $IdentityName = 'PDFEditor.StoreValidation'
    $Publisher = 'CN=PDF Editor Store Validation'
    $PublisherDisplayName = 'cloudWebium'
    $SourceUrl = 'https://github.com/rafalbedkowski/PDFEditor'
}
$channel = if ($ValidateOnly) { 'DO-NOT-SUBMIT' } else { 'submission' }
$work = Join-Path $root ('build/store/' + (Get-Date -Format 'yyyyMMdd-HHmmssfff'))
$stage = Join-Path $work 'stage'
$out = Join-Path $root ('release/store/' + $channel)
New-Item -ItemType Directory -Force -Path "$stage/Assets", $out | Out-Null
Copy-Item -LiteralPath $application -Destination "$stage/App" -Recurse
Copy-Item -LiteralPath "$root/LICENSE" -Destination "$stage/App/LICENSE.txt"
@"
PDF Editor is distributed under GNU AGPL version 3.
Corresponding PDF Editor source: $SourceUrl
PyMuPDF 1.26.7 source: https://pypi.org/project/PyMuPDF/1.26.7/#files
"@ | Set-Content "$stage/App/SOURCE.txt" -Encoding UTF8
& $python "$PSScriptRoot/store_assets.py" "$stage/Assets"
if ($LASTEXITCODE) { throw 'Nie udało się utworzyć ikon pakietu.' }
[xml]$manifest = Get-Content "$PSScriptRoot/AppxManifest.xml" -Raw
$manifest.Package.Identity.SetAttribute('Name', $IdentityName)
$manifest.Package.Identity.SetAttribute('Publisher', $Publisher)
$manifest.Package.Identity.SetAttribute('Version', $Version)
$manifest.Package.Properties.PublisherDisplayName = $PublisherDisplayName
$manifest.Save("$stage/AppxManifest.xml")
$msix = Join-Path $out "PDF-Editor-$Version-$channel-x64.msix"
& $makeAppx pack /d $stage /p $msix /o 2>&1 | Set-Content "$work/pack.log"
if ($LASTEXITCODE) { Get-Content "$work/pack.log" -Tail 30; throw 'MakeAppx pack nie powiodło się.' }
& $makeAppx unpack /p $msix /d "$work/check" 2>&1 | Set-Content "$work/unpack.log"
if ($LASTEXITCODE) { Get-Content "$work/unpack.log" -Tail 30; throw 'MakeAppx unpack nie powiodło się.' }
foreach ($file in Get-ChildItem "$stage/App" -File -Recurse) {
    $relative = [IO.Path]::GetRelativePath("$stage/App", $file.FullName)
    if ((Get-FileHash $file.FullName).Hash -ne (Get-FileHash (Join-Path "$work/check/App" $relative)).Hash) {
        throw "Pakiet zawiera zmieniony plik: $relative"
    }
}
$hash = (Get-FileHash $msix).Hash
"$hash  $([IO.Path]::GetFileName($msix))" | Set-Content "$out/SHA256SUMS.txt" -Encoding ascii
Write-Output $msix
