"""A PLC simulator that answers Modbus TCP like a real one (function 3, read holding registers; function 6, write one).

Registers used by the demo (see config/modbus_rules.json), values scaled x10:
    40001 (offset 0)  press 7 hydraulic oil temperature, °C x10
    40002 (offset 1)  compressor 2 outlet pressure, bar x10
    40003 (offset 2)  press 7 cycle counter
    40004 (offset 3)  line B state (0 stopped, 1 running, 2 fault)

    python -m hudkit.plc_sim --port 5020                 # serves the registers, prints every change
    python -m hudkit.plc_sim --port 5020 --scenario overheat   # oil temperature rises to 87 °C, then cools down

Any Modbus client (OpenBridge's poller, a SCADA, modpoll, Node-RED) can read it.
"""
from __future__ import annotations

import argparse
import socket
import struct
import threading
import time

OIL, AIR, CYCLES, STATE = 0, 1, 2, 3
DEFAULTS = [720, 72, 1840, 1]           # 72.0 °C, 7.2 bar, cycles, running


def _recv_exact(c, n):
    buf = b''
    while len(buf) < n:
        chunk = c.recv(n - len(buf))
        if not chunk:
            raise OSError('closed')
        buf += chunk
    return buf


class PLC:
    def __init__(self, host='127.0.0.1', port=5020, registers=None):
        self.regs = list(registers or DEFAULTS) + [0] * 60
        self.lock = threading.Lock()
        self.sock = socket.create_server((host, port))
        self.port = self.sock.getsockname()[1]
        self.reads = 0
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._accept, name='plc-sim', daemon=True).start()
        return self

    def stop(self):
        self._stop.set()
        try:
            self.sock.close()
        except OSError:
            pass

    def set(self, offset, value):
        with self.lock:
            self.regs[offset] = int(round(value)) & 0xFFFF

    def get(self, offset):
        with self.lock:
            return self.regs[offset]

    def _accept(self):
        while not self._stop.is_set():
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, c):
        with c:
            while not self._stop.is_set():
                try:
                    tid, proto, length, unit = struct.unpack('>HHHB', _recv_exact(c, 7))
                    pdu = _recv_exact(c, length - 1)
                except (OSError, struct.error):
                    return
                fn = pdu[0]
                if fn == 3 and len(pdu) >= 5:
                    addr, n = struct.unpack('>HH', pdu[1:5])
                    if not 1 <= n <= 125 or addr + n > len(self.regs):
                        out = bytes([0x83, 2])                     # illegal data address
                    else:
                        with self.lock:
                            vals = self.regs[addr:addr + n]
                        self.reads += 1
                        out = bytes([3, 2 * n]) + struct.pack('>%dH' % n, *vals)
                elif fn == 6 and len(pdu) >= 5:
                    addr, val = struct.unpack('>HH', pdu[1:5])
                    if addr >= len(self.regs):
                        out = bytes([0x86, 2])
                    else:
                        self.set(addr, val)
                        out = pdu[:5]
                else:
                    out = bytes([fn | 0x80, 1])                    # illegal function
                c.sendall(struct.pack('>HHHB', tid, 0, len(out) + 1, unit) + out)


def overheat_profile(t):
    """Oil temperature (°C) over time for the 'overheat' scenario: 72 -> 87 °C in 14 s, then back to 74 °C."""
    if t < 2:
        return 72.0
    if t < 16:
        return 72.0 + (t - 2) * (15.0 / 14.0)
    if t < 24:
        return 87.0
    if t < 34:
        return 87.0 - (t - 24) * 1.3
    return 74.0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Modbus TCP PLC simulator (OpenBridge industrial demo kit)')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=5020)
    ap.add_argument('--scenario', choices=['steady', 'overheat'], default='steady')
    a = ap.parse_args(argv)
    plc = PLC(a.host, a.port).start()
    print('PLC simulator: Modbus TCP on %s:%d (registers 40001-40004)' % (a.host, plc.port), flush=True)
    t0 = time.time()
    last = None
    try:
        while True:
            if a.scenario == 'overheat':
                plc.set(OIL, overheat_profile(time.time() - t0) * 10)
            cur = (plc.get(OIL) / 10.0, plc.get(AIR) / 10.0)
            if cur != last:
                print('  oil %.1f °C   air %.1f bar' % cur, flush=True)
                last = cur
            time.sleep(0.25)
    except KeyboardInterrupt:
        plc.stop()


if __name__ == '__main__':
    main()
