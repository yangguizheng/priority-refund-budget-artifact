"""Grid means and within-seed paired contrasts. Unit of a bootstrap draw = one whole seed."""
from pathlib import Path
from collections import defaultdict
import gzip,csv,numpy as np,hashlib
R=Path(__file__).resolve().parent
def save(name,rows):
 with (R/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
data=defaultdict(dict)
assert hashlib.sha256(gzip.decompress((R/'grid.csv.gz').read_bytes())).hexdigest()=='a74066136c285fe7b8f9c1a0e0312024e65dbab3d4a45471d0cc707cd0a72179'
for row in csv.DictReader(gzip.open(R/'grid.csv.gz','rt')):
 d={k:int(v) if k not in ('topology','method') else v for k,v in row.items()}
 n=d['n'];o=d['shared_pct'];top=d['topology'];cap=d['cap'];m=d['method'];seed=d['seed']
 key=n,o,top,cap,m
 feasible=min(6*n,(o*24+(100-o)*24*n)//100)
 assert seed not in data[key] and d['distinct']<=feasible and d['extra']+d['distinct']<=6*n
 assert d['distinct']<=d['accepted']<=24*n-d['avoidable']
 assert d['partial']<=d['frames'] and (not cap or d['bytes']<=d['frames']*cap)
 assert d['bytes']>=49*d['frames']+8*d['records']+d['records']*d['bits']/8
 data[key][seed]=[d['bits'],d['distinct'],100*d['distinct']/(6*n),100*d['distinct']/feasible,
  100*d['accepted']/(24*n),100*d['avoidable']/(24*n),d['extra'],d['bytes'],d['frames'],d['partial'],d['records']]
assert len(data)==2380 and all(len(s)==40 for s in data.values())
cols=['bits','distinct','util_pct','demand_adj_pct','accepted_pct','avoidable_pct','extra','bytes','frames','partial','records']
arr={k:np.array([s[j] for j in range(40)]) for k,s in data.items()}
modes=['union','direct','threshold','k3','k7','minimum','bitmap']
def stats(a):
 means=a.mean(axis=0)
 return dict(**dict(zip(cols,means)),partial_pct=100*means[9]/means[8] if means[8] else 0)
def paired(a,b):
 diff=a-b
 lo,hi=np.percentile(W@diff,[2.5,97.5],axis=0)
 def field(i):
  return {cols[i]+k:x for k,x in zip(('_delta','_lo','_hi'),(diff[:,i].mean(),lo[i],hi[i]))}
 out={}
 for i in [2,3,4,5,6,7]:out.update(field(i))
 return dict(**out,greater=int(sum(diff[:,2]>1e-10)),tie=int(sum(abs(diff[:,2])<=1e-10)),less=int(sum(diff[:,2]<-1e-10)))
W=np.random.default_rng(20261213).multinomial(40,np.ones(40)/40,5000)/40
cells=[];pairs=[];macros=[];deltas=[];probes=[]
for (n,o,t,c,m),a in arr.items():
 key=dict(n=n,shared_pct=o,topology=t,cap=c)
 cells.append(dict(**key,method=m,**stats(a)))
 if m!='minimum':continue
 for z in modes:
  if z==m:continue
  b=arr[n,o,t,c,z]
  pairs.append(dict(**key,comparator=z,**paired(a,b)))
  if t=='p0' or not o or (z=='bitmap' and not c) or (z=='threshold' and t in ['aligned','mesh']):
   assert np.array_equal(a[:,1:7],b[:,1:7])
  if z in ['threshold','k7','bitmap'] and min(a[:,2]-b[:,2])<0:
   j=(a[:,2]-b[:,2]).argmin()
   probes.append(dict(**key,comparator=z,seed=j,M=a[j,1],baseline=b[j,1],gap=a[j,1]-b[j,1]))
for n in [4,8,16,32]:
 for c in [0,128,512]:
  # The 25 random-ring cells have equal weight. Reuse the same 40 seed blocks.
  val={m:np.mean([arr[n,o,'p'+str(p),c,m] for o in range(0,101,25) for p in range(0,101,25)],axis=0) for m in modes}
  for m,a in val.items():
   macros.append(dict(n=n,cap=c,method=m,**stats(a)))
   if m!='minimum':deltas.append(dict(n=n,cap=c,comparator=m,**paired(val['minimum'],a)))
save('cells.csv',cells);save('cell_pairs.csv',pairs);save('macro.csv',macros);save('macro_pairs.csv',deltas);save('exceptions.csv',probes)
for row in deltas:
 if row['comparator']=='threshold' or row['n']==32:
  print(row['n'],row['cap'],row['comparator'],*[round(row[k],3) for k in ['util_pct_delta','util_pct_lo','util_pct_hi','accepted_pct_delta','bytes_delta']])
for c in [0,128,512]:
 for m in ['threshold','k7','bitmap']:
  tests=[r for r in pairs if r['n']==32 and r['comparator']==m and r['topology'].startswith('p') and r['cap']==c]
  print(c,m,'cells(+ 0 -)',*[sum(np.sign(r['util_pct_delta'])==x for r in tests) for x in [1,0,-1]],'worst/best',[(z['shared_pct'],z['topology'],round(z['util_pct_delta'],2)) for z in [f(tests,key=lambda r:r['util_pct_delta']) for f in (min,max)]])

