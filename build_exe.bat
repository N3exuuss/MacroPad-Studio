@echo off
cd /d "%~dp0"
if not exist macropad_editor.py (
  echo Soubor macropad_editor.py musi byt ve stejne slozce jako tento skript.
  pause
  exit /b 1
)

set "PYCMD="
for %%I in (python.exe) do set "PYCMD=%%~$PATH:I"
if not defined PYCMD if exist "%LOCALAPPDATA%\Programs\Thonny\python.exe" set "PYCMD=%LOCALAPPDATA%\Programs\Thonny\python.exe"
if not defined PYCMD if exist "C:\Program Files (x86)\Thonny\python.exe" set "PYCMD=C:\Program Files (x86)\Thonny\python.exe"
if not defined PYCMD if exist "C:\Program Files\Thonny\python.exe" set "PYCMD=C:\Program Files\Thonny\python.exe"

if not defined PYCMD (
  echo Python nebyl nalezen.
  pause
  exit /b 1
)

echo Pouzivam Python: "%PYCMD%"
"%PYCMD%" -m pip install --upgrade pyinstaller pyserial customtkinter pillow
if errorlevel 1 goto chyba

if exist logo.png (
  echo Generuji logo.ico z logo.png...
  "%PYCMD%" -c "from PIL import Image; img = Image.open('logo.png'); img.save('logo.ico', sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])"
  if errorlevel 1 goto chyba
  "%PYCMD%" -m PyInstaller --onedir --windowed --clean --noconfirm --collect-all customtkinter --add-data "logo.png;." --add-data "logo.ico;." --icon="logo.ico" --name MacroPadEditor macropad_editor.py
) else (
  "%PYCMD%" -m PyInstaller --onedir --windowed --clean --noconfirm --collect-all customtkinter --name MacroPadEditor macropad_editor.py
)
if errorlevel 1 goto chyba

echo.
echo HOTOVO: slozka dist\MacroPadEditor je pripravena pro Inno Setup!
pause
exit /b 0
:chyba
echo.
echo Sestaveni se nepovedlo.
pause
exit /b 1