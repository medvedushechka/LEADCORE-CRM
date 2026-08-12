$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Виртуальное окружение не найдено. Сначала выполни .\setup.ps1"
}

if (-not (Test-Path ".env")) {
    throw "Файл .env не найден. Сначала выполни .\setup.ps1"
}

Write-Host "[LeadCore] CRM будет доступна по адресу http://127.0.0.1:5000"
& $VenvPython -m flask run --host 127.0.0.1 --port 5000
if ($LASTEXITCODE -ne 0) {
    throw "Сервер Flask завершился с кодом $LASTEXITCODE."
}
