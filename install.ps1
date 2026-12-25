param([ValidateSet('codex','desktop','web','both')][string]$Target='both')
$ErrorActionPreference='Stop'
function Invoke-CheckedTool([string]$Executable,[string[]]$Parameters) {
    & $Executable @Parameters
    if ($LASTEXITCODE -ne 0) { throw "$Executable failed ($LASTEXITCODE). See the error above." }
}
Invoke-CheckedTool 'python' @('-c','import sys; assert sys.version_info >= (3,10)')
if ($Target -in @('codex','both')) {
    Invoke-CheckedTool 'codex' @('plugin','marketplace','add',$PSScriptRoot)
    Invoke-CheckedTool 'codex' @('plugin','add','prompt-distiller@distiller-local')
    if (Test-Path -LiteralPath (Join-Path $env:APPDATA 'Codex++\user_scripts\prompt-distiller\codexpp.json')) {
        Invoke-CheckedTool 'python' @('-X','utf8',(Join-Path $PSScriptRoot 'install_sidebar.py'),'--update-existing')
    }
    Write-Host 'Codex: review the UserPromptSubmit command in /hooks before using tags.'
}
if ($Target -in @('desktop','web','both')) {
    $profileName=if ($Target -eq 'web') {'web'} else {'desktop'}
    $package=Join-Path $PSScriptRoot 'dist\dsh-prompt-distiller-1.0.0.tgz'
    if (!(Test-Path -LiteralPath $package -PathType Leaf)) { throw 'Missing DSH package.' }
    Invoke-CheckedTool 'dsh' @('plugin','--profile',$profileName,'add',$package,'--ignore-scripts')
}
& python -c 'import PIL,cv2' 2>$null
if ($LASTEXITCODE -ne 0) { Write-Warning 'Optional media modules: python -m pip install pillow opencv-python' }
