$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Executable,
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$Arguments
    )

    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Команда завершилась с кодом ${LASTEXITCODE}: $Executable $($Arguments -join ' ')"
    }
}

function Test-PythonRuntime {
    param(
        [string]$Command,
        [string[]]$Arguments = @()
    )

    $PreviousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = "SilentlyContinue"

    try {
        & $Command @Arguments --version *> $null
        return $LASTEXITCODE -eq 0
    }
    finally {
        $ErrorActionPreference = $PreviousErrorActionPreference
    }
}

function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($version in @("-3.13", "-3.12", "-3.11", "-3")) {
            if (Test-PythonRuntime -Command "py" -Arguments @($version)) {
                return @("py", $version)
            }
        }
    }

    if ((Get-Command python -ErrorAction SilentlyContinue) -and (Test-PythonRuntime -Command "python")) {
        return @("python")
    }

    throw "Python не найден. Установи Python 3.11+ и добавь его в PATH."
}

$PythonCommand = Find-Python
$PythonExe = $PythonCommand[0]
$PythonArgs = @()
if ($PythonCommand.Count -gt 1) {
    $PythonArgs = $PythonCommand[1..($PythonCommand.Count - 1)]
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[LeadCore] Создаю виртуальное окружение..."
    Invoke-Checked $PythonExe @PythonArgs -m venv .venv
}

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Write-Host "[LeadCore] Обновляю pip..."
Invoke-Checked $VenvPython -m pip install --upgrade pip

Write-Host "[LeadCore] Устанавливаю зависимости..."
Invoke-Checked $VenvPython -m pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"

    $SecretKey = & $VenvPython -c "import secrets; print(secrets.token_hex(32))"
    if ($LASTEXITCODE -ne 0) {
        throw "Не удалось сгенерировать SECRET_KEY."
    }

    $EnvContent = Get-Content ".env" -Raw
    $EnvContent = $EnvContent -replace '(?m)^SECRET_KEY=.*$', "SECRET_KEY=$SecretKey"
    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $ProjectRoot ".env"), $EnvContent, $Utf8NoBom)

    Write-Host "[LeadCore] Создан .env с новым SECRET_KEY."
}

Write-Host "[LeadCore] Проверяю импорт приложения..."
Invoke-Checked $VenvPython -c "from wsgi import app; print('[LeadCore] Импорт приложения: OK')"

Write-Host "[LeadCore] Применяю миграции базы данных..."
Invoke-Checked $VenvPython -m flask db upgrade

Write-Host "[LeadCore] Проверяю начальные данные..."
Invoke-Checked $VenvPython -m flask seed-dev

Write-Host "[LeadCore] Добавляю демонстрационные данные для проверки интерфейса..."
Invoke-Checked $VenvPython -m flask seed-demo

Write-Host ""
Write-Host "[LeadCore] Готово. Запуск проекта: .\start.ps1"
