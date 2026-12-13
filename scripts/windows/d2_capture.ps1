<#
.SYNOPSIS
Guided Windows D2 Capture Pilot (Section 7 Parts A, B, C, D) for Mayank's laptop.

.DESCRIPTION
Runs timed 5-minute capture sessions with explicit interface selection, snaplen=80,
own-host BPF capture filter, 1-second Get-NetTCPConnection/Get-NetUDPEndpoint process logging,
and automated UTC start/stop metadata matching harp_qos.d2_pipeline.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InterfaceName,
    [string]$OutRoot = "$env:TEMP\harp_d2_sessions",
    [int]$DurationSec = 300,
    [switch]$IncludeUnseen,
    [string[]]$Sessions = @()
)

$ErrorActionPreference = "Stop"

# Re-use preflight gate first so we never capture the wrong adapter
$preflightScript = Join-Path $PSScriptRoot "d2_preflight.ps1"
& $preflightScript -InterfaceName $InterfaceName -OutRoot $OutRoot
if ($LASTEXITCODE -ne 0) {
    Write-Error "Preflight failed; refusing to start capture."
    exit 1
}

$dumpcap = (Get-Command dumpcap.exe -ErrorAction SilentlyContinue).Source
if (-not $dumpcap) { $dumpcap = "C:\Program Files\Wireshark\dumpcap.exe" }

$ad = Get-NetAdapter -Name $InterfaceName
$localIps = @(Get-NetIPAddress -InterfaceIndex $ad.ifIndex -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '169.254.*' -and $_.IPAddress -notlike 'fe80:*' -and $_.IPAddress -ne '127.0.0.1' -and $_.IPAddress -ne '::1' } |
    Select-Object -ExpandProperty IPAddress)
$hostFilter = ($localIps | ForEach-Object { "host $_" }) -join " or "

$plan = @(
    @{ id="S1"; kind="single"; label="INTERACTIVE_REALTIME"; open="Chrome (Google Meet active call with camera + mic ON)"; close="Firefox/Edge YouTube, curl.exe downloads, OS updates"; act="Talk + stream video actively in Chrome Meet for the full interval."; allowed=@("chrome") },
    @{ id="S2"; kind="single"; label="STREAMING"; open="Firefox or Edge (YouTube locked to 1080p; NOT Chrome)"; close="Chrome/Meet, curl.exe downloads, OS updates"; act="Play a continuous 1080p YouTube video without pausing."; allowed=@("firefox","msedge") },
    @{ id="S3"; kind="single"; label="BULK"; open="Separate PowerShell running curl.exe download (command shown below)"; close="Chrome Meet, Firefox/Edge YouTube, updates"; act="Keep curl.exe downloading continuously until the timer stops."; allowed=@("curl","curl.exe") },
    @{ id="S4"; kind="single"; label="BEST_EFFORT"; open="Ordinary web browsing in Firefox/Edge or Chrome (docs/news tabs) or Windows/Winget update"; close="Meet calls, 1080p video streams, curl downloads"; act="Browse ordinary pages casually (~1 click every 15-20s) or let app updater run."; allowed=@("firefox","msedge","chrome","winget","svchost") },
    @{ id="M1"; kind="mixed"; label="MIXED"; open="Chrome (Google Meet call) AND separate PowerShell curl.exe download TOGETHER"; close="Firefox/Edge YouTube"; act="Keep Meet active while curl.exe downloads continuously for the full interval."; proc_map=@{ "chrome"="INTERACTIVE_REALTIME"; "curl"="BULK"; "curl.exe"="BULK" } },
    @{ id="M2"; kind="mixed"; label="MIXED"; open="Firefox/Edge (YouTube 1080p) AND separate PowerShell curl.exe download TOGETHER"; close="Chrome Meet"; act="Play 1080p YouTube while curl.exe downloads continuously for the full interval."; proc_map=@{ "firefox"="STREAMING"; "msedge"="STREAMING"; "curl"="BULK"; "curl.exe"="BULK" } }
)

if ($IncludeUnseen) {
    $plan += @(
        @{ id="U1"; kind="unseen"; label="UNKNOWN"; open="Unseen video-call app (e.g., Zoom / Teams / Jitsi desktop, NEVER Chrome Meet)"; close="All S1-M2 training apps"; act="Hold a 5-minute call in the unseen app (UNKNOWN holdout evaluation)." },
        @{ id="U2"; kind="unseen"; label="UNKNOWN"; open="Unseen chat / streaming / file-sync app (e.g., Discord / Slack / Syncthing / rclone)"; close="All S1-M2 training apps"; act="Use the unseen app steadily for 5 minutes (UNKNOWN holdout evaluation)." }
    )
}

if ($Sessions.Count -gt 0) {
    $plan = $plan | Where-Object { $Sessions -contains $_.id }
}

foreach ($spec in $plan) {
    $sid = $spec.id
    Write-Host ""
    Write-Host "========================================================================"
    Write-Host "SESSION $sid | Label: $($spec.label) | Duration: $DurationSec sec ($([Math]::Round($DurationSec/60.0,1)) min)"
    Write-Host "  1. OPEN  : $($spec.open)"
    Write-Host "  2. CLOSE : $($spec.close)"
    if ($sid -in @("S3","M1","M2")) {
        Write-Host "  3. DOWNLOAD COMMAND (run in another PowerShell window; ~1 GB test binary):"
        Write-Host '     while ($true) { curl.exe -L -o "$env:TEMP\harp_curl_test.bin" https://ash-speed.hetzner.com/1GB.bin; if ($LASTEXITCODE -ne 0) { break } }'
        Write-Host '     (Temporary safe path; delete "$env:TEMP\harp_curl_test.bin" right after the session stops.)'
    }
    Write-Host "  4. ACTION: $($spec.act)"
    Write-Host "========================================================================"
    Read-Host "[$sid] Verify the app setup above, then press ENTER to START $DurationSec sec capture"

    $stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
    $sessionId = "${sid}_${stamp}"
    $sdir = Join-Path $OutRoot $sessionId
    New-Item -ItemType Directory -Force -Path $sdir | Out-Null

    $pcapPath = Join-Path $sdir "packets.pcapng"
    $socksPath = Join-Path $sdir "sockets_1s.jsonl"
    $metaPath = Join-Path $sdir "session_meta.json"

    $startUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $capProc = Start-Process -FilePath $dumpcap -ArgumentList @("-q", "-i", $InterfaceName, "-s", "80", "-f", $hostFilter, "-w", $pcapPath) -PassThru -WindowStyle Hidden

    try {
        $deadline = (Get-Date).AddSeconds($DurationSec)
        while ((Get-Date) -lt $deadline) {
            $tsUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
            $procMap = @{}
            Get-Process | ForEach-Object { $procMap[$_.Id] = $_.ProcessName }
            $lines = [System.Collections.Generic.List[string]]::new()

            Get-NetTCPConnection -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -gt 0 } | ForEach-Object {
                $pname = $procMap[$_.OwningProcess]
                if ($pname) {
                    $lines.Add((@{
                        ts_utc = $tsUtc; proto = "tcp"; local_ip = $_.LocalAddress; local_port = [int]$_.LocalPort;
                        remote_ip = $_.RemoteAddress; remote_port = [int]$_.RemotePort; process_name = $pname
                    } | ConvertTo-Json -Compress))
                }
            }
            Get-NetUDPEndpoint -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -gt 0 } | ForEach-Object {
                $pname = $procMap[$_.OwningProcess]
                if ($pname) {
                    $lines.Add((@{
                        ts_utc = $tsUtc; proto = "udp"; local_ip = $_.LocalAddress; local_port = [int]$_.LocalPort;
                        remote_ip = "*"; remote_port = 0; process_name = $pname
                    } | ConvertTo-Json -Compress))
                }
            }
            if ($lines.Count -gt 0) {
                [System.IO.File]::AppendAllLines($socksPath, $lines)
            }
            $rem = [Math]::Max(0, [int][Math]::Ceiling(($deadline - (Get-Date)).TotalSeconds))
            Write-Host -NoNewline ("`r[$sid] Capturing... {0,3}s remaining " -f $rem)
            Start-Sleep -Seconds 1
        }
        Write-Host "`r[$sid] 5-minute capture DONE! Stopping dumpcap...            "
    }
    finally {
        if ($capProc -and -not $capProc.HasExited) {
            Stop-Process -Id $capProc.Id -ErrorAction SilentlyContinue
            Wait-Process -Id $capProc.Id -Timeout 5 -ErrorAction SilentlyContinue
        }
    }

    $stopUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $specObj = [ordered]@{ id = $spec.id; kind = $spec.kind; label = $spec.label; duration_s = $DurationSec }
    if ($spec.ContainsKey("allowed")) { $specObj["allowed_procs"] = $spec.allowed }
    if ($spec.ContainsKey("proc_map")) { $specObj["proc_map"] = $spec.proc_map }

    $metaObj = [ordered]@{
        session_id = $sessionId
        iface = $InterfaceName
        local_ips = $localIps
        start_utc = $startUtc
        stop_utc = $stopUtc
        snaplen = 80
        bpf_filter = $hostFilter
        session_spec = $specObj
    }
    ($metaObj | ConvertTo-Json -Depth 5) | Set-Content -Encoding UTF8 -Path $metaPath

    Write-Host "[$sid] STOP your activity now! (If curl.exe ran, press Ctrl+C in that window and delete `$env:TEMP\harp_curl_test.bin)"
    Write-Host "[$sid] Saved temporary capture in: $sdir"
}

Write-Host ""
Write-Host "All Windows sessions finished."
Write-Host "Next: copy '$OutRoot' to the HARP-QoS repo ('.tmp_d2_sessions') and run:"
Write-Host "  PYTHONPATH=src .venv/bin/python scripts/d2_extract_and_eval.py --sessions-dir .tmp_d2_sessions"
exit 0
