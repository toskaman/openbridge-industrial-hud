"""Play a scenario for real: the site systems are simulated, everything else is the real stack.

    simulators (PLC Modbus TCP, MQTT broker, RTLS gateway, CMMS)  --->  OpenBridge  --->  ENGO glasses / HUD Studio

Messages go through the same transports a site would use (HTTP POST /hud, MQTT openbridge/hud/in/..., Modbus TCP
registers). The wearer's taps come from the glasses; with --auto-tap the player presses for them (unattended demo).
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

from hudkit import broker as B
from hudkit.scenarios import Scenario, localise

CONTROL_PORT = 7791          # OpenBridge glasses hub control port (127.0.0.1)
DIM, BOLD, CYAN, YELLOW, GREEN, RESET = '\033[2m', '\033[1m', '\033[36m', '\033[33m', '\033[32m', '\033[0m'


def _c(s, colour):
    return s if not sys.stdout.isatty() else colour + s + RESET


class Transports:
    def __init__(self, webhook='http://127.0.0.1:8795', token=None, mqtt=('127.0.0.1', 1883), control=CONTROL_PORT):
        self.webhook, self.token, self.mqtt, self.control = webhook.rstrip('/'), token, mqtt, control

    def post(self, msg):
        req = urllib.request.Request(self.webhook + '/hud', data=json.dumps(msg).encode('utf-8'), method='POST',
                                     headers={'Content-Type': 'application/json',
                                              **({'Authorization': 'Bearer ' + self.token} if self.token else {})})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read() or b'{}')

    def publish(self, msg, topic='openbridge/hud/in/demo'):
        B.publish(self.mqtt[0], self.mqtt[1], topic, json.dumps(msg).encode('utf-8'))

    def _get(self, path):
        req = urllib.request.Request(self.webhook + path,
                                     headers={'Authorization': 'Bearer ' + self.token} if self.token else {})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read() or b'{}')

    def events(self, after=0):
        return self._get('/hud/events?after=%d' % after)

    def state(self):
        return self._get('/hud/state')

    def press(self, event='next'):
        with socket.create_connection(('127.0.0.1', self.control), timeout=5) as s:
            s.sendall((json.dumps({'press': event}) + '\n').encode())
            return s.makefile('rb').readline()

    def wait_ready(self, seconds=40):
        end = time.time() + seconds
        while time.time() < end:
            try:
                urllib.request.urlopen(self.webhook + '/hud', timeout=1).close()
                return True
            except (urllib.error.URLError, OSError):
                time.sleep(0.5)
        return False


EXPECTED = {'ack': {'acked'}, 'step': {'step_done'}, 'seen': {'seen', 'info_seen'}}


def beep():
    try:
        import winsound
        winsound.Beep(1200, 180)
        winsound.Beep(1600, 220)
    except Exception:                                   # noqa: BLE001 - not on Windows / no sound: the console says it
        sys.stdout.write('\a')
        sys.stdout.flush()


def wait_for_wearer(tx, note, timeout, out):
    """Filming: block until the wearer's real double tap shows up in OpenBridge's answers. Returns seconds waited."""
    start = time.time()
    try:
        seq = tx.events(0).get('last', 0)
    except OSError:
        seq = 0
    beep()
    what = {'ack': 'acquitter', 'step': 'étape faite', 'seen': 'vu', 'close': 'fermer le résumé'}.get(note, note)
    out(_c('        >>> DOUBLE TAP sur la branche maintenant (%s)' % what, BOLD + YELLOW))
    while time.time() - start < timeout:
        time.sleep(0.3)
        try:
            if note == 'close':
                if tx.state().get('procedure') is None:
                    break
                continue
            got = tx.events(seq)
        except OSError:
            continue
        if any(e.get('event') in EXPECTED.get(note, ()) for e in got.get('events', ())):
            break
    else:
        out(_c('        (aucun tap en %d s : j\'appuie à ta place pour que la prise continue)' % timeout, DIM))
        try:
            tx.press('next')
        except OSError:
            pass
    waited = time.time() - start
    out(_c('        tap reçu après %.1f s (l\'ENGO 3 transmet le double tap environ 2 s après le geste)' % waited, GREEN))
    return waited


def play(scn: Scenario, tx: Transports, plc=None, lang='fr', auto_tap=False, speed=1.0, out=print, wait_tap=False,
         tap_timeout=45.0):
    """Run one scenario in real time. Returns the list of what was sent (for the console log).
    wait_tap (filming): the timeline stops at each tap until the wearer's real tap arrives."""
    steps = sorted(scn.steps, key=lambda s: s[0])
    t0 = time.time()
    sent, i = [], 0
    next_track = 0.0
    out(_c('\n== %s ==  %s' % (scn.t(lang), scn.t(lang, 'subtitle')), BOLD))
    while True:
        t = (time.time() - t0) * speed
        if plc is not None and scn.plc is not None:
            for reg, val in scn.plc(t).items():
                plc.set(reg, val)
        if scn.tracks is not None and t >= next_track:
            batch = [localise(m, lang) for m in scn.tracks(t)]
            if batch:
                try:
                    tx.post(batch)
                except OSError as e:
                    out(_c('  ! RTLS -> webhook failed: %s' % e, YELLOW))
            next_track = t + 0.25
        while i < len(steps) and steps[i][0] <= t:
            st = steps[i]
            i += 1
            kind = st[1]
            stamp = _c('%5.1f s' % st[0], DIM)
            if kind == 'caption':
                out('%s  %s' % (stamp, _c(st[2][lang], CYAN)))
            elif kind == 'hud':
                _, _, via, msg, label = st
                msg = localise(msg, lang)
                try:
                    tx.post(msg) if via == 'webhook' else tx.publish(msg, 'openbridge/hud/in/%s' % (msg.get('source') or 'demo'))
                    out('%s  %s %s' % (stamp, _c('->', GREEN), label))
                except OSError as e:
                    out(_c('%s  ! %s failed: %s' % (stamp, label, e), YELLOW))
                sent.append(msg)
            elif kind == 'tap':
                if wait_tap:
                    t0 += wait_for_wearer(tx, st[2], tap_timeout, out) / speed
                elif auto_tap:
                    try:
                        tx.press('next')
                        out('%s  %s' % (stamp, _c('[auto] double tap (%s)' % st[2], YELLOW)))
                    except OSError as e:
                        out(_c('%s  ! tap failed: %s' % (stamp, e), YELLOW))
                else:
                    out('%s  %s' % (stamp, _c('>>> DOUBLE TAP NOW on the temple (%s)' % st[2], BOLD + YELLOW)))
        if t >= scn.duration:
            break
        time.sleep(0.05)
    return sent


class Silence:
    """Context helper for tests: collect lines instead of printing."""

    def __init__(self):
        self.lines = []
        self.lock = threading.Lock()

    def __call__(self, line):
        with self.lock:
            self.lines.append(line)
