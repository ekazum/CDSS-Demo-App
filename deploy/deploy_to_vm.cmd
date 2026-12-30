@echo off
rem Puts the demo on the VM and starts it: builds the image on this PC, copies it with the configuration and
rem the admin password file, and starts the application behind Caddy. data\cdss-data.db goes along and takes its
rem place only while the VM holds no CDSS-data; after that a new run reaches the VM by upload, and a deploy leaves
rem the VM's CDSS-data as it is.
rem Run after azure_create_vm.cmd, and again for every new version:
rem     C:\Github\CDSS-Demo-App\deploy\deploy_to_vm.cmd
setlocal
call "%~dp0vm_settings.cmd"
set "ROOT=%~dp0.."
set "TARGET=%VM_USER%@%VM_HOST%"
set "IMAGE_FILE=%TEMP%\cdss-demo-app.tar"

rem The admin password file of the VM, created on the first run. While it holds no password it opens in Notepad,
rem and the script waits up to 15 minutes for it to be saved: Notepad may open a tab and return at once.
if not exist "%~dp0.env.vm" (
    > "%~dp0.env.vm" echo CDSS_DEMO_ADMIN_SECRET=
)
set "TRIES=0"
:password
findstr /r /c:"^CDSS_DEMO_ADMIN_SECRET=................" "%~dp0.env.vm" >nul
if not errorlevel 1 goto password_set
if "%TRIES%"=="0" (
    echo The admin password file opens in Notepad.
    echo Write a password of at least 16 letters and digits right after the = sign, and save.
    start "" notepad "%~dp0.env.vm"
)
set /a TRIES+=1
if %TRIES% geq 180 (
    echo The admin password in deploy\.env.vm needs at least 16 letters and digits after the = sign.
    echo Write it, save the file, and run this script again.
    exit /b 1
)
ping -n 6 127.0.0.1 >nul
goto password
:password_set
rem The CDSS-data of this PC, sent along when there is one.
set "DATA_FILE="
if exist "%ROOT%\data\cdss-data.db" set DATA_FILE="%ROOT%\data\cdss-data.db"

call "%~dp0vm_open_ssh.cmd"
if errorlevel 1 exit /b 1

echo Building the image ...
docker compose -f "%~dp0compose.yaml" build
if errorlevel 1 exit /b 1
docker save cdss-demo-app:latest -o "%IMAGE_FILE%"
if errorlevel 1 exit /b 1

echo Waiting for the VM to finish its first start ...
ssh -o StrictHostKeyChecking=accept-new %TARGET% "cloud-init status --wait >/dev/null; docker --version"
if errorlevel 1 exit /b 1

echo Copying to %VM_HOST% ...
scp "%IMAGE_FILE%" "%~dp0compose.vm.yaml" "%~dp0Caddyfile" "%~dp0vm_backup.sh" "%~dp0.env.vm" ^
    %DATA_FILE% %TARGET%:%VM_DIR%/
if errorlevel 1 exit /b 1
del "%IMAGE_FILE%"

echo Starting ...
rem On the VM: the CDSS-data sent along takes its place only where none is, each other file takes its place and its
rem Unix line endings, the image is loaded, and both containers are created again, so Caddy reads the Caddyfile that
rem was just copied. A VM left without CDSS-data stops the deploy before anything else changes.
ssh %TARGET% "cd %VM_DIR% && mkdir -p data && if [ -f cdss-data.db ]; then if [ -f data/cdss-data.db ]; then rm cdss-data.db; else mv cdss-data.db data/cdss-data.db; fi; fi && if [ ! -f data/cdss-data.db ]; then echo 'The VM holds no CDSS-data: place data\cdss-data.db on this PC and run again.'; exit 1; fi && mv compose.vm.yaml compose.yaml && mv .env.vm .env && sed -i 's/\r$//' .env compose.yaml Caddyfile vm_backup.sh && chmod 600 .env && chmod +x vm_backup.sh && echo CDSS_DEMO_HOST=%VM_SITE_NAMES% > host.env && docker load -i cdss-demo-app.tar && rm cdss-demo-app.tar && docker compose up -d --remove-orphans --force-recreate && docker image prune -f"
if errorlevel 1 exit /b 1

echo.
echo The demo is running: https://%VM_HOST%/admin
if defined VM_SHORT_HOST echo Its short address: https://%VM_SHORT_HOST%/admin
