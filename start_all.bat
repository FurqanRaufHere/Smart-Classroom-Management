@echo off
REM ====================================================================
REM  Start the whole Smart Classroom system in three windows:
REM    1. the detection API (python main.py in api\)
REM    2. the controller   (dist\SmartClassroom.exe if built, else python)
REM    3. the Streamlit dashboard (pointed at whichever database #2 writes)
REM  Run this from the project root:  start_all.bat
REM ====================================================================
cd /d "%~dp0"

echo Starting the detection API...
start "Smart Classroom - API" cmd /k "cd /d "%~dp0api" && python main.py"

REM Give the API a few seconds to load the model before the controller calls it.
timeout /t 5 /nobreak >nul

echo Starting the controller...
if exist "%~dp0dist\SmartClassroom.exe" (
    REM The .exe writes its database into dist\logs next to itself.
    start "Smart Classroom - Controller" cmd /k "cd /d "%~dp0dist" && SmartClassroom.exe"
    set "DASH_DB=%~dp0dist\logs\smart_classroom.db"
) else (
    REM Running from source writes to the project-root logs folder.
    start "Smart Classroom - Controller" cmd /k "cd /d "%~dp0controller" && python main.py"
    set "DASH_DB=%~dp0logs\smart_classroom.db"
)

echo Starting the dashboard...
start "Smart Classroom - Dashboard" cmd /k "cd /d "%~dp0" && set "SMART_CLASSROOM_DB=%DASH_DB%" && streamlit run dashboard\app.py"

echo.
echo Three windows should now be open. Close any window to stop that part.
