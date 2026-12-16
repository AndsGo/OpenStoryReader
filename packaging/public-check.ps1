param([Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{40}$')][string]$Thumbprint)
$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
python packaging/check_release.py
if ($LASTEXITCODE) { throw 'Archive validation failed' }
$version = python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])"
$zip = "dist/OpenStoryReader-$version-win-x64.zip"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path $zip).Path)
$temp = Join-Path ([IO.Path]::GetTempPath()) ("osr-" + [guid]::NewGuid().ToString('N') + '.exe')
try {
    $entry = $archive.GetEntry('OpenStoryReader/OpenStoryReader.exe')
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $temp)
    $sig = Get-AuthenticodeSignature -LiteralPath $temp
    if ($sig.Status -ne 'Valid' -or !$sig.TimeStamperCertificate -or $sig.SignerCertificate.Thumbprint -ne $Thumbprint) {
        throw 'Release executable needs the expected trusted signature and timestamp'
    }
} finally {
    $archive.Dispose()
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
}
if (!(Select-String -LiteralPath SECURITY.md -Pattern '^Private contact: (https://[^ ]+|[^ @]+@[^ @]+\.[^ @]+)$')) {
    throw 'Confirm a monitored private channel and update SECURITY.md before building'
}
if (Select-String -LiteralPath docs/rights.md -SimpleMatch '- [ ]') {
    throw 'Outstanding rights checks in docs/rights.md'
}
Write-Output 'Technical checks passed. Verify the private channel and rights records manually before distribution.'
