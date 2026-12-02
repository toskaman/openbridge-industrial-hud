"""Tests for the demo kit: broker, PLC simulator, scenarios, and (with an OpenBridge checkout on OPENBRIDGE_HOME or
next to this kit) the whole chain PLC -> Modbus -> OpenBridge, MQTT broker -> OpenBridge -> MQTT answers, webhook.
Everything here is simulated: these tests prove the software chain, not the glasses."""
import json
import os
import socket
import struct
import sys
import threading
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT))

from hudkit import broker as B            # noqa: E402
from hudkit import plc_sim as P           # noqa: E402
from hudkit import scenarios as S         # noqa: E402

OB = None
for cand in (os.environ.get('OPENBRIDGE_HOME'), KIT.parent / 'openbridge', KIT.parent / 'OpenBridge'):
    if cand and (Path(cand) / 'src' / 'glasses' / 'industrial.py').is_file():
        OB = Path(cand).resolve()
        sys.path.insert(0, str(OB))
        break


class Sub:
    """Tiny MQTT subscriber used to check the broker."""

    def __init__(self, port, filt):
        self.s = socket.create_connection(('127.0.0.1', port), timeout=3)
        body = B._str('MQTT') + bytes([4, 2]) + struct.pack('>H', 30) + B._str('t')
        self.s.sendall(bytes([0x10]) + B._remaining(len(body)) + body)
        assert self.s.recv(4)[0] == 0x20
        body = struct.pack('>H', 1) + B._str(filt) + b'\x00'
        self.s.sendall(bytes([0x82]) + B._remaining(len(body)) + body)
        assert self.s.recv(5)[0] == 0x90
        self.fh = self.s.makefile('rb')

    def recv(self):
        ptype, flags, body = B.Broker._read(self.fh)
        ln = struct.unpack('>H', body[:2])[0]
        return body[2:2 + ln].decode(), body[2 + ln:]


class TestBroker(unittest.TestCase):
    def test_wildcards(self):
        self.assertTrue(B.topic_matches('openbridge/hud/in/#', 'openbridge/hud/in/plc/b'))
        self.assertTrue(B.topic_matches('a/+/c', 'a/b/c'))
        self.assertFalse(B.topic_matches('a/+/c', 'a/b/d'))
        self.assertFalse(B.topic_matches('a/b', 'a/b/c'))

    def test_publish_reaches_subscriber(self):
        b = B.Broker('127.0.0.1', 0).start()
        self.addCleanup(b.stop)
        sub = Sub(b.port, 'openbridge/hud/in/#')
        time.sleep(0.1)
        B.publish('127.0.0.1', b.port, 'openbridge/hud/in/plc', b'{"x":1}')
        self.assertEqual(sub.recv(), ('openbridge/hud/in/plc', b'{"x":1}'))


class TestPLC(unittest.TestCase):
    def test_read_and_write_registers(self):
        plc = P.PLC('127.0.0.1', 0).start()
        self.addCleanup(plc.stop)
        with socket.create_connection(('127.0.0.1', plc.port), timeout=3) as s:
            s.sendall(struct.pack('>HHHBBHH', 7, 0, 6, 1, 3, 0, 2))
            data = s.recv(64)
            self.assertEqual(struct.unpack('>HH', data[9:13]), (720, 72))
            s.sendall(struct.pack('>HHHBBHH', 8, 0, 6, 1, 6, 0, 861))
            s.recv(64)
        self.assertEqual(plc.get(P.OIL), 861)

    def test_overheat_profile(self):
        self.assertEqual(P.overheat_profile(0), 72.0)
        self.assertGreater(P.overheat_profile(17), 85)
        self.assertLess(P.overheat_profile(40), 78)


class TestScenarios(unittest.TestCase):
    def test_every_message_is_bilingual_and_valid_json(self):
        for scn in S.ALL.values():
            self.assertGreater(scn.duration, 20)
            times = [s[0] for s in scn.steps]
            self.assertEqual(times, sorted(times), scn.id)
            for lang in ('fr', 'en'):
                for st in scn.steps:
                    if st[1] == 'caption':
                        self.assertTrue(st[2][lang])
                    if st[1] == 'hud':
                        msg = S.localise(st[3], lang)
                        self.assertNotIn("'fr'", json.dumps(msg))
                        self.assertIn(msg['type'], ('alarm', 'clear', 'info', 'procedure', 'proximity'))

    def test_forklift_comes_close_then_goes_silent(self):
        dists = [m['distance_m'] for t in range(0, 20) for m in S._tracks(t) if m['id'] == 'forklift-12']
        self.assertLess(min(dists), 3.0)
        self.assertEqual([m for m in S._tracks(26) if m['id'] == 'forklift-7'], [])

    def test_procedure_files(self):
        for f in (KIT / 'procedures').glob('*.json'):
            doc = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual(doc['type'], 'procedure', f.name)
            self.assertTrue(all(s['text'] for s in doc['steps']))


@unittest.skipIf(OB is None, 'no OpenBridge checkout (set OPENBRIDGE_HOME)')
class TestWithOpenBridge(unittest.TestCase):
    def test_procedure_files_pass_openbridge_validation(self):
        from src.glasses.industrial import parse_message
        for f in (KIT / 'procedures').glob('*.json'):
            self.assertEqual(parse_message(f.read_bytes())['type'], 'procedure')

    def test_plc_to_glasses_over_modbus(self):
        from src.glasses import hub as G
        from src.glasses import industrial as IND
        from src.glasses import industrial_feed as F
        plc = P.PLC('127.0.0.1', 0).start()
        self.addCleanup(plc.stop)
        h = G.Hub(link=G.NullLink(), settings={'grant': []})
        eng = h.attach_industrial(IND.Industrial())
        rules = json.loads((KIT / 'config' / 'modbus_rules.json').read_text(encoding='utf-8'))['rules']
        poll = F.ModbusPoller(eng, '127.0.0.1', plc.port, rules=rules, hub=h)
        self.addCleanup(poll.stop)
        poll.poll_once()
        plc.set(P.OIL, 862)
        poll.poll_once()
        self.assertIsInstance(h.menu.screen, IND.AlarmScreen)
        self.assertEqual(eng.alarms['press-7/oil-temp'].severity, 'critical')

    def test_mqtt_in_and_answers_out(self):
        from src.glasses import hub as G
        from src.glasses import industrial as IND
        from src.glasses import industrial_feed as F
        b = B.Broker('127.0.0.1', 0).start()
        self.addCleanup(b.stop)
        out = Sub(b.port, 'openbridge/hud/out/#')
        h = G.Hub(link=G.NullLink(), settings={'grant': []})
        h.ctx.input = 'tap'
        eng = h.attach_industrial(IND.Industrial())
        lock = threading.RLock()
        feed = F.MqttFeed(eng, '127.0.0.1', b.port, hub=h, lock=lock).connect()
        self.addCleanup(feed.stop)
        B.publish('127.0.0.1', b.port, 'openbridge/hud/in/scada', json.dumps(
            {'type': 'alarm', 'id': 'comp-2/pressure', 'severity': 'warning', 'title': 'Low pressure'}).encode())
        for _ in range(20):
            feed.step(0.1)
            if eng.alarms:
                break
        self.assertIn('comp-2/pressure', eng.alarms)
        with lock:
            h.press('next')
            h.tick()
        feed.step(0.1)
        topic, payload = out.recv()
        while not topic.startswith('openbridge/hud/out/acked'):
            topic, payload = out.recv()
        self.assertEqual(json.loads(payload)['event'], 'acked')

    def test_live_player_through_the_webhook(self):
        from src.glasses import hub as G
        from src.glasses import industrial as IND
        from src.glasses import industrial_feed as F
        from hudkit import live as L
        h = G.Hub(link=G.NullLink(), settings={'grant': []})
        eng = h.attach_industrial(IND.Industrial())
        feed = F.WebhookFeed(eng, 0, hub=h, lock=threading.RLock()).start()
        self.addCleanup(feed.stop)
        b = B.Broker('127.0.0.1', 0).start()
        self.addCleanup(b.stop)
        tx = L.Transports('http://127.0.0.1:%d' % feed.port, mqtt=('127.0.0.1', b.port))
        self.assertTrue(tx.wait_ready(5))
        sink = L.Silence()
        L.play(S.PROCEDURE, tx, lang='en', speed=20.0, out=sink)
        self.assertEqual(eng.procedure.title, 'Lockout press 7')
        self.assertTrue(any('DOUBLE TAP NOW' in l for l in sink.lines))


if __name__ == '__main__':
    unittest.main()
