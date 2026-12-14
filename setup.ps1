$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path '.venv/Scripts/python.exe')) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Nie udało się utworzyć środowiska Python.' }
    }
    & '.venv/Scripts/python.exe' -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Nie udało się zainstalować bibliotek.' }
    & '.venv/Scripts/python.exe' -c 'from build_release import prepare_models; prepare_models()'
    if ($LASTEXITCODE -ne 0) { throw 'Nie udało się przygotować modeli OCR.' }
} finally {
    Pop-Location
}
