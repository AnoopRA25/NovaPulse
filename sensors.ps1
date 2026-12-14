[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'SilentlyContinue'
$pc = Get-CimInstance Win32_ComputerSystem
$gpu = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
$packs = @(Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData | ForEach-Object {
    $id = $_.InstanceName
    $full = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity | Where-Object InstanceName -eq $id
    $cycle = Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount | Where-Object InstanceName -eq $id
    @{design=$_.DesignedCapacity;full=$full.FullChargedCapacity;cycles=$cycle.CycleCount}
})
$info = @{model="$($pc.Manufacturer) $($pc.Model)";gpu=$gpu;packs=$packs}
$info | ConvertTo-Json -Compress -Depth 5
$parentId = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
while ($parentId -and (Get-Process -Id $parentId)) {
    $engines = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Where-Object UtilizationPercentage -gt 0
    $peak = $null
    if ($engines) {
        $totals = $engines | Group-Object { $_.Name -replace '^pid_\d+_', '' } | ForEach-Object { ($_.Group | Measure-Object UtilizationPercentage -Sum).Sum }
        $peak = [math]::Min(100.0,[double](($totals | Measure-Object -Maximum).Maximum))
    } elseif (Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Select-Object -First 1) { $peak=0 }
    $readings = @(Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor)
    $thermal = @($readings | Where-Object { $_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU Package|GPU Core|CPU Core|Tctl|SSD|Drive|Composite|Temperature|CCD' } | ForEach-Object { @{name=$_.Name;value=[math]::Round($_.Value,1)} })
    $fans = @($readings | Where-Object SensorType -eq 'Fan' | ForEach-Object { "$($_.Name)  $([math]::Round($_.Value)) RPM" })
    $power = @($readings | Where-Object { $_.SensorType -eq 'Power' -and $_.Name -match 'CPU Package|GPU Package|GPU Power' } | ForEach-Object { "$($_.Name)  $([math]::Round($_.Value,1)) W" })
    if (!$thermal) {
        $nv = Get-Command nvidia-smi.exe -CommandType Application
        if ($nv -and $nv.Source.StartsWith($env:SystemRoot)) {
            $val = & $nv.Source --query-gpu=temperature.gpu --format=csv,noheader,nounits | Select-Object -First 1
            if ($val -match '^\d+$') { $thermal=@(@{name='NVIDIA GPU';value=[int]$val}) }
        }
    }
    $temps = @($thermal | ForEach-Object { "$($_.name)  $($_.value) C" })
    @{load=$peak;temps=$temps;thermal=$thermal;fans=$fans;power=$power} | ConvertTo-Json -Compress -Depth 5
    Start-Sleep -Seconds 4
}
