#!/usr/bin/env python3
"""OpenBridge industrial demo kit for ENGO / ActiveLook glasses: one command per demo.

    python demo.py check                                   # Python, OpenBridge checkout, Pillow, ports
    python demo.py studio                                  # open HUD Studio (ENGO 3 emulator) from OpenBridge
    python demo.py run alarm      --link studio            # 1. machine alarm (Modbus PLC + MQTT), ack by tap
    python demo.py run proximity  --link ble               # 2. forklift approaching (RTLS gateway -> webhook)
    python demo.py run procedure  --link phone             # 3. hands-free lockout procedure + report
    python demo.py run connector  --link studio            # 4. curl / Node-RED / Python write to the glasses
    python demo.py run all --link ble --lang fr            # the four, one after the other
    python demo.py film all --link phone                   # FILMING on real glasses: waits for your real taps
    python demo.py render --out docs/media                 # the demo videos (HUD Studio renderer + ffmpeg)

--link studio: HUD Studio on this PC (no glasses). --link ble: real ENGO glasses over this PC's Bluetooth.
--link phone: the paired OpenBridge Companion holds the Bluetooth link (PC without Bluetooth).
--auto-tap presses for the wearer (unattended runs). Without it, the console says when to double-tap.

OpenBridge is found from --openbridge, the OPENBRIDGE_HOME variable, or a sibling folder named openbridge.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))

from hudkit import broker as B          # noqa: E402
from hudkit import live as L            # noqa: E402
from hudkit import plc_sim as P         # noqa: E402
from hudkit.scenarios import ALL        # noqa: E402

CANDIDATES = [KIT.parent / 'openbridge', KIT.parent / 'OpenBridge', Path(r'Z:\Hackatons\OpenBridge\OpenBridge')]


def find_openbridge(explicit=None):
    for p in [explicit, os.environ.get('OPENBRIDGE_HOME'), *CANDIDATES]:
        if p and (Path(p) / 'src' / 'glasses' / 'industrial.py').is_file():
            return Path(p).resolve()
    return None


def port_free(port, host='127.0.0.1'):
    with socket.socket() as s:
        return s.connect_ex((host, port)) != 0


def cmd_check(a):
    ob = find_openbridge(a.openbridge)
    rows = [('Python >= 3.10', sys.version_info >= (3, 10), sys.version.split()[0]),
            ('OpenBridge with industrial screens', ob is not None, str(ob or 'not found: --openbridge PATH or OPENBRIDGE_HOME')),
            ('Pillow (videos, HUD Studio)', _has('PIL'), 'pip install pillow'),
            ('ffmpeg (videos only)', shutil.which('ffmpeg') is not None, 'optional'),
            ('bleak (--link ble only)', _has('bleak'), 'pip install bleak'),
            ('port 8795 free (webhook)', port_free(8795), ''), ('port 1883 free (MQTT)', port_free(1883), 'or --mqtt HOST:PORT'),
            ('port 5020 free (PLC)', port_free(5020), '')]
    for name, ok, note in rows:
        print('  %s %-38s %s' % ('OK ' if ok else '-- ', name, note))
    return 0 if ob else 1


def _has(mod):
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def cmd_studio(a):
    ob = _need_openbridge(a)
    return subprocess.call([sys.executable, '-m', 'src.adapters.hud_studio', '--model', a.glasses], cwd=ob)


def _need_openbridge(a):
    ob = find_openbridge(a.openbridge)
    if ob is None:
        sys.exit('OpenBridge not found. Clone https://github.com/toskaman/openbridge next to this kit, or pass '
                 '--openbridge PATH (or set OPENBRIDGE_HOME).')
    return ob


def cmd_run(a):
    ob = _need_openbridge(a)
    names = list(ALL) if a.scenario == 'all' else [a.scenario]
    procs, broker, plc = [], None, None
    mqtt_host, _, mqtt_port = (a.mqtt or '127.0.0.1:1883').partition(':')
    mqtt_port = int(mqtt_port or 1883)
    try:
        if not a.mqtt:
            broker = B.Broker('127.0.0.1', mqtt_port).start()
            print('MQTT broker (demo) on 127.0.0.1:%d' % broker.port)
        plc = P.PLC('127.0.0.1', a.plc_port).start()
        print('PLC simulator (Modbus TCP) on 127.0.0.1:%d' % plc.port)
        rules = KIT / 'config' / ('modbus_rules.json' if a.lang == 'fr' else 'modbus_rules.en.json')
        # --link phone needs the paired Companion: discover only phones (no TV / vacuum scan); otherwise offline.
        reach = ['--providers', 'android'] if a.link == 'phone' else ['--offline']
        cmd = [sys.executable, '-m', 'src.cli', 'glasses', 'run', '--link', a.link, '--glasses', a.glasses, *reach,
               '--site', '--mqtt', '%s:%d' % (mqtt_host, mqtt_port), '--webhook', str(a.webhook_port),
               '--modbus', '127.0.0.1:%d' % plc.port, '--modbus-rules', str(rules), '--operator', a.operator]
        if a.mirror:
            cmd.append('--mirror')
        if getattr(a, 'takeover', False):
            cmd.append('--takeover')
        if a.link == 'studio' and port_free(7789):
            print('Starting HUD Studio (ENGO emulator)...')
            procs.append(subprocess.Popen([sys.executable, '-m', 'src.adapters.hud_studio', '--model', a.glasses], cwd=ob))
            for _ in range(40):
                if not port_free(7789):
                    break
                time.sleep(0.5)
        print('Starting OpenBridge glasses hub: %s' % ' '.join(cmd[2:]), flush=True)
        log = open(a.log, 'a', encoding='utf-8') if getattr(a, 'log', None) else None
        procs.append(subprocess.Popen(cmd, cwd=ob, stdout=log, stderr=subprocess.STDOUT if log else None))
        tx = L.Transports('http://127.0.0.1:%d' % a.webhook_port, mqtt=(mqtt_host, mqtt_port))
        if not tx.wait_ready(90):
            print('OpenBridge did not open the webhook. Check the window above (glasses connected? phone paired and '
                  'on the same network? HUD Studio open?).')
            return 1
        if getattr(a, 'serve', False):
            print('SERVING: glasses connected, PLC on 127.0.0.1:%d, MQTT %s:%d, webhook :%d. '
                  'Play a demo with: python demo.py play <demo>' % (plc.port, mqtt_host, mqtt_port, a.webhook_port), flush=True)
            if a.luma is not None:
                time.sleep(1)
                print('brightness:', tx_control({'engo_control': {'op': 'luma_set', 'value': a.luma}}), flush=True)
            procs[-1].wait()
            print('OpenBridge stopped (exit %s)' % procs[-1].returncode, flush=True)
            return procs[-1].returncode
        film = getattr(a, 'film', False)
        print('Ready. %s' % ('TOURNAGE : la démo attend tes vrais double taps.' if film else
                             'Unattended (--auto-tap).' if a.auto_tap else 'Double-tap the temple when the console says so.'))
        for i, n in enumerate(names):
            if film:
                _film_intro(i + 1, len(names), ALL[n], a.lang)
            L.play(ALL[n], tx, plc=plc, lang=a.lang, auto_tap=a.auto_tap, speed=a.speed, wait_tap=film)
            if film:
                input('\n  Démo %d/%d terminée. Coupe l\'enregistrement, puis Entrée%s ' % (
                    i + 1, len(names), ' pour la suivante' if i + 1 < len(names) else ' pour finir'))
            elif i + 1 < len(names):
                time.sleep(3)
        print('\nDone. What the wearer did (acks, steps, report):  curl http://127.0.0.1:%d/hud/events' % a.webhook_port)
        if a.keep:
            print('Still running, Ctrl+C to stop.')
            procs[-1].wait()
        return 0
    except KeyboardInterrupt:
        return 130
    finally:
        for p in procs:
            p.terminate()
        if plc:
            plc.stop()
        if broker:
            broker.stop()


def tx_control(req, port=L.CONTROL_PORT):
    """One request to the running OpenBridge glasses hub (control port, 127.0.0.1)."""
    import json
    with socket.create_connection(('127.0.0.1', port), timeout=10) as s:
        s.sendall((json.dumps(req) + '\n').encode())
        return json.loads(s.makefile('rb').readline() or b'{}')


class ModbusWriter:
    """Sets the PLC simulator's registers over Modbus TCP (function 6) when it runs in another process (serve)."""

    def __init__(self, port, host='127.0.0.1'):
        self.addr, self.tid = (host, port), 0

    def set(self, reg, value):
        import struct
        self.tid = (self.tid + 1) & 0xFFFF
        with socket.create_connection(self.addr, timeout=3) as s:
            s.sendall(struct.pack('>HHHBBHH', self.tid, 0, 6, 1, 6, reg, int(round(value)) & 0xFFFF))
            s.recv(64)


def cmd_serve(a):
    """Connect the glasses and keep OpenBridge, the PLC simulator and the MQTT broker running (Ctrl+C to stop)."""
    a.serve, a.film, a.auto_tap, a.keep, a.scenario = True, False, False, False, 'all'
    return cmd_run(a)


def cmd_play(a):
    """Play one demo against a running `serve` (glasses stay connected between demos)."""
    tx = L.Transports('http://127.0.0.1:%d' % a.webhook_port, mqtt=tuple((a.mqtt or '127.0.0.1:1883').split(':')[:1]) +
                      (int((a.mqtt or '127.0.0.1:1883').split(':')[1]),))
    if not tx.wait_ready(5):
        sys.exit('Nothing running: start `python demo.py serve --link phone` first.')
    if a.luma is not None:
        print('brightness:', tx_control({'engo_control': {'op': 'luma_set', 'value': a.luma}}), flush=True)
    names = list(ALL) if a.scenario == 'all' else [a.scenario]
    for i, n in enumerate(names):
        if a.home:
            tx_control({'engo_control': {'op': 'home'}})
        L.play(ALL[n], tx, plc=ModbusWriter(a.plc_port), lang=a.lang, auto_tap=a.auto_tap, speed=a.speed,
               wait_tap=not a.auto_tap, tap_timeout=a.tap_timeout)
        if i + 1 < len(names):
            time.sleep(a.gap)
    return 0


def _film_intro(i, n, scn, lang):
    print('\n' + '=' * 72)
    print('  DÉMO %d/%d : %s' % (i, n, scn.t(lang)))
    print('  1. Téléphone derrière le verre droit, mise au point bloquée sur l\'affichage, exposition baissée.')
    print('  2. Lance l\'enregistrement.')
    print('=' * 72)
    input('  Appuie sur Entrée quand l\'enregistrement tourne... ')
    for k in (5, 4, 3, 2, 1):
        print('  %d...' % k, flush=True)
        time.sleep(1)


def cmd_film(a):
    """Filming on the real glasses: waits for your real taps, beeps when it is time, pauses between demos."""
    a.film, a.auto_tap, a.keep = True, False, False
    return cmd_run(a)


def cmd_render(a):
    ob = _need_openbridge(a)
    sys.path.insert(0, str(ob))
    sys.path.insert(0, str(KIT / 'tools'))
    import render_videos as R
    return R.main(['--out', a.out, '--lang', a.lang] + (['--only', a.only] if a.only else []) + (['--gif'] if a.gif else []))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--openbridge', default=None, help='path to the OpenBridge checkout')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    st = sub.add_parser('studio')
    st.add_argument('--glasses', default='ENGO 3')
    r = sub.add_parser('run')
    r.add_argument('scenario', choices=list(ALL) + ['all'])
    r.add_argument('--link', choices=['studio', 'ble', 'phone'], default='studio')
    r.add_argument('--glasses', default='ENGO 3')
    r.add_argument('--lang', choices=['fr', 'en'], default='fr')
    r.add_argument('--auto-tap', action='store_true')
    r.add_argument('--takeover', action='store_true', help='take the glasses over from the phone (standalone mode, other app)')
    r.add_argument('--mirror', action='store_true', help='with ble / phone: also draw in HUD Studio on the PC')
    r.add_argument('--mqtt', default=None, help='use this broker instead of the demo one (HOST:PORT)')
    r.add_argument('--webhook-port', type=int, default=8795)
    r.add_argument('--plc-port', type=int, default=5020)
    r.add_argument('--operator', default='technicien')
    r.add_argument('--speed', type=float, default=1.0)
    r.add_argument('--keep', action='store_true', help='leave OpenBridge running at the end')
    fm = sub.add_parser('film', help='film the demos on real glasses: waits for your taps, pauses between demos')
    fm.add_argument('scenario', choices=list(ALL) + ['all'])
    fm.add_argument('--link', choices=['studio', 'ble', 'phone'], default='phone')
    fm.add_argument('--glasses', default='ENGO 3')
    fm.add_argument('--lang', choices=['fr', 'en'], default='fr')
    fm.add_argument('--takeover', action='store_true', help='take the glasses over from the phone (standalone mode, other app)')
    fm.add_argument('--mirror', action='store_true', help='also draw the frames in HUD Studio on the PC')
    fm.add_argument('--mqtt', default=None)
    fm.add_argument('--webhook-port', type=int, default=8795)
    fm.add_argument('--plc-port', type=int, default=5020)
    fm.add_argument('--operator', default='technicien')
    fm.add_argument('--speed', type=float, default=1.0)
    sv = sub.add_parser('serve', help='connect the glasses and keep everything running; then `play` demos')
    sv.add_argument('--link', choices=['studio', 'ble', 'phone'], default='phone')
    sv.add_argument('--glasses', default='ENGO 3')
    sv.add_argument('--lang', choices=['fr', 'en'], default='fr')
    sv.add_argument('--takeover', action='store_true', help='take the glasses over from the phone (standalone mode, other app)')
    sv.add_argument('--mirror', action='store_true')
    sv.add_argument('--mqtt', default=None)
    sv.add_argument('--webhook-port', type=int, default=8795)
    sv.add_argument('--plc-port', type=int, default=5020)
    sv.add_argument('--operator', default='technicien')
    sv.add_argument('--speed', type=float, default=1.0)
    sv.add_argument('--luma', type=int, default=None, help='glasses brightness 0-15 once connected')
    sv.add_argument('--log', default=None, help='write OpenBridge output to this file')
    pl = sub.add_parser('play', help='play a demo on the glasses connected by `serve`')
    pl.add_argument('scenario', choices=list(ALL) + ['all'])
    pl.add_argument('--lang', choices=['fr', 'en'], default='fr')
    pl.add_argument('--auto-tap', action='store_true', help='press for the wearer (default: wait for real taps)')
    pl.add_argument('--tap-timeout', type=float, default=60.0)
    pl.add_argument('--luma', type=int, default=None)
    pl.add_argument('--home', action='store_true', help='go back to the home screen before each demo')
    pl.add_argument('--gap', type=float, default=6.0)
    pl.add_argument('--mqtt', default=None)
    pl.add_argument('--webhook-port', type=int, default=8795)
    pl.add_argument('--plc-port', type=int, default=5020)
    pl.add_argument('--speed', type=float, default=1.0)
    rd = sub.add_parser('render')
    rd.add_argument('--out', default=str(KIT / 'docs' / 'media'))
    rd.add_argument('--lang', choices=['fr', 'en'], default='fr')
    rd.add_argument('--only', default=None)
    rd.add_argument('--gif', action='store_true')
    a = ap.parse_args(argv)
    return {'check': cmd_check, 'studio': cmd_studio, 'run': cmd_run, 'film': cmd_film, 'serve': cmd_serve,
            'play': cmd_play, 'render': cmd_render}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
