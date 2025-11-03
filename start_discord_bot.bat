@echo off
chcp 65001 >nul
echo ========================================
echo 启动 Plonkit Discord Bot...
echo ========================================
echo.

:: 先停止所有正在运行的 Discord Bot 进程
echo [1/3] 检查并停止旧的 Bot 进程...
for /f "tokens=2" %%i in ('wmic process where "CommandLine like '%%discord_bot.py%%'" get ProcessId /format:csv ^| findstr /R "[0-9]"') do (
    echo    - 找到旧进程 PID: %%i，正在终止...
    taskkill /F /PID %%i >nul 2>&1
)

timeout /t 2 /nobreak >nul
echo    - 清理完成
echo.

:: 等待进程完全关闭
echo [2/3] 等待进程完全关闭...
timeout /t 1 /nobreak >nul
echo.

:: 启动新的 Bot
echo [3/3] 启动新的 Discord Bot...
echo.
python discord_bot.py

echo.
echo Bot 已退出
pause
