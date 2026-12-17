# remote_dynamic_analysis.ps1
# 远程动态分析脚本 — 在 WPS 教育版虚拟机上执行
# 通过 SSH 传输到远程 VM 后运行：
#   ssh -i ~/.ssh/asm_vm admin@192.168.142.129 'powershell -File remote_dynamic_analysis.ps1'
# 或将脚本内容复制到远程 PowerShell 执行

$ErrorActionPreference = "Continue"
$OutputDir = "C:\Users\admin\Desktop\wps_analysis"
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

Write-Host "=== 鸿合 HiteWPSHelper WPS 自动附加失效 — 远程动态分析 ===" -ForegroundColor Cyan
Write-Host "开始时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
Write-Host ""

# -----------------------------------------------------------
# 步骤 1: 系统与进程基线
# -----------------------------------------------------------
Write-Host "--- 步骤 1: 系统与进程基线 ---" -ForegroundColor Yellow
Get-Process | Where-Object { $_.ProcessName -like "*wpp*" -or $_.ProcessName -like "*wps*" -or $_.ProcessName -like "*et*" -or $_.ProcessName -like "*Hite*" } | 
    Select-Object ProcessName, Id, Path, Company, StartTime | Format-Table -AutoSize | Out-File "$OutputDir\01_process_baseline.txt"

Get-NetTCPConnection -State Listen | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess | Format-Table -AutoSize | Out-File "$OutputDir\01_listening_ports.txt"

# -----------------------------------------------------------
# 步骤 2: WPS 放映窗口枚举（Spy++ 替代方案）
# -----------------------------------------------------------
Write-Host "--- 步骤 2: WPS 放映窗口枚举 ---" -ForegroundColor Yellow
& "$PSScriptRoot\enumerate_windows_enhanced.ps1" -ProcessNames @("wpp", "wps", "et", "powerpnt") | Out-File "$OutputDir\02_window_enumeration.txt"

# -----------------------------------------------------------
# 步骤 3: HiteAddIn.exe 运行监控
# -----------------------------------------------------------
Write-Host "--- 步骤 3: HiteAddIn.exe 运行监控 ---" -ForegroundColor Yellow
$hiteProc = Get-Process -Name "HiteAddIn" -ErrorAction SilentlyContinue
if ($hiteProc) {
    Write-Host "HiteAddIn.exe 已运行，PID=$($hiteProc.Id)" -ForegroundColor Green
    $hiteProc | Select-Object ProcessName, Id, Path, StartTime, Company | Format-List | Out-File "$OutputDir\03_hiteaddin_info.txt"
    
    # 检查模块加载
    $hiteProc.Modules | Select-Object ModuleName, FileName, FileVersionInfo | Format-Table -AutoSize | Out-File "$OutputDir\03_hiteaddin_modules.txt"
    
    # 检查打开的端口/连接
    Get-NetTCPConnection -OwningProcess $hiteProc.Id | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State | Format-Table -AutoSize | Out-File "$OutputDir\03_hiteaddin_connections.txt"
} else {
    Write-Host "HiteAddIn.exe 未运行" -ForegroundColor Red
    "HiteAddIn.exe 未运行" | Out-File "$OutputDir\03_hiteaddin_info.txt"
}

# -----------------------------------------------------------
# 步骤 4: 检查日志文件
# -----------------------------------------------------------
Write-Host "--- 步骤 4: 检查日志文件 ---" -ForegroundColor Yellow
$logPaths = @(
    "C:\ProgramData\HiClass\HiteAddInPai\Logs\log.txt",
    "C:\ProgramData\HiClass\HiteWPSHelper\Log\*"
)
foreach ($lp in $logPaths) {
    if (Test-Path $lp) {
        Get-Content $lp -Tail 100 | Out-File "$OutputDir\04_log_$(($lp -replace '[^a-zA-Z0-9]', '_')).txt"
        Write-Host "日志已收集: $lp" -ForegroundColor Green
    } else {
        Write-Host "日志不存在: $lp" -ForegroundColor DarkGray
    }
}

# -----------------------------------------------------------
# 步骤 5: 注册表配置检查
# -----------------------------------------------------------
Write-Host "--- 步骤 5: 注册表配置检查 ---" -ForegroundColor Yellow
$regPaths = @(
    "HKLM:\SOFTWARE\HiClass\HiteLightBoard",
    "HKLM:\SOFTWARE\WOW6432Node\HiClass\HiteLightBoard",
    "HKLM:\SOFTWARE\HiClass\HiteTools"
)
foreach ($rp in $regPaths) {
    if (Test-Path $rp) {
        Get-ItemProperty -Path $rp | Format-List | Out-File "$OutputDir\05_registry_$(($rp -replace '[^a-zA-Z0-9]', '_')).txt"
        Write-Host "注册表已收集: $rp" -ForegroundColor Green
    } else {
        Write-Host "注册表不存在: $rp" -ForegroundColor DarkGray
    }
}

# -----------------------------------------------------------
# 步骤 6: WPS 安装路径确认
# -----------------------------------------------------------
Write-Host "--- 步骤 6: WPS 安装路径确认 ---" -ForegroundColor Yellow
$wpsPaths = @(
    "C:\Program Files (x86)\Kingsoft\WPS Office\",
    "C:\Program Files\Kingsoft\WPS Office\",
    "C:\Users\$env:USERNAME\AppData\Local\Kingsoft\WPS Office\",
    "C:\ksola\"
)
foreach ($wp in $wpsPaths) {
    if (Test-Path $wp) {
        Get-ChildItem $wp -Filter "wpp.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName | Out-File "$OutputDir\06_wps_paths.txt"
        Write-Host "WPS 路径发现: $wp" -ForegroundColor Green
    }
}

# -----------------------------------------------------------
# 步骤 7: 防火墙规则
# -----------------------------------------------------------
Write-Host "--- 步骤 7: 防火墙规则 ---" -ForegroundColor Yellow
netsh advfirewall firewall show rule name=all | Select-String -Pattern "Hite|HiteAddIn|WPS|wpp" | Out-File "$OutputDir\07_firewall_rules.txt"

# -----------------------------------------------------------
# 步骤 8: WPS 放映窗口详细信息（如 HiteAddIn 正在运行）
# -----------------------------------------------------------
Write-Host "--- 步骤 8: WPS 放映窗口详细信息 ---" -ForegroundColor Yellow
Add-Type @"
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

public class Win32 {
    [DllImport("user32.dll", SetLastError=true, CharSet=CharSet.Auto)]
    public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll", CharSet=CharSet.Auto, SetLastError=true)]
    public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll", CharSet=CharSet.Auto, SetLastError=true)]
    public static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);
    [DllImport("user32.dll", SetLastError=true)]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll", SetLastError=true)]
    public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", SetLastError=true)]
    public static extern IntPtr GetParent(IntPtr hWnd);
    [DllImport("user32.dll", SetLastError=true)]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", SetLastError=true)]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
}
[StructLayout(LayoutKind.Sequential)]
public struct RECT { public int Left, Top, Right, Bottom; }

$sb = New-Object System.Text.StringBuilder
[Win32]::EnumWindows({
    param($hWnd, $lParam)
    $pid = 0; [void][Win32]::GetWindowThreadProcessId($hWnd, [ref]$pid)
    try { $p = Get-Process -Id $pid -ErrorAction SilentlyContinue; $pn = if($p){$p.ProcessName}else{"?"} } catch {$pn = "?"}
    $cls = New-Object System.Text.StringBuilder 256; $txt = New-Object System.Text.StringBuilder 512
    [Win32]::GetClassName($hWnd, $cls, 256) | Out-Null; [Win32]::GetWindowText($hWnd, $txt, 512) | Out-Null
    $vis = [Win32]::IsWindowVisible($hWnd)
    $par = [Win32]::GetParent($hWnd)
    if ($vis -or $txt.Length -gt 0) {
        $rect = New-Object RECT; [Win32]::GetWindowRect($hWnd, [ref]$rect) | Out-Null
        Write-Host ("HWND=0x{0:X8} PID={1} Proc={2} Class={3} Title={4} Visible={5} Parent=0x{6:X8} Rect=({7},{8},{9},{10})" -f `
            $hWnd.ToInt64(), $pid, $pn, $cls.ToString(), $txt.ToString(), $vis, $par.ToInt64(), $rect.Left, $rect.Top, $rect.Right, $rect.Bottom)
    }
    return $true
}, [IntPtr]::Zero) | Out-File "$OutputDir\08_all_windows.txt"

Write-Host ""
Write-Host "=== 动态分析完成，输出目录: $OutputDir ===" -ForegroundColor Cyan
Write-Host "结束时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
