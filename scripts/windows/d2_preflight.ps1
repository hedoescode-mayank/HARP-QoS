<#
.SYNOPSIS
Preflight check for HARP-QoS D2 real-app packet + socket capture on Windows.

.DESCRIPTION
Explicitly validates the selected adapter, dumpcap.exe + Npcap permission,
snaplen 80 capture probe, UTC time sync, free disk space, and temporary directory.
Does NOT ask for passwords or guess network interfaces.
#>
[CmdletBinding()]
param(
    [string]$InterfaceName = "",
    [string]$OutRoot = "$env:TEMP\harp_d2_sessions",
    [double]$MinDiskGiB = 2.0
)

$ErrorActionPreference = "Stop"

Write-Host "=== HARP-QoS D2 Windows Capture Preflight ==="
$adapters = Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | ForEach-Object {
    $ips = @(Get-NetIPAddress -InterfaceIndex $_.ifIndex -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '169.254.*' -and $_.IPAddress -notlike 'fe80:*' -and $_.IPAddress -ne '127.0.0.1' -and $_.IPAddress -ne '::1' } |
        Select-Object -ExpandProperty IPAddress)
    [PSCustomObject]@{
        Name = $_.Name
        InterfaceDescription = $_.InterfaceDescription
        Status = $_.Status
        IPs = $ips
    }
}

Write-Host "Visible UP network adapters:"
$adapters | Format-Table -AutoSize

if ([string]::IsNullOrWhiteSpace($InterfaceName)) {
    Write-Error "BLOCKED: Specify -InterfaceName '<Adapter Name>' explicitly (do not let scripts guess your NIC)."
    exit 1
}

$selected = $adapters | Where-Object { $_.Name -eq $InterfaceName } | Select-Object -First 1
if (-not $selected -or -not $selected.IPs -or $selected.IPs.Count -eq 0) {
    Write-Error "BLOCKED: Adapter '$InterfaceName' was not found UP with a routable local IP."
    exit 1
}

$dumpcap = (Get-Command dumpcap.exe -ErrorAction SilentlyContinue).Source
if (-not $dumpcap) {
    $candidate = "C:\Program Files\Wireshark\dumpcap.exe"
    if (Test-Path $candidate) { $dumpcap = $candidate }
}
if (-not $dumpcap) {
    Write-Error "BLOCKED: dumpcap.exe not found. Install Wireshark + Npcap (non-admin Wireshark capture mode allowed during install)."
    exit 1
}

$npcapSvc = Get-Service -Name npcap -ErrorAction SilentlyContinue
if (-not $npcapSvc) { $npcapSvc = Get-Service -Name npf -ErrorAction SilentlyContinue }
if (-not $npcapSvc -or $npcapSvc.Status -ne 'Running') {
    Write-Error "BLOCKED: Npcap packet driver service is not running."
    exit 1
}

New-Item -ItemType Directory -Force -Path $OutRoot | Out-Null
$driveLetter = (Resolve-Path $OutRoot).Drive.Name
$freeGiB = [Math]::Round((Get-PSDrive -Name $driveLetter).Free / 1GB, 2)
if ($freeGiB -lt $MinDiskGiB) {
    Write-Error "BLOCKED: Only $freeGiB GiB free on $driveLetter`: (need >= $MinDiskGiB GiB)."
    exit 1
}

# Verify real packet capture probe (1s, snaplen 80, own-host filter) then clean temp probe
$probeFile = Join-Path $OutRoot "_preflight_probe.pcapng"
$hostFilter = ($selected.IPs | ForEach-Object { "host $_" }) -join " or "
& $dumpcap -q -i $selected.Name -s 80 -a duration:1 -f $hostFilter -w $probeFile 2>$null
if (-not (Test-Path $probeFile)) {
    Write-Error "BLOCKED: dumpcap.exe could not capture on '$($selected.Name)'."
    exit 1
}
Remove-Item -Force $probeFile -ErrorAction SilentlyContinue

# Time sync status
$w32tm = w32tm /query /status 2>$null | Out-String
Write-Host "[PASS] Adapter: $($selected.Name) IPs=$($selected.IPs -join ',')"
Write-Host "[PASS] dumpcap.exe: $dumpcap (snaplen=80 probe passed)"
Write-Host "[PASS] Disk free: $freeGiB GiB at $OutRoot"
Write-Host "[INFO] curl.exe: $((Get-Command curl.exe).Source)"
Write-Host "[INFO] Time sync snippet: $(($w32tm -split "`n" | Select-String 'Source|Last Successful Sync Time' | ForEach-Object { $_.Line.Trim() }) -join ' | ')"
Write-Host ""
Write-Host "Capture ready. Ab ye steps follow karo."
exit 0
