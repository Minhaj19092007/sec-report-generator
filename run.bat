@echo off
title Event Report Editor Manager
cd /d "%~dp0"

:MENU
cls
echo ===================================================
echo           EVENT REPORT EDITOR CONTROLLER
echo ===================================================
echo.
echo   [1] Start Both (Backend + Frontend)
echo   [2] Stop Both  (Port 8000 + Port 5173)
echo   [3] Restart Both
echo   [4] Exit
echo.
echo ===================================================
set /p choice="Enter your choice (1-4): "

if "%choice%"=="1" goto START
if "%choice%"=="2" goto STOP
if "%choice%"=="3" goto RESTART
if "%choice%"=="4" goto EXIT
goto MENU

:START
cls
call "%~dp0start.bat"
goto MENU

:STOP
cls
call "%~dp0stop.bat"
goto MENU

:RESTART
cls
echo Restarting services...
call "%~dp0stop.bat"
timeout /t 2 /nobreak >nul
call "%~dp0start.bat"
goto MENU

:EXIT
exit
