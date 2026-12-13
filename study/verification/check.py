"""Check archived local runs against the independent Linux runs. Python >=3.9."""
from pathlib import Path
import json, gzip, hashlib
root=Path(__file__).resolve().parents[1]
report={}
for folder,base in [('theory','plan'),('retrieval','plan'),('system','protocol')]:
    src=root/folder/base
    h=hashlib.sha256(src.with_suffix('.md').read_bytes()).hexdigest()
    assert h==src.with_suffix('.sha256').read_text().split()[0]
    report[folder+'_protocol_sha256']=h
digests={}
for line in (root/'verification/linux-digests.txt').read_text().splitlines():
    h,f=line.split()
    with (gzip.open(root/'retrieval/measurements.csv.gz') if f=='-' else open(root/'theory'/f,'rb')) as src:
        dig=hashlib.sha256();lines=0
        for chunk in iter(lambda:src.read(1<<20),b''):
            lines+=chunk.count(b'\n');dig.update(chunk)
        assert h==dig.hexdigest()
        digests['measurements.csv' if f=='-' else f]=h
        if f=='-': assert lines-1==623*12*5*5*8;report['rows']=lines-1
report['matched_digests']=digests
def runs(b):
    with gzip.open(b/'raw.jsonl.gz','rt') as f: data=[json.loads(x) for x in f]
    z={tuple(r[k] for k in ('n','seed','mode','topology')):r for r in data}
    assert len(z)==len(data)==54
    return z
b=root/'system'
a,c=runs(b),runs(b/'linux')
assert a.keys()==c.keys()
report['runs_per_host']=len(a)
for k in ('requests','sync','states'):
    def signature(row):
        if k=='states':return {x:y for x,y in row.items() if x!='wal'}
        return row[:-1]
    for key in a:
        assert [signature(r) for r in a[key][k]]==[signature(r) for r in c[key][k]],(k,key)
    report['matched_'+k]=sum(len(r[k]) for r in a.values())
def faults(folder):
    vals=json.loads((folder/'faults.json').read_text())
    for x in vals.values():
        if 'retry_after_broken_frame_ns' in x: assert x.pop('retry_after_broken_frame_ns')>=20000000
    return vals
assert faults(b)==faults(b/'linux')
report['fault_outcomes_matched']=True
print(json.dumps(report,indent=2))
