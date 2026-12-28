@echo off
rem Creates the Azure VM of the demo: Ubuntu with Docker, a public name, ports 80 and 443 open to all,
rem and SSH open to this PC only. The SSH key is created on this PC when it has none.
rem Run once, after "az login":   C:\Github\CDSS-Demo-App\deploy\azure_create_vm.cmd
setlocal
call "%~dp0vm_settings.cmd"

call az account show --output none
if errorlevel 1 (
    echo Sign in to Azure first: az login
    exit /b 1
)

rem The resource group is created once; the VM takes its region from VM_LOCATION either way.
call az group show --name %VM_GROUP% --output none 2>nul
if errorlevel 1 (
    echo Creating resource group %VM_GROUP% ...
    call az group create --name %VM_GROUP% --location %VM_LOCATION% --output none
    if errorlevel 1 exit /b 1
)

echo Creating VM %VM_NAME% in %VM_LOCATION% ...
call az vm create --resource-group %VM_GROUP% --name %VM_NAME% --location %VM_LOCATION% ^
    --image %VM_IMAGE% --size %VM_SIZE% ^
    --admin-username %VM_USER% --generate-ssh-keys ^
    --public-ip-address %VM_NAME%-ip --public-ip-sku Standard --public-ip-address-dns-name %VM_DNS_LABEL% ^
    --nsg %VM_NAME%-nsg --nsg-rule NONE ^
    --custom-data "%~dp0vm-cloud-init.yaml" --output none
if errorlevel 1 exit /b 1

echo Opening ports 80 and 443 ...
call az network nsg rule create --resource-group %VM_GROUP% --nsg-name %VM_NAME%-nsg --name web ^
    --priority 100 --direction Inbound --access Allow --protocol Tcp ^
    --destination-port-ranges 80 443 --output none
if errorlevel 1 exit /b 1

call "%~dp0vm_open_ssh.cmd"
if errorlevel 1 exit /b 1

echo.
echo The VM is created: %VM_HOST%
echo It installs Docker on its first start. Then run deploy_to_vm.cmd.
