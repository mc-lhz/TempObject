# monitor_process.ps1 - 监控目标进程启动、窗口创建、DLL 加载
param([string]$ProcessName = "HiteAddIn")

Write-Host "开始监控进程: $ProcessName" -ForegroundColor Cyan

while($true) {
    $procs = Get-Process -Name $ProcessName -ErrorAction SilentlyContinue
    if($procs) {
        foreach($p in $procs) {
            Write-Host ("[{0}] 进程已启动: {1} PID={2} 路径={3}" -f (Get-Date -Format "HH:mm:ss.fff"), $p.ProcessName, $p.Id, $p.Path) -ForegroundColor Green
        }
        break
    }
    Start-Sleep -Milliseconds 500
}

Write-Host "监控结束，进程已找到。" -ForegroundColor Green
