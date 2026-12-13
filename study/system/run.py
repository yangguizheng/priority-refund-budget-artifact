"""Run the preregistered O1 loopback workload. No third party dependencies."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
from gateway import connect, exchange, frame, U64

ROOT = Path(__file__).resolve().parent
MODES = ['union', 'threshold', 'minimum', 'bitmap']
SEEDS = [17, 41, 73]
SIZES = [4, 12]
Q = 24
ROUNDS = 18


def control(s, *args):
    value, _, _ = exchange(s, frame(b'!', 255, json.dumps(args).encode()))
    return json.loads(value)


def read(s, site, doc):
    value, size, dt = exchange(s, frame(b'R', site, U64.pack(doc)))
    assert size == 53 and value in (b'Y', b'F', b'D')
    return value.decode(), size, dt


def sync_bytes(mode, n, count):
    # Two length-prefixed headers (22 each), record count (4), reply code (1).
    ext = {'union': 0, 'minimum': count, 'threshold': (count+7)//8,
           'bitmap': count*((n+7)//8)}[mode]
    return 49 + count*8 + ext


class Cluster:
    def start(self, i):
        self.proc[i] = subprocess.Popen([sys.executable, '-B', str(ROOT/'gateway.py'),
                              self.tmp.name+'/'+str(i)+'.db', self.mode,
                              str(self.n), str(i), str(self.q)], stdout=subprocess.PIPE)

    def attach(self, i):
        self.ports[i] = int(self.proc[i].stdout.readline())
        self.s[i] = connect(self.ports[i])

    def restart(self, i, rc):
        self.s[i].close()
        assert self.proc[i].wait(timeout=10) == rc
        self.proc[i].stdout.close()
        self.start(i)
        self.attach(i)

    def __init__(self, mode, n, q):
        self.mode, self.n, self.q = mode, n, q
        self.s, self.ports, self.proc = {}, {}, {}
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT)

    def __enter__(self):
        try:
            for i in range(self.n):
                self.start(i)
            for i in range(self.n):
                self.attach(i)
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *args):
        for s in self.s.values():
            s.close()
        for p in self.proc.values():
            if p.poll() is None:
                p.terminate()
            p.wait()
            p.stdout.close()
        self.tmp.cleanup()

    def cmd(self, i, *args):
        return control(self.s[i], *args)

    def audit(self):
        status = [self.cmd(i, 'audit') for i in range(self.n)]
        return [x[0] for x in status], [x[1] for x in status]


def workload(n, seed):
    rng = random.Random(seed + n*1000)
    for r in range(ROUNDS):
        for i in range(n):
            new = 1000000 + 2*(r*n+i)
            yield r, i, [r, rng.randrange(r+1), new,
                         new+1 if rng.random() < 0.5 else rng.randrange(r+1)]


def trial(mode, n, seed, topology):
    central = mode == 'central'
    k = 1 if central else n
    limit = n*Q if central else Q
    budget = n*Q
    req, sync, states, preps = [], [], [], []
    traffic = list(workload(n, seed))
    committed = set()
    rng = random.Random(200000 + seed + n*1000)
    with Cluster(mode, k, limit) as g:
        wal0, _ = g.audit()
        for r in range(ROUNDS + (0 if central else n-1)):
            if r < ROUNDS:
                for _, i, docs in traffic[r*n:(r+1)*n]:
                    for x in docs:
                        status, size, dt = read(g.s[0 if central else i], i, x)
                        req.append([r, i, x, status, size, dt])
                        if status == 'Y':
                            committed.add(x)
                        assert len(committed) <= budget
            if not central:
                frozen = [g.cmd(i, 'freeze') for i in range(n)]
                preps.append(frozen)
                order = list(range(n))
                if r < ROUNDS and topology == 'changing':
                    rng.shuffle(order)
                for a, b in zip(order, order[1:]+order[:1]):
                    count = frozen[a][0]
                    ok, size, dt = g.cmd(a, 'send', g.ports[b])
                    assert ok == 'Y' and size == sync_bytes(mode, n, count)
                    sync.append([r, a, b, count, size, dt])
            wal, rows = g.audit()
            bills = [[x for x, _, charge in st if charge] for st in rows]
            usage = list(map(len, bills))
            all_known = [{entry[0] for entry in st} for st in rows]
            assert max(usage) <= limit and set().union(*bills) == committed
            assert set().union(*all_known) == committed
            assert all(a >= b for a,b in zip(wal, wal0))
            states.append(dict(distinct=len(committed), bills=bills,
                               known=list(map(len,all_known)), wal=wal))
        if not central:
            assert all(x == len(committed) for x in states[-1]['known'])
            if mode != 'union':
                assert sum(usage) == len(committed)
    return dict(mode=mode, n=n, seed=seed, topology=topology, wal0=wal0,
                requests=req, sync=sync, states=states, freeze=preps)


def fault(mode):
    central = mode == 'central'
    n = 1 if central else 3
    out = {}
    with Cluster(mode, n, 3 if central else 1) as g:
        def ask(i, doc, expected):
            assert read(g.s[i], i, doc)[0] == expected
        def known(i):
            return [row[0] for row in g.cmd(i, 'audit')[1]]
        def charged(i):
            return [x for x, _, z in g.cmd(i,'audit')[1] if z]
        def send(i, j, freeze=True):
            if freeze:
                g.cmd(i,'freeze')
            result = g.cmd(i,'send',g.ports[j])
            assert result[0] == 'Y'
            return result[2]
        for point, rc, expected in [('pre',71,[]),('post',72,[3])]:
            g.cmd(0,'arm',point)
            try:
                read(g.s[0],0,3)
            except (EOFError, OSError):
                pass
            else:
                raise AssertionError('unexpected reply')
            assert g.proc[0].wait(timeout=10) == rc
            if central:
                try:
                    unavailable = connect(g.ports[0])
                except OSError:
                    out['offline_connection_refused'] = True
                else:
                    unavailable.close()
                    raise AssertionError('expected center down')
            g.restart(0,rc)
            out['read_'+point] = charged(0)
            assert out['read_'+point] == expected
        ask(0,3,'Y')
        g.cmd(0,'revoke',3)
        ask(0,3,'D')
        g.cmd(0,'revoke',9)
        ask(0,9,'D')
        assert known(0) == [3]
        out['local_denied_known_and_new'] = True
        if central:
            return out
        ask(1,3,'Y')
        ask(2,5,'Y')
        ask(1,7,'F')
        g.cmd(0,'freeze')
        assert g.cmd(0,'truncate',g.ports[2]) == 'truncated'
        assert known(2) == [5]
        g.cmd(2,'delay',0.020)
        dt = send(0,2,False)
        assert dt >= 20000000 and known(2) == [3,5]
        out['retry_after_broken_frame_ns'] = dt
        g.cmd(2,'freeze')
        for point, rc in [('pre',71),('post',72)]:
            g.cmd(1,'arm',point)
            assert g.cmd(2,'send',g.ports[1]) == 'disconnected'
            g.restart(1,rc)
            out['merge_'+point] = [known(1), charged(1)]
            assert known(1) == ([3] if point=='pre' else [3,5])
        reusable = mode in ['minimum','bitmap']
        assert charged(1) == ([] if reusable else [3])
        ask(1,7,'Y' if reusable else 'F')
        out['reused_slot_A_C_B'] = reusable
        old = g.audit()[1]
        send(2,1,False)
        assert g.audit()[1] == old
        body = b'\x00\x00\x00\x01'+U64.pack(8)+b'\x01'
        result = exchange(g.s[1], frame(b'M',2,body,b'other-o1-task-v1'))[0]
        assert result == b'X' and g.audit()[1] == old
        out['duplicate_unchanged_and_other_domain_denied'] = True
        send(0,1)
        ask(1,7,'F' if mode=='union' else 'Y')
        out['reused_after_direct_A_B'] = 7 in charged(1)
        ask(0,3,'D')
        assert set(charged(0)+charged(1)+charged(2)) == set(known(0)+known(1)+known(2))
    return out


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    digest = hashlib.sha256((ROOT/'protocol.md').read_bytes()).hexdigest()
    assert digest == (ROOT/'protocol.sha256').read_text().split()[0]
    phases = [(m,n,seed,t) for m in MODES for n in SIZES for seed in SEEDS
              for t in ('ring','changing')]
    phases.extend(('central',n,s,'online') for n in SIZES for s in SEEDS)
    random.Random(20261212).shuffle(phases)
    faults = {m:fault(m) for m in MODES+['central']}
    (ROOT/'faults.json').write_text(json.dumps(faults,indent=2)+'\n')
    meta = dict(protocol=digest, seed_order=20261212, rounds=ROUNDS, quota=Q,
                machine=platform.machine(), cpu_count=os.cpu_count(), os=platform.system(),
                version=platform.release(), python=platform.python_version(),
                sqlite=sqlite3.sqlite_version, perf_counter_resolution=time.get_clock_info('perf_counter').resolution)
    (ROOT/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
    with gzip.open(ROOT/'raw.jsonl.gz','wt') as target:
        for k, args in enumerate(phases, 1):
            item = trial(*args)
            target.write(json.dumps(item,separators=(',',':'))+'\n')
            target.flush()
            print(k, args, item['states'][ROUNDS-1]['distinct'], flush=True)


if __name__ == '__main__':
    main()
