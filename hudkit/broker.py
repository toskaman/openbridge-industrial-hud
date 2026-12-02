"""A small MQTT 3.1.1 broker for demos and tests (standard library only).

Enough for the demo kit to run on a laptop with nothing installed: CONNECT, SUBSCRIBE (with + and # wildcards),
PUBLISH QoS 0 and 1, PINGREQ, DISCONNECT. No retained messages, no persistence, no authentication: use Mosquitto or
your site broker for anything beyond a demo.

    python -m hudkit.broker --port 1883
"""
from __future__ import annotations

import argparse
import socket
import struct
import threading


def _remaining(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _str(s: str) -> bytes:
    b = s.encode('utf-8')
    return struct.pack('>H', len(b)) + b


def topic_matches(filt: str, topic: str) -> bool:
    f, t = filt.split('/'), topic.split('/')
    for i, part in enumerate(f):
        if part == '#':
            return True
        if i >= len(t) or (part != '+' and part != t[i]):
            return False
    return len(f) == len(t)


class Broker:
    def __init__(self, host='127.0.0.1', port=1883):
        self.sock = socket.create_server((host, port), reuse_port=False)
        self.port = self.sock.getsockname()[1]
        self.clients = {}                 # conn -> list of filters
        self.lock = threading.Lock()
        self.published = 0
        self._stop = threading.Event()
        self.on_publish = None            # optional fn(topic, payload) for logging / tests

    def start(self):
        threading.Thread(target=self._accept, name='mini-broker', daemon=True).start()
        return self

    def stop(self):
        self._stop.set()
        try:
            self.sock.close()
        except OSError:
            pass
        with self.lock:
            for c in list(self.clients):
                try:
                    c.close()
                except OSError:
                    pass
            self.clients.clear()

    def _accept(self):
        while not self._stop.is_set():
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    @staticmethod
    def _read(fh):
        h = fh.read(1)
        if not h:
            return None, None, None
        n, mult = 0, 1
        for _ in range(4):
            b = fh.read(1)
            if not b:
                return None, None, None
            n += (b[0] & 0x7F) * mult
            mult *= 128
            if not b[0] & 0x80:
                break
        body = fh.read(n) if n else b''
        if len(body) != n:
            return None, None, None
        return h[0] >> 4, h[0] & 0x0F, body

    def _send(self, c, data):
        try:
            c.sendall(data)
        except OSError:
            pass

    def _client(self, c):
        fh = c.makefile('rb')
        with self.lock:
            self.clients[c] = []
        try:
            while not self._stop.is_set():
                ptype, flags, body = self._read(fh)
                if ptype is None:
                    return
                if ptype == 1:                                        # CONNECT
                    self._send(c, b'\x20\x02\x00\x00')
                elif ptype == 8:                                      # SUBSCRIBE
                    pid = body[:2]
                    pos, codes = 2, bytearray()
                    while pos < len(body):
                        ln = struct.unpack('>H', body[pos:pos + 2])[0]
                        filt = body[pos + 2:pos + 2 + ln].decode('utf-8', 'replace')
                        qos = body[pos + 2 + ln] & 0x03
                        pos += 3 + ln
                        with self.lock:
                            self.clients[c].append(filt)
                        codes.append(min(qos, 1))
                    self._send(c, bytes([0x90]) + _remaining(2 + len(codes)) + pid + bytes(codes))
                elif ptype == 3:                                      # PUBLISH
                    qos = (flags >> 1) & 0x03
                    ln = struct.unpack('>H', body[:2])[0]
                    topic = body[2:2 + ln].decode('utf-8', 'replace')
                    pos = 2 + ln
                    if qos:
                        self._send(c, b'\x40\x02' + body[pos:pos + 2])
                        pos += 2
                    self._route(topic, body[pos:])
                elif ptype == 12:                                     # PINGREQ
                    self._send(c, b'\xd0\x00')
                elif ptype == 14:                                     # DISCONNECT
                    return
        finally:
            with self.lock:
                self.clients.pop(c, None)
            try:
                c.close()
            except OSError:
                pass

    def _route(self, topic, payload):
        self.published += 1
        if self.on_publish:
            try:
                self.on_publish(topic, payload)
            except Exception:                                          # noqa: BLE001 - logging only
                pass
        body = _str(topic) + payload
        pkt = bytes([0x30]) + _remaining(len(body)) + body              # delivered at QoS 0
        with self.lock:
            targets = [c for c, filts in self.clients.items() if any(topic_matches(f, topic) for f in filts)]
        for c in targets:
            self._send(c, pkt)


def publish(host, port, topic, payload: bytes, client_id='hudkit-pub'):
    """Connect, publish once (QoS 0), disconnect. Works with any MQTT 3.1.1 broker."""
    with socket.create_connection((host, port), timeout=5) as s:
        body = _str('MQTT') + bytes([4, 2]) + struct.pack('>H', 30) + _str(client_id)
        s.sendall(bytes([0x10]) + _remaining(len(body)) + body)
        ack = s.recv(4)
        if len(ack) < 4 or ack[0] != 0x20 or ack[3] != 0:
            raise OSError('broker refused the connection')
        body = _str(topic) + payload
        s.sendall(bytes([0x30]) + _remaining(len(body)) + body)
        s.sendall(b'\xe0\x00')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Small MQTT broker for the OpenBridge industrial demo kit')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=1883)
    ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args(argv)
    b = Broker(a.host, a.port)
    if a.verbose:
        b.on_publish = lambda t, p: print('[mqtt] %s %s' % (t, p[:160].decode('utf-8', 'replace')), flush=True)
    b.start()
    print('MQTT broker on %s:%d (Ctrl+C to stop)' % (a.host, b.port), flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        b.stop()


if __name__ == '__main__':
    main()
