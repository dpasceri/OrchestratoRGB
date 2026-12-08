# Deletes the two folders iCUE left on the disk that need administrator rights:
# C:\ProgramData\Corsair and C:\Program Files\Corsair (docs/windows/removal.md).
#
#   powershell -ExecutionPolicy Bypass -File tools\windows\remove-icue-leftovers.ps1
#
# Windows asks for permission once; that click is the owner's. It deletes these two
# folders and nothing else, and refuses if iCUE is installed again. It cannot be undone.

$folders = (Join-Path $env:ProgramData 'Corsair'), (Join-Path $env:ProgramFiles 'Corsair')

if (Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'Corsair\Corsair iCUE5 Software\iCUE.exe')) {
    'iCUE is installed here: nothing was deleted.'
    exit 1
}

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    # Start this same file again with administrator rights: this is where Windows asks.
    Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`""
    exit
}

foreach ($folder in $folders) {
    if (-not (Test-Path -LiteralPath $folder)) {
        "already gone: $folder"
        continue
    }
    Remove-Item -LiteralPath $folder -Recurse -Force -ErrorAction Continue
    if (Test-Path -LiteralPath $folder) { "STILL THERE: $folder" } else { "deleted: $folder" }
}
'This window closes in five seconds.'
Start-Sleep -Seconds 5
