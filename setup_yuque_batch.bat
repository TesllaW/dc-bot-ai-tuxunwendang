@echo off
chcp 65001 >nul
echo 正在安装批量处理语雀数据所需的依赖...
echo.

pip install selenium webdriver-manager

echo.
echo 安装完成！
echo.
echo 使用方法：
echo   1. 编辑 yuque_urls.txt 或 yuque_urls.json，添加所有要处理的国家URL
echo   2. 运行: python batch_yuque_scraper.py --urls-file yuque_urls.txt
echo.

pause

