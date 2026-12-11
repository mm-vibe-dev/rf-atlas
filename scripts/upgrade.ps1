param([string]$Wheel,[string]$Sha256,[string]$Version='2.0.0rc2',[string]$InstallRoot=(Join-Path $env:LOCALAPPDATA 'RFAtlasApp'),[switch]$Shortcuts)
& (Join-Path $PSScriptRoot 'install.ps1') -Wheel $Wheel -Sha256 $Sha256 -Version $Version -InstallRoot $InstallRoot -Shortcuts:$Shortcuts
