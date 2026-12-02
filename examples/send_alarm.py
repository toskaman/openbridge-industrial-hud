#!/usr/bin/env python3
"""Send one alarm to the glasses, over HTTP or MQTT. Standard library only.

    python examples/send_alarm.py --http http://127.0.0.1:8795 --title "Low level tank 3" --value 18 --unit % --limit 20
    python examples/send_alarm.py --mqtt 127.0.0.1:1883 --severity critical --title "Press 7 overheating" --value 86
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hudkit.broker import publish  # noqa: E402  (any MQTT 3.1.1 broker; paho-mqtt works too)

ap = argparse.ArgumentParser()
ap.add_argument('--http', default=None, help='OpenBridge webhook base URL')
ap.add_argument('--mqtt', default=None, help='broker HOST:PORT (topic openbridge/hud/in/<source>)')
ap.add_argument('--token', default=None)
ap.add_argument('--id', default='tank-3/level')
ap.add_argument('--severity', default='warning', choices=['critical', 'warning', 'info'])
ap.add_argument('--title', default='Cuve 3 : niveau bas')
ap.add_argument('--value', type=float, default=None)
ap.add_argument('--unit', default='')
ap.add_argument('--limit', type=float, default=None)
ap.add_argument('--location', default='')
ap.add_argument('--source', default='python')
a = ap.parse_args()
msg = {k: v for k, v in dict(type='alarm', id=a.id, severity=a.severity, title=a.title, value=a.value, unit=a.unit,
                             limit=a.limit, location=a.location, source=a.source).items() if v not in (None, '')}
if a.mqtt:
    host, _, port = a.mqtt.partition(':')
    publish(host, int(port or 1883), 'openbridge/hud/in/%s' % a.source, json.dumps(msg).encode())
    print('published', msg)
else:
    req = urllib.request.Request((a.http or 'http://127.0.0.1:8795').rstrip('/') + '/hud', json.dumps(msg).encode(),
                                 {'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + a.token} if a.token else {})})
    print(urllib.request.urlopen(req, timeout=5).read().decode())
