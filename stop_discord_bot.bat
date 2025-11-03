@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
echo ========================================
echo 停止 Plonkit Discord Bot
echo ========================================
echo.

set FOUND=0

:: 查找所有运行 discord_bot.py 的 Python 进程
echo [查找] 正在查找 Discord Bot 进程...
for /f "tokens=2 delims=," %%i in ('wmic process where "CommandLine like '%%discord_bot.py%%'" get ProcessId /format:csv ^| findstr /R "^[0-9]"') do (
    set PID=%%i
    set PID=!PID:"=!
    echo [找到] Discord Bot 进程 PID: !PID!
    taskkill /F /PID !PID! >nul 2>&1
    if !errorlevel! == 0 (
        echo [成功] 进程 !PID! 已终止
    ) else (
        echo [失败] 无法终止进程 !PID!
    )
    set FOUND=1
)

if !FOUND! == 0 (
    echo [信息] 没有找到运行中的 Discord Bot 进程
) else (
    echo.
    echo [等待] 等待进程完全关闭...
    timeout /t 2 /nobreak >nul
    echo [完成] 所有 Discord Bot 进程已停止
)

echo.
echo [检查] 再次检查是否有残留进程...
for /f "tokens=2 delims=," %%i in ('wmic process where "CommandLine like '%%discord_bot.py%%'" get ProcessId /format:csv ^| findstr /R "^[0-9]"') do (
    set PID=%%i
    set PID=!PID:"=!
    echo [警告] 仍有残留进程 PID: !PID!
)

echo.
echo ========================================
pause
