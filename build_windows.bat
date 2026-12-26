@echo off
REM AsadSave Windows .exe build - Windows PC par chalao
REM Pehle ffmpeg.exe isi folder mein rakho (MP3 aur merge ke liye):
REM   https://www.gyan.dev/ffmpeg/builds/  (ffmpeg-release-essentials.zip ke bin folder se)
setlocal
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip yt-dlp yt-dlp-ejs deno pyinstaller pillow
python make_icon.py
if exist ffmpeg.exe (
  python -m PyInstaller --onefile --windowed --name AsadSave --icon asadsave.ico --collect-all yt_dlp --collect-all yt_dlp_ejs --add-binary "ffmpeg.exe;." --add-data "AsadSaveFont-Bold.ttf;." --add-binary ".venv\Scripts\deno.exe;." --add-data "AsadSaveFont-Bold.ttf;." asadsave.py
) else (
  echo WARNING: ffmpeg.exe nahi mila, exe banegi lekin MP3/merge ke liye ffmpeg saath rakhna hoga.
  python -m PyInstaller --onefile --windowed --name AsadSave --icon asadsave.ico --collect-all yt_dlp --collect-all yt_dlp_ejs --add-binary ".venv\Scripts\deno.exe;." --add-data "AsadSaveFont-Bold.ttf;." asadsave.py
)
echo.
echo Tayyar: dist\AsadSave.exe
echo Note: bina code-signing ke Windows SmartScreen warning de sakta hai.
pause
