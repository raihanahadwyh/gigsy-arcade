
# Developer setup (Windows PowerShell):
# One virtual environment per service, Nuxt packages, Docker services.

$ErrorActionPreference = "Stop"

Set-Location (Join-Path $PSScriptRoot "..")

foreach ($svc in "gateway", "mystery", "kitchen", "quiz") {
    Write-Host "==> $svc"

    if (-not (Test-Path "$svc/.venv")) {
        conda run -n genai python -m venv "$svc/.venv"

        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create Python environment for $svc"
        }
    }

    & "$svc/.venv/Scripts/python.exe" -m pip install -q --upgrade pip

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to upgrade pip for $svc"
    }

    & "$svc/.venv/Scripts/python.exe" -m pip install -q -r "$svc/requirements.txt"

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install requirements for $svc"
    }
}

Push-Location web
try {
    npm ci --no-audit --no-fund

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install Nuxt dependencies"
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created .env. Fill in the values (see DEVELOPING.md)."
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis mailpit

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to start Docker services"
    }
}

Write-Host "Setup done. Next: scripts/start.ps1"
