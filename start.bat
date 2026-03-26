@echo off
echo Starting KolkataRail System...
echo.

:: Activate virtualenv
call d:\2026\KR@\kolkataRail\Scripts\activate.bat

:: Start NirbhayaSathi backend (port 8001)
echo [1/3] Starting NirbhayaSathi on port 8001...
start "NirbhayaSathi" cmd /k "cd /d D:\2026\KR@\NirbhayaSathi && uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

:: Wait 2 seconds
timeout /t 2 /nobreak >nul

:: Start crowdIntelligence backend (port 8000)
echo [2/3] Starting CrowdIntelligence on port 8000...
start "CrowdIntelligence" cmd /k "cd /d D:\2026\KR@\crowdIntelligence && uvicorn main:app --host 0.0.0.0 --port 8000 --reload"

:: Wait 2 seconds
timeout /t 2 /nobreak >nul

:: Start root portal (port 5000)
echo [3/3] Starting Root Portal on port 5000...
start "KolkataRail Portal" cmd /k "cd /d D:\2026\KR@ && uvicorn main:app --host 0.0.0.0 --port 5000 --reload"

echo.
echo ====================================
echo All servers started!
echo Open on phone: http://172.16.60.46:5000/portal.html
echo Open on PC:    http://localhost:5000/portal.html
echo ====================================
pause