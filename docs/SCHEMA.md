# HUD message format: `openbridge.hud/1`

One JSON object per message, or a list of up to 50. UTF-8, at most 16 KiB. `"schema": "openbridge.hud/1"` is
optional; unknown fields are ignored. Every message has a `type` and an `id` (max 80 characters). `source` (who sent
it, max 60) is echoed in every answer.

The glasses' fonts are ASCII only: accents are folded on the glasses (é → e, ° dropped), not in your data. Keep titles
short: about 14 characters fit in the large font, 22 in the normal one.

## `alarm`

```json
{"type": "alarm", "id": "press-7/oil-temp", "severity": "critical", "title": "Press 7 overheating",
 "value": 86.4, "unit": "°C", "limit": 85, "location": "Line B - Station 3", "detail": "Hydraulic oil",
 "source": "plc-line-b", "requires_ack": true}
```

| Field | Required | Meaning |
|---|---|---|
| `severity` | yes | `critical` (red, pulsing frame), `warning` (orange) or `info` |
| `title` | yes | what is wrong, max 160 |
| `value`, `unit`, `limit` | no | shown large, with "limit 85" beside it |
| `location` / `detail` | no | one line under the value |
| `requires_ack` | no | default `true` for critical and warning, `false` for info |

Sending the same `id` again updates it in place (value, severity). The same or a lower severity stays acknowledged;
a higher one needs a new acknowledgement, and the reaction time is measured from that escalation.

## `clear`

```json
{"type": "clear", "id": "press-7/oil-temp"}
```

Removes an alarm (or a vehicle) with that id.

## `proximity`

```json
{"type": "proximity", "id": "forklift-12", "label": "Forklift 12", "distance_m": 4.2, "bearing_deg": -60,
 "speed_kmh": 8, "danger_m": 3, "caution_m": 8}
```

`bearing_deg`: 0 ahead, positive to the right, negative to the left, ±180 behind (relative to the wearer). Send
updates often (2 to 10 per second). Under `caution_m` (default 8) the screen shows CAUTION, under `danger_m`
(default 3) DANGER with a flashing frame. A vehicle that was in caution or danger and sends nothing for 3 s shows
NO SIGNAL until it reports again or is cleared.

## `procedure`

```json
{"type": "procedure", "id": "loto-press-7", "title": "Lockout press 7",
 "steps": [{"text": "Stop the press at the console", "check": "RUN light off"},
           {"text": "Fit your padlock and tag on Q1", "warning": "One padlock per person"}],
 "open": true}
```

Up to 40 steps; a step can be a plain string. `check` is shown in green under the step, `warning` in orange above
it. `open: false` stores it without taking over the screen (the wearer opens it from Site → Procedure).

## `info`

```json
{"type": "info", "id": "wo-4521", "title": "Work order #4521", "text": "Press 7 hydraulic filter, before 2 pm",
 "ttl_s": 30}
```

A card over the top of the screen for `ttl_s` seconds (default 8). A tap dismisses it.

## Answers: what the wearer did

Every answer is one JSON record:

```json
{"schema": "openbridge.hud/1", "event": "acked", "id": "press-7/oil-temp", "at": 1765011619.53, "by": "technician",
 "severity": "critical", "title": "Press 7 overheating", "via": "double tap", "source": "plc-line-b", "reaction_s": 5.1}
```

| `event` | When |
|---|---|
| `raised`, `severity`, `cleared` | an alarm appears, changes severity, is cleared |
| `acked` | the wearer acknowledged it (`reaction_s` from its current severity) |
| `zone`, `seen`, `track_cleared` | a vehicle changes zone, the wearer saw the alert, it is cleared |
| `procedure_started`, `step_done`, `step_undone`, `procedure_finished` | procedure progress; `procedure_finished` carries the full `report` (steps, times, total) |
| `info_seen` | the wearer dismissed a site message |

Where they go: MQTT `openbridge/hud/out/<event>/<id>`, `GET /hud/events?after=<seq>` on the webhook, the
`--webhook-callback` URL (POST, JSON), and `openbridge glasses hud` (state and last 20 records).
