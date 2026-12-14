param(
    [string]$SampleDir = "F:\Reverse\reverse\pen\samples\HiteWPSHelper\HiteWPSHelper_V8.3.3.20221130",
    [string]$StageDir = "F:\Reverse\reverse\pen\stage2",
    [int]$ScreenStatus = 1
)

$ErrorActionPreference = "Stop"
$fakeWps = Join-Path $StageDir "fake_wps\wpp.exe"
$fakeServer = Join-Path $StageDir "fake_server\FakeVstoServer.exe"
$proxy = Join-Path $StageDir "proxy\StaticToolbarProxy.exe"
$hiteAddIn = Join-Path $SampleDir "HiteAddIn.exe"

foreach ($p in @($fakeWps, $fakeServer, $proxy, $hiteAddIn)) {
    if (-not (Test-Path $p)) { throw "Missing file: $p" }
}

# Clean previous fixture processes only.
Get-Process -Name HiteAddIn,wpp,FakeVstoServer,StaticToolbarProxy -ErrorAction SilentlyContinue | Stop-Process -Force

$runtimeTemp = Join-Path $StageDir "runtime_launcher"
New-Item -ItemType Directory -Path $runtimeTemp -Force | Out-Null

$oldTemp = $env:TEMP
$oldTmp = $env:TMP
try {
    $env:TEMP = $runtimeTemp
    $env:TMP = $runtimeTemp

    $wppProc = Start-Process -FilePath $fakeWps -WorkingDirectory (Split-Path $fakeWps) -PassThru
    $serverProc = Start-Process -FilePath $fakeServer -ArgumentList "$ScreenStatus" -WorkingDirectory (Split-Path $fakeServer) -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 2
    $hiteProc = Start-Process -FilePath $hiteAddIn -WorkingDirectory $SampleDir -PassThru
}
finally {
    $env:TEMP = $oldTemp
    $env:TMP = $oldTmp
}

Start-Sleep -Seconds 9
$proxyProc = Start-Process -FilePath $proxy -ArgumentList "--pid $($hiteProc.Id) --side right" -PassThru
Start-Sleep -Seconds 2

$info = [ordered]@{
    HiteAddInPid = $hiteProc.Id
    FakeWpsPid = $wppProc.Id
    FakeVstoServerPid = $serverProc.Id
    ToolbarProxyPid = $proxyProc.Id
    ScreenStatus = $ScreenStatus
    RuntimeTemp = $runtimeTemp
}
$info | ConvertTo-Json | Set-Content -Path (Join-Path $StageDir "launch_pids.json") -Encoding UTF8
$info | Format-List
