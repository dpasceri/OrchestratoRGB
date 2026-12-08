# How heavy a set of programs is on this PC: their processor time and their
# memory, read once a second for as long as asked, with the middle value and
# the highest of each at the end.
#
#   powershell -ExecutionPolicy Bypass -File tools\windows\program-load.ps1 -Seconds 300 -Out C:\somewhere\rest.csv
#
# -Match is a pattern for the programs to watch, tried on each program's name
# and on its path. As it stands it finds Corsair's. -Line, when given, is a
# second pattern a program's command line must also fit: `-Match python -Line
# hub_drive` watches the Python that runs that one script and no other. -Out
# keeps every reading as a CSV file; without it only the summary is printed.
#
# What the numbers are:
#   processor  the program's own processor time (kernel and user) between two
#              readings, as a share of ONE core: 100 is one core fully busy.
#              This PC's count of cores is printed, to turn it into a share of
#              the whole PC.
#   working    the memory the program has in RAM right now (its working set).
#   private    the memory only it can use (its private bytes), in RAM or not.
#
# Programs that were running at the start are read from Windows' own table of
# processes (Win32_Process) once a second: no install, no administrator, and
# services are seen as well as programs.
#
# A program that starts later and may be gone again within the second (iCUE
# was found starting a helper nine times a second, each one crashing) is
# caught another way: twenty times a second the list of processes is looked
# through for new ones, each new one is held open, and when it ends its whole
# processor time is read and counted in the second it ended in. One that
# lives less than a twentieth of a second can be missed, so that row is "at
# least". No memory is given for these.
#
# Not seen by either way: work done inside a driver.

param(
    [int]$Seconds = 300,
    [double]$Every = 1.0,
    [double]$Fast = 0.05,
    [string]$Match = 'corsair|icue',
    [string]$Line = '',
    [string]$Out = ''
)

$ErrorActionPreference = 'Stop'
$cores = [Environment]::ProcessorCount

function Find-Programs {
    Get-CimInstance Win32_Process -Property ProcessId, Name, ExecutablePath, CommandLine |
        Where-Object { $_.Name -match $Match -or ($_.ExecutablePath -and $_.ExecutablePath -match $Match) } |
        Where-Object { -not $Line -or ($_.CommandLine -and $_.CommandLine -match $Line) }
}

function Middle([double[]]$values) {
    if (-not $values -or $values.Count -eq 0) { return [double]::NaN }
    $sorted = @($values | Sort-Object)
    $n = $sorted.Count
    if ($n % 2) { return [double]$sorted[($n - 1) / 2] }
    return ([double]$sorted[$n / 2 - 1] + [double]$sorted[$n / 2]) / 2
}

$known = New-Object 'System.Collections.Generic.HashSet[int]'      # read once a second
$names = New-Object 'System.Collections.Generic.HashSet[string]'   # names to look for among new processes
$held = @{}                                                        # pid -> a new process held open
$short = @{ cpu = 0.0; ended = 0; started = 0; unsure = 0 }        # since the last one-second reading
$shortNames = @{}

function Learn($found) {
    foreach ($row in $found) {
        $id = [int]$row.ProcessId
        if (-not $held.ContainsKey($id)) { [void]$known.Add($id) }
        [void]$names.Add(($row.Name -replace '\.exe$', ''))
    }
}

function Watch-New {
    foreach ($p in [Diagnostics.Process]::GetProcesses()) {
        $keep = $false
        if ($names.Contains($p.ProcessName) -and -not $known.Contains($p.Id) -and -not $held.ContainsKey($p.Id)) {
            try {
                $null = $p.Handle                                   # held open: its times can be read after it ends
                $ours = $p.ProcessName -match $Match
                if (-not $ours) {
                    try { $ours = $p.MainModule.FileName -match $Match } catch { $short.unsure++ }
                }
                if ($ours -and $Line) {                 # -Line holds for a program that comes later, too
                    $told = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)" -Property CommandLine).CommandLine
                    $ours = [bool]($told -and $told -match $Line)
                }
                if ($ours) {
                    $held[$p.Id] = @{ p = $p; name = $p.ProcessName }
                    $short.started++
                    $keep = $true
                }
            } catch { }
        }
        if (-not $keep) { $p.Dispose() }
    }
    foreach ($id in @($held.Keys)) {
        $entry = $held[$id]
        $gone = $false
        try { $gone = $entry.p.HasExited } catch { $gone = $true }
        if ($gone) {
            try {
                $short.cpu += $entry.p.TotalProcessorTime.TotalSeconds
                $short.ended++
                $shortNames[$entry.name] = 1 + [int]$shortNames[$entry.name]
            } catch { $short.unsure++ }
            $entry.p.Dispose()
            $held.Remove($id)
        }
    }
}

$first = @(Find-Programs)
if ($first.Count -eq 0) { Write-Output "No running program matches '$Match'."; exit 1 }
Learn $first

$clock = [Diagnostics.Stopwatch]::StartNew()
$before = @{}          # pid -> processor time so far (100 ns units), and when it was read
$readings = New-Object System.Collections.Generic.List[object]
$totals = New-Object System.Collections.Generic.List[object]
$ticks = [int][math]::Ceiling($Seconds / $Every)
$lastTick = 0.0
$startedInAll = 0; $endedInAll = 0; $shortCpuInAll = 0.0

for ($tick = 0; $tick -le $ticks; $tick++) {
    $due = $tick * $Every
    while ($clock.Elapsed.TotalSeconds -lt $due) {
        Watch-New
        $left = $due - $clock.Elapsed.TotalSeconds
        if ($left -gt 0) { Start-Sleep -Milliseconds ([int]([math]::Min($left, $Fast) * 1000)) }
    }
    Watch-New

    if ($tick -gt 0 -and $tick % 10 -eq 0) { Learn @(Find-Programs) }   # a lasting program may have started
    $now = $clock.Elapsed.TotalSeconds
    $rows = @()
    if ($known.Count -gt 0) {
        $filter = (@($known) | ForEach-Object { "ProcessId=$_" }) -join ' OR '
        $rows = @(Get-CimInstance Win32_Process -Filter $filter -Property ProcessId, Name, KernelModeTime, UserModeTime, WorkingSetSize, PrivatePageCount)
    }

    $sumCpu = 0.0; $sumWorking = 0.0; $sumPrivate = 0.0; $counted = 0
    foreach ($row in $rows) {
        $id = [int]$row.ProcessId
        $spent = [double]$row.KernelModeTime + [double]$row.UserModeTime
        $working = [double]$row.WorkingSetSize / 1MB
        $private = [double]$row.PrivatePageCount / 1MB
        $sumWorking += $working; $sumPrivate += $private
        if ($before.ContainsKey($id)) {
            $gap = $now - $before[$id].at
            if ($gap -gt 0) {
                $cpu = ($spent - $before[$id].spent) / 1e7 / $gap * 100
                $sumCpu += $cpu; $counted++
                $readings.Add([pscustomobject]@{ t = [math]::Round($now, 3); pid = $id; name = $row.Name
                    cpu = [math]::Round($cpu, 3); working_mb = [math]::Round($working, 2); private_mb = [math]::Round($private, 2) })
            }
        }
        $before[$id] = @{ spent = $spent; at = $now }
    }
    if ($counted -gt 0) {
        $gap = $now - $lastTick
        $shortShare = if ($gap -gt 0) { $short.cpu / $gap * 100 } else { 0.0 }
        $readings.Add([pscustomobject]@{ t = [math]::Round($now, 3); pid = 0; name = '(short-lived)'
            cpu = [math]::Round($shortShare, 3); working_mb = ''; private_mb = '' })
        $totals.Add([pscustomobject]@{ t = [math]::Round($now, 3); lasting = $sumCpu; short = $shortShare; cpu = $sumCpu + $shortShare
            working_mb = $sumWorking; private_mb = $sumPrivate; started = $short.started })
    }
    $startedInAll += $short.started; $endedInAll += $short.ended; $shortCpuInAll += $short.cpu
    $short.cpu = 0.0; $short.started = 0; $short.ended = 0
    $lastTick = $now
}
$watched = $clock.Elapsed.TotalSeconds
foreach ($id in @($held.Keys)) { $held[$id].p.Dispose() }

if ($Out) {
    $readings | Export-Csv -Path $Out -NoTypeInformation -Encoding UTF8
}

"Watched for {0:N0} s, one reading every {1} s, {2} readings of the whole set. Cores on this PC: {3}." -f $watched, $Every, $totals.Count, $cores
"Processor is a share of one core (100 = one core fully busy). Memory is in MB."
""
$summary = foreach ($group in ($readings | Where-Object { $_.pid -ne 0 } | Group-Object pid, name)) {
    $rows = $group.Group
    [pscustomobject]@{
        program = $rows[0].name; pid = $rows[0].pid; readings = $rows.Count
        cpu_middle = [math]::Round((Middle ([double[]]$rows.cpu)), 2)
        cpu_highest = [math]::Round(($rows.cpu | Measure-Object -Maximum).Maximum, 2)
        working_middle = [math]::Round((Middle ([double[]]$rows.working_mb)), 1)
        working_highest = [math]::Round(($rows.working_mb | Measure-Object -Maximum).Maximum, 1)
        private_middle = [math]::Round((Middle ([double[]]$rows.private_mb)), 1)
        private_highest = [math]::Round(($rows.private_mb | Measure-Object -Maximum).Maximum, 1)
    }
}
$shortRow = [pscustomobject]@{
    program = '(short-lived, at least)'; pid = ''; readings = $totals.Count
    cpu_middle = [math]::Round((Middle ([double[]]$totals.short)), 2)
    cpu_highest = [math]::Round(($totals.short | Measure-Object -Maximum).Maximum, 2)
    working_middle = ''; working_highest = ''; private_middle = ''; private_highest = ''
}
$all = [pscustomobject]@{
    program = 'ALL TOGETHER'; pid = ''; readings = $totals.Count
    cpu_middle = [math]::Round((Middle ([double[]]$totals.cpu)), 2)
    cpu_highest = [math]::Round(($totals.cpu | Measure-Object -Maximum).Maximum, 2)
    working_middle = [math]::Round((Middle ([double[]]$totals.working_mb)), 1)
    working_highest = [math]::Round(($totals.working_mb | Measure-Object -Maximum).Maximum, 1)
    private_middle = [math]::Round((Middle ([double[]]$totals.private_mb)), 1)
    private_highest = [math]::Round(($totals.private_mb | Measure-Object -Maximum).Maximum, 1)
}
@($summary | Sort-Object cpu_middle -Descending) + $shortRow + $all | Format-Table -AutoSize | Out-String -Width 200
"Short-lived programs: {0} started and {1} ended while watching ({2:N1} started a second); their processor time adds up to {3:N1} s, a mean of {4:N2} of one core. Not checked: {5}." -f $startedInAll, $endedInAll, ($startedInAll / $watched), $shortCpuInAll, ($shortCpuInAll / $watched * 100), $short.unsure
if ($shortNames.Count) { "Their names: " + (($shortNames.GetEnumerator() | ForEach-Object { "$($_.Key) x $($_.Value)" }) -join ', ') }
if ($Out) { "Every reading is in $Out" }
