<#
.SYNOPSIS
  SEA-AL00 (nova 5 / Kirin 810 / HarmonyOS 2.0.291) quick temporary root.
  CVE-2023-6241 + late-load SukiSU-Nova (kernelsu_signed_route1_route3.ko
  by default, allow_shell=1).

.DESCRIPTION
  Pushes cl_root / xqsu / kernelsu_signed.ko / cert.der, runs cl_root in the
  background, streams the COMPLETE cl_root log incrementally (dd by byte
  offset; no tail / no Select-Object truncation), polls /proc/modules
  internally for success, then verifies
  /proc/modules, su -c id, allow_shell and ksud. Ends with pause.

.EXAMPLE
  .\get-root.ps1 -Serial <your-device-serial>
  .\get-root.ps1 -Serial <your-device-serial> -Attempts 8
  .\get-root.ps1 -Serial <your-device-serial> -Module root\ksu\modsign\kernelsu_signed.ko
#>

param(
    [string]$Adb = 'E:\AndroidStudio\platform-tools\adb.exe',
    [string]$Serial = '<device-serial>',
    [string]$Module = 'root\ksu\modsign\kernelsu_signed_route1_route3.ko',
    [int]$Attempts = 6,
    [int]$PollSeconds = 5,
    [int]$AttemptSeconds = 180
)

$ErrorActionPreference = 'Continue'
if (-not (Test-Path $Adb)) { $Adb = 'adb' }

$here = $PSScriptRoot
$rootDir = Join-Path $here 'root'
$clRoot = Join-Path $rootDir 'exploit\cl_root'
$xqsu = Join-Path $rootDir 'exploit\xqsu'
if ([System.IO.Path]::IsPathRooted($Module)) { $ko = $Module } else { $ko = Join-Path $here $Module }
$cert = Join-Path $rootDir 'ksu\modsign\cert.der'
$tmp = '/data/local/tmp'

function Wait-Device {
    for ($i = 0; $i -lt 60; $i++) {
        $state = (& $Adb -s $Serial get-state 2>&1) -join ' '
        if ($state -match '^device$') { return $true }
        Start-Sleep -Seconds 2
    }
    return $false
}

function Show-NewLog {
    # Print only the bytes appended since the last call, so the complete log
    # is shown while cl_root is running. No tail / no truncation.
    param(
        [string]$DeviceLog,
        [ref]$Offset
    )
    $sizeText = (& $Adb -s $Serial shell "wc -c < $DeviceLog 2>/dev/null" 2>$null) -join ' '
    $size = 0
    if ($sizeText -match '(\d+)') { $size = [int]$Matches[1] }
    if ($size -gt $Offset.Value) {
        $count = $size - $Offset.Value
        & $Adb -s $Serial shell "dd if=$DeviceLog bs=1 skip=$($Offset.Value) count=$count 2>/dev/null"
        $Offset.Value += $count
    }
}

Write-Host '============================================================'
Write-Host ' SEA-AL00 quick root (CVE-2023-6241 + SukiSU-Nova late-load)'
Write-Host '============================================================'

Write-Host ''
Write-Host '[1] adb devices (full output)'
& $Adb devices

if (-not (Wait-Device)) {
    Write-Host "[-] device $Serial not online"
    pause
    exit 1
}

Write-Host ''
Write-Host '[2] device info (full adb output)'
& $Adb -s $Serial shell 'getprop ro.product.model; getprop ro.build.version.release; getprop ro.build.display.id; cat /proc/version'

Write-Host ''
Write-Host '[3] check kernelsu module (full adb output)'
$mod = & $Adb -s $Serial shell 'grep -a kernelsu /proc/modules'
$mod

if ($mod -match 'kernelsu') {
    if ($mod -notmatch '\bLive\b') {
        Write-Host '[*] kernelsu is present but Loading; waiting up to 30s for Live ...'
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Seconds 1
            $mod = & $Adb -s $Serial shell 'grep -a kernelsu /proc/modules'
            if ($mod -match '\bLive\b') { break }
        }
        $mod
    }
    if ($mod -match '\bLive\b') {
        Write-Host '[+] kernelsu already loaded; skipping exploit'
    } else {
        Write-Host '[-] kernelsu is still Loading; not starting another finit_module (a reboot may be required)'
        pause
        exit 1
    }
} else {
    Write-Host ''
    Write-Host '[4] push files to /data/local/tmp (full adb output)'
    & $Adb -s $Serial push $clRoot "$tmp/cl_root"
    & $Adb -s $Serial push $xqsu "$tmp/xqsu"
    & $Adb -s $Serial push $ko "$tmp/kernelsu_signed.ko"
    & $Adb -s $Serial push $cert "$tmp/cert.der"
    & $Adb -s $Serial shell "chmod 755 $tmp/cl_root $tmp/xqsu"

    $loaded = $false
    for ($attempt = 1; $attempt -le $Attempts; $attempt++) {
        Write-Host ''
        Write-Host "===== attempt $attempt/$Attempts ====="
        if (-not (Wait-Device)) {
            Write-Host '[-] device offline; waiting for reboot/online...'
            Start-Sleep -Seconds 5
            continue
        }

        $log = "$tmp/getroot_$attempt.log"
        Write-Host "[*] ATT=1 $tmp/cl_root > $log 2>&1 &"
        & $Adb -s $Serial shell "rm -f $log; (ATT=1 $tmp/cl_root > $log 2>&1 &)"
        Write-Host "[*] cl_root output (live; waiting for kernelsu Live) ..."

        $deadline = (Get-Date).AddSeconds($AttemptSeconds)
        $offset = 0
        $hit = $false
        while ((Get-Date) -lt $deadline) {
            Start-Sleep -Seconds $PollSeconds
            Show-NewLog -DeviceLog $log -Offset ([ref]$offset)
            $m = & $Adb -s $Serial shell 'grep -a kernelsu /proc/modules' 2>$null
            if ($m -match 'kernelsu.*\bLive\b') { $hit = $true; break }
            $finished = & $Adb -s $Serial shell "grep -qa 'ROOT SHIELD-FREE OK' $log && echo DONE || true" 2>$null
            if ($finished -match 'DONE') {
                Write-Host '    cl_root reached its end but kernelsu is not loaded (cert add_key denied before the SELinux bypass); will retry'
                break
            }
            $state = (& $Adb -s $Serial get-state 2>&1) -join ' '
            if ($state -notmatch '^device$') {
                Write-Host '    device not online; stopping this poll'
                break
            }
        }

        Show-NewLog -DeviceLog $log -Offset ([ref]$offset)

        $mAfter = & $Adb -s $Serial shell 'grep -a kernelsu /proc/modules' 2>$null
        if ($mAfter -match 'kernelsu.*\bLive\b') {
            $hit = $true
        } elseif ($mAfter -match 'kernelsu') {
            Write-Host '[-] kernelsu is present but still Loading; not retrying (a reboot may be required)'
            break
        }

        if ($hit) {
            Write-Host '[+] kernelsu module loaded'
            $loaded = $true
            break
        }
        Write-Host "[-] attempt $attempt did not load kernelsu; retrying (the SELinux bypass applied by this attempt should persist)"
        Wait-Device | Out-Null
    }

    if (-not $loaded) {
        Write-Host '[-] kernelsu was not confirmed after the attempts; see the full log above'
    }
}

Write-Host ''
Write-Host '[5] verify /proc/modules (full adb output)'
& $Adb -s $Serial shell 'cat /proc/modules'

Write-Host ''
Write-Host '[6] verify su -c id (full adb output)'
& $Adb -s $Serial shell 'su -c id'

Write-Host ''
Write-Host '[7] verify allow_shell (full adb output)'
& $Adb -s $Serial shell 'cat /sys/module/kernelsu/parameters/allow_shell'

Write-Host ''
Write-Host '[8] verify ksud / allowlist via su (full adb output)'
& $Adb -s $Serial shell 'su -c "ls -l /data/adb/ksud /data/adb/ksu/.allowlist"'

Write-Host ''
Write-Host '=== done ==='
pause
