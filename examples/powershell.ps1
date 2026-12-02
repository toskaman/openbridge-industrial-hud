# Send an alarm to the glasses from Windows PowerShell (OpenBridge webhook on this PC).
$hud = if ($env:HUD) { $env:HUD } else { 'http://127.0.0.1:8795' }
$headers = @{}
if ($env:OB_HUD_TOKEN) { $headers['Authorization'] = "Bearer $($env:OB_HUD_TOKEN)" }
$alarm = @{
  type = 'alarm'; id = 'comp-2/pressure'; severity = 'warning'
  title = 'Pression basse'; value = 5.8; unit = 'bar'; limit = 6.5
  location = 'Compresseur 2'; source = 'powershell'
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$hud/hud" -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($alarm))
# Answers from the wearer:
Invoke-RestMethod -Uri "$hud/hud/events?after=0" -Headers $headers | ConvertTo-Json -Depth 5
