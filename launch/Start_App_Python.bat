@echo off
setlocal
REM ============================================================
REM  wbsae app - start with a Python already approved on this computer
REM  For computers whose policy (App Control, AppLocker) blocks Start_App.bat.
REM  Needs Python 3.10 or newer from your system, an approved install, Anaconda or python.org.
REM  Installs only Python packages, for your user account; no programs are downloaded.
REM  Keep this window open while you use the app; close it to stop.
REM ============================================================
title wbsae app (approved Python)
cd /d "%~dp0.." || (echo ERROR: cannot open the app folder. & pause & exit /b 1)
if not exist "pyproject.toml" (
  echo ERROR: keep the launch folder inside the complete app folder.
  pause & exit /b 1
)
set "LOG=%CD%\startup_setup.log"
echo wbsae app setup with approved Python %DATE% %TIME% > "%LOG%"

REM ---- 1. find Python 3.10+ ----
set "PY="
if defined WBSAE_PYTHON call :try_py "%WBSAE_PYTHON%"
call :try_py "%ProgramData%\anaconda3\python.exe"
call :try_py "%ProgramData%\Anaconda3\python.exe"
call :try_py "%ProgramData%\miniconda3\python.exe"
call :try_py "%USERPROFILE%\anaconda3\python.exe"
call :try_py "%USERPROFILE%\miniconda3\python.exe"
call :try_py "%LOCALAPPDATA%\anaconda3\python.exe"
for /d %%D in ("%ProgramFiles%\Python3*") do call :try_py "%%D\python.exe"
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :try_py "%%D\python.exe"
for /f "delims=" %%I in ('where python.exe 2^>nul ^| findstr /v /i "WindowsApps"') do call :try_py "%%I"
if not defined PY goto :no_python
echo [1/3] Python: "%PY%"
REM Anaconda's Python needs its library folders on PATH (what "conda activate" does), else numpy can fail to load.
for %%F in ("%PY%") do set "PYDIR=%%~dpF"
set "PATH=%PYDIR%;%PYDIR%Library\mingw-w64\bin;%PYDIR%Library\usr\bin;%PYDIR%Library\bin;%PYDIR%Scripts;%PATH%"
"%PY%" --version >> "%LOG%" 2>&1

REM ---- 2. packages, for this user only (quick when already installed) ----
echo [2/3] Checking packages (first start: a few minutes) ...
set "WHL="
for %%W in ("vendor\wbsae-*.whl") do set "WHL=%%~fW"
if not defined WHL (echo ERROR: vendor\wbsae-*.whl is missing; download the whole app again. & pause & exit /b 1)
set PIPARGS=install --user --disable-pip-version-check --no-warn-script-location "%WHL%" -r launch\requirements.txt
"%PY%" -m pip %PIPARGS% >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       Trying again with the Windows certificate store ...
  "%PY%" -m pip %PIPARGS% --use-feature=truststore >> "%LOG%" 2>&1
)
if errorlevel 1 goto :pip_failed

REM ---- 2b. smoke test the Python and optional R/Stata environments ----
echo [2b/3] Running environment smoke test ...
set "PYTHONPATH=%CD%\src"
"%PY%" -m pip show wbsae shiny pandas numpy statsmodels pyshp openpyxl PyYAML >> "%LOG%" 2>&1
"%PY%" "%CD%\scripts\smoke_test_environment.py" --json >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       The Python smoke test found missing packages. See startup_setup.log.
  goto :pip_failed
)

REM ---- 3. run the app from this folder (no program is created) ----
set "PYTHONPATH=%CD%\src"
call :use_source
if defined WBSAE_SETUP_ONLY (echo Setup finished. & exit /b 0)
echo [3/3] Starting. Your browser opens with the app; keep this window open while you use it.
"%PY%" -m wbsae_app
if errorlevel 1 pause
exit /b

REM ---------------------------------------------------------------------------
:try_py
if defined PY exit /b
if not exist "%~1" exit /b
"%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=%~1"
exit /b

:no_python
echo.
echo ERROR: no Python 3.10 or newer found on this computer.
echo  - Install Python or Anaconda from an approved source or python.org, then start again.
echo  - If Python is installed somewhere else, set WBSAE_PYTHON to the full path of python.exe.
pause & exit /b 1

:pip_failed
echo.
echo ERROR: the packages could not be installed. What the log says:
set "HINT="
findstr /i /c:"certificate" /c:"SSL" "%LOG%" >nul && set "HINT=1" && echo  - Secure downloads are blocked by the network's certificate check. Ask IT how to use pip on this network (proxy or certificates), or try another network.
findstr /i /c:"No module named pip" "%LOG%" >nul && set "HINT=1" && echo  - This Python has no pip. Use a Python or Anaconda installation that includes pip, or ask IT.
findstr /i /c:"403" /c:"407" /c:"ProxyError" /c:"Could not find a version" "%LOG%" >nul && set "HINT=1" && echo  - The network blocked the download from pypi.org. Ask IT to allow pypi.org and files.pythonhosted.org.
findstr /i /c:"Failed to establish" /c:"getaddrinfo" /c:"timed out" "%LOG%" >nul && set "HINT=1" && echo  - No connection to the internet. The first start needs internet; later starts do not.
findstr /i /c:"Access is denied" /c:"blocked" "%LOG%" >nul && set "HINT=1" && echo  - The computer's policy blocked part of the installation. Please send startup_setup.log to IT or to the app's authors.
if not defined HINT echo  - Not a known problem. Please send startup_setup.log from the app folder.
echo.
echo Last lines of startup_setup.log:
powershell -NoProfile -Command "Get-Content -Tail 12 -LiteralPath '%LOG%'" 2>nul || more +0 "%LOG%"
pause & exit /b 1

REM ---- optional, for developers: use the wbsae source code instead of the bundled package ----
REM  Put the folder that holds wbsae's pyproject.toml on the first line of wbsae_source.txt
REM  (e.g. D:\Minh\sae_new\Python), or set the environment variable WBSAE_SOURCE.
:use_source
if not defined WBSAE_SOURCE if exist "wbsae_source.txt" set /p WBSAE_SOURCE=<"wbsae_source.txt"
if not defined WBSAE_SOURCE exit /b
set "WBSAE_SOURCE=%WBSAE_SOURCE:"=%"
if not exist "%WBSAE_SOURCE%\wbsae\__init__.py" goto :source_missing
echo       Using the wbsae source code in "%WBSAE_SOURCE%"
set "PYTHONPATH=%WBSAE_SOURCE%;%PYTHONPATH%"
exit /b
:source_missing
echo       WARNING: no wbsae source code at "%WBSAE_SOURCE%" - see wbsae_source.txt; using the bundled wbsae.
exit /b
