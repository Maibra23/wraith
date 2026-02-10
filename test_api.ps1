$body = '{"scenario":"A user wants to login with valid credentials"}'
$response = Invoke-RestMethod -Uri 'http://localhost:8000/analyze/' -Method POST -Body $body -ContentType 'application/json' -TimeoutSec 300
$response | ConvertTo-Json -Depth 10
