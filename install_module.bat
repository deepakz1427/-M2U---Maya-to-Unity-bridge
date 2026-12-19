@echo off
setlocal
set "MOD_ROOT=%~dp0"
if "%MOD_ROOT:~-1%"=="\" set "MOD_ROOT=%MOD_ROOT:~0,-1%"
set "MAYA_MOD_DIR=%USERPROFILE%\Documents\maya\modules"

if not exist "%MAYA_MOD_DIR%" mkdir "%MAYA_MOD_DIR%"

(
    echo + M2UBridge 2.1.0 %MOD_ROOT%
    echo MAYA_PLUG_IN_PATH+:=plug-ins
    echo PYTHONPATH+:=scripts
    echo XBMLANGPATH+:=icons
) > "%MAYA_MOD_DIR%\m2u_bridge.mod"

echo Installed M2U Bridge (V2.1) module to:
echo   %MAYA_MOD_DIR%\m2u_bridge.mod
echo.
echo Next: Open Maya ^> Windows ^> Settings/Preferences ^> Plug-in Manager
echo       and enable "m2u_bridge.py" (Loaded / Auto load).
pause
