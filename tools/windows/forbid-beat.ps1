# Takes away what tools\windows\allow-beat.ps1 made: the firewall rules named
# "rgb-hardware beat". After it the leader's beat is not let in any more.
#
#   powershell -ExecutionPolicy Bypass -File tools\windows\forbid-beat.ps1
#
# Windows asks for permission once; that click is the owner's. It does one thing: it
# removes those rules and no others. It stops no program: a listener that is running goes
# on running and hears nothing.

$name = 'rgb-hardware beat'

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    # Start this same file again with administrator rights: this is where Windows asks.
    Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`""
    exit
}

$rules = @(Get-NetFirewallRule -Group $name -ErrorAction SilentlyContinue)
if (-not $rules) {
    "No rule named '$name' was there."
} else {
    $rules | Remove-NetFirewallRule
    "Removed $($rules.Count) rule(s) named '$name'."
}
if (Get-NetFirewallRule -Group $name -ErrorAction SilentlyContinue) { "STILL THERE: '$name'" }
'This window closes in ten seconds.'
Start-Sleep -Seconds 10
