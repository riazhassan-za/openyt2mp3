@echo off
.\venv\Scripts\python.exe fetch_deno.py
if errorlevel 1 exit /b 1
.\venv\Scripts\pyinstaller.exe app.spec --noconfirm
if errorlevel 1 exit /b 1
powershell -Command "Compress-Archive -Path dist\OpenYT2MP3 -DestinationPath openyt2mp3.zip -Force -ErrorAction Stop"
if errorlevel 1 exit /b 1
