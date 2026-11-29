@echo off
setlocal EnableExtensions
rem ---------------------------------------------------------------------------
rem Add a packaged Python to this WorldWard folder, so Start-IRGS.cmd needs no
rem separate Python install. Downloads the official CPython 3.13.17 for Windows
rem (NuGet package "python", published by the Python Software Foundation),
rem checks its SHA-512 and unpacks it into runtime\python. Nothing else changes.
rem Needs Windows 10 or 11 (curl, tar and certutil are built in).
rem ---------------------------------------------------------------------------
set "VERSION=3.13.17"
set "EXPECTED=0e667928bb4f19573c6cd88f65133b2e07b243a5c716f335b56aa66bb9ec6f82328256d22c3a29e23a0276ac5c6a6d786211feab524890ad1e56629196c6b29c"
set "URL=https://api.nuget.org/v3-flatcontainer/python/%VERSION%/python.%VERSION%.nupkg"
cd /d "%~dp0.."
set "TARGET=%CD%\runtime\python"
if exist "%TARGET%\python.exe" (
  echo A packaged Python is already in runtime\python. Delete that folder first to replace it.
  goto :done
)
set "WORK=%TEMP%\worldward-python-%RANDOM%"
mkdir "%WORK%" || goto :fail
echo Downloading Python %VERSION% for Windows...
curl.exe -fsSL -o "%WORK%\python.zip" "%URL%" || goto :fail
set "ACTUAL="
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%WORK%\python.zip" SHA512') do if not defined ACTUAL set "ACTUAL=%%H"
set "ACTUAL=%ACTUAL: =%"
if /i not "%ACTUAL%"=="%EXPECTED%" (
  echo The download does not match the expected SHA-512. Nothing was installed.
  goto :cleanup_fail
)
mkdir "%WORK%\x" && tar -xf "%WORK%\python.zip" -C "%WORK%\x" || goto :cleanup_fail
if not exist "%WORK%\x\tools\python.exe" goto :cleanup_fail
mkdir "%TARGET%" 2>nul
xcopy /e /i /q /y "%WORK%\x\tools" "%TARGET%" >nul || goto :cleanup_fail
rmdir /s /q "%WORK%"
"%TARGET%\python.exe" -c "import sys, sqlite3; print('Packaged Python', sys.version.split()[0], 'is ready.')" || goto :fail
goto :done

:cleanup_fail
if defined WORK if exist "%WORK%" rmdir /s /q "%WORK%"
:fail
echo Python could not be added. Check your connection and try again.
pause
exit /b 1

:done
pause
exit /b 0
