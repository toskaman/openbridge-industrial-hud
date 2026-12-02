<h1 align="center">OpenBridge Industrial HUD</h1>

<p align="center"><b>Site data in the technician's field of view, answered with a tap.</b><br>
Machine alarms, vehicle proximity and hands-free procedures on <a href="https://www.engoeyewear.com">ENGO</a> glasses
(<a href="https://www.activelook.net">ActiveLook by Microoled</a>), driven by <a href="https://github.com/toskaman/openbridge">OpenBridge</a>.</p>

<p align="center">
  <a href="docs/media/openbridge_engo_industrial_demo_en.mp4"><b>Watch the 3-minute film</b></a> ·
  <a href="https://toskaman.github.io/openbridge-industrial-hud/pitch/"><b>One-page overview</b></a> ·
  <a href="#run-it-in-5-minutes"><b>Run it</b></a> ·
  <a href="docs/SCHEMA.md"><b>Message format</b></a> ·
  <a href="README.fr.md">Français</a>
</p>

<p align="center"><sub>HARDWARE PARTNERS: <a href="https://www.engoeyewear.com">ENGO</a> heads-up display glasses,
powered by <a href="https://www.activelook.net">ActiveLook by Microoled</a></sub></p>

---

Any system on a site (a PLC, a SCADA, a CMMS, a location gateway, a Node-RED flow, a 5-line script) sends a small
JSON message. The wearer sees what matters, in large type, without taking anything out of a pocket, and answers with
a double tap on the temple of the ENGO 3. The answer (acknowledgement, step done, full report) goes back to the system
that asked, time-stamped.

```
 PLC (Modbus TCP) ──┐
 SCADA / Node-RED ──┼─ MQTT ──┐                                     ┌──> ENGO 3 (Bluetooth LE, from the PC or the phone)
 CMMS / RTLS ───────┴─ HTTP ──┴──> OpenBridge (screens, priorities) ─┤
                                         │                           └──> HUD Studio emulator (no glasses needed)
                     acks, steps, reports ┘──> MQTT openbridge/hud/out/#  ·  GET /hud/events  ·  callback URL
```

## Filmed on a real ENGO 3

<p align="center"><img src="docs/media/real/alarme_engo3_reel.gif" width="360" alt="Machine alarm on a real ENGO 3 Photochromic, filmed through the lens"></p>

The four demos running on a real **ENGO 3 Photochromic** (3 Dec 2026), filmed with a phone through the lens. The PC has
no Bluetooth: the OpenBridge Companion on the phone holds the link. **The double taps were sent by OpenBridge's control
port** (the wearer was holding the camera), so what this proves is the display path, not the tap gesture.
[Full film, 1 min 55](docs/media/real/00_film_4_demos_engo3_reel.mp4) ·
[alarm](docs/media/real/01_alarme_engo3_reel.mp4) · [forklift](docs/media/real/02_chariot_engo3_reel.mp4) ·
[procedure](docs/media/real/03_procedure_engo3_reel.mp4) · [connector](docs/media/real/04_connecteur_engo3_reel.mp4)
(cropped around the display, rotated upright, idle moments cut, no sound).

## The four demos

| | Demo | What it shows | Data path |
|---|---|---|---|
| <img src="docs/media/01_alarm_en.gif" width="300" alt="Machine alarm acknowledged with a tap"> | **1. Machine alarm** | Press 7 oil temperature rises past 80 °C (warning) then 85 °C (critical). The screen takes over; a double tap acknowledges; the time-stamped ack goes back to supervision; the alarm clears itself under 78 °C. | PLC Modbus TCP → OpenBridge poller · SCADA → MQTT |
| <img src="docs/media/02_proximity_en.gif" width="300" alt="Forklift approaching"> | **2. Vehicle proximity** | A forklift crosses in front: CAUTION under 8 m with side and speed, DANGER under 3 m. A second forklift's tag goes silent: the glasses say NO SIGNAL instead of clearing the alert. | RTLS / UWB gateway → HTTP webhook |
| <img src="docs/media/03_procedure_en.gif" width="300" alt="Hands-free lockout procedure"> | **3. Hands-free procedure** | The CMMS sends a 6-step lockout procedure. One step at a time, with its checkpoint; a double tap confirms it. The full report (who, what, when, how long) goes back to the CMMS. | CMMS → HTTP webhook → report back |
| <img src="docs/media/04_connector_en.gif" width="300" alt="Any system writes to the glasses"> | **4. One connector** | curl, Node-RED and a Python script write to the glasses. No SDK to embed, no app to write: one POST or one MQTT message. | HTTP · MQTT |

The videos directly in [`docs/media/`](docs/media) are rendered by `tools/render_videos.py`: the real OpenBridge code (hub,
screens, Modbus poller, ActiveLook frames) on a simulated clock, drawn by HUD Studio, OpenBridge's pixel-exact
304 × 256 ENGO 3 emulator. **They are labelled SIMULATED: they are not footage of the physical glasses.** Each run
also writes its audit trail (`*.audit.json`).

## Run it in 5 minutes

You need Python 3.10+, [OpenBridge](https://github.com/toskaman/openbridge) next to this folder (or `OPENBRIDGE_HOME`),
and Pillow for the emulator. Nothing else: the kit brings its own MQTT broker and PLC simulator.

```bash
git clone https://github.com/toskaman/openbridge
git clone https://github.com/toskaman/openbridge-industrial-hud
cd openbridge-industrial-hud
pip install pillow            # + bleak for --link ble
python demo.py check

python demo.py run alarm --link studio          # HUD Studio window, no glasses
python demo.py run all   --link ble             # real ENGO glasses over this PC's Bluetooth
python demo.py run all   --link phone           # PC without Bluetooth: the paired OpenBridge Companion holds the link
python demo.py run all   --link studio --auto-tap   # unattended: the player taps for the wearer
python demo.py film all  --link phone              # filming on real glasses: waits for your taps (film.cmd on Windows)
```

The console narrates each step and says when to double-tap. On ENGO 3, the double tap on the temple is the input
(the gesture sensor of ENGO 1 and 2 works too). The phone and watch buttons, and the voice, send the same events.

Render the videos yourself: `python demo.py render --lang en --gif` (needs ffmpeg).

## Plug in your own systems

Start OpenBridge with the feeds you need ([full reference](docs/INTEGRATION.md)):

```bash
openbridge glasses run --link ble --site \
  --mqtt 192.168.1.20:1883 \
  --webhook 8795 --webhook-host 0.0.0.0 --webhook-token "$TOKEN" \
  --modbus 192.168.1.50:502 --modbus-rules config/modbus_rules.json
```

Then send messages ([format](docs/SCHEMA.md)):

```bash
curl -X POST http://openbridge-pc:8795/hud -H "Authorization: Bearer $TOKEN" -d '{
  "type": "alarm", "id": "press-7/oil-temp", "severity": "critical",
  "title": "Press 7 overheating", "value": 86.4, "unit": "°C", "limit": 85, "location": "Line B" }'
```

| Feed | In | Out (what the wearer did) |
|---|---|---|
| HTTP webhook | `POST /hud` (JSON or a list, Bearer token off localhost) | `GET /hud/events?after=N`, `GET /hud/state`, optional callback URL |
| MQTT (LAN broker) | `openbridge/hud/in/#` | `openbridge/hud/out/<event>/<id>` |
| Modbus TCP | holding registers + thresholds with hysteresis ([rules](config/modbus_rules.json)) | through MQTT / webhook like the others |
| Control port | `openbridge glasses hud --message '{...}'` (127.0.0.1) | `openbridge glasses hud` (state) |

Examples: [curl](examples/curl.sh) · [PowerShell](examples/powershell.ps1) · [Python](examples/send_alarm.py) ·
[Mosquitto](examples/mosquitto.sh) · [Node-RED flow](examples/node-red-flow.json) · [procedures](procedures/).

## Design rules

- **Information layer, not a safety function.** It complements certified systems (guards, emergency stops,
  anti-collision); it never replaces them. See [docs/SAFETY.md](docs/SAFETY.md).
- **Stale is never shown as safe.** A vehicle tag that goes quiet in the danger or caution zone shows NO SIGNAL.
- **Priorities:** vehicle in danger > unacknowledged alarm > vehicle in caution > procedure > the wearer's own menus.
  When nothing needs them, the glasses hand back the screen the wearer was on.
- **Every answer is traced:** acknowledgements (with reaction time from the current severity), steps, reports.
- **LAN only:** public MQTT brokers and Modbus devices are refused; the webhook needs a token off localhost.
- **Designed for the real optics:** 24 / 38 / 64 px fonts, the measured visible window of the ENGO 3, red-green
  palette, no accents on the glasses (their fonts are ASCII; see the [firmware requests](https://github.com/toskaman/openbridge/blob/main/docs/partners/engo/ENGO_FEATURE_REQUESTS.md)).

## Status

| Part | Status |
|---|---|
| Industrial screens, feeds, ack / step / report trail | In OpenBridge (`src/glasses/industrial.py`, `industrial_feed.py`), unit-tested |
| End-to-end chain PLC → Modbus → OpenBridge, MQTT in/out, webhook | Tested on loopback (this repo's `tests/`) |
| Rendering | HUD Studio emulator: SIMULATED |
| On real ENGO 3 glasses | **Display filmed on a real ENGO 3 Photochromic on 3 Dec 2026** through the phone link ([videos](docs/media/real/)). Taps sent by OpenBridge's control port, not yet by the temple. [How to film it](docs/REAL_GLASSES.md) |

## Layout

```
demo.py                 one command per demo (check, studio, run, render)
hudkit/broker.py        small MQTT 3.1.1 broker (demo only)
hudkit/plc_sim.py       Modbus TCP PLC simulator (registers 40001-40004)
hudkit/scenarios.py     the four timelines (FR / EN), shared by the live demo and the videos
hudkit/live.py          plays a timeline through the real transports
tools/render_videos.py  renders the videos with OpenBridge + HUD Studio
config/, procedures/, examples/, docs/
```

AGPL-3.0, like OpenBridge. ENGO and ActiveLook are trademarks of their owners and are named here as OpenBridge
hardware partners.
