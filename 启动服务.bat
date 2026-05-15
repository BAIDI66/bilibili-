@echo off
chcp 65001 >nul
title B站评论分析器

echo ====================================
echo   🎬 B站评论分析器 - 正在启动...
echo ====================================
echo.

cd /d "%~dp0"

echo 📦 检查依赖...
pip install -r requirements.txt -q 2>nul

echo.
echo ✅ 服务启动中...
echo ⏳ 浏览器即将自动打开...
echo.

python web_app.py

pause
