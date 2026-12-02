# Safety position

**OpenBridge Industrial HUD is an information layer. It is not a safety function and must never be used as one.**

- It does not replace machine guarding, emergency stops, lockout devices, certified anti-collision or
  person-detection systems, gas detectors or any other protective measure required on the site.
- A message can be late or lost (Wi-Fi, Bluetooth, a battery, a broker restart). The glasses can be off, out of
  range or not worn. Nothing on the site may depend on a message being seen.
- It is not certified to any functional-safety standard (IEC 61508, ISO 13849, ISO 3691-4, ...).

## What the software does to stay honest

- **Stale is never shown as safe.** A vehicle that stops reporting while in the caution or danger zone shows NO SIGNAL
  ("stay alert") instead of disappearing.
- **No silent drop.** Oversized, malformed or unknown messages are refused with a reason (HTTP 400, refusal counters
  on MQTT), never half-applied.
- **Priorities are fixed:** a vehicle in danger comes before an alarm, an alarm before a procedure. A higher severity
  of the same alarm needs a new acknowledgement.
- **Read-only to machines.** The Modbus poller only reads holding registers; nothing in the industrial screens writes
  to a PLC or starts a machine.
- **LAN only.** Public MQTT brokers and Modbus hosts are refused. The webhook binds to 127.0.0.1 unless told otherwise,
  and then requires a token.
- **Traceable.** Every acknowledgement, step and report is time-stamped with who and how (double tap, phone, voice).

## Wearing glasses on a site

The ENGO glasses are sports glasses, not certified PPE. Where eye protection is required, use certified safety
eyewear; ask ENGO / ActiveLook about their industrial safety-glasses offer (with Augmentalix). Check with the site's
safety officer that a heads-up display is acceptable for the task (driving a vehicle, working at height, ...).
