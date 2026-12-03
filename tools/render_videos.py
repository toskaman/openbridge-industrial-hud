"""Render the demo videos: the four scenarios played through the real OpenBridge code on a simulated clock.

With --real DIR (alarm.mp4, proximity.mp4, procedure.mp4, connector.mp4: takes filmed through the lens of a real
ENGO 3, cropped upright, starting 0.5 s before the scenario's t=0), the right pane shows that footage instead of the
emulator, and the videos say so. Without it:
What is real: the OpenBridge glasses hub and its industrial screens, the ActiveLook frames they produce, the HUD Studio
renderer (pixel-exact 304 x 256 ENGO 3 emulator), the Modbus TCP poller reading the PLC simulator over a socket.
What is simulated: the clock (so the videos are reproducible), the site systems (PLC, RTLS, CMMS), the wearer's taps.
The videos are labelled SIMULATED on every frame: they are not footage of the physical glasses.

    python tools/render_videos.py --out docs/media --lang fr [--only alarm] [--gif]
(needs an OpenBridge checkout on the path: run it through `python demo.py render`.)
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))

from hudkit import plc_sim as P                        # noqa: E402
from hudkit.scenarios import ALL, localise              # noqa: E402

W, H = 1920, 1080
FPS = 15
BG = (7, 11, 20)
PANEL = (14, 20, 34)
LINE = (34, 44, 66)
TXT = (232, 236, 245)
SUB = (150, 162, 186)
MUTED = (98, 110, 134)
ACC = (45, 212, 191)          # teal (OpenBridge site accent)
LIME = (163, 230, 53)
WARN = (251, 146, 60)
ALERT = (244, 63, 94)


def font(name, size):
    cands = {
        'reg': ['/usr/share/fonts/opentype/inter/Inter-Regular.otf', 'C:/Windows/Fonts/segoeui.ttf', 'DejaVuSans.ttf'],
        'semi': ['/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', 'C:/Windows/Fonts/seguisb.ttf', 'DejaVuSans-Bold.ttf'],
        'bold': ['/usr/share/fonts/opentype/inter/Inter-Bold.otf', 'C:/Windows/Fonts/segoeuib.ttf', 'DejaVuSans-Bold.ttf'],
        'mono': ['/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 'C:/Windows/Fonts/consola.ttf', 'DejaVuSansMono.ttf'],
    }[name]
    for c in cands:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _f(name, size, _cache={}):
    key = (name, size)
    if key not in _cache:
        _cache[key] = font(name, size)
    return _cache[key]


def wrap_px(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if draw.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


T = {
    'fr': {'sim': 'SIMULÉ · rendu HUD Studio (émulateur ENGO 3, 304×256 pixel-exact), pas une capture des lunettes',
           'glasses': 'Ce que voit le porteur', 'log': 'Flux du site', 'partners': 'ENGO · ActiveLook by Microoled, partenaires matériels d\'OpenBridge',
           'tap': 'DOUBLE TAP', 'temp': 'Température huile presse 7 (registre 40001)', 'map': 'Vue de dessus (passerelle RTLS)',
           'steps': 'Procédure : rapport en direct', 'payload': 'Dernier message envoyé', 'demo': 'Démo',
           'intro1': 'Light AR pour l\'industrie', 'intro2': 'Quatre démonstrations OpenBridge sur lunettes ENGO 3',
           'intro3': 'Alarmes machine · Proximité engins · Procédures mains libres · Un connecteur pour tout le site',
           'real': 'Vraies ENGO 3 Photochromic filmées à travers le verre, 3 déc. 2026 · taps envoyés par le PC',
           'tap_pc': 'TAP ENVOYÉ PAR LE PC', 'intro_real': 'Filmé sur de vraies lunettes ENGO 3 Photochromic',
           'you': 'vous', 'warn': 'alerte', 'crit': 'critique', 'outro1': 'Le code, les simulateurs et ces vidéos sont ouverts',
           'outro2': 'github.com/toskaman/openbridge-industrial-hud'},
    'en': {'sim': 'SIMULATED · HUD Studio render (ENGO 3 emulator, pixel-exact 304×256), not footage of the glasses',
           'glasses': 'What the wearer sees', 'log': 'Site feed', 'partners': 'ENGO · ActiveLook by Microoled, OpenBridge hardware partners',
           'tap': 'DOUBLE TAP', 'temp': 'Press 7 oil temperature (register 40001)', 'map': 'Top view (RTLS gateway)',
           'steps': 'Procedure: live report', 'payload': 'Last message sent', 'demo': 'Demo',
           'intro1': 'Light AR for industry', 'intro2': 'Four OpenBridge demos on ENGO 3 glasses',
           'intro3': 'Machine alarms · Vehicle proximity · Hands-free procedures · One connector for the whole site',
           'real': 'Real ENGO 3 Photochromic filmed through the lens, 3 Dec 2026 · taps sent by the PC',
           'tap_pc': 'TAP SENT BY THE PC', 'intro_real': 'Filmed on real ENGO 3 Photochromic glasses',
           'you': 'you', 'warn': 'warning', 'crit': 'critical', 'outro1': 'The code, the simulators and these videos are open',
           'outro2': 'github.com/toskaman/openbridge-industrial-hud'},
}


def describe(rec, lang):
    """Audit record from the engine -> one line for the side panel."""
    fr = lang == 'fr'
    e, i = rec['event'], rec['id']
    if e == 'raised':
        v = rec.get('value')
        sev = {'critical': 'CRITIQUE' if fr else 'CRITICAL', 'warning': 'ALERTE' if fr else 'WARNING'}.get(rec.get('severity'), 'INFO')
        return ('%s %s %s' % (sev, i, ('%.1f' % v) if v is not None else '')).strip(), ALERT if rec.get('severity') == 'critical' else WARN
    if e == 'severity':
        sev = {'critical': 'CRITIQUE' if fr else 'CRITICAL', 'warning': 'ALERTE' if fr else 'WARNING'}.get(rec['severity'], 'INFO')
        v = rec.get('value')
        return ('%s %s %s' % (sev, i, ('%.1f' % v) if v is not None else '')).strip(), ALERT if rec['severity'] == 'critical' else WARN
    if e == 'acked':
        return ('Acquittée en %.1f s -> MQTT out/acked' if fr else 'Acked in %.1f s -> MQTT out/acked') % rec['reaction_s'], LIME
    if e == 'cleared':
        return ('Levée : %s' if fr else 'Cleared: %s') % i, ACC
    if e == 'zone':
        z = rec['zone']
        name = {'danger': 'DANGER', 'caution': 'ATTENTION' if fr else 'CAUTION', 'clear': 'DÉGAGÉ' if fr else 'CLEAR'}[z]
        return '%s %s %.1f m' % (name, i, rec['distance_m']), ALERT if z == 'danger' else WARN if z == 'caution' else ACC
    if e == 'seen':
        return ('Vu par le porteur : %s' if fr else 'Seen by the wearer: %s') % i, LIME
    if e == 'procedure_started':
        return ('Procédure reçue : %d étapes' if fr else 'Procedure received: %d steps') % rec['steps'], ACC
    if e == 'step_done':
        return ('Étape %d/%d validée' if fr else 'Step %d/%d done') % (rec['step'], rec['of']), LIME
    if e == 'procedure_finished':
        return ('Rapport -> GMAO : %.0f s au total' if fr else 'Report -> CMMS: %.0f s total') % rec['report']['total_s'], LIME
    if e == 'info_seen':
        return ('Lu par le porteur : %s' if fr else 'Read by the wearer: %s') % i, LIME
    return '%s %s' % (e, i), SUB


class VClock:
    def __init__(self, t=1_765_011_600.0):        # a weekday morning, 09:00 Paris
        self.t0 = self.t = t

    def __call__(self):
        return self.t


def compose_frame(scn, lang, idx, total, t, lens, caption, log, visual, tap_age, real=False):
    tr = T[lang]
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    # header
    d.text((60, 34), 'OpenBridge', font=_f('bold', 30), fill=TXT)
    ox = 60 + d.textlength('OpenBridge', font=_f('bold', 30)) + 10
    d.text((ox, 34), '× ENGO', font=_f('bold', 30), fill=ACC)
    d.text((60, 76), '%s %d/%d · %s' % (tr['demo'], idx, total, scn.t(lang)), font=_f('semi', 24), fill=SUB)
    x = W - 60
    for s in reversed(scn.sources):
        w = d.textlength(s, font=_f('semi', 20)) + 28
        d.rounded_rectangle((x - w, 40, x, 76), 18, outline=LINE, width=2)
        d.text((x - w + 14, 47), s, font=_f('semi', 20), fill=TXT)
        x -= w + 30
        if s != scn.sources[0]:
            d.text((x + 6, 44), '→', font=_f('semi', 22), fill=MUTED)
    d.line((60, 118, W - 60, 118), fill=LINE, width=2)
    # caption
    d.rounded_rectangle((60, 140, 840, 360), 18, fill=PANEL)
    lines = wrap_px(d, caption or '', _f('semi', 29), 720)
    for k, ln in enumerate(lines[:6]):
        d.text((90, 166 + k * 40), ln, font=_f('semi', 29), fill=TXT)
    # visual
    d.rounded_rectangle((60, 380, 840, 700), 18, fill=PANEL)
    visual(d, im, (60, 380, 840, 700))
    # log
    d.rounded_rectangle((60, 720, 840, 1010), 18, fill=PANEL)
    d.text((90, 736), tr['log'].upper(), font=_f('semi', 18), fill=MUTED)
    for k, (ts, line, colour) in enumerate(log[-7:]):
        d.text((90, 770 + k * 33), '%5.1f s' % ts, font=_f('mono', 20), fill=MUTED)
        d.text((190, 770 + k * 33), line[:52], font=_f('mono', 20), fill=colour)
    # glasses
    gx, gy = 900, 150
    d.text((gx, gy - 6), tr['glasses'].upper(), font=_f('semi', 18), fill=MUTED)
    if real:                                    # the filmed lens, centred in the same 912 px pane
        gx += (912 - lens.width) // 2
    frame_box = (gx - 6, gy + 24, gx + lens.width + 6, gy + 30 + lens.height)
    d.rounded_rectangle(frame_box, 26, outline=LINE, width=3)
    im.paste(lens, (gx, gy + 27))
    if tap_age is not None and tap_age < 1.2:
        a = tap_age / 1.2
        cx, cy = gx + lens.width - 40, gy + 70
        for r in (28 + 60 * a, 18 + 40 * a):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=LIME, width=4)
        label = tr['tap_pc'] if real else tr['tap']
        tw = d.textlength(label, font=_f('bold', 26))
        d.rounded_rectangle((cx - tw - 70, cy - 22, cx - 50, cy + 22), 22, fill=LIME)
        d.text((cx - tw - 60, cy - 16), label, font=_f('bold', 26), fill=BG)
    d.text((900, gy + 40 + lens.height), tr['real'] if real else tr['sim'], font=_f('reg', 18), fill=MUTED)
    # footer + progress
    d.text((900, 1010), tr['partners'], font=_f('reg', 18), fill=MUTED)
    d.rectangle((60, 1046, W - 60, 1050), fill=LINE)
    d.rectangle((60, 1046, 60 + int((W - 120) * min(1, t / scn.duration)), 1050), fill=ACC)
    return im


# ---------------------------------------------------------------- scenario visuals

def visual_alarm(series, lang):
    def draw(d, im, box):
        x0, y0, x1, y1 = box
        d.text((x0 + 30, y0 + 16), T[lang]['temp'].upper(), font=_f('semi', 18), fill=MUTED)
        px0, py0, px1, py1 = x0 + 80, y0 + 60, x1 - 30, y1 - 40
        lo, hi = 65.0, 92.0

        def Y(v):
            return py1 - (v - lo) / (hi - lo) * (py1 - py0)
        for v, c, lab in ((80, WARN, '80 °C ' + T[lang]['warn']), (85, ALERT, '85 °C ' + T[lang]['crit'])):
            d.line((px0, Y(v), px1, Y(v)), fill=c, width=2)
            d.text((px1 - d.textlength(lab, font=_f('reg', 16)), Y(v) - 22), lab, font=_f('reg', 16), fill=c)
        for v in (70, 75, 90):
            d.text((x0 + 26, Y(v) - 10), '%d' % v, font=_f('mono', 16), fill=MUTED)
        if len(series) > 1:
            span = 40.0
            pts = [(px0 + (ts / span) * (px1 - px0), Y(v)) for ts, v in series]
            d.line(pts, fill=TXT, width=4)
            lx, ly = pts[-1]
            v = series[-1][1]
            c = ALERT if v >= 85 else WARN if v >= 80 else ACC
            d.ellipse((lx - 8, ly - 8, lx + 8, ly + 8), fill=c)
            d.text((lx + 12 if lx < px1 - 140 else lx - 130, ly - 40), '%.1f °C' % v, font=_f('bold', 28), fill=c)
    return draw


def visual_map(state, lang):
    def draw(d, im, box):
        x0, y0, x1, y1 = box
        d.text((x0 + 30, y0 + 16), T[lang]['map'].upper(), font=_f('semi', 18), fill=MUTED)
        cx, cy, s = (x0 + x1) // 2, y0 + 190, 13.0
        for r, c in ((8, WARN), (3, ALERT)):
            d.ellipse((cx - r * s, cy - r * s, cx + r * s, cy + r * s), outline=c, width=2)
        d.rectangle((x0 + 40, cy - 34, x1 - 40, cy - 30), fill=LINE)
        d.rectangle((x0 + 40, cy + 30, x1 - 40, cy + 34), fill=LINE)
        d.polygon([(cx, cy - 14), (cx - 10, cy + 10), (cx + 10, cy + 10)], fill=TXT)
        d.text((cx + 14, cy + 6), T[lang]['you'], font=_f('reg', 18), fill=SUB)
        for tid, (x, y, st, label) in state.items():
            px, py = cx + x * s, cy - y * s
            if not (x0 + 10 < px < x1 - 10 and y0 + 40 < py < y1 - 10):
                continue
            c = {'danger': ALERT, 'caution': WARN, 'lost': MUTED}.get(st, ACC)
            d.rounded_rectangle((px - 16, py - 10, px + 16, py + 10), 4, fill=c if st != 'lost' else None,
                                outline=c, width=3)
            d.text((px + 20, py - 12), label + (' ?' if st == 'lost' else ''), font=_f('semi', 18), fill=c)
    return draw


def visual_steps(eng_ref, lang):
    def draw(d, im, box):
        x0, y0, x1, y1 = box
        d.text((x0 + 30, y0 + 16), T[lang]['steps'].upper(), font=_f('semi', 18), fill=MUTED)
        eng = eng_ref[0]
        p = eng.procedure if eng else None
        last = eng_ref[1]
        if p is None and last is None:
            return
        rep = p.report() if p is not None else last
        for k, s in enumerate(rep['steps']):
            y = y0 + 50 + k * 34
            done = s['done_at'] is not None
            cur = p is not None and not done and k == p.step
            c = LIME if done else TXT if cur else MUTED
            d.text((x0 + 30, y), '✓' if done else '›' if cur else '·', font=_f('bold', 24), fill=c)
            d.text((x0 + 64, y + 2), s['text'][:44], font=_f('semi' if cur else 'reg', 21), fill=c)
            if done:
                d.text((x1 - 90, y + 4), '%5.1f s' % s['took_s'], font=_f('mono', 18), fill=MUTED)
        if rep.get('total_s'):
            d.text((x0 + 30, y1 - 44), ('Total %.0f s · rapport envoyé à la GMAO' if lang == 'fr' else
                                        'Total %.0f s · report sent to the CMMS') % rep['total_s'], font=_f('semi', 21), fill=LIME)
    return draw


def visual_payload(last, lang):
    def draw(d, im, box):
        x0, y0, x1, y1 = box
        d.text((x0 + 30, y0 + 16), T[lang]['payload'].upper(), font=_f('semi', 18), fill=MUTED)
        if not last:
            return
        label, msg = last[0]
        d.text((x0 + 30, y0 + 48), label[:62], font=_f('mono', 18), fill=ACC)
        body = json.dumps({k: v for k, v in msg.items() if k != 'source'}, ensure_ascii=False, indent=1)
        lines = []
        for ln in body.splitlines():
            lines += textwrap.wrap(ln, 58, subsequent_indent='   ') or ['']
        for k, ln in enumerate(lines[:10]):
            d.text((x0 + 30, y0 + 84 + k * 22), ln, font=_f('mono', 18), fill=TXT)
    return draw


# ---------------------------------------------------------------- the player

class RealClip:
    """Frames of a filmed take, read in step with the scenario clock (clip starts 0.5 s before t=0)."""
    LEAD = 0.5

    def __init__(self, path, fps, size=768):
        import subprocess as sp
        self.size, self.fps, self.n = size, fps, 0
        self.p = sp.Popen(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', 'fps=%d,scale=%d:%d:flags=lanczos' % (fps, size, size),
                           '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=sp.PIPE, bufsize=10 ** 8)
        self.last = Image.new('RGB', (size, size))

    def at(self, t):
        want = int(round((t + self.LEAD) * self.fps))
        while self.n <= want:
            buf = self.p.stdout.read(self.size * self.size * 3)
            if len(buf) < self.size * self.size * 3:
                break
            self.last = Image.frombytes('RGB', (self.size, self.size), buf)
            self.n += 1
        return self.last


def render_scenario(scn, lang, frames_dir, idx, total, fps=FPS, real=None):
    from src.glasses import hub as G
    from src.glasses import industrial as IND
    from src.glasses import industrial_feed as FEED
    from src.glasses.preview import to_image

    clock = VClock()
    hub = G.Hub(link=G.NullLink(), settings={'grant': [], 'language': lang, 'hud_language': lang}, clock=clock)
    hub.ctx.input = 'tap'
    hub.ctx.glasses_battery = 81
    hub.ctx.linked = True
    eng = hub.attach_industrial(IND.Industrial(clock=clock, operator='technicien'))
    lock = threading.RLock()
    log, series, track_state, last_payload = [], [], {}, []
    proc_ref = [eng, None]
    eng.listeners.append(lambda rec: log.append((clock.t - clock.t0, *describe(rec, lang))))

    def _keep_report(rec):
        if rec['event'] == 'procedure_finished':
            proc_ref[1] = rec['report']
    eng.listeners.append(_keep_report)

    plc = poller = None
    if scn.plc is not None:
        plc = P.PLC('127.0.0.1', 0).start()
        rules = json.loads((KIT / 'config' / ('modbus_rules.json' if lang == 'fr' else 'modbus_rules.en.json')).read_text(encoding='utf-8'))
        poller = FEED.ModbusPoller(eng, '127.0.0.1', plc.port, rules=rules['rules'], hub=hub, lock=lock,
                                   source='plc-ligne-b')
    if scn.id == 'alarm':
        visual = visual_alarm(series, lang)
    elif scn.id == 'proximity':
        visual = visual_map(track_state, lang)
    elif scn.id == 'procedure':
        visual = visual_steps(proc_ref, lang)
    else:
        visual = visual_payload(last_payload, lang)

    steps = sorted(scn.steps, key=lambda s: s[0])
    caption, i, n, next_poll, next_track, last_tap = '', 0, 0, 0.0, 0.0, None
    hub.redraw(force=True)
    while True:
        t = n / fps
        clock.t = clock.t0 + t
        if plc is not None:
            for reg, val in scn.plc(t).items():
                plc.set(reg, val)
            if t >= next_poll:
                poller.poll_once()
                series.append((t, plc.get(P.OIL) / 10.0))
                next_poll = t + 0.5
        if scn.tracks is not None and t >= next_track:
            msgs = [localise(m, lang) for m in scn.tracks(t)]
            if msgs:
                hub.hud(msgs)
            for m in msgs:
                tr = eng.tracks.get(m['id'])
                b = math.radians(m['bearing_deg'])
                track_state[m['id']] = (m['distance_m'] * math.sin(b), m['distance_m'] * math.cos(b),
                                        eng.track_state(tr) if tr else 'clear', m['label'])
            for tid in list(track_state):
                tr = eng.tracks.get(tid)
                if tr is None:
                    track_state.pop(tid)
                else:
                    x, y, _, lab = track_state[tid]
                    track_state[tid] = (x, y, eng.track_state(tr), lab)
            next_track = t + 0.25
        while i < len(steps) and steps[i][0] <= t:
            st = steps[i]
            i += 1
            if st[1] == 'caption':
                caption = st[2][lang]
            elif st[1] == 'hud':
                msg = localise(st[3], lang)
                log.append((t, ('-> ' + st[4]) if len(st[4]) < 50 else ('-> ' + st[4][:47] + '...'), SUB))
                last_payload[:] = [(st[4], msg)]
                hub.hud(msg)
            elif st[1] == 'tap':
                hub.press('next')
                last_tap = t
        hub.tick()
        frame = hub.redraw(force=True)
        lens = real.at(t) if real is not None else to_image(frame, 'ENGO 3', 'lens', 3)
        img = compose_frame(scn, lang, idx, total, t, lens, caption, log, visual,
                            None if last_tap is None else t - last_tap, real=real is not None)
        img.save(frames_dir / ('%05d.png' % n), compress_level=1)
        n += 1
        if t >= scn.duration:
            break
    if plc is not None:
        poller.stop()
        plc.stop()
    return n, eng


def title_card(lang, lines, n_frames, frames_dir, start, accent_line=None):
    # fade-in over the first ~0.3 s whatever the frame rate
    tr = T[lang]
    for k in range(n_frames):
        im = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(im)
        a = min(1.0, k / 8.0)
        col = tuple(int(c * a + BG[j] * (1 - a)) for j, c in enumerate(TXT))
        y = 380
        for j, (txt, size, weight, colour) in enumerate(lines):
            colour = tuple(int(c * a + BG[q] * (1 - a)) for q, c in enumerate(colour))
            w = d.textlength(txt, font=_f(weight, size))
            d.text(((W - w) / 2, y), txt, font=_f(weight, size), fill=colour)
            y += size + 30
        w = d.textlength(tr['partners'], font=_f('reg', 20))
        d.text(((W - w) / 2, 980), tr['partners'], font=_f('reg', 20), fill=MUTED)
        im.save(frames_dir / ('%05d.png' % (start + k)), compress_level=1)
    return n_frames


def encode(frames_dir, out, fps=FPS):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', str(frames_dir / '%05d.png'),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', '30',
                    '-movflags', '+faststart', str(out)], check=True)


def make_gif(mp4, gif, start, length, width=640):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(start), '-t', str(length), '-i', str(mp4), '-vf',
                    'fps=10,scale=%d:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4' % width,
                    str(gif)], check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=str(KIT / 'docs' / 'media'))
    ap.add_argument('--lang', choices=['fr', 'en'], default='fr')
    ap.add_argument('--only', default=None, help='one scenario id')
    ap.add_argument('--gif', action='store_true', help='also make short GIFs for the README')
    ap.add_argument('--no-full', action='store_true', help='skip the combined film')
    ap.add_argument('--real', default=None, help='folder with the takes filmed on real glasses (see the docstring)')
    a = ap.parse_args(argv)
    if shutil.which('ffmpeg') is None:
        sys.exit('ffmpeg is needed to encode the videos')
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names = [a.only] if a.only else list(ALL)
    total = len(ALL)
    made = []
    full = Path(tempfile.mkdtemp(prefix='hud_full_'))
    fn = 0
    tr = T[a.lang]
    vfps = 30 if a.real else FPS
    if not a.only and not a.no_full:
        lines = [('OpenBridge × ENGO', 64, 'bold', TXT), (tr['intro1'], 40, 'semi', ACC), (tr['intro2'], 30, 'reg', SUB)]
        if a.real:
            lines.append((tr['intro_real'], 28, 'semi', LIME))
        lines.append((tr['intro3'], 24, 'reg', MUTED))
        fn += title_card(a.lang, lines, 4 * vfps, full, fn)
    for name in names:
        scn = ALL[name]
        idx = list(ALL).index(name) + 1
        tmp = Path(tempfile.mkdtemp(prefix='hud_%s_' % name))
        clip = Path(a.real) / ('%s.mp4' % name) if a.real else None
        fps = 30 if clip else FPS
        n, eng = render_scenario(scn, a.lang, tmp, idx, total, fps=fps, real=RealClip(clip, fps) if clip else None)
        mp4 = out / ('%02d_%s_%s.mp4' % (idx, name, a.lang))
        encode(tmp, mp4, fps)
        made.append(str(mp4))
        (out / ('%02d_%s_%s.audit.json' % (idx, name, a.lang))).write_text(
            json.dumps({'note': ('site feed replayed on a simulated clock; glasses footage filmed on a real ENGO 3 on 3 Dec 2026'
                                 if a.real else 'SIMULATED run (emulator + simulated clock)'), 'log': eng.log},
                       ensure_ascii=False, indent=1),
            encoding='utf-8')
        if a.gif:
            gif = out / ('%02d_%s_%s.gif' % (idx, name, a.lang))
            start = {'alarm': 12, 'proximity': 6, 'procedure': 4, 'connector': 2}.get(name, 0)
            make_gif(mp4, gif, start, 14)
            made.append(str(gif))
        if not a.only and not a.no_full:
            fn += title_card(a.lang, [('%s %d/%d' % (tr['demo'], idx, total), 30, 'semi', ACC),
                                      (scn.t(a.lang), 52, 'bold', TXT), (scn.t(a.lang, 'subtitle'), 28, 'reg', SUB)],
                             int(2.5 * vfps), full, fn)
            for k in range(n):
                shutil.move(str(tmp / ('%05d.png' % k)), str(full / ('%05d.png' % fn)))
                fn += 1
        shutil.rmtree(tmp, ignore_errors=True)
        print('rendered', name, n, 'frames', flush=True)
    if not a.only and not a.no_full:
        fn += title_card(a.lang, [(tr['outro1'], 40, 'semi', TXT), (tr['outro2'], 32, 'semi', ACC),
                                  ('github.com/toskaman/openbridge', 28, 'reg', SUB)], 4 * vfps, full, fn)
        film = out / ('openbridge_engo_industrial_demo_%s.mp4' % a.lang)
        encode(full, film, vfps)
        made.append(str(film))
    shutil.rmtree(full, ignore_errors=True)
    print(json.dumps({'made': made}, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
