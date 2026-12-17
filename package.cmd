@echo off
cd /d "%~dp0"
.venv\Scripts\pyinstaller --noconfirm --onefile --name TravelSim --collect-submodules uvicorn --add-data "web;web" --add-data "examples/chengdu.json;examples" server.py
