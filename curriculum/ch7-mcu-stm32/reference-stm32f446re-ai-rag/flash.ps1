# ==============================================================================
# NUCLEO-F446RE One-Click Build & Flash Script
# ==============================================================================

$workspaceDir = $PSScriptRoot
Set-Location $workspaceDir

# 1. Setup GCC, Ninja, and CMake paths from STM32CubeIDE
$cubeRoot = "C:\ST\STM32CubeIDE_2.2.0"
$cmakeExe = (Get-ChildItem $cubeRoot -Recurse -Filter "cmake.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
$ninjaDir = (Get-ChildItem $cubeRoot -Recurse -Filter "ninja.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).DirectoryName
$gccDir = (Get-ChildItem $cubeRoot -Recurse -Filter "arm-none-eabi-gcc.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).DirectoryName
$makeDir = (Get-ChildItem $cubeRoot -Recurse -Filter "make.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).DirectoryName
$progExe = (Get-ChildItem $cubeRoot -Recurse -Filter "STM32_Programmer_CLI.exe" -ErrorAction SilentlyContinue | Select-Object -First 1).FullName

$env:PATH = "$ninjaDir;$gccDir;$makeDir;" + $env:PATH

# 2. Build via CMake
Write-Host "`n[1/3] Building IamTest (CMake + Ninja)..." -ForegroundColor Cyan
& $cmakeExe --build Debug
if ($LASTEXITCODE -ne 0) {
    Write-Host "[BUILD FAILED] Please check compiler errors." -ForegroundColor Red
    exit $LASTEXITCODE
}

# 3. Safe copy ELF to ASCII directory to prevent Korean path issues in ST tool
$elfSrc = Join-Path $workspaceDir "Debug\IamTest.elf"
$tempElf = "C:\YOON\IamTest.elf"
if (-not (Test-Path "C:\YOON")) { New-Item -ItemType Directory -Path "C:\YOON" -Force | Out-Null }
Copy-Item -LiteralPath $elfSrc -Destination $tempElf -Force

# 4. Flash via STM32CubeProgrammer CLI
Write-Host "`n[2/3] Flashing to NUCLEO-F446RE via SWD..." -ForegroundColor Cyan
& $progExe -c port=SWD -w $tempElf -v -rst

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n[3/3] FLASH COMPLETE! Board is running live!" -ForegroundColor Green
} else {
    Write-Host "`n[FLASH FAILED] Please check ST-Link USB cable connection." -ForegroundColor Red
}
