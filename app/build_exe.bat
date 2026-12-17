@echo off
rem Builds ScholasticWriting.exe on Windows.
rem Run from the project folder: app\build_exe.bat
rem Needs Python 3.11 or later.

python -m pip install -r app\requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed ^
  --name ScholasticWriting ^
  --paths core ^
  --add-data "core;core" ^
  --add-data "app\help.html;." ^
  --collect-all accessible_output2 ^
  app\scholastic_writing.py

echo.
echo Done. The app is in the dist folder: dist\ScholasticWriting.exe
