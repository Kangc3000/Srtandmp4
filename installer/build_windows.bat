@echo off
REM Build Windows installer for Video SRT Combiner.
REM Run from anywhere; this script cd's to the project root first.

setlocal
cd /d "%~dp0\.."
echo Project root: %CD%

echo.
echo === [1/4] Downloading FFmpeg ===
python installer\get_ffmpeg.py windows installer\build_ffmpeg
if errorlevel 1 goto :error

echo.
echo === [2/4] Installing PyInstaller (if missing) ===
python -m pip install --quiet --upgrade pyinstaller
if errorlevel 1 goto :error

echo.
echo === [3/4] Building exe with PyInstaller ===
python -m PyInstaller installer\VideoSRTCombiner.spec --clean --noconfirm
if errorlevel 1 goto :error
if not exist "dist\VideoSRTCombiner\VideoSRTCombiner.exe" (
    echo PyInstaller did not produce expected exe.
    goto :error
)

echo.
echo === [4/4] Building installer with Inno Setup ===
set "ISCC="
for %%P in (
    "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    "%ProgramFiles%\Inno Setup 6\ISCC.exe"
) do (
    if exist %%P set "ISCC=%%~P"
)
if "%ISCC%"=="" (
    echo Inno Setup not found. Install with:
    echo   winget install JRSoftware.InnoSetup
    goto :error
)
echo Using: %ISCC%
"%ISCC%" installer\installer.iss
if errorlevel 1 goto :error

echo.
echo === DONE ===
for %%F in (dist\VideoSRTCombiner-Setup-*.exe) do echo Installer: %%~fF
goto :end

:error
echo.
echo *** BUILD FAILED ***
exit /b 1

:end
endlocal
