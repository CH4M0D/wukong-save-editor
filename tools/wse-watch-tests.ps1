# Wukong Save Editor - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
# Shows how far a test run that writes to a log file has got: percent done, time so far, and a rough time left.
# Background test runs write to .test-logs\gta.txt (upstream's tests) or .test-logs\wse.txt (ours).
# Run in a terminal:  powershell -ExecutionPolicy Bypass -File tools\wse-watch-tests.ps1
#            or:      powershell -ExecutionPolicy Bypass -File tools\wse-watch-tests.ps1 -Log .test-logs\wse.txt
# Stop it with Ctrl+C; it also stops by itself when the run ends.
param([string]$Log = (Join-Path $PSScriptRoot '..\.test-logs\gta.txt'))

function Format-Span($s) { if ($null -eq $s) { return '--:--' }; '{0:00}:{1:00}' -f [math]::Floor($s.TotalMinutes), $s.Seconds }

Write-Host "Watching $Log (Ctrl+C to stop watching; the tests keep running)"
while (-not (Test-Path $Log)) { Write-Host -NoNewline "`rWaiting for a test run to start...   "; Start-Sleep 2 }
while ($true) {
    $text = Get-Content $Log -Raw -ErrorAction SilentlyContinue
    if ($null -eq $text) { $text = '' }
    # the run's first line is "STARTED <unix time>"; older logs fall back to the file's creation time
    if ($text -match 'STARTED (\d+)') { $start = [DateTimeOffset]::FromUnixTimeSeconds([long]$Matches[1]).LocalDateTime }
    else { $start = (Get-Item $Log).CreationTime }
    $m = [regex]::Matches($text, '\[\s*(\d+)%\]')
    $pct = if ($m.Count) { [int]$m[$m.Count - 1].Groups[1].Value } else { 0 }
    $elapsed = (Get-Date) - $start
    $left = if ($pct -gt 0 -and $pct -lt 100) { [timespan]::FromSeconds($elapsed.TotalSeconds * (100 - $pct) / $pct) } else { $null }
    $bar = ('#' * [math]::Floor($pct / 5)).PadRight(20, '.')
    $summary = [regex]::Match($text, '(?m)^[=\s]*(\d+ (failed|passed|error|errors|skipped)[^\r\n]* in [\d.]+s[^\r\n]*)$')
    if ($summary.Success) {
        Write-Host ("`r[{0}] 100%  took {1}          " -f ('#' * 20), (Format-Span $elapsed))
        Write-Host "Finished: $($summary.Groups[1].Value.Trim(' ='))"
        Write-Host 'Claude compares the failures with the known list before saying whether anything broke.'
        break
    }
    Write-Host -NoNewline ("`r[{0}] {1,3}%  running {2}  about {3} left   " -f $bar, $pct, (Format-Span $elapsed), (Format-Span $left))
    Start-Sleep 5
}
