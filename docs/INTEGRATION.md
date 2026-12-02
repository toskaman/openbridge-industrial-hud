# Integrating a site with OpenBridge and ENGO glasses

This is for the person who connects the glasses to what a site already has. Nothing is installed on the PLC, the
SCADA or the CMMS: they send messages, OpenBridge draws them, the glasses show them.

## 1. Where OpenBridge runs

A Windows or Linux PC on the site network (an industrial mini PC is enough), Python 3.10+, the OpenBridge checkout.
The glasses link to it in one of two ways:

- `--link ble`: the PC's own Bluetooth (`pip install bleak`), the glasses within about 10 m;
- `--link phone`: the wearer's Android phone (OpenBridge Companion, paired once) holds the Bluetooth link and relays
  over the network. That is the option for a technician who moves around the site.

`--mirror` also draws every frame in HUD Studio on the PC, for a supervisor or a demo screen.

## 2. Choose the feeds

```bash
openbridge glasses run --link phone --site --operator "j.martin" \
  --mqtt 10.0.0.20:1883 --mqtt-topic "openbridge/hud/in/#" --mqtt-user hud \
  --webhook 8795 --webhook-host 10.0.0.31 --webhook-token "$OB_HUD_TOKEN" --webhook-callback http://10.0.0.40/gmao/hud \
  --modbus 10.0.0.50:502 --modbus-rules site/modbus_rules.json
```

| Option | Effect |
|---|---|
| `--site` | industrial screens on (implied by any feed) and the Site entry first on the glasses' home |
| `--mqtt HOST[:PORT]` | subscribe to `--mqtt-topic`; answers published under `openbridge/hud/out/`; password from `OB_MQTT_PASSWORD`. LAN brokers only. |
| `--webhook PORT` | `POST /hud`, `GET /hud/state`, `GET /hud/events?after=N`. Bound to 127.0.0.1 unless `--webhook-host`; any other address needs a token (`--webhook-token` or `OB_HUD_TOKEN`). |
| `--webhook-callback URL` | every answer POSTed there as JSON (fire and forget, 5 s timeout) |
| `--modbus HOST[:PORT]` + `--modbus-rules FILE` | poll holding registers (function 3) and raise / clear alarms from thresholds. LAN devices only. |
| `--operator NAME` | the `by` field of every answer |

## 3. Modbus rules

```json
{"unit": 1, "interval": 0.5, "rules": [
  {"id": "press-7/oil-temp", "register": 0, "scale": 0.1, "title": "Press 7 overheating", "unit": "°C",
   "warning": 80, "critical": 85, "clear": 78, "location": "Line B - Station 3"},
  {"id": "comp-2/pressure", "register": 1, "scale": 0.1, "title": "Low pressure", "unit": "bar",
   "warning": 6.5, "below": true, "clear": 6.8, "location": "Compressor 2"}
]}
```

`register` is the offset (40001 = 0). `scale` multiplies the raw value; `signed` reads two's complement. `below: true`
watches for low values. Between `clear` and the threshold, the alarm stays (hysteresis): no flicker on a noisy value.
OpenBridge only reads: it never writes to a PLC.

## 4. Mapping existing systems

| You have | Send |
|---|---|
| SCADA / HMI alarms | MQTT bridge or a script: one `alarm` per active alarm, `clear` when it goes back to normal |
| Node-RED | an `mqtt out` node on `openbridge/hud/in/<name>` ([example flow](../examples/node-red-flow.json)) |
| CMMS / work orders | `POST /hud` with an `info` (new order) or a `procedure` (the order's steps); listen for `procedure_finished` |
| RTLS / UWB / radar anti-collision | `proximity` messages several times a second, relative to the wearer's tag |
| Anything else | `curl`, PowerShell, Python: see [examples/](../examples) |

## 5. Answers back

Subscribe to `openbridge/hud/out/#`, poll `GET /hud/events?after=<last seq>`, or give a callback URL. Store them: the
`procedure_finished` record is a complete, time-stamped report of the intervention.

## 6. Before a pilot

- Read [SAFETY.md](SAFETY.md) with the site's safety officer.
- Test with `--link studio` first, then on the real glasses ([REAL_GLASSES.md](REAL_GLASSES.md)).
- Check the visible window on your pair: `openbridge glasses set --x-offset N` if a screen edge is cut.
