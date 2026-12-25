param(
    [string]$Adb = 'E:\AndroidStudio\platform-tools\adb.exe',
    [string]$Serial = '<device-serial>',
    [int]$MaxRounds = 8
)
$ErrorActionPreference = 'Continue'
$here = 'H:\解锁\Huawei\0_Root'

function Wait-Dev {
    for ($i = 0; $i -lt 25; $i++) {
        $d = & $Adb devices 2>$null
        if ($d -match ([regex]::Escape($Serial) + '\s+device')) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}
function ModuleLoaded {
    $r = & $Adb -s $Serial shell 'grep -q " kernelsu " /proc/modules && echo YES || echo NO' 2>$null
    return (($r -join '') -match 'YES')
}
function RootDaemonOk {
    $r = & $Adb -s $Serial shell '/data/local/tmp/xqsu -c id' 2>$null
    return (($r -join ' ') -match 'uid=0')
}
function LatestSerial {
    $log = ((& $Adb -s $Serial shell 'ls -t /data/local/tmp/v*.log 2>/dev/null | head -1') -join '').Trim()
    if (-not $log) { return '' }
    $s = & $Adb -s $Serial shell "tr -d '\000' < $log | grep -a 'keyring serial' | tail -1" 2>$null
    if (($s -join '') -match 'keyring serial=(\d+)') { return $Matches[1] }
    return ''
}
function RunStage([int]$att) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here 'run_sf.ps1') -Attempts $att -PollsPerAttempt 9 -HitWaitSeconds 8
}

for ($round = 1; $round -le $MaxRounds; $round++) {
    Write-Host "##### round $round"
    if (-not (Wait-Dev)) { Write-Host 'device offline'; break }
    if (ModuleLoaded) { Write-Host 'MODULE LOADED'; break }

    if (-not (RootDaemonOk)) {
        Write-Host 'no root daemon yet: running exploit'
        RunStage 6
        if (-not (Wait-Dev)) { continue }
    }
    $ser = LatestSerial
    Write-Host "keyring serial: $ser"
    if ($ser) {
        Write-Host 'adding cert'
        & $Adb -s $Serial shell "/data/local/tmp/xqsu -c '/data/local/tmp/keyadd $ser'" | Out-Host
    }
    Start-Sleep -Seconds 2
    if (-not (Wait-Dev)) { continue }
    Write-Host 'loading module'
    RunStage 3
    Start-Sleep -Seconds 3
    if (-not (Wait-Dev)) { continue }
    if (ModuleLoaded) { Write-Host 'MODULE LOADED'; break }
    Write-Host 'module not loaded, retrying'
}
& $Adb -s $Serial shell 'head -3 /proc/modules; cat /proc/uptime'
