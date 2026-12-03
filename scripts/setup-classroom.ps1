$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8 = '1'
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Se necesita Python 3.11 para reproducir el entorno de clase.' }
}
# The lock records the exercised portable runtime. Upstream cert-issuer also
# declares safe-pysha3 for native/other adapters, which this Bitcoin path avoids.
& .\.venv\Scripts\python.exe -m pip install --no-deps -r requirements-classroom.lock.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudo instalar el entorno de clase.' }
& .\.venv\Scripts\python.exe -c "from app.main import app; from app.services.bitcoin_transaction import build_signed_transaction; from app.services.verification_service import verify_credential; print('Entorno portable importado correctamente')"
if ($LASTEXITCODE -ne 0) { throw 'Fallo la comprobacion del entorno.' }
if (-not (Test-Path '.env')) {
    & .\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; p=Path('.env'); text=Path('.env.example').read_text(encoding='utf-8'); p.write_text(text.replace('API_KEY=\n', 'API_KEY='+secrets.token_urlsafe(32)+'\n'), encoding='utf-8'); print('Se creo .env con una API_KEY nueva; el modo prepare permite consultar la evidencia sin emitir de nuevo.')"
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear la configuracion local.' }
}
Write-Output 'La configuracion de emisor y los secretos se conservan en .env y secrets/. No se regeneran.'
