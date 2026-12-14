@echo off
setlocal
chcp 65001 >nul
title Instalador de Moviola
rem Lanzado desde PowerShell 7, el de Windows hereda sus modulos y no encuentra los propios (Get-FileHash): que use los suyos.
set "PSModulePath="
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\instalar.ps1" %*
set "COD=%errorlevel%"
echo.
if not "%MOVIOLA_SIN_PAUSA%"=="1" pause
exit /b %COD%
