@echo off
rem Settings of the Azure VM, shared by the deployment scripts.

rem Azure resource group that holds the VM and everything created with it.
set "VM_GROUP=cdss-demo"
rem Name of the VM.
set "VM_NAME=cdss-demo"
rem Azure region of the VM.
set "VM_LOCATION=israelcentral"
rem Size of the VM.
set "VM_SIZE=Standard_B2ats_v2"
rem Operating system image.
set "VM_IMAGE=Ubuntu2404"
rem Admin user on the VM; vm-cloud-init.yaml names the same user.
set "VM_USER=azureuser"
rem First part of the public name. Azure asks for a label that is free in the region.
set "VM_DNS_LABEL=cdss-demo-hrs"
rem A second, shorter public name for the doctors' links: an A record at freedns.afraid.org that holds the VM's IP
rem address. Empty for none.
set "VM_SHORT_HOST=cdss-survey.us.to"

rem The public name of the VM, and the folder of the deployment on it.
set "VM_HOST=%VM_DNS_LABEL%.%VM_LOCATION%.cloudapp.azure.com"
rem Every name Caddy serves, separated as in a Caddyfile.
set "VM_SITE_NAMES=%VM_HOST%"
if defined VM_SHORT_HOST set "VM_SITE_NAMES=%VM_HOST%, %VM_SHORT_HOST%"
set "VM_DIR=/srv/cdss-demo"
