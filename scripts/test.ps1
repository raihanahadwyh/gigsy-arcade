
#!/usr/bin/env pwsh
# Run every service's tests with the practice model,
# then run the evaluation harness and model switch check.

$ErrorActionPreference = "Stop"

# Move to the project root directory
Set-Location (Join-Path $PSScriptRoot "..")

# Run each service's tests
$services = @("gateway", "mystery", "kitchen", "quiz")

foreach ($svc in $services) {
    Write-Host "==> $svc tests" -ForegroundColor Cyan

    # Change to the service directory
    Push-Location $svc

    try {
        # Run pytest using this service's virtual environment
        & ".\.venv\Scripts\python.exe" -m pytest -q tests

        if ($LASTEXITCODE -ne 0) {
            throw "$svc tests failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        # Return to the project root
        Pop-Location
    }
}

# Run evaluation harness with practice model
Write-Host "==> Evaluation harness" -ForegroundColor Cyan

& ".\gateway\.venv\Scripts\python.exe" evals/run.py --model fake

if ($LASTEXITCODE -ne 0) {
    throw "Evaluation harness failed with exit code $LASTEXITCODE"
}

# Run model switch check
& ".\gateway\.venv\Scripts\python.exe" evals/model_switch_check.py

if ($LASTEXITCODE -ne 0) {
    throw "Model switch check failed with exit code $LASTEXITCODE"
}
