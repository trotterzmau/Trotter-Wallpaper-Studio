@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10+ and enable "Add Python to PATH".
  pause
  exit /b 1
)
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --clean --windowed --onefile --collect-all comtypes --icon app_icon.ico --name "Trotter Wallpaper Studio" main.py
echo.
echo EXE is in the dist folder.
pause
