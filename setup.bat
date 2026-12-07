@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Shorts Forge - Automatic Setup
echo ============================================
echo   Shorts Forge - Automatic Setup
echo ============================================
set NEEDRESTART=0

echo.
echo [1/7] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo Python not found. Installing...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  set NEEDRESTART=1
) else ( echo Python OK )

echo.
echo [2/7] Checking FFmpeg...
ffmpeg -version >nul 2>&1
if errorlevel 1 (
  echo FFmpeg not found. Installing...
  winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
  set NEEDRESTART=1
) else ( echo FFmpeg OK )

echo.
echo [3/7] Checking Ollama...
ollama --version >nul 2>&1
if errorlevel 1 (
  echo Ollama not found. Installing...
  winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
  set NEEDRESTART=1
) else ( echo Ollama OK )

if "%NEEDRESTART%"=="1" (
  echo.
  echo ============================================
  echo  Some programs were just installed.
  echo  CLOSE THIS WINDOW and double-click setup.bat AGAIN.
  echo ============================================
  pause
  exit /b
)

echo.
echo [4/7] Creating virtual environment and installing packages...
if not exist venv ( python -m venv venv )
call venv\Scripts\activate
python -m pip install --upgrade pip >nul
pip install -r requirements.txt
pip install piper-tts

echo.
echo [5/7] Downloading Piper voice...
if not exist piper_voices mkdir piper_voices
if not exist piper_voices\en_US-lessac-medium.onnx (
  python -m piper.download_voices en_US-lessac-medium --data-dir piper_voices
)
if not exist piper_voices\en_US-lessac-medium.onnx (
  echo Trying direct download...
  curl -L -o piper_voices\en_US-lessac-medium.onnx "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
  curl -L -o piper_voices\en_US-lessac-medium.onnx.json "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"
)

echo.
echo [6/7] Downloading AI model (llama3.2, ~2 GB, wait...)
start "" /B ollama serve >nul 2>&1
timeout /t 4 >nul
ollama pull llama3.2

echo.
echo [7/7] Settings file...
if not exist .env copy .env.example .env >nul
powershell -NoProfile -Command "(Get-Content .env) -replace '^PIPER_EXE=.*','PIPER_EXE=python -m piper' | Set-Content .env"
echo.
echo Pixabay API key chahiye (free): https://pixabay.com/api/docs/
echo Wahan login karke "Your API key" copy karein, yahan paste karke Enter dabayein.
set /p PKEY=Pixabay key: 
if not "!PKEY!"=="" powershell -NoProfile -Command "(Get-Content .env) -replace '^PIXABAY_API_KEY=.*','PIXABAY_API_KEY=!PKEY!' | Set-Content .env"

echo.
echo ============================================
echo  SETUP COMPLETE!
echo  Ab run.bat par double-click karein.
echo ============================================
pause
