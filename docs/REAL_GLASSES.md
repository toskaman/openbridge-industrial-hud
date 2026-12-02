# Running and filming the demos on real ENGO glasses

The videos in `docs/media` come from the emulator. To show the same thing on a real pair (ENGO 3, ENGO 3
Photochromic, ENGO 2), about 20 minutes:

## 1. Prepare (once)

```bash
pip install bleak pillow
openbridge glasses set --hud-lang fr      # or en: the language of the glasses' own words
```

Close the ENGO app on the phone (the glasses accept one controller at a time), or start with `--link phone` if the
OpenBridge Companion is paired.

## 2. Run

```bash
python demo.py run alarm --link ble --mirror --lang fr
```

`--mirror` opens HUD Studio on the PC and draws the same frames: film the PC screen and the glasses together. The
console says when to double-tap. Then `proximity`, `procedure`, `connector`, or `all`.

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
