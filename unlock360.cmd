chcp 65001
@echo off

REM password: ZnVja3htZWR1

reg query "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" > passwordHashBackup.log 2>&1

echo 已备份到passwordHashBackup.log中，是否开始替换？
pause

reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v xstatus /t REG_SZ /d "$2y$10$ESbTSUlMll3eCt2fcNDUfONxv.eO7MSwn2FoMkTbZVZ1GktUCIcyi" /f
reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v tstatus /t REG_SZ /d "$2y$10$ESbTSUlMll3eCt2fcNDUfONxv.eO7MSwn2FoMkTbZVZ1GktUCIcyi" /f
reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v UnPassFix /t REG_DWORD /d 1 /f
reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v QuitPassFix /t REG_DWORD /d 1 /f
reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v UnPassDyn /t REG_DWORD /d 0 /f
reg add "HKLM\SOFTWARE\WOW6432Node\360Safe\360EntSecurity" /v QuitPassDyn /t REG_DWORD /d 0 /f
pause

echo 替换完成。