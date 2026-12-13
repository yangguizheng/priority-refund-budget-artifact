"""Single-writer O1 gateway. Only for the private loopback harness."""
import json
import os
from pathlib import Path
import select
import socket
import sqlite3
import struct
import sys
from time import perf_counter_ns as ns, sleep

HOST = "127.0.0.1"
DOMAIN = b'fixed-o1-task-v1'
U32 = struct.Struct('!I')
U64 = struct.Struct('!Q')
HEADER = struct.Struct('!Ic16sB')
HEADER_LEN = HEADER.size


def frame(op, sender, body=b'', domain=DOMAIN):
    return HEADER.pack(HEADER_LEN - 4 + len(body), op, domain, sender) + body


def recvn(s, n):
    buf = bytearray()
    while len(buf) < n:
        part = s.recv(n - len(buf))
        if not part:
            raise EOFError
        buf.extend(part)
    return bytes(buf)


def exchange(s, data):
    start = ns()
    s.sendall(data)
    msg = recvn(s, U32.unpack(recvn(s, 4))[0])
    dt = ns() - start
    if msg[:17] != b'=' + DOMAIN:
        raise ValueError('reply')
    return msg[18:], len(data) + len(msg) + 4, dt


def connect(port):
    s = socket.create_connection((HOST, port), timeout=10)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return s


def pack(records, mode, n):
    count = len(records)
    ids = b''.join(U64.pack(x) for x, _ in records)
    if mode == 'threshold':
        bits = sum(ev << k for k, (_, ev) in enumerate(records))
        suffix = bits.to_bytes((count + 7)//8, 'little')
    elif mode == 'union':
        suffix = b''
    else:
        width = 1 if mode == 'minimum' else (n + 7)//8
        suffix = b''.join(ev.to_bytes(width, 'little') for _, ev in records)
    return U32.pack(count) + ids + suffix


def unpack(body, mode, n):
    count = U32.unpack_from(body)[0]
    extra = body[4+8*count:]
    bits = int.from_bytes(extra, 'little') if mode == 'threshold' else 0
    width = 1 if mode == 'minimum' else (n + 7)//8
    for k in range(count):
        x = U64.unpack_from(body, 4+8*k)[0]
        if mode == 'threshold':
            ev = (bits >> k) & 1
        elif mode == 'union':
            ev = 0
        else:
            ev = int.from_bytes(extra[k*width:(k+1)*width], 'little')
        yield x, ev


class Gateway:
    def __init__(self, path, mode, n, site, quota):
        self.mode, self.n, self.i, self.q = mode, n, site, quota
        self.db = sqlite3.connect(path, isolation_level=None)
        self.wal = Path(path + '-wal')
        db = self.db
        db.executescript("""
          PRAGMA journal_mode=WAL;
          PRAGMA synchronous=FULL;
          PRAGMA wal_autocheckpoint=0;
          CREATE TABLE IF NOT EXISTS ledger(x INTEGER PRIMARY KEY, ev INTEGER, debit INTEGER);
          CREATE TABLE IF NOT EXISTS revoked(x INTEGER PRIMARY KEY);
        """)
        config = db.execute("PRAGMA journal_mode").fetchone()[0]
        assert config == 'wal' and db.execute('PRAGMA synchronous').fetchone()[0] == 2
        self.sockets = {}
        self.crash = None
        self.delay = 0
        self.frozen = None

    def usage(self):
        return self.db.execute('SELECT COUNT(*) FROM ledger WHERE debit=1').fetchone()[0]

    def commit(self):
        assert 0 <= self.usage() <= self.q
        if self.crash == 'pre':
            os._exit(71)
        self.db.commit()
        if self.crash == 'post':
            os._exit(72)

    def read(self, x):
        db = self.db
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM revoked WHERE x=?', (x,)).fetchone():
            db.rollback()
            return b'D'
        if db.execute('SELECT 1 FROM ledger WHERE x=?', (x,)).fetchone() is None:
            if self.usage() >= self.q:
                db.rollback()
                return b'F'
            rank = (self.i - x) % self.n
            ev = {'union': 0, 'central': 0, 'minimum': rank,
                  'threshold': 1, 'bitmap': 1 << rank}[self.mode]
            db.execute('INSERT INTO ledger VALUES (?,?,1)', (x, ev))
        self.commit()
        return b'Y'

    def merge(self, peer, body):
        if self.delay:
            sleep(self.delay)
            self.delay = 0
        db = self.db
        db.execute('BEGIN IMMEDIATE')
        known = {x: (ev, spent) for x, ev, spent in db.execute('SELECT * FROM ledger')}
        changes = []
        for x, witness in unpack(body, self.mode, self.n):
            previous, charged = known.get(x, (0, 0))
            rank = (self.i - x) % self.n
            if self.mode == 'minimum':
                ev = min(previous, witness) if x in known else witness
                free = ev < rank
            elif self.mode == 'bitmap':
                ev = previous | witness
                free = bool(ev & ((1 << rank) - 1))
            elif self.mode == 'threshold':
                free = bool(witness and (peer - x) % self.n < rank)
                ev = previous | int(free)
            else:
                ev, free = 0, False
            value = (ev, 0 if free else charged)
            if known.get(x) != value:
                changes.append((x, *value))
        db.executemany('INSERT OR REPLACE INTO ledger VALUES (?,?,?)', changes)
        self.commit()
        return b'Y'

    def control(self, args):
        op, *p = args
        if op == 'freeze':
            t = ns()
            records = self.db.execute('SELECT x,ev FROM ledger ORDER BY x').fetchall()
            self.frozen = frame(b'M', self.i, pack(records, self.mode, self.n))
            return [len(records), ns()-t]
        if op == 'audit':
            return [self.wal.stat().st_size, self.db.execute('SELECT * FROM ledger ORDER BY x').fetchall()]
        if op == 'arm':
            self.crash = p[0]
        if op == 'delay':
            self.delay = p[0]
        if op == 'revoke':
            self.db.execute('INSERT INTO revoked VALUES (?)', p)
        if op in ['send', 'truncate']:
            port = p[0]
            if port not in self.sockets:
                self.sockets[port] = connect(port)
            s = self.sockets[port]
            try:
                if op == 'truncate':
                    s.sendall(self.frozen[:-1])
                    s.shutdown(socket.SHUT_WR)
                    assert s.recv(1) == b''
                    self.sockets.pop(port).close()
                    return 'truncated'
                ok, size, dt = exchange(s, self.frozen)
                return [ok.decode(), size, dt]
            except (OSError, EOFError):
                self.sockets.pop(port).close()
                return 'disconnected'
        return 'ok'

    def handle(self, s):
        data = recvn(s, U32.unpack(recvn(s, 4))[0])
        op, domain, peer, payload = data[:1], data[1:17], data[17], data[18:]
        if domain != DOMAIN:
            reply = b'X'
        elif op == b'R':
            reply = self.read(U64.unpack(payload)[0])
        elif op == b'M':
            reply = self.merge(peer, payload)
        elif op == b'!':
            reply = json.dumps(self.control(json.loads(payload))).encode()
        else:
            raise ValueError(op)
        s.sendall(frame(b'=', self.i, reply))


def serve():
    path, mode, n, site, quota = sys.argv[1:]
    gw = Gateway(path, mode, int(n), int(site), int(quota))
    listener = socket.socket()
    listener.bind((HOST, 0))
    listener.listen()
    print(listener.getsockname()[1], flush=True)
    clients = {listener}
    while True:
        for s in select.select(list(clients), [], [])[0]:
            if s is listener:
                client, _ = listener.accept()
                client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                client.settimeout(10)
                clients.add(client)
            else:
                try:
                    gw.handle(s)
                except (EOFError, OSError):
                    clients.remove(s)
                    s.close()


if __name__ == '__main__':
    serve()
