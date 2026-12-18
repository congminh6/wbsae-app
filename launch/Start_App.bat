@echo off
setlocal
REM ============================================================
REM  Small Area Estimation Studio - one-click start (Windows)
REM  Double-click. Your browser opens with the app.
REM  Keep this window open while you use the app; close it to stop.
REM  First start: downloads Python and the packages (a few minutes).
REM ============================================================
title Small Area Estimation Studio
cd /d "%~dp0.." || (echo ERROR: cannot open the app folder. & pause & exit /b 1)
if not exist "pyproject.toml" (
  echo ERROR: keep the launch folder inside the complete app folder.
  pause & exit /b 1
)
set "LOG=%CD%\startup_setup.log"
echo Small Area Estimation Studio setup %DATE% %TIME% > "%LOG%"

REM Company networks that inspect HTTPS need the Windows certificate store.
set "UV_SYSTEM_CERTS=1"
set "UV_NATIVE_TLS=1"
REM Keep the Python environment out of OneDrive and other synced folders.
if not defined UV_PROJECT_ENVIRONMENT set "UV_PROJECT_ENVIRONMENT=%LOCALAPPDATA%\wbsae-app\env"
REM Copy packages instead of hard-linking them: OneDrive and some managed laptops refuse hard links (os error 396).
if not defined UV_LINK_MODE set "UV_LINK_MODE=copy"

call :find_uv
if not defined UV goto :no_uv
REM App Control / AppLocker may block programs in user folders: then use the approved-Python launcher.
"%UV%" --version >> "%LOG%" 2>&1
if errorlevel 1 goto :policy_blocked

echo [2/3] Checking Python and packages (first start: a few minutes) ...
"%UV%" sync --frozen >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       Trying again with a Python already installed on this computer ...
  "%UV%" sync --frozen --python-preference only-system >> "%LOG%" 2>&1
)
if errorlevel 1 goto :setup_failed
echo.

call :use_source
if defined WBSAE_SETUP_ONLY (echo Setup finished. & exit /b 0)
echo [2b/3] Running environment smoke test ...
"%UV%" run --frozen --no-sync python scripts\smoke_test_environment.py --json >> "%LOG%" 2>&1
if errorlevel 1 (
  echo       The Python environment smoke test found missing packages. See startup_setup.log.
  goto :setup_failed
)
echo [3/3] Starting. Your browser opens with the app; keep this window open while you use it.
"%UV%" run --frozen --no-sync wbsae-app
if errorlevel 1 pause
exit /b

REM ---------------------------------------------------------------------------
:find_uv
set "UV="
if defined WBSAE_UV if exist "%WBSAE_UV%" set "UV=%WBSAE_UV%"
if not defined UV for /f "delims=" %%I in ('where uv.exe 2^>nul') do if not defined UV set "UV=%%I"
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if defined UV goto :uv_found
echo [1/3] Installing uv, which sets up Python for this app - no administrator rights ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >> "%LOG%" 2>&1
if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if defined UV goto :uv_found
echo       Trying to get uv through a Python already on this computer ...
call :uv_via_pip py
if not defined UV call :uv_via_pip python
if defined UV goto :uv_found
exit /b
:uv_found
echo [1/3] uv found: "%UV%"
exit /b
:uv_via_pip
%1 -m pip install --user --upgrade uv >> "%LOG%" 2>&1 || exit /b
REM pip --user puts uv.exe in %APPDATA%\Python\PythonXY\Scripts
for /f "delims=" %%U in ('where /r "%APPDATA%\Python" uv.exe 2^>nul') do if not defined UV set "UV=%%U"
exit /b

REM ---------------------------------------------------------------------------
:no_uv
echo.
echo ERROR: could not install uv, the tool that sets up Python for this app.
echo  - Your computer may block downloads from astral.sh. Ask IT to install "uv",
echo    or install Python 3.10 or newer from an approved source or python.org and start again.
echo  - If uv is installed somewhere else, set WBSAE_UV to the full path of uv.exe.
echo  Details: startup_setup.log in the app folder.
pause & exit /b 1

:policy_blocked
echo.
echo This computer's security policy does not allow uv to run from your user folder.
echo Use launch\Start_App_Python.bat instead: it works with Python 3.10 or newer from Software Center
echo or Anaconda, and installs only Python packages. See docs\INSTALL.md.
pause & exit /b 1

:setup_failed
echo.
echo ERROR: setup did not finish. What the log says:
set "HINT="
findstr /i /c:"certificate" /c:"UnknownIssuer" /c:"invalid peer" "%LOG%" >nul && set "HINT=1" && echo  - Secure downloads are blocked by the network's certificate check. Try another network or off VPN, or ask IT to allow pypi.org, files.pythonhosted.org and github.com.
findstr /i /c:"python-build-standalone" /c:"No interpreter found" /c:"Failed to download Python" "%LOG%" >nul && set "HINT=1" && echo  - Python could not be downloaded. Install Python 3.10 or newer from an approved source or python.org, then start again: the app will use it.
findstr /i /c:"os error 32" /c:"being used by another process" /c:"Access is denied" "%LOG%" >nul && set "HINT=1" && echo  - A file is locked. Close other Small Area Estimation Studio windows and try again. If it repeats, restart the computer.
findstr /i /c:"dns error" /c:"timed out" /c:"Connection refused" /c:"error sending request" "%LOG%" >nul && set "HINT=1" && echo  - No connection to the internet. The first start needs internet; later starts do not.
findstr /i /c:"403 Forbidden" /c:"407" /c:"not found in the package registry" /c:"Failed to fetch" "%LOG%" >nul && set "HINT=1" && echo  - The network blocked a download. Ask IT to allow pypi.org, files.pythonhosted.org and github.com, or try another network.
findstr /i /c:"blocked by group policy" /c:"Application Control" /c:"os error 4551" /c:"os error 1260" /c:"has been blocked" "%LOG%" >nul && set "HINT=1" && echo  - This computer's policy blocks the Python that uv sets up. Use launch\Start_App_Python.bat instead with an existing approved Python.
findstr /i /c:"Distribution not found" "%LOG%" >nul && set "HINT=1" && echo  - Files are missing from the app folder. Download the complete app again and unzip all of it.
findstr /i /c:"os error 396" /c:"incompatible hardlinks" /c:"failed to hardlink" "%LOG%" >nul && set "HINT=1" && echo  - Windows refused a file link in uv's cache. Run "uv cache clean" and start again, or use launch\Start_App_Python.bat.
if not defined HINT echo  - Not a known problem. Please send startup_setup.log from the app folder.
echo.
echo Last lines of startup_setup.log:
powershell -NoProfile -Command "Get-Content -Tail 12 -LiteralPath '%LOG%'"
pause & exit /b 1

REM ---- optional, for developers: use the wbsae source code instead of the pinned package ----
REM  Put the folder that holds wbsae's pyproject.toml on the first line of wbsae_source.txt
REM  (e.g. D:\Minh\sae_new\Python), or set the environment variable WBSAE_SOURCE.
:use_source
if not defined WBSAE_SOURCE if exist "wbsae_source.txt" set /p WBSAE_SOURCE=<"wbsae_source.txt"
if not defined WBSAE_SOURCE exit /b
set "WBSAE_SOURCE=%WBSAE_SOURCE:"=%"
if not exist "%WBSAE_SOURCE%\pyproject.toml" goto :source_missing
echo       Using the wbsae source code in "%WBSAE_SOURCE%"
"%UV%" pip install --python "%UV_PROJECT_ENVIRONMENT%" --no-deps -e "%WBSAE_SOURCE%" >> "%LOG%" 2>&1
if errorlevel 1 echo       WARNING: could not install the wbsae source code; using the pinned wbsae. See startup_setup.log.
exit /b
:source_missing
echo       WARNING: no wbsae source code at "%WBSAE_SOURCE%" - see wbsae_source.txt; using the pinned wbsae.
exit /b
