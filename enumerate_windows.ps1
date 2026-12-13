# enumerate_windows.ps1 - 枚举 WPS 放映窗口，用于动态复现阶段
param([string]$ProcessName = "wpp")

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
}

$processes = Get-Process -Name $ProcessName -ErrorAction SilentlyContinue
if(-not $processes) { Write-Host "未找到进程: $ProcessName"; exit }

foreach($p in $processes) {
    Write-Host "`n=== 进程: $($p.ProcessName) PID=$($p.Id) ====" -ForegroundColor Cyan
    $found = $false
    $callback = {
        param($hWnd, $lParam)
        $pid = 0
        [void][Win32]::GetWindowThreadProcessId($hWnd, [ref]$pid)
        if($pid -eq $p.Id) {
            $cls = New-Object System.Text.StringBuilder 256
            $txt = New-Object System.Text.StringBuilder 512
            [Win32]::GetClassName($hWnd, $cls, 256) | Out-Null
            [Win32]::GetWindowText($hWnd, $txt, 512) | Out-Null
            $visible = [Win32]::IsWindowVisible($hWnd)
            $parent = [Win32]::GetParent($hWnd)
            if($visible -or $txt.Length -gt 0) {
                Write-Host ("  HWND=0x{0:X8} 类={1} 标题='{2}' 可见={3} 父=0x{4:X8}" -f $hWnd.ToInt64(), $cls.ToString(), $txt.ToString(), $visible, $parent.ToInt64()) -ForegroundColor Yellow
                $found = $true
            }
        }
        return $true
    }
    [Win32]::EnumWindows($callback, [IntPtr]::Zero) | Out-Null
    if(-not $found) { Write-Host "  (无可见窗口)" -ForegroundColor DarkGray }
}
