@echo off
cd /d "%~dp0"
if not exist ".venv-check\Scripts\python.exe" py -3.12 -m venv .venv-check
if errorlevel 1 goto failed
.venv-check\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto failed
.venv-check\Scripts\python.exe verify_release.py %*
if errorlevel 1 goto failed
echo Checks finished. Review any PENDING items above.
if "%~1"=="" pause
exit /b 0
:failed
echo CHECK FAILED. See the error above.
if "%~1"=="" pause
exit /b 1
