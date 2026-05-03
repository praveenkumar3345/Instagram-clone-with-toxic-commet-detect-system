@echo off
setlocal

REM Always run relative to this script's folder so the bat works from anywhere.
set "ROOT=%~dp0"
pushd "%ROOT%" >nul

echo Starting Instagram...
echo.
echo Starting Backend Server...
start "Backend Server" cmd /k "cd /d \"%ROOT%server\" && npm run dev"

timeout /t 3 /nobreak > nul

echo Starting Frontend...
start "Frontend" cmd /k "cd /d \"%ROOT%insta-clone\" && npm run dev"

echo.
echo Both servers are starting in separate windows!
echo Backend: http://localhost:3001
echo Frontend: http://localhost:5173

popd >nul
pause
