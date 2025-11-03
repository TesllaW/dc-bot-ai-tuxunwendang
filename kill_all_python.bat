@echo off
chcp 65001 >nul
echo 警告：这将终止所有 Python 进程！
echo.
pause

echo 正在终止所有 Python 进程...
taskkill /F /IM python.exe /T 2>nul

if %errorlevel% == 0 (
    echo 所有 Python 进程已终止
) else (
    echo 没有找到 Python 进程或终止失败
)

pause

