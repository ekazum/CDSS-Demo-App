@echo off
rem Copies ratings.db from the VM to this PC, into ratings-backups\ under a name with the date and time.
rem Run whenever a copy is wanted:   C:\Github\CDSS-Demo-App\deploy\backup_ratings.cmd
setlocal
call "%~dp0vm_settings.cmd"
set "ROOT=%~dp0.."
set "TARGET=%VM_USER%@%VM_HOST%"

call "%~dp0vm_open_ssh.cmd"
if errorlevel 1 exit /b 1

set "STAMP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"`) do set "STAMP=%%i"
if not exist "%ROOT%\ratings-backups" mkdir "%ROOT%\ratings-backups"

ssh -o StrictHostKeyChecking=accept-new %TARGET% "%VM_DIR%/vm_backup.sh"
if errorlevel 1 exit /b 1
scp %TARGET%:%VM_DIR%/ratings-backup.db "%ROOT%\ratings-backups\ratings-%STAMP%.db"
if errorlevel 1 exit /b 1

echo Saved ratings-backups\ratings-%STAMP%.db
