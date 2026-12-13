"""Isolated document accounting. One issuer credit per site, four sites."""
MODES=('union','threshold','minimum','bitmap','home','center')
class Policy:
 def __init__(self,item,net,mode):
  self.x=item;self.net=net;self.mode=mode;self.view=[{} for _ in range(4)];self.pay=[set() for _ in range(4)]
  self.U=set();self.hist=[[] for _ in range(4)];self.rounds=[]
  self.avoid=self.data=self.remote=self.denied=self.replans=self.changed=self.flip=self.tokens=0
 def rank(self,i,f):return (self.x['perm'][i]-self.x['rot'][f])%4
 def step(self,t,actions):
  g=self.x[self.net][t];m=self.mode; before=len(self.U); b0=self.data
  for i,f in enumerate(actions):
   assert f not in [a for a,ok in self.hist[i]] and 0<=f<10
   if self.hist[i] and not self.hist[i][-1][1]:self.replans+=1
   feasible=f in self.U or len(self.U)<4
   ok=f in self.view[i]
   if m=='center':ok=feasible; self.remote+=1
   elif not ok:
    a=i
    if m=='home':
     a=next(j for j in range(4) if self.rank(j,f)==0)
     if a!=i:
      if [a,i] not in g or [i,a] not in g:a=-1
      else:self.remote+=1
    if a>=0:
     if f in self.view[a]:ok=True
     elif not self.pay[a]:
      ok=True;k=self.rank(a,f)
      self.view[a][f]=(1<<k) if m=='bitmap' else (k if m=='minimum' else 1)
      self.pay[a].add(f)
     if ok and m=='home':self.view[i][f]=1
   if ok:self.U.add(f)
   else:
    self.denied+=1
    if feasible:self.avoid+=1
   self.hist[i].append((f,int(ok)))
   assert len(self.U)<=4 and all(len(v)<=1 for v in self.pay)
   if m!='center':assert set.union(*self.pay)==self.U
  if m!='center':
   old=[s.copy() for s in self.view]
   for i,j in g:
    w={'union':0,'threshold':1,'minimum':2,'bitmap':4,'home':0}[m];size=len(old[i])
    self.data+=49+8*size+(w*size+7)//8
    for f,a in old[i].items():
     b=self.view[j].get(f);k=self.rank(j,f);drop=False
     if m=='threshold':
      drop=bool(a and self.rank(i,f)<k);new=int(drop or b or 0)
     elif m=='minimum':drop=a<k;new=a if b is None else min(a,b)
     elif m=='bitmap':new=a|(b or 0);drop=bool(new&((1<<k)-1))
     else:new=1
     if drop:self.pay[j].discard(f)
     self.view[j][f]=new
    assert set.union(*self.pay)==self.U
   assert set.union(*(set(v) for v in self.view))==self.U
  self.rounds.append([len(self.U)-before,[next(iter(s),-1) for s in self.pay],self.data-b0])
 def export(self):
  return dict(net=self.net,mode=self.mode,covered=sorted(self.U),denied=self.denied,avoidable=self.avoid,
      replans=self.replans,changed=self.changed,flips=self.flip,extra=sum(map(len,self.pay))-len(self.U) if self.mode!='center' else 0,
      peer_bytes=self.data,remote_calls=self.remote,planner_tokens=self.tokens,hist=self.hist,rounds=self.rounds)

