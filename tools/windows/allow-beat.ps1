# Lets the leader's beat in through Windows' firewall: TCP port 27610, from ONE address,
# for this checkout's Python and no other program, on the wired network's profile
# (docs/MULTI_MACHINE.md, "The beat, as it is built"; docs/windows/setup.md, "The door, made
# ready and not opened").
#
#   powershell -ExecutionPolicy Bypass -File tools\windows\allow-beat.ps1 -Leader <the leader's address>
#   powershell -ExecutionPolicy Bypass -File tools\windows\allow-beat.ps1 -Leader <the leader's address> -Show
#
# Windows asks for permission once; that click is the owner's. It does one thing: it makes
# the firewall rules named "rgb-hardware beat" (one for python.exe, one for pythonw.exe,
# alike in everything else), in place of any of that name that were there. It starts
# nothing and nothing listens because of it. tools\windows\forbid-beat.ps1 takes them away.
#
# -Show says what would be made and makes nothing; it asks for no permission.
#
# The leader's address is given here by hand and is written nowhere in the repository.
#
# "This checkout's Python": the program that really holds the door is not
# .venv\Scripts\python.exe, which is a small starter, but the Python it starts
# (such as %LOCALAPPDATA%\Programs\Python\Python314\python.exe), and Windows' firewall
# goes by the program that holds the door. So the rule names that one, as the checkout's
# own Python says it is. It is this user's Python; the port and the one address are what
# keep the rule narrow.

param(
    [Parameter(Mandatory = $true)][string]$Leader,
    [switch]$Show
)

$name = 'rgb-hardware beat'
$port = 27610

# One address and nothing wider: no range, no subnet, no name, not "any".
$address = $null
if ($Leader -match '[/\-,\*\s]' -or -not [System.Net.IPAddress]::TryParse($Leader, [ref]$address)) {
    "'$Leader' is not one address. Nothing was changed."
    exit 2
}
if ($address.Equals([System.Net.IPAddress]::Any) -or $address.Equals([System.Net.IPAddress]::IPv6Any) -or
    $address.Equals([System.Net.IPAddress]::Broadcast) -or [System.Net.IPAddress]::IsLoopback($address)) {
    "'$Leader' is not another machine's address. Nothing was changed."
    exit 2
}
$Leader = $address.ToString()

# The checkout's Python, and the Python it really runs.
$checkout = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$starter = Join-Path $checkout '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $starter)) {
    "No Python at $starter. Nothing was changed."
    exit 2
}
$real = (& $starter -c "import sys; print(sys._base_executable)").Trim()
$programs = @($real, (Join-Path (Split-Path -Parent $real) 'pythonw.exe')) | Where-Object { Test-Path -LiteralPath $_ }
if (-not $programs) {
    "The checkout's Python does not say which program it runs. Nothing was changed."
    exit 2
}

# The wired network, and the profile Windows has given it.
$wired = @(Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' -and $_.PhysicalMediaType -eq '802.3' })
if ($wired.Count -ne 1) {
    "Found $($wired.Count) wired networks that are up, and the rule is for exactly one. Nothing was changed."
    exit 2
}
$profile = (Get-NetConnectionProfile -InterfaceIndex $wired[0].ifIndex).NetworkCategory.ToString()
if ($profile -eq 'DomainAuthenticated') { $profile = 'Domain' }

if ($Show) {
    "Would make the rule '$name' (and make nothing now):"
    "  in, allow, TCP, this PC's port $port"
    "  from $Leader and from no other address"
    "  on wired networks, profile $profile (the profile of '$($wired[0].Name)')"
    foreach ($program in $programs) { "  for $program" }
    exit 0
}

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    # Start this same file again with administrator rights: this is where Windows asks.
    Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Leader', $Leader
    exit
}

Get-NetFirewallRule -Group $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
foreach ($program in $programs) {
    New-NetFirewallRule -DisplayName "$name ($(Split-Path -Leaf $program))" -Group $name `
        -Description 'The leader PC telling this one the show time. Made by tools\windows\allow-beat.ps1; forbid-beat.ps1 takes it away.' `
        -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -RemoteAddress $Leader `
        -Program $program -Profile $profile -InterfaceType Wired -Enabled True | Out-Null
}
"Made:"
Get-NetFirewallRule -Group $name | ForEach-Object {
    $where = $_ | Get-NetFirewallAddressFilter
    $what = $_ | Get-NetFirewallPortFilter
    $who = $_ | Get-NetFirewallApplicationFilter
    "  $($_.DisplayName): $($_.Direction), $($_.Action), $($what.Protocol) port $($what.LocalPort), from $($where.RemoteAddress), profile $($_.Profile), for $($who.Program)"
}
'This window closes in twenty seconds.'
Start-Sleep -Seconds 20
