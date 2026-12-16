param([Parameter(Mandatory)][string]$Zip)
$ErrorActionPreference = 'Stop'
$zipPath = (Resolve-Path -LiteralPath $Zip).Path
$root = Join-Path $env:TEMP ('osr-review-' + [guid]::NewGuid().ToString('N'))
$inputDir = New-Item -ItemType Directory -Path "$root\input" -Force
Copy-Item -LiteralPath $zipPath -Destination "$inputDir\reader.zip"
Copy-Item -LiteralPath "$PSScriptRoot\guest.cmd" -Destination $inputDir.FullName
(Get-FileHash -LiteralPath $zipPath).Hash | Set-Content "$inputDir\expected.txt" -Encoding ascii
$folder = [Security.SecurityElement]::Escape($inputDir.FullName)
@"
<Configuration>
  <Networking>Disable</Networking>
  <ClipboardRedirection>Disable</ClipboardRedirection>
  <MappedFolders><MappedFolder>
    <HostFolder>$folder</HostFolder>
    <SandboxFolder>C:\Review</SandboxFolder>
    <ReadOnly>true</ReadOnly>
  </MappedFolder></MappedFolders>
  <LogonCommand><Command>cmd.exe /k C:\Review\guest.cmd</Command></LogonCommand>
</Configuration>
"@ | Set-Content "$root\Reader.wsb" -Encoding utf8
Write-Output "$root\Reader.wsb"
