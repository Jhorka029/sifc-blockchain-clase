$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$keyLine = Get-Content .env | Where-Object { $_ -match '^API_KEY=' } | Select-Object -First 1
if (-not $keyLine) { throw 'Falta API_KEY en .env' }
$headers = @{ 'X-API-Key' = $keyLine.Substring(8).Trim().Trim('"') }
$payload = Get-Content examples/certificate-request.json -Raw | ConvertFrom-Json
$payload.request_id = [guid]::NewGuid().ToString()
$payload.student.id = 'demo-local-1'
$payload.student.name = 'Estudiante de ejemplo'
$body = $payload | ConvertTo-Json -Depth 10
$job = Invoke-RestMethod http://127.0.0.1:8000/api/v1/certificates -Method Post -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
for ($i = 0; $i -lt 60; $i++) {
    $state = Invoke-RestMethod ('http://127.0.0.1:8000' + $job.status_url) -Headers $headers
    if ($state.status -in @('prepared','mock_issued','issued','failed','needs_review')) { break }
    Start-Sleep -Seconds 1
}
New-Item -ItemType Directory -Force data/demo | Out-Null
$state | ConvertTo-Json -Depth 20 | Set-Content -Encoding utf8 data/demo/job.json
$stage = if ($state.status -in @('mock_issued','issued')) { 'issued' } else { 'unsigned' }
Invoke-WebRequest ('http://127.0.0.1:8000/api/v1/certificates/' + $job.certificate_id + '/document?stage=' + $stage) -Headers $headers -OutFile data/demo/certificate.json
$state | Select-Object job_id,status,mode,blockchain_anchored,transaction_id,error_code,error_message
Write-Output 'Documento guardado en data/demo/certificate.json'
