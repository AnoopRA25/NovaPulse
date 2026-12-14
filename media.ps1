$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$mgrType=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$propsType=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties,Windows.Media.Control,ContentType=WindowsRuntime]
$convert=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1
function AwaitWin($op,$type){
    $task=$convert.MakeGenericMethod($type).Invoke($null,@($op))
    if($task.Wait(3000)){return $task.Result}
}
$manager=AwaitWin ($mgrType::RequestAsync()) $mgrType
$parentId=(Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
while($parentId -and (Get-Process -Id $parentId -ErrorAction SilentlyContinue)){
    $item=@{state='idle'}
    try {
        $s=$manager.GetCurrentSession()
        if($s -and $s.GetPlaybackInfo().PlaybackStatus.ToString() -eq 'Playing'){
            $m=AwaitWin ($s.TryGetMediaPropertiesAsync()) $propsType
            $item=@{state='playing';title=$m.Title;source=$s.SourceAppUserModelId}
        }
    } catch {$item=@{state='unavailable'}}
    $item | ConvertTo-Json -Compress
    Start-Sleep -Seconds 3
}
