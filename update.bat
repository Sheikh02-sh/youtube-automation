@echo off
cd /d "%~dp0"
call venv\Scripts\activate
pip install -r requirements.txt
echo.
echo Urdu/Hindi ke liye behtar AI model (qwen2.5:7b, ~4.7 GB, kam az kam 8 GB RAM chahiye).
set /p YN=Download karein? (y/n): 
if /i "%YN%"=="y" ollama pull qwen2.5:7b
echo.
echo UPDATE COMPLETE - ab run.bat chalayein.
pause
