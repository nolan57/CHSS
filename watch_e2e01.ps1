param([int]$ProcId = 0)
if ($ProcId -eq 0) { Write-Output "usage: watch_e2e01.ps1 -ProcId <pid>"; exit 2 }
Wait-Process -Id $ProcId
$out = "D:\Docs\SS\DSS_project\build_e2e01_gate_out.json"
$done = "D:\Docs\SS\DSS_project\build_e2e01_DONE.txt"
if (Test-Path $out) {
    $j = Get-Content -Raw $out | ConvertFrom-Json
    $gates = ($j.gates.PSObject.Properties | ForEach-Object { "$($_.Name):$($_.Value.ok)" }) -join ", "
    Set-Content -Path $done -Value "verdict=$($j.verdict) | gates=[$gates] | runtime_s=$($j.runtime_s)"
} else {
    Set-Content -Path $done -Value "NO_OUT_JSON (check build_e2e01_run.err)"
}
