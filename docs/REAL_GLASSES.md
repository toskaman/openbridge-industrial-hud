# Running and filming the demos on real ENGO glasses

*Done on 3 Dec 2026 on an ENGO 3 Photochromic, link held by the OpenBridge Companion on a Blackview BV9300 Pro, taps
sent by OpenBridge's control port (`demo.py serve --link phone --takeover`, then `demo.py play <demo> --auto-tap`):
[docs/media/real](media/real/).*

The videos in `docs/media` show that footage, with the explanations composed beside it
(`tools/render_videos.py --real`). To run or film the demos again on a real pair (ENGO 3, ENGO 3 Photochromic,
ENGO 2), about 20 minutes:

## 1. Prepare (once)

```bash
pip install bleak pillow
openbridge glasses set --hud-lang fr      # or en: the language of the glasses' own words
```

Close the ENGO app on the phone (the glasses accept one controller at a time), or start with `--link phone` if the
OpenBridge Companion is paired.

## 2. Run

```bash
python demo.py film alarm --link phone --mirror --lang fr   # PC without Bluetooth: the Companion holds the link
python demo.py film alarm --link ble --mirror --lang fr     # PC with Bluetooth
```

`film` waits for your real double taps (it beeps when it is time), pauses between demos so you can start and stop
the recording, and presses for you only if no tap arrives within 45 s. `--mirror` draws the same frames in HUD
Studio on the PC. Then `proximity`, `procedure`, `connector`, or `all`. On Windows, `film.cmd` wraps all this in a
menu with a 20-second connection test. French checklist: [TOURNAGE.md](TOURNAGE.md).

## 3. Film through the lens

- A phone behind the right lens, as close as possible, focus locked on the display (tap and hold on the screen).
  Lower the exposure: the micro-OLED is bright, the room should be darker.
- Brightness: Settings on the glasses, or `openbridge glasses run` → phone / watch controls.
- Keep the double tap in frame: it is the point of the demo.

## 4. Record the evidence

- Put the clip in OpenBridge's `docs/evidence/` with the date, the glasses model and firmware version
  (`openbridge glasses status`).
- Only then change the status line in the README from "not yet filmed on the real pair" to the date of the test.
  Until then, everything stays labelled SIMULATED.
