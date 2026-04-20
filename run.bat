@echo off
setlocal EnableExtensions

:: ===== EDIT THESE =====
set "MAYA_HOME=C:\Program Files\Autodesk\Maya2023"
set "WORK_DIR=%~dp0"
set "RUN_SCRIPT=%WORK_DIR%run.py"

pushd "%WORK_DIR%" || exit /b 1

:: Run run.py with mayapy (passes through any extra args you add to the .bat)
"%MAYA_HOME%\bin\mayapy.exe" "%RUN_SCRIPT%" %*
:: Or, if you want to always pass a work file:
:: "%MAYA_HOME%\bin\mayapy.exe" "%RUN_SCRIPT%" --work-file "%WORK_FILE%"

set "EC=%ERRORLEVEL%"
popd
if %EC% neq 0 (
    echo.
    echo Application exited with error code %EC%
    pause
)
exit /b %EC%
