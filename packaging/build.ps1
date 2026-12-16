param([string]$Thumbprint, [uri]$TimestampUrl)
if ([bool]$Thumbprint -ne [bool]$TimestampUrl) { throw 'Provide both Thumbprint and TimestampUrl' }
$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
$env:PYTHONPATH = "$PWD\src"
$python = (Get-Command python.exe).Source
$prefix = & $python -c "import sys;print(sys.base_prefix)"
$env:PATH = "$(Split-Path $python);$prefix;$prefix\DLLs;$env:SystemRoot\System32;$env:SystemRoot"
New-Item -Force -ItemType Directory build | Out-Null
python packaging/prepare.py
if ($LASTEXITCODE) { throw 'Source review failed' }
python -m PyInstaller --noconfirm --clean --onedir --icon "$PWD/src/openstoryreader/static/icon.ico" --name OpenStoryReader --specpath build --paths "$PWD/src" --add-data "$PWD/src/openstoryreader/static:openstoryreader/static" --add-data "$PWD/src/openstoryreader/examples:openstoryreader/examples" --add-data "$PWD/src/openstoryreader/release/LICENSE:openstoryreader/release" --add-data "$PWD/src/openstoryreader/release/PRIVACY.md:openstoryreader/release" --add-data "$PWD/src/openstoryreader/release/source.zip:openstoryreader/release" --add-data "$PWD/src/openstoryreader/release/SECURITY.md:openstoryreader/release" --add-data "$PWD/src/openstoryreader/release/NOTICE.md:openstoryreader/release" --collect-all pymupdf packaging/windows.py
if ($LASTEXITCODE) { throw 'Build failed' }
python packaging/offline.py
if ($LASTEXITCODE) { throw 'Sample rendering failed' }
python packaging/native.py
if ($LASTEXITCODE) { throw 'Native dependency verification failed' }
Copy-Item README.zh-CN.md,README.md,LICENSE,NOTICE.md,SECURITY.md,PRIVACY.md,CHANGELOG.md,packaging/Family.cmd,packaging/StartReader.cmd dist/OpenStoryReader/
$licenses = 'dist/OpenStoryReader/licenses'
New-Item -ItemType Directory -Force $licenses | Out-Null
Copy-Item "$prefix/LICENSE.txt" "$licenses/Python.txt"
$site = python -c "import sysconfig;print(sysconfig.get_path('purelib'))"
foreach ($line in Get-Content packaging/windows.txt) {
    $pkg, $pinned = $line -split '=='
    $pkg = $pkg.ToLowerInvariant().Replace('-', '_')
    $folder = Get-Item -LiteralPath "$site/$pkg-$pinned.dist-info"
    if (!$folder) { throw "Missing locked package $pkg-$pinned" }
    $target = New-Item -ItemType Directory -Force "$licenses/$pkg"
    Get-ChildItem -LiteralPath $folder.FullName -Recurse -File |
        Where-Object Name -Match '^(LICENSE|COPYING|NOTICE)' | Copy-Item -Destination $target.FullName
}
if ((python -c "import platform;print(platform.python_version())") -ne '3.13.7') { throw 'Review CPython source pin' }
Copy-Item packaging/windows.txt,packaging/upstream.json $licenses
Copy-Item docs/rights.md,docs/release.md dist/OpenStoryReader/
Copy-Item packaging/licenses "$licenses/native" -Recurse
if ($Thumbprint) {
    & "$PSScriptRoot/sign.ps1" -Thumbprint $Thumbprint -TimestampUrl $TimestampUrl
} else {
    Write-Warning 'Unsigned local build only'
}
Copy-Item LICENSE "$licenses/pymupdf/AGPL-3.0.txt"
$version = python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])"
Compress-Archive -Force -Path dist/OpenStoryReader -DestinationPath "dist/OpenStoryReader-$version-win-x64.zip"
