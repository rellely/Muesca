@echo off
rem ============================================================================
rem  Abrir Muesca: doble clic y listo.
rem  - Si no hay Python, descarga el instalador OFICIAL de python.org (firmado
rem    por la Python Software Foundation) y lo instala solo para este usuario,
rem    sin preguntas ni permisos de administrador.
rem  - Luego abre Muesca.pyw, que la primera vez instala las librerias y deja
rem    Muesca en el menu Inicio y arrancando con Windows.
rem ============================================================================
setlocal
chcp 65001 >nul
title Muesca
set "CARPETA=%~dp0"
set "VERSION=3.12.10"
set "PROPIO=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
set "PYW="

rem 1) El Python que instala este archivo
if exist "%PROPIO%" set "PYW=%PROPIO%"
if defined PYW goto abrir
if defined MUESCA_FORZAR_INSTALAR goto instalar

rem 2) Otro Python 3.10 o posterior que ya tengas (con el lanzador "py")
for /f "usebackq delims=" %%i in (`py -3 -c "import sys,os;print(os.path.join(sys.base_prefix,'pythonw.exe') if sys.version_info>=(3,10) else '')" 2^>nul`) do set "PYW=%%i"
if defined PYW if exist "%PYW%" goto abrir
set "PYW="

:instalar
echo.
echo   Preparando Muesca por primera vez...
echo   Instalando Python %VERSION% (oficial, de python.org). Tarda 1-2 minutos.
echo   No cierres esta ventana.
echo.
set "ARQ=amd64"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ARQ=arm64"
set "URL=https://www.python.org/ftp/python/%VERSION%/python-%VERSION%-%ARQ%.exe"
set "INSTALADOR=%TEMP%\python-%VERSION%-%ARQ%.exe"
curl.exe -L --fail --silent --show-error -o "%INSTALADOR%" "%URL%"
if errorlevel 1 powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing -Uri '%URL%' -OutFile '%INSTALADOR%'"
if not exist "%INSTALADOR%" goto error
"%INSTALADOR%" /quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 AssociateFiles=0
del "%INSTALADOR%" >nul 2>&1
if not exist "%PROPIO%" goto error
set "PYW=%PROPIO%"

:abrir
start "" "%PYW%" "%CARPETA%Muesca.pyw"
exit /b 0

:error
echo.
echo   No se pudo instalar Python automaticamente.
echo   Comprueba la conexion a Internet y vuelve a abrir este archivo.
echo   (Tambien puedes instalarlo a mano: winget install Python.Python.3.12)
echo.
pause
exit /b 1
