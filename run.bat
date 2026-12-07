@echo off
cd /d "%~dp0"
title Shorts Forge
call venv\Scripts\activate
start "" /B ollama serve >nul 2>&1
start "" http://localhost:5000
python app.py
pause
