@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 icc_plot.py Book2.xlsx
) else (
  python icc_plot.py Book2.xlsx
)

if errorlevel 1 (
  echo.
  echo Failed. Make sure Python + pandas/matplotlib/scipy/openpyxl are installed.
  pause
  exit /b 1
)

echo.
echo Done. PNG files are in this folder.
pause
