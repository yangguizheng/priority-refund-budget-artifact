"""32 real workers, one outstanding operation per worker, two-host stdio coordination."""
from codec import *
import os,time,shlex,subprocess as sp,json,gzip,random
R=Path(__file__).resolve().parent; N=32; Q=6; HALF=N//2
local=[sys.executable,'-B',str(R/'node.py')]
other=shlex.split(os.environ['O1_REMOTE']) if 'O1_REMOTE' in os.environ else local
hosts=[]
def send(batch):
 t=time.perf_counter_ns()
 for h,p in enumerate(hosts):
  part=batch if batch[0]=='reset' else batch[h*HALF:(h+1)*HALF]
  print(json.dumps(part,separators=(',',':')),file=p.stdin,flush=True)
 out=[]
 for p in hosts:out+=json.loads(p.stdout.readline())
 assert len(out)==N
 return out,time.perf_counter_ns()-t

def run(index,mode,seed,fault):
 init,_=send(['reset',index,mode,N,Q]);assert init==[[]]*N
 rng=random.Random(seed);docs=[]
 for i in range(N):
  a=list(range(12))+list(range(1024+i*12,1036+i*12));rng.shuffle(a);docs.append(a)
 log=dict(mode=mode,seed=seed,fault=fault,rounds=[],failures=[],drops=0,deferred=0)
 committed=set();delayed=[];w=width(mode,N)
 def execute(batch,when,info,tag):
  before=None
  if when:
   before,_=send([['state']]*N)
   for j,phase in when.items():batch[j][2]=phase
  res,elapsed=send(batch)
  info[tag+'_ns']=elapsed
  if when:
   retry=[None]*N
   rec,_=send([['state']]*N)
   for j,phase in when.items():
    assert res[j]==['crash',71 if phase=='pre' else 72]
    assert (before[j]==rec[j])==(phase=='pre')
    retry[j]=['frame',batch[j][1],None]
   recovered,_=send(retry)
   again,_=send([['state']]*N)
   for j,phase in when.items():
    assert (rec[j]==again[j])==(phase=='post')
    log['failures'].append(dict(site=j,op=tag,phase=phase,exit=res[j][1],before=before[j],restart=rec[j],retried=again[j]))
    res[j]=recovered[j]
  size=0;answer=[]
  for i,(a,b) in enumerate(zip(batch,res)):
   if a is None:assert b is None;answer.append(None);continue
   op,j,body=parse(bytes.fromhex(b))
   assert op==b'=' and i==j and body in [b'Y',b'F']
   size+=(len(a[1])+len(b))//2;answer.append(body.decode())
  info[tag+'_bytes']=size
  return answer
 def merge(messages,when,info,tag):
  batch=[None]*N
  for j,msg in messages:
   assert batch[j] is None
   batch[j]=['frame',msg,None]
  reply=execute(batch,when,info,tag)
  assert all(reply[j]=='Y' for j,msg in messages)
 for t in range(12+N-1):
  info=dict(t=t,reads=[],edges=[]);log['rounds'].append(info)
  if t<12:
   for b in range(2):
    ids=[a[2*t+b] for a in docs]
    batch=[['frame',g.frame(b'R',i,g.U64.pack(x)).hex(),None] for i,x in enumerate(ids)]
    reply=execute(batch,{0:'pre',16:'post'} if fault and t==0 and b==0 else {},info,'read'+str(b))
    committed.update(x for x,r in zip(ids,reply) if r=='Y')
    assert len(committed)<=N*Q
    info['reads'].append([ids,reply])
  snap,info['freeze_ns']=send([['freeze']]*N)
  order=list(range(N))
  if t<12:rng.shuffle(order)
  messages=[]
  for i,j in zip(order,order[1:]+order[:1]):
   op,src,body=parse(bytes.fromhex(snap[i]));assert src==i and op==b'M'
   count=g.U32.unpack_from(body)[0]
   cross=(i<HALF)!=(j<HALF)
   if fault and t<3 and cross:
    if t==0:delayed.append([j,snap[i]]);log['deferred']+=1;decision='defer'
    else:log['drops']+=1;decision='drop'
   else:
    messages.append([j,snap[i]]);decision='merge'
   info['edges'].append([i,j,count,decision])
  assert len(messages)>=2
  when={}
  if fault and t==0:
   a,b=[next(j for j,msg in messages if j//HALF==h) for h in range(2)]
   when={a:'post',b:'pre'}
  merge(messages,when,info,'sync')
  if fault and t==4:
   assert delayed
   merge(delayed,{},info,'stale')
   old,_=send([['state']]*N)
   merge(delayed,{},info,'duplicate')
   new,_=send([['state']]*N)
   assert old==new
  ledgers,_=send([['state']]*N)
  bills=[[x for x,v,debit in a if debit] for a in ledgers]
  assert all(len(a)<=Q for a in bills)
  assert set().union(*map(set,bills))==committed
  assert all({x for x,v,d in a}<=committed for a in ledgers)
  info.update(bills=bills,known=[len(a) for a in ledgers],distinct=len(committed),extra=sum(map(len,bills))-len(committed))
 assert min(info['known'])==len(committed)
 assert mode=='union' or info['extra']==0
 return log
if __name__=='__main__':
 dest=Path(sys.argv[1]);dest.mkdir(parents=True,exist_ok=False)
 try:
  env=[]
  for i,cmd in enumerate([local,other]):
   p=sp.Popen(cmd+[str(i*HALF),str(HALF)],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
   hosts.append(p);env.append(json.loads(p.stdout.readline()))
  print(env,flush=True)
  (dest/'hosts.json').write_text(json.dumps(env,indent=2))
  trials=[(m,s,False) for s in [17,41,73] for m in ['union','threshold','minimum','bitmap']]+[('minimum',17,True)]
  for i,c in enumerate(trials):
   t=time.monotonic();res=run(i,*c)
   (dest/f'{i:02}.json.gz').write_bytes(gzip.compress(json.dumps(res,separators=(',',':')).encode(),mtime=0))
   print(i,*c,res['rounds'][11]['distinct'],res['rounds'][11]['extra'],round(time.monotonic()-t,2),flush=True)
 finally:
  for p in hosts:p.stdin.close()
  for p in hosts:assert p.wait()==0

