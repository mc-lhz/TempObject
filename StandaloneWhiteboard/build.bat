@echo off
:: StandaloneWhiteboard 构建脚本
:: 使用 csc.exe 编译（适用于 .NET Framework 4.0 环境，无需 Visual Studio）
:: 前提：已安装 .NET Framework 4.0 或更高

set CSC="C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist %CSC% (
    echo 错误: 未找到 csc.exe，请安装 .NET Framework 4.0 开发者包
    pause
    exit /b 1
)

set OUTDIR=.\bin
if not exist %OUTDIR% mkdir %OUTDIR%

echo 正在编译 HiteWhiteBoard.exe...
%CSC% /target:winexe /out:%OUTDIR%\HiteWhiteBoard.exe /platform:x86 /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll WhiteboardApp.cs NativeMethods.cs WpsMonitor.cs OverlayManager.cs StrokeEngine.cs ToolbarManager.cs WhiteboardForm.cs

if %errorlevel% equ 0 (
    echo 编译成功: %OUTDIR%\HiteWhiteBoard.exe
) else (
    echo 编译失败，错误代码: %errorlevel%
    pause
    exit /b %errorlevel%
)

echo 复制所需 DLL 到输出目录...
:: 复制 Qt DLL（如需 Qt 界面，可选）
:: copy "..\samples\HiteWPSHelper\HiteWPSHelper_V8.3.3.20221130\Qt5Core.dll" %OUTDIR%\

echo 构建完成。
pause
