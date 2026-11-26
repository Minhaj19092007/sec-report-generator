@echo off
title Launch Sample Report Editor
echo =======================================================
echo     Starting Sample Report Editor
echo =======================================================
echo.

cd /d "%~dp0"

echo 1. Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "Event Report Editor - Backend" cmd /k "python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"

echo 2. Starting Vite Frontend on http://localhost:5173 ...
start "Event Report Editor - Frontend" cmd /k "cd /d "%~dp0\frontend" && npm run dev"

echo.
echo Waiting 3 seconds for servers to initialize...
timeout /t 3 /nobreak >nul

echo 3. Opening web browser at http://localhost:8000 ...
start http://localhost:8000

echo.
echo =======================================================
echo   Services successfully started!
echo   - Web UI:           http://localhost:8000
echo   - Backend API Docs: http://127.0.0.1:8000/docs
echo.
echo   To stop all servers, run stop.bat
echo =======================================================
pause
