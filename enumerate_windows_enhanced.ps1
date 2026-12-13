# enumerate_windows_enhanced.ps1 - 增强版 WPS 放映窗口枚举
# 用于动态复现阶段：安装 WPS 后运行，抓取放映窗口类名/标题/HWND/进程名
param([string[]]$ProcessNames = @("wpp", "wps", "et", "powerpnt"))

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
    public static extern bool IsZoomed(IntPtr hWnd);

    [DllImport("user32.dll", SetLastError=true)]
    public static extern bool IsIconic(IntPtr hWnd);
}

$results = New-Object System.Collections.Generic.List[object]

$callback = {
    param($hWnd, $lParam)
    $pid = 0
    [void][Win32]::GetWindowThreadProcessId($hWnd, [ref]$pid)
    if ($pid -eq 0) { return $true }

    try {
        $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
        $procName = if ($proc) { $proc.ProcessName } else { "UNKNOWN($pid)" }
    } catch {
        $procName = "UNKNOWN($pid)"
    }

    $cls = New-Object System.Text.StringBuilder 256
    $txt = New-Object System.Text.StringBuilder 512
    [Win32]::GetClassName($hWnd, $cls, 256) | Out-Null
    [Win32]::GetWindowText($hWnd, $txt, 512) | Out-Null
    $visible = [Win32]::IsWindowVisible($hWnd)
    $parent = [Win32]::GetParent($hWnd)
    $zoomed = [Win32]::IsZoomed($hWnd)
    $iconic = [Win32]::IsIconic($hWnd)

    $className = $cls.ToString()
    $windowTitle = $txt.ToString()

    # 匹配 WPS 相关窗口
    $isWps = ($procName -like "*wpp*" -or $procName -like "*wps*" -or $procName -like "*et*" -or
              $className -like "*Hite*" -or $className -like "*PPT*" -or
              $windowTitle -like "*WPS*" -or $windowTitle -like "*演示*" -or $windowTitle -like "*SlideShow*")

    if ($visible -or $windowTitle.Length -gt 0) {
        if ($isWps -or $ProcessNames.Contains($procName)) {
            $entry = [ordered]@{
                HWND = "0x{0:X8}" -f $hWnd.ToInt64()
                ClassName = $className
                Title = $windowTitle
                ProcessName = $procName
                PID = $pid
                Visible = $visible
                Zoomed = $zoomed
                Iconic = $iconic
                Parent = "0x{0:X8}" -f $parent.ToInt64()
            }
            $results.Add($entry)
            Write-Host ("  HWND={0} 类={1} 标题='{2}' 进程={3} PID={4} 可见={5} 最大化={6} 最小化={7} 父=0x{8:X8}" -f
                $entry.HWND, $entry.ClassName, $entry.Title, $entry.ProcessName, $entry.PID,
                $entry.Visible, $entry.Zoomed, $entry.Iconic, $entry.Parent) -ForegroundColor Yellow
        }
    }
    return $true
}

foreach ($pn in $ProcessNames) {
    $procs = Get-Process -Name $pn -ErrorAction SilentlyContinue
    if (-not $procs) { continue }

    foreach ($p in $procs) {
        Write-Host "`n=== 进程: $($p.ProcessName) PID=$($p.Id) 路径=$($p.Path) ===" -ForegroundColor Cyan
        $found = $false
        [Win32]::EnumWindows($callback, [IntPtr]::Zero) | Out-Null
    }
}

if ($results.Count -eq 0) {
    Write-Host "未找到匹配的 WPS 窗口。" -ForegroundColor DarkGray
}

# 导出结果
$outFile = "C:\Users\admin\AppData\Local\Temp\reverse\pen\wps_windows_enumerate.txt"
$results | ConvertTo-Json -Depth 3 | Out-File -FilePath $outFile -Encoding utf8
Write-Host "`n结果已导出: $outFile" -ForegroundColor Green
