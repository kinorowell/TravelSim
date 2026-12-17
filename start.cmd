@echo off
cd /d "%~dp0"
if exist dist\TravelSim.exe (
 start "" "dist\TravelSim.exe"
 exit /b
)
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv || goto fail
.venv\Scripts\python -m pip install -r requirements.txt || goto fail
call npm ci || goto fail
call npm run build || goto fail
.venv\Scripts\python server.py
exit /b
:fail
pause
exit /b 1
