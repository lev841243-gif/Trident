@echo off
setlocal
cd /d "%~dp0"
set "TEMP=%~dp0temp"
set "TMP=%TEMP%"
if not exist "%TEMP%\" mkdir "%TEMP%"
start "" "%~dp0blender-4.5.18-windows-x64\blender.exe" --offline-mode --disable-autoexec "%~dp0Trident-Crown-v02.blend"