@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem 优先启动已打包的 EXE（免 Python 环境、带控制窗口）
if exist "%~dp0dist\SxjStudyConsole.exe" (
  start "" "%~dp0dist\SxjStudyConsole.exe"
  exit /b 0
)
title 安全培训 · 学习控制台
echo.
echo   未找到 dist\SxjStudyConsole.exe，改用 Python 源码启动...
echo   如浏览器没有自动打开，请访问 http://127.0.0.1:8787/
echo.
python -u sxj_gui.py
if errorlevel 1 pause
