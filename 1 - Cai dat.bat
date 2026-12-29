@echo off
cd /d "%~dp0"
set PY=
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set PY=py -3
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set PY=python
if not defined PY (
  echo Chua co Python 3.10 tro len. Cai tu https://www.python.org/downloads/
  echo Nho tick vao o "Add python.exe to PATH", roi chay lai file nay.
  pause
  exit /b 1
)
%PY% -m venv .venv
if errorlevel 1 goto loi
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto loi
echo.
echo CAI DAT XONG. Mo game trong Phone Link roi chay "2 - Kiem tra.bat".
pause
exit /b 0
:loi
echo.
echo CAI DAT BI LOI. Chup man hinh nay de hoi.
pause
exit /b 1
