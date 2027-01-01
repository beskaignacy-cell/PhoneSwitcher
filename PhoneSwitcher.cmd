@echo off
setlocal
title Phone Switcher for GTA V Enhanced
where py.exe >nul 2>nul
if errorlevel 1 goto python
py -3 -I -B "%~dp0installer\Install.py"
goto done
:python
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python -I -B "%~dp0installer\Install.py"
goto done
:missing
echo Please install Python 3.11 for Windows, including the Python launcher.
:done
pause
endlocal
