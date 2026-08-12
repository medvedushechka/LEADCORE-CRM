$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Виртуальное окружение не найдено. Сначала выполни .\setup.ps1"
}

Write-Host "[LeadCore] Проверяю импорт приложения..."
& $VenvPython -c "from wsgi import app; print('[LeadCore] Импорт приложения: OK')"
if ($LASTEXITCODE -ne 0) {
    throw "Импорт приложения завершился с кодом $LASTEXITCODE."
}

Write-Host "[LeadCore] Проверяю синтаксис Python..."
& $VenvPython -m compileall -q app migrations tests config.py wsgi.py
if ($LASTEXITCODE -ne 0) {
    throw "Проверка синтаксиса завершилась с кодом $LASTEXITCODE."
}

Write-Host "[LeadCore] Запускаю smoke-тесты..."
& $VenvPython -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) {
    throw "Smoke-тесты завершились с кодом $LASTEXITCODE."
}

Write-Host "[LeadCore] Проверки пройдены."
