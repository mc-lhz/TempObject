@echo off
setlocal

set ROOT=%~dp0
set CSC=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe
set GXX=g++

if not exist "%ROOT%fake_wps" mkdir "%ROOT%fake_wps"
if not exist "%ROOT%fake_server" mkdir "%ROOT%fake_server"
if not exist "%ROOT%proxy" mkdir "%ROOT%proxy"

powershell -NoProfile -Command "Get-Process -Name HiteAddIn,wpp,FakeVstoServer,StaticToolbarProxy -ErrorAction SilentlyContinue | Stop-Process -Force"

echo [1/3] Build fake WPS window...
%GXX% -m32 -O2 -mwindows -o "%ROOT%fake_wps\wpp.exe" "%ROOT%fake_wps\fake_wps.cpp" -static -s
if errorlevel 1 goto :fail

echo [2/3] Build fake VSTO server...
"%CSC%" /target:winexe /out:"%ROOT%fake_server\FakeVstoServer.exe" /platform:x86 /reference:System.dll "%ROOT%fake_server\FakeVstoServer.cs"
if errorlevel 1 goto :fail

echo [3/3] Build original toolbar proxy...
"%CSC%" /target:winexe /out:"%ROOT%proxy\StaticToolbarProxy.exe" /platform:x86 /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll "%ROOT%proxy\StaticToolbarProxy.cs"
if errorlevel 1 goto :fail

echo Build completed.
endlocal
exit /b 0

:fail
echo Build failed.
endlocal
exit /b 1
