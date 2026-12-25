# Download only. Does not execute the package or overwrite an existing install.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$base = 'https://github.com/beizx/prompt-distiller/releases/latest/download'
$name = 'Prompt-Distiller-Windows.zip'
$parent = Join-Path $env:LOCALAPPDATA 'Programs'
$dest = Join-Path $parent 'Prompt-Distiller'
if (Test-Path -LiteralPath $dest) {
    throw "Already exists: $dest. Check the installed version before updating."
}
$stage = Join-Path $parent ('Prompt-Distiller-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $stage -Force
$zip = Join-Path $stage $name
$contents = Join-Path $stage 'package'
try {
    $check = Join-Path $stage 'SHA256SUMS.txt'
    Invoke-WebRequest -UseBasicParsing -Uri "$base/SHA256SUMS.txt" -OutFile $check
    $line = (Get-Content -LiteralPath $check -Raw).Trim()
    if ($line -notmatch '^([0-9A-Fa-f]{64})  Prompt-Distiller-Windows\.zip$') { throw 'Invalid checksum file.' }
    $expected = $Matches[1]
    Invoke-WebRequest -UseBasicParsing -Uri "$base/$name" -OutFile $zip
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) {
        throw 'Checksum mismatch. Retry the download.'
    }
    Expand-Archive -LiteralPath $zip -DestinationPath $contents
    foreach ($item in 'install.ps1','.agents\plugins\marketplace.json','plugins\prompt-distiller\core\pd.py','install_sidebar.py') {
        if (!(Test-Path -LiteralPath (Join-Path $contents $item) -PathType Leaf)) { throw "Missing $item" }
    }
    [IO.Directory]::Move($contents, $dest)
    Write-Output "Verified and unpacked to $dest"
} finally {
    if ((Split-Path -Parent $stage) -eq $parent -and (Split-Path -Leaf $stage) -match '^Prompt-Distiller-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $stage -Recurse -Force
    }
}
