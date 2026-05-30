# build.ps1 - Compila la GUI a un .exe portable usando PyInstaller.
# Uso: PowerShell> .\build.ps1

$ErrorActionPreference = "Stop"

Write-Host "==> Instalando dependencias (incluyendo PyInstaller)..." -ForegroundColor Cyan
python -m pip install -r requirements-gui.txt

Write-Host "==> Limpiando builds anteriores..." -ForegroundColor Cyan
if (Test-Path "build") { Remove-Item -Recurse -Force build }
if (Test-Path "dist") { Remove-Item -Recurse -Force dist }
if (Test-Path "vps-backup-tool.spec") { Remove-Item -Force vps-backup-tool.spec }

Write-Host "==> Compilando .exe..." -ForegroundColor Cyan
python -m PyInstaller `
    --onefile `
    --noconsole `
    --name vps-backup-tool `
    --add-data "config.yaml.example;." `
    --add-data ".env.example;." `
    --collect-all customtkinter `
    --collect-all darkdetect `
    gui.py

if (Test-Path "dist\vps-backup-tool.exe") {
    Write-Host ""
    Write-Host "Build OK." -ForegroundColor Green
    Write-Host "Ejecutable: $(Resolve-Path 'dist\vps-backup-tool.exe')" -ForegroundColor Green
    Write-Host ""
    Write-Host "Para usarlo:"
    Write-Host "  1. Copia dist\vps-backup-tool.exe a la carpeta donde quieras (ej. C:\MacSoft\DevOps\vps-backup-tool\)"
    Write-Host "  2. Asegurate de tener config.yaml y .env en la misma carpeta que el .exe"
    Write-Host "  3. Doble click al .exe"
} else {
    Write-Host "Build fallo." -ForegroundColor Red
    exit 1
}
