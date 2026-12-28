@echo off
rem Lets this PC, and only this PC, reach the VM by SSH: sets the firewall rule to its current public address.
rem Called by the other deployment scripts, after vm_settings.cmd.

set "MY_IP="
for /f "usebackq delims=" %%i in (`curl -s https://api.ipify.org`) do set "MY_IP=%%i"
if "%MY_IP%"=="" (
    echo Could not find the public address of this PC. Check the internet connection.
    exit /b 1
)

call az network nsg rule create --resource-group %VM_GROUP% --nsg-name %VM_NAME%-nsg --name ssh ^
    --priority 110 --direction Inbound --access Allow --protocol Tcp ^
    --source-address-prefixes %MY_IP% --destination-port-ranges 22 --output none
if errorlevel 1 exit /b 1
echo SSH to the VM is open for %MY_IP% only.
