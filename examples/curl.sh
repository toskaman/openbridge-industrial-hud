#!/bin/sh
# Send messages to the glasses with curl (OpenBridge webhook, default http://127.0.0.1:8795).
# Start OpenBridge first:  python demo.py run connector --keep   (or: openbridge glasses run --site --webhook 8795)
HUD=${HUD:-http://127.0.0.1:8795}
AUTH=${OB_HUD_TOKEN:+-H "Authorization: Bearer $OB_HUD_TOKEN"}

# 1. A critical machine alarm (needs a tap to acknowledge)
curl -s -X POST "$HUD/hud" $AUTH -H 'Content-Type: application/json' -d '{
  "type": "alarm", "id": "press-7/oil-temp", "severity": "critical",
  "title": "Surchauffe presse 7", "value": 86.4, "unit": "°C", "limit": 85,
  "location": "Ligne B - Poste 3", "source": "curl"
}'; echo

# 2. A short site message (work order)
curl -s -X POST "$HUD/hud" $AUTH -H 'Content-Type: application/json' -d '{
  "type": "info", "id": "wo-4521", "title": "Bon de travail #4521",
  "text": "Filtre hydraulique presse 7, avant 14 h", "ttl_s": 30, "source": "gmao"
}'; echo

# 3. A whole procedure from a file
curl -s -X POST "$HUD/hud" $AUTH -H 'Content-Type: application/json' --data-binary @../procedures/loto_press7.fr.json; echo

# 4. What the wearer did (acks, steps, report), as JSON
curl -s "$HUD/hud/events?after=0" $AUTH; echo

# 5. Clear the alarm when the machine is back to normal
curl -s -X POST "$HUD/hud" $AUTH -H 'Content-Type: application/json' -d '{"type":"clear","id":"press-7/oil-temp"}'; echo
