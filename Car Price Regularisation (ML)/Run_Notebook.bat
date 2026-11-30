@echo off
setlocal
cd /d "%~dp0"

set "NOTEBOOK_PATH=%~dp0Advanced_regression_Car_Price\RR_Car_Price_Prediction_Nilesh_Sharma.ipynb"
if not exist "%NOTEBOOK_PATH%" (
    echo Could not find the solution notebook:
    echo %NOTEBOOK_PATH%
    pause
    exit /b 1
)

if exist "%~dp0.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)

"%PYTHON_EXE%" -m notebook "%NOTEBOOK_PATH%"
if errorlevel 1 (
    echo.
    echo Jupyter could not start. Follow the setup commands in README.md first.
    pause
    exit /b 1
)
endlocal
