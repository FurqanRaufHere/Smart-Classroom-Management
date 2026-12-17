@echo off
REM ====================================================================
REM  Build the Smart Classroom controller into one Windows .exe.
REM  Run this from the project root:  build.bat
REM  Result:  dist\SmartClassroom.exe  (with config.json copied next to it)
REM ====================================================================
cd /d "%~dp0"

echo Building SmartClassroom.exe with PyInstaller...
python -m PyInstaller SmartClassroom.spec --noconfirm --clean
if errorlevel 1 (
    echo.
    echo BUILD FAILED. Is PyInstaller installed?  pip install -r requirements.txt
    exit /b 1
)

REM Put config.json next to the .exe so the controller can read it.
copy /y "controller\config.json" "dist\config.json" >nul

echo.
echo Done. The controller is at:  dist\SmartClassroom.exe
echo Edit dist\config.json for the demo machine (COM port, camera, etc.).
