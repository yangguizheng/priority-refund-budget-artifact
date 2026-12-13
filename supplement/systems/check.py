"""Independent reconstruction of wave decisions, all bills, view sizes and frame costs."""
import csv,gzip,json,sys,statistics as st
from pathlib import Path
from codec import width
R=Path(__file__).resolve().parent
directory=Path(sys.argv[1]) if len(sys.argv)>1 else R/'raw'
N=32;Q=6; trials={};summary=[]
def replay(run):
 m=run['mode'];w=width(m,N);fault=run['fault']
 assert len(run['rounds'])==43
 V=[{} for _ in range(N)];B=[set() for _ in V];U=set();delayed=[];read_times=[];sync_times=[]
 accepted=0;ack=[];drops=0
 def apply(messages,tag):
  total=0
  for i,j,v in messages:
   total+=49+len(v)*8+(len(v)*w+7)//8
   for x,val in v.items():
    rank=(j-x)%N
    if m=='threshold':
     free=val and (i-x)%N<rank
     update=int(free or V[j].get(x,0))
    elif m=='minimum':
     update=min(val,V[j].get(x,N));free=update<rank
    elif m=='bitmap':
     update=val|V[j].get(x,0);free=(update&-update).bit_length()-1<rank
    else:free=False;update=0
    V[j][x]=update
    if free:B[j].discard(x)
  assert total==row[tag+'_bytes']
 for t,row in enumerate(run['rounds']):
  assert row['t']==t and len(row['reads'])==(2 if t<12 else 0)
  for b,(items,replies) in enumerate(row['reads']):
   assert len(items)==len(replies)==N and row['read'+str(b)+'_bytes']==53*N
   read_times.append(row['read'+str(b)+'_ns']/1e6)
   for i,(x,status) in enumerate(zip(items,replies)):
    ok=x in V[i] or len(B[i])<Q
    assert status==('Y' if ok else 'F')
    accepted+=ok
    if ok and x not in V[i]:
     rank=(i-x)%N
     V[i][x]={'threshold':1,'bitmap':1<<rank,'minimum':rank,'union':0}[m]
     B[i].add(x);U.add(x)
  messages=[]
  assert all(sorted(a[k] for a in row['edges'])==list(range(N)) for k in (0,1))
  for i,j,c,act in row['edges']:
   assert c==len(V[i])
   msg=(i,j,V[i].copy())
   if fault and t<3 and i//16!=j//16:
    if t==0:assert act=='defer';delayed.append(msg)
    else:assert act=='drop';drops+=1
   else:assert act=='merge';messages.append(msg)
  apply(messages,'sync')
  if fault and t==4:apply(delayed,'stale');apply(delayed,'duplicate')
  if t<12:sync_times.append((row['freeze_ns']+row['sync_ns'])/1e6)
  bills=[sorted(z) for z in B]
  assert row['bills']==bills and row['known']==list(map(len,V))
  assert set.union(*B)==U and len(U)==row['distinct']<=N*Q and max(map(len,B))<=Q
  assert sum(map(len,B))-len(U)==row['extra']
  ack.append((row['reads'],bills,row['known']))
 assert len(delayed)==run['deferred'] and drops==run['drops']
 assert all(set(v)==U for v in V) and (m=='union' or sum(map(len,B))==len(U))
 assert len(run['failures'])==(4 if fault else 0)
 if fault:
  assert {(f['op'],f['phase']) for f in run['failures']}=={(o,p) for o in ['read0','sync'] for p in ['pre','post']}
  for f in run['failures']:
   pre=f['phase']=='pre'
   assert f['exit']==(71 if pre else 72)
   assert (f['restart']==f['before'])==pre and (f['restart']==f['retried'])!=pre
 active=run['rounds'][:12];end=active[-1]
 stats=dict(method=m,seed=run['seed'],fault=int(fault),accepted=accepted,distinct=end['distinct'],util_pct=end['distinct']/(Q*N)*100,
    extra=end['extra'],final_extra=row['extra'],active_bytes=sum(q['sync_bytes'] for q in active),
    drain_bytes=sum(q['sync_bytes'] for q in run['rounds'][12:]),redelivered_bytes=sum(q.get('stale_bytes',0)+q.get('duplicate_bytes',0) for q in active),
    dropped=drops,delayed=len(delayed),crashes=len(run['failures']),all_know_rounds=next(k for k,r in enumerate(run['rounds'][11:]) if min(r['known'])==len(U)),
    read_wave_ms=st.median(read_times) if not fault else '',sync_wave_ms=st.median(sync_times) if not fault else '')
 return ack,stats
for f in sorted(directory.glob('*.json.gz')):
 r=json.loads(gzip.decompress(f.read_bytes()))
 ack,stats=replay(r);trials[r['mode'],r['seed'],r['fault']]=ack;summary.append(stats)
assert len(trials)==13
for seed in (17,41,73):
 assert trials['minimum',seed,False]==trials['bitmap',seed,False]
with open(directory.parent/'per_run.csv','w') as f:
 out=csv.DictWriter(f,fieldnames=summary[0],lineterminator='\n');out.writeheader();out.writerows(summary)
print('checked 13 runs, 559 round-level snapshots, 9984 logical reads')
for m in ('union','threshold','minimum','bitmap'):
 a=[t for t in summary if t['method']==m and not t['fault']]
 print(m,'means',*[round(st.mean(t[k] for t in a),3) for k in ['accepted','distinct','extra','final_extra','active_bytes','read_wave_ms','sync_wave_ms']])
with (R/'legacy_cost.csv').open() as f:old=list(csv.DictReader(f))
for n in ('4','12'):
 for field in ('original_bytes','packed_bytes'):
  totals={m:sum(int(x[field]) for x in old if x['mode']==m and x['n']==n) for m in ('minimum','threshold')}
  print(n,field,totals,round(100*(totals['minimum']/totals['threshold']-1),4))
print(summary[-1])

