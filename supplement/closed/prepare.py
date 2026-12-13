"""Prepare input without sending answer labels to inference processes."""
from pathlib import Path
from hashlib import sha256
import sys,random,json,gzip
import pyarrow.parquet as pq
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parents[1]/'study/retrieval'))
from schedules import contacts
def key(x):return sha256(('O1-20261213/'+x).encode()).hexdigest()
data=Path(sys.argv[1]); base=Path(sys.argv[2])
assert sha256((data/'hotpot.parquet').read_bytes()).hexdigest()=='c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6'
groups={'bridge':192,'yes':32,'no':32}; eligible={g:[] for g in groups}
for x in pq.read_table(data/'hotpot.parquet').to_pylist():
 t=x['context']['title']; z=set(x['supporting_facts']['title'])
 if len(t)!=len(set(t)) or len(t)!=10 or len(z)!=2 or not z.issubset(t):continue
 g='bridge' if x['type']=='bridge' else x['answer']
 if g in groups:eligible[g].append(x)
print('eligible',[(k,len(v)) for k,v in eligible.items()])
arr=[(g,x) for g,n in groups.items() for x in sorted(eligible[g],key=lambda z:key(z['id']))[:n]]
edges=contacts(base);start,end=edges[0][0],edges[-1][0]
from collections import defaultdict
active=defaultdict(list)
for t,i,j in edges:active[i,j].append(t)
questions=[];labels=[];design=[]
for g,x in sorted(arr,key=lambda z:key(z[1]['id'])):
 qid=x['id'];rng=random.Random(int(key(qid),16))
 ctx=x['context'];order=rng.sample(range(10),10)
 titles=[ctx['title'][i] for i in order]
 passages=[' '.join(' '.join(ctx['sentences'][i]).split()) for i in order]
 gold=sorted(titles.index(t) for t in set(x['supporting_facts']['title']))
 labels.append(dict(id=qid,stratum=g,gold=gold,answer=x['answer']))
 ring=[];contact=[[] for i in range(5)]
 for t in range(5):
  a=rng.sample(range(4),4);ring.append([list(l) for l in zip(a,a[1:]+a[:1])])
 actors=rng.sample(range(41),4);t0=rng.randint(start,end-18000)
 for i,u in enumerate(actors):
  for j,v in enumerate(actors):
   for b in sorted({(s-t0)//3600 for s in active[u,v]}):
    if 0<=b<5:contact[b].append([i,j])
 info=dict(id=qid,perm=rng.sample(range(4),4),rot=[rng.randrange(4) for i in order],ring=ring,contact=contact)
 design.append(info);questions.append(dict(**info,question=x['question'],titles=titles,passages=passages))
assert len(questions)==len({y['id'] for y in questions})==256
for name,raw in [('design',design),('gold',labels),('questions',questions)]:
 d=json.dumps(raw,ensure_ascii=False,separators=(',',':')).encode()
 print(name,len(d),sha256(d).hexdigest())
 ((data if name!='design' else R)/(name+'.json.gz')).write_bytes(gzip.compress(d,mtime=0))

