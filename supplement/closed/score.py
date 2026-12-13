"""Replay logged actions and score Hotpot answers (answer normalization follows hotpot_evaluate_v1.py)."""
import re,string,sys,gzip,csv,io,json
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import numpy as np
from policy import Policy,MODES
R=Path(__file__).resolve().parent
def read(f):return json.loads(gzip.decompress(f.read_bytes()))
def dump(name,rows):
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader();w.writerows(rows)
 data=buf.getvalue().encode()
 (R/name).write_bytes(gzip.compress(data,mtime=0) if name.endswith('.gz') else data)
def tokens(s):
 x=re.sub(r'\b(a|an|the)\b',' ',s.lower().translate(str.maketrans('','',string.punctuation)))
 return [sha256(t.encode()).hexdigest() for t in x.split()]
def metrics(pred,y):
 p=tokens(pred); gold=y['words'];em=int(p==gold)
 common=sum((Counter(p)&Counter(gold)).values())
 if not em and (p in special or gold in special):common=0
 return em,2*common/(len(p)+len(gold)) if common else 0
special=[tokens(x) for x in ['yes','no','noanswer']]
if len(sys.argv)>1:
 data=Path(sys.argv[1])
 assert sha256(gzip.decompress(data.read_bytes())).hexdigest()=='6f97cbf4bb81f0ea0d762335a16e6b74f5abfec0d33bf652271a53b6946a6e2a'
 original=read(data)
 ref=[dict(id=y['id'],stratum=y['stratum'],gold=y['gold'],words=tokens(y['answer'])) for y in original]
 (R/'reference.json.gz').write_bytes(gzip.compress(json.dumps(ref,separators=(',',':')).encode(),mtime=0))
labels=read(R/'reference.json.gz'); design=read(R/'design.json.gz')
assert len(labels)==len(design)==256 and len({y['id'] for y in labels})==256
assert [z['id'] for z in design]==[y['id'] for y in labels]
assert sha256(gzip.decompress((R/'design.json.gz').read_bytes())).hexdigest()=='733be11c6aa1a94e126774bcb549b38a7902960e2fbe355e5d6f6361743940c6'
groups={g:[i for i,y in enumerate(labels) if y['stratum']==g] for g in ('bridge','yes','no')}
assert list(map(len,groups.values()))==[192,32,32]
rng=np.random.default_rng(20261213)
W=np.zeros((5000,256))
for a in groups.values():W[:,a]=rng.multinomial(len(a),np.ones(len(a))/len(a),5000)
W/=256
samples=[];runs=[];conditions=defaultdict(list);ans_ablate=defaultdict(list)
def add(query,setting,r):
 samples.append(dict(**query,net=setting[1],method=setting[2],**r));conditions[setting].append(r)
def am(reader,y):
 em,f1=metrics(reader['answer'],y);assert len(reader['ids'])==reader['output']<=20
 return dict(em=em,f1=f1,reader_in=reader['input'],reader_out=reader['output'],empty=int(not reader['answer']),at_limit=int(reader['output']==20))
for scale in ('4','7'):
 raw=R/('raw'+scale);env=json.loads((raw/'env.json').read_text())
 for f,h in env['code'].items():assert sha256((R/f).read_bytes()).hexdigest()==h
 a=[read(raw/f'{i:03}.json.gz') for i in range(0,256,16)]
 assert all(z['model']==scale and len(z['rows'])==16 for z in a)
 flat=sum((z['rows'] for z in a),[]);assert [x['id'] for x in flat]==[y['id'] for y in labels]
 runs.append(dict(model=scale,blocks=len(a),peak_allocated_bytes=max(z['peak_bytes'] for z in a),
  block_seconds=sum(z['elapsed_s'] for z in a),unique_plans=sum(sum(p[0] for p in z['unique_plans']) for z in a),
  logical_plans=256*12*20,unique_answers=sum(z['unique_answers'] for z in a),logical_answers=256*13,
  unique_tokens=sum(z['unique_reader_tokens']+sum(p[1] for p in z['unique_plans']) for z in a)))
 for x,y,d in zip(flat,labels,design):
  base=dict(model=scale,id=x['id'],stratum=y['stratum'],contact_edges=sum(map(len,d['contact'])))
  init=x['initial'];assert len(init)==4 and all(sorted(r)==list(range(10)) for r in init)
  trials={(a['net'],a['mode']):a for a in x['trials']};assert len(trials)==len(x['trials'])==12
  unseen=am(x['no_evidence'],y)
  ans_ablate[scale].append(dict(**base,**unseen))
  cache={():x['no_evidence']}
  for net in ('ring','contact'):
   for m in MODES:
    a=trials[net,m];st=Policy(d,net,m);fixed=Policy(d,net,m)
    for t in range(5):
     ids=[]
     for i in range(4):
      f,ok=a['hist'][i][t];ids.append(f)
      used={q for q,b in st.hist[i]}
      blind=next(q for q in init[i] if q not in used)
      if not t:assert f==blind
      if f!=blind:
       st.flip+=1
       if not st.hist[i][-1][1]:st.changed+=1
     st.step(t,ids);fixed.step(t,[row[t] for row in init])
    st.tokens=a['planner_tokens'];assert st.tokens>0
    assert json.loads(json.dumps(st.export()))=={k:v for k,v in a.items() if k!='reader'}
    assert {f for h in a['hist'] for f,ok in h if ok}==st.U and len(st.U)<=4
    if m not in ['home','center']:assert len(st.U)>0
    reader=a['reader'];assert cache.setdefault(tuple(a['covered']),reader)==reader
    both=int(set(y['gold'])<=st.U)
    s=am(reader,y)
    res=dict(util=len(st.U)/4,covered=len(st.U),support_both=both,joint=both*s['em'],**s,
     denied=a['denied']/20,avoidable=a['avoidable']/20,replans=a['replans'],changed=a['changed'],
     flips=a['flips'],extra=a['extra'],peer_bytes=a['peer_bytes'],remote_calls=a['remote_calls'],
     planner_tokens=st.tokens,logical_tokens=st.tokens+s['reader_in']+s['reader_out'],
     em_without_both=(1-both)*s['em'],no_evidence_em=unseen['em'],no_evidence_f1=unseen['f1'],
     static_util=len(fixed.U)/4,static_support=int(set(y['gold'])<=fixed.U),static_avoidable=fixed.avoid/20,
     feedback_gain=(len(st.U)-len(fixed.U))/4,support_gain=both-int(set(y['gold'])<=fixed.U))
    add(base,(scale,net,m),res)
   for k in ['hist','covered','reader','denied','changed','planner_tokens','extra']:
    assert trials[net,'minimum'][k]==trials[net,'bitmap'][k]
   assert [v[:2] for v in trials[net,'minimum']['rounds']]==[v[:2] for v in trials[net,'bitmap']['rounds']]
  for k in ['hist','covered','reader']:assert trials['ring','center'][k]==trials['contact','center'][k]
  for item in samples[-12:]:
   a=trials[item['net'],item['method']];b=trials[item['net'],'threshold']
   item['different_set_vs_T']=int(a['covered']!=b['covered'])
   item['different_answer_vs_T']=int(tokens(a['reader']['answer'])!=tokens(b['reader']['answer']))
def avg(rows,fields):return {k:round(sum(r[k] for r in rows)/len(rows),8) for k in fields}
summ=[];strata=[];pairs=[]
for (s,n,m),row in conditions.items():
 assert len(row)==256
 key=dict(model=s,net=n,method=m)
 for g,idx in [('all',list(range(256))),*groups.items()]:
  z=[row[i] for i in idx];rp=sum(r['replans'] for r in z)
  out=dict(**key,n=len(z),**avg(z,z[0]),changed_share=sum(r['changed'] for r in z)/rp if rp else '')
  if g=='all':summ.append(out)
  else:strata.append(dict(stratum=g,**out))
 if m!='minimum':continue
 for other in [*MODES,'static','no_evidence']:
  if other==m:continue
  for metric in ['util','support_both','joint','em','f1','denied','avoidable','peer_bytes','logical_tokens']:
   x=np.array([r[metric] for r in row])
   if other in MODES:y=np.array([r[metric] for r in conditions[s,n,other]])
   elif other=='static' and metric in ['util','support_both','avoidable']:
    y=np.array([r[{'util':'static_util','support_both':'static_support','avoidable':'static_avoidable'}[metric]] for r in row])
   elif other=='no_evidence' and metric in ['em','f1']:y=np.array([r['no_evidence_'+metric] for r in row])
   else:continue
   diff=x-y;lo,hi=np.percentile(W@diff,[2.5,97.5])
   pairs.append(dict(**key,comparator=other,metric=metric,delta=diff.mean(),lower=lo,upper=hi,
                     greater=sum(diff>0),equal=sum(diff==0),less=sum(diff<0)))
dump('compute.csv',runs);dump('summary.csv',summ);dump('by_stratum.csv',strata);dump('pairs.csv',pairs)
dump('per_query.csv.gz',samples);dump('no_evidence.csv.gz',sum(ans_ablate.values(),[]))
print('validated',len(samples),'trajectories',len(samples)*20,'operations, nonempty contact schedules',sum(any(a['contact']) for a in design))
for r in pairs:
 if r['comparator']=='threshold' and r['metric'] in ['util','joint','support_both','em','f1']:
  print(*[r[k] for k in ['model','net','metric']],*(round(100*r[k],3) for k in ['delta','lower','upper']),r['greater'],r['less'])

