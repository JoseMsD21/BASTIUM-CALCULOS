@echo off
rem Bastium · suite de gestion (casos, clientes, conocimiento, documentos, vigilancia).
rem Abre una ventana sobria de carga, sin consola. "Bastium.bat demo" abre datos ficticios.
cd /d "%~dp0"
set MODO=
if /i "%~1"=="demo" set MODO=--demo

where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw -3 "scripts\arranque_bastium.py" --app gestor %MODO%
    exit /b 0
)
where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw "scripts\arranque_bastium.py" --app gestor %MODO%
    exit /b 0
)
echo.
echo   Bastium necesita Python 3.13 o superior.
echo   Instalelo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH"
echo   y vuelva a abrir este archivo.
echo.
pause
