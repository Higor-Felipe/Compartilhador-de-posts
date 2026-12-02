@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===============================================
echo  Gerando CompartilhadorFB.exe
echo ===============================================
echo.

py -m pip install --upgrade pip
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto erro

py -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name CompartilhadorFB ^
  --add-data "front;front" ^
  --collect-all playwright ^
  main.py
if errorlevel 1 goto erro

echo.
echo ===============================================
echo  Pronto! O executavel esta em:  dist\CompartilhadorFB.exe
echo  Copie esse arquivo para qualquer PC com Windows que tenha
echo  Google Chrome ou Microsoft Edge instalado.
echo ===============================================
pause
exit /b 0

:erro
echo.
echo Ocorreu um erro. Confira as mensagens acima.
pause
exit /b 1
