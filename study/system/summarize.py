"""Recheck persisted counters and aggregate timings. Times are nanoseconds on disk."""
from pathlib import Path
import gzip,json,csv,math,statistics,hashlib
from collections import defaultdict
R=Path(__file__).resolve().parent
rows=[json.loads(t) for t in gzip.open(R/'raw.jsonl.gz','rt')]
env=json.loads((R/'environment.json').read_text())
assert env['protocol']==hashlib.sha256((R/'protocol.md').read_bytes()).hexdigest()
fault=json.loads((R/'faults.json').read_text())
assert len(rows)==54
group=defaultdict(list)
ix={}
def pct(vals,p):
    return round(sorted(vals)[math.ceil(len(vals)*p)-1]/1000,3) if vals else 0
def score(row):
    n,m,seed,t=(row[k] for k in ('n','mode','seed','topology'))
    key=(n,t,m,seed)
    assert key not in ix
    ix[key]=row
    assert len(row['requests'])==n*18*4
    assert len(row['sync'])==(18+n-1)*n if m!='central' else not row['sync']
    seen=set()
    for step,z in enumerate(row['states']):
        for r,i,x,a,b,d in row['requests'][step*n*4:(step+1)*n*4]:
            assert r==step and b==53 and d>0
            if a=='Y':seen.add(x)
            assert len(seen)<=n*24
        assert len(seen)==z['distinct']
        assert set().union(*z['bills'])==seen
        assert max(map(len,z['bills']))<=(n*24 if m=='central' else 24)
        assert set(z['wal']) and all(a>=b for a,b in zip(z['wal'],row['wal0']))
    for r,s,j,c,b,dt in row['sync']:
        assert b==49+8*c+{'union':0,'threshold':(c+7)//8,'bitmap':c*((n+7)//8),'minimum':c}[m]
    group[n,t,m].append(row)
for row in rows:score(row)
for (n,t,m,seed),row in ix.items():
    if m=='minimum':
        for other in ['bitmap']+(['threshold'] if t=='ring' else []):
            that=ix[n,t,other,seed]
            assert [r[:5] for r in row['requests']]==[r[:5] for r in that['requests']]
            for a,b in zip(row['states'],that['states']):
                assert a['bills']==b['bills'] and a['known']==b['known']
        final=row['states'][-1]
        assert sum(map(len,final['bills']))==final['distinct']==min(final['known'])
for k,v in fault.items():
    assert v['read_pre']==[] and v['read_post']==[3] and v['local_denied_known_and_new']
    if k!='central':
        assert v['retry_after_broken_frame_ns']>=20000000 and v['duplicate_unchanged_and_other_domain_denied']
        assert v['reused_slot_A_C_B']==(k in ('minimum','bitmap'))
        assert v['reused_after_direct_A_B']==(k!='union')
    else:assert v['offline_connection_refused']
def report(items):
    sec=items[0]; n=sec['n']; m=sec['mode']
    data=dict(n=n,topology=sec['topology'],mode=m,runs=len(items))
    for t in ['requests','sync','freeze','accept','deny','tailSync']:
        if t=='freeze':
            times=[u[1] for v in items for z in v['freeze'][:18] for u in z]
        elif t in ('accept','deny'):
            times=[u[-1] for v in items for u in v['requests'] if u[3]==('Y' if t=='accept' else 'F')]
        elif t=='tailSync':
            times=[u[-1] for v in items for u in v['sync'] if u[0]>=18]
        else:times=[u[-1] for v in items for u in v[t] if u[0]<18]
        data[t+'_count']=len(times)
        for p,tag in [(.5,'p50'),(.95,'p95'),(1,'max')]:
            data[t+'_'+tag+'_us']=pct(times,p)
    def avg(f):return round(statistics.mean(f(r) for r in items),3)
    data.update(distinct=avg(lambda x:x['states'][17]['distinct']),
      used_pct=avg(lambda x:100*x['states'][17]['distinct']/(24*n)),
      request_bytes=avg(lambda x:sum(u[4] for u in x['requests'])),
      sync_bytes=avg(lambda x:sum(u[4] for u in x['sync'] if u[0]<18)),
      wal_bytes=avg(lambda x:sum(x['states'][17]['wal'])-sum(x['wal0'])),
      tail_wal_bytes=avg(lambda x:sum(x['states'][-1]['wal'])-sum(x['states'][17]['wal'])),
      tail_sync_bytes=avg(lambda x:sum(u[4] for u in x['sync'] if u[0]>=18)),
      extra=avg(lambda x:sum(map(len,x['states'][17]['bills']))-x['states'][17]['distinct']),
      final_extra=avg(lambda x:sum(map(len,x['states'][-1]['bills']))-x['states'][-1]['distinct']))
    def converge(v):
        for j,z in enumerate(v['states'][17:]):
            if min(z['known'])==z['distinct']==sum(map(len,z['bills'])):return j
        return -1
    data['tail_to_exact']=','.join(str(converge(x)) for x in sorted(items,key=lambda x:x['seed']))
    cap=n*24
    data['max_possible_sync_frame_pair']=0 if m=='central' else 49+8*cap+{'union':0,'threshold':(cap+7)//8,'minimum':cap,'bitmap':cap*((n+7)//8)}[m]
    return data
reports=[report(v) for k,v in sorted(group.items())]
for a in reports:
    print(*(a[f] for f in ('n','topology','mode','distinct','used_pct','requests_p50_us','requests_p95_us','sync_p95_us','sync_bytes','wal_bytes','tail_to_exact')))
with open(R/'summary.csv','w') as f:
    out=csv.DictWriter(f,fieldnames=reports[0]);out.writeheader();out.writerows(reports)
with open(R/'per_run.csv','w') as f:
    out=csv.DictWriter(f,fieldnames=['seed']+list(reports[0]));out.writeheader()
    for row in rows:out.writerow({'seed':row['seed'],**report([row])})
print('total requests',sum(len(x['requests']) for x in rows),'active syncs',sum(a['sync_count'] for a in reports))
