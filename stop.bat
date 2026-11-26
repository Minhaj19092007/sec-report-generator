@echo off
title Stop Sample Report Editor
echo =======================================================
echo     Stopping Sample Report Editor (Ports 8000 & 5173)
echo =======================================================
echo.

echo 1. Stopping processes on port 8000 (Backend)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Stopping PID %%a...
    taskkill /F /T /PID %%a >nul 2>&1
)

echo 2. Stopping processes on port 5173 (Frontend)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5173 ^| findstr LISTENING') do (
    echo Stopping PID %%a...
    taskkill /F /T /PID %%a >nul 2>&1
)

:: PowerShell fallback
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1

:: Close server terminal windows
taskkill /FI "WINDOWTITLE eq Event Report Editor - Backend*" /F /T >nul 2>&1
taskkill /FI "WINDOWTITLE eq Event Report Editor - Frontend*" /F /T >nul 2>&1
taskkill /FI "WINDOWTITLE eq Backend Server (FastAPI)*" /F /T >nul 2>&1
taskkill /FI "WINDOWTITLE eq Frontend Server (Vite)*" /F /T >nul 2>&1

echo.
echo =======================================================
echo   All servers have been stopped.
echo =======================================================
timeout /t 3 >nul
