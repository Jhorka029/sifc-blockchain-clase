$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path $PSScriptRoot -Parent
Set-Location $projectDirectory
$env:PYTHONUTF8 = '1'
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    throw 'Primero ejecuta scripts/setup-classroom.ps1 para instalar el entorno.'
}
$ready = $false
try { $ready = (Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2).status -eq 'ok' } catch {}
if (-not $ready) {
    New-Item -ItemType Directory -Force data | Out-Null
    Start-Process -FilePath (Join-Path $projectDirectory '.venv/Scripts/python.exe') -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $projectDirectory -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectDirectory 'data/api-launch.stdout.log') -RedirectStandardError (Join-Path $projectDirectory 'data/api-launch.stderr.log') | Out-Null
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Milliseconds 500
        try { $ready = (Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2).status -eq 'ok' } catch {}
        if ($ready) { break }
    }
}
if (-not $ready) { throw 'No se pudo iniciar la API. Revisa data/api-launch.stderr.log.' }
Start-Process 'http://127.0.0.1:8000/'
Write-Output 'Proyecto disponible en http://127.0.0.1:8000/'
