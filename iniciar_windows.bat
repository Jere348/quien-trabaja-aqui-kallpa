@echo off
cd /d "%~dp0"
if not exist ".venv\.instalado" (
  echo Primera vez: instalando el juego, necesita internet...
  if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || python -m venv .venv
  )
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
  if errorlevel 1 (
    echo No se pudo instalar. Revisa que tengas Python 3.10 o superior e internet.
    pause
    exit /b 1
  )
  type nul > ".venv\.instalado"
)
".venv\Scripts\python.exe" app.py --abrir
pause
