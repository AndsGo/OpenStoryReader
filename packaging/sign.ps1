param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{40}$')][string]$Thumbprint,
    [Parameter(Mandatory)][uri]$TimestampUrl,
    [string]$SignTool
)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath "$PSScriptRoot/../dist/OpenStoryReader/OpenStoryReader.exe").Path
if ($TimestampUrl.Scheme -ne 'https' -or !$TimestampUrl.Host -or $TimestampUrl.UserInfo) {
    throw 'Use an HTTPS RFC 3161 endpoint without credentials'
}
if (!$SignTool) {
    $SignTool = Get-ChildItem "${env:ProgramFiles(x86)}/Windows Kits/10/bin/*/x64/signtool.exe" |
        Sort-Object { [version]$_.Directory.Parent.Name } -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
if (!$SignTool) { throw 'Install Windows SDK SignTool' }
$tool = Get-AuthenticodeSignature -LiteralPath $SignTool
if ($tool.Status -ne 'Valid' -or $tool.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') {
    throw 'SignTool must have a valid Microsoft signature'
}
$cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
    Where-Object { $_.Thumbprint -eq $Thumbprint -and $_.HasPrivateKey }
if (!$cert -or !$cert.Verify()) { throw 'No trusted current-user signing certificate with a private key' }
& $SignTool sign /s My /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl.AbsoluteUri /td SHA256 $exe
if ($LASTEXITCODE -ne 0) { throw 'Signing failed' }
& $SignTool verify /pa /all /tw /v $exe
if ($LASTEXITCODE -ne 0) { throw 'Authenticode verification failed' }
$sig = Get-AuthenticodeSignature -LiteralPath $exe
if ($sig.Status -ne 'Valid' -or !$sig.TimeStamperCertificate -or $sig.SignerCertificate.Thumbprint -ne $Thumbprint) {
    throw 'Signer or timestamp verification failed'
}
