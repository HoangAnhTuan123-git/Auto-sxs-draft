@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Hay chay "1 - Cai dat.bat" truoc.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -u gather.py --minutes 10 %*
pause
