param(
    [string]$Adb = 'E:\AndroidStudio\platform-tools\adb.exe',
    [string]$Serial = '<device-serial>',
    [int]$FirstAttempts = 6,
    [int]$LoadAttempts = 4
)
$ErrorActionPreference = 'Continue'
$here = 'H:\解锁\Huawei\0_Root'

function Wait-Dev {
    for ($i = 0; $i -lt 20; $i++) {
        $d = & $Adb devices 2>$null
        if ($d -match ([regex]::Escape($Serial) + '\s+device')) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

Write-Host '### stage 1: exploit for root daemon + keyring serial'
if (-not (Wait-Dev)) { Write-Host 'device offline'; exit 1 }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here 'run_sf.ps1') -Attempts $FirstAttempts -PollsPerAttempt 9 -HitWaitSeconds 10
if ($LASTEXITCODE -ne 0) { Write-Host 'stage1 failed'; exit 1 }

$log = (& $Adb -s $Serial shell 'ls -t /data/local/tmp/v*.log | head -1') -join ''
$log = $log.Trim()
Write-Host "latest log: $log"
$serOut = (& $Adb -s $Serial shell "tr -d '\000' < $log | grep -a 'keyring serial' | tail -1") -join ''
Write-Host $serOut
if ($serOut -notmatch 'keyring serial=(\d+)') { Write-Host 'no keyring serial'; exit 1 }
$ser = $Matches[1]
Start-Sleep -Seconds 2
Write-Host "### stage 2: keyadd cert to ring $ser"
$r = & $Adb -s $Serial shell "/data/local/tmp/xqsu -c '/data/local/tmp/keyadd $ser'"
Write-Host $r

Write-Host '### stage 3: exploit to load signed kernelsu module'
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here 'run_sf.ps1') -Attempts $LoadAttempts -PollsPerAttempt 9 -HitWaitSeconds 6

Start-Sleep -Seconds 3
Write-Host '### stage 4: module state'
& $Adb -s $Serial shell 'head -3 /proc/modules; cat /proc/uptime'

