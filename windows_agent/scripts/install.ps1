# Antigravity AI Desktop Agent Windows Installer
[CmdletBinding()]
param(
    [switch]$DevMode = $false
)

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "     Antigravity AI Desktop Agent Installer (Windows 10/11) " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$InstallDir = "$env:LOCALAPPDATA\Programs\AntigravityDesktopAgent"
$SourceExe = "$PSScriptRoot\..\dist\AntigravityDesktopAgent\AntigravityDesktopAgent.exe"
$SourceDir = "$PSScriptRoot\..\dist\AntigravityDesktopAgent"

if ($DevMode) {
    Write-Host "[1/3] Installing Python dependencies for development..." -ForegroundColor Yellow
    python -m pip install -r "$PSScriptRoot\..\requirements.txt"
}

if (Test-Path $SourceDir) {
    Write-Host "[2/3] Installing application files to: $InstallDir ..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    Copy-Item -Path "$SourceDir\*" -Destination $InstallDir -Recurse -Force
} else {
    Write-Host "Error: Compiled package not found. Run 'python build/build_exe.py' first." -ForegroundColor Red
    exit 1
}

$InstalledExe = "$InstallDir\AntigravityDesktopAgent.exe"

Write-Host "[3/3] Creating Windows shortcuts..." -ForegroundColor Yellow
$WshShell = New-Object -ComObject WScript.Shell

# Desktop Shortcut
$DesktopPath = [Environment]::GetFolderPath("Desktop")
$DesktopShortcut = $WshShell.CreateShortcut("$DesktopPath\Antigravity AI Desktop Agent.lnk")
$DesktopShortcut.TargetPath = $InstalledExe
$DesktopShortcut.WorkingDirectory = $InstallDir
$DesktopShortcut.Description = "Antigravity AI Desktop Agent - Autonomous Windows OS Assistant"
$DesktopShortcut.Save()

# Start Menu Shortcut
$StartMenuPath = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
$StartShortcut = $WshShell.CreateShortcut("$StartMenuPath\Antigravity AI Desktop Agent.lnk")
$StartShortcut.TargetPath = $InstalledExe
$StartShortcut.WorkingDirectory = $InstallDir
$StartShortcut.Description = "Antigravity AI Desktop Agent - Autonomous Windows OS Assistant"
$StartShortcut.Save()

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Installation Successful!" -ForegroundColor Green
Write-Host " Shortcuts created on Desktop and Start Menu." -ForegroundColor Green
Write-Host " Global Push-to-Talk Hotkey: Ctrl+0" -ForegroundColor Green
Write-Host " Global Emergency Stop Hotkey: Esc" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green

