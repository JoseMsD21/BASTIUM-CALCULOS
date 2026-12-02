@echo off
rem Instalador de BASTIUM: pide autorizacion y descarga lo necesario
rem (ver instalador\instalar-bastium.ps1).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\instalar-bastium.ps1"
if errorlevel 1 pause
