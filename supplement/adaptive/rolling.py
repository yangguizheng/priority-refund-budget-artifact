"""Causal partition selection on the original 41-device contact record.
Tie rule: smaller sum of squared widths, then smaller last cut. No target
data in the decision except for the explicitly labeled oracle."""
from pathlib import Path
import sys,random,json,csv,itertools
import numpy as np
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R.parents[1]/'study/retrieval'))
from cut_audit import contacts,path_oracle,exact
N=41;KS=(3,7,15,31)
def partitions(weights,ks):
 n=len(weights)
 # Compute objective on half-open [i,j) via summed rectangles.
 P=np.pad(weights.astype(np.int64),((1,0),(1,0))).cumsum(0).cumsum(1)
 index=np.arange(n+1);a,b=np.meshgrid(index,index,indexing='ij')
 loss=P[a,a]+P[b,b]-P[a,b]-P[b,a]
 # 10,000 exceeds n squared, so balance only breaks exact ties.
 cost=loss*10000+(b-a)**2
 inf=10**14; cost[b<=a]=inf
 dp=np.full(n+1,inf,dtype=np.int64);dp[0]=0
 prev={};res={}
 for j in range(1,max(ks)+1):
  candidates=dp[:,None]+cost
  prev[j]=candidates.argmin(axis=0);dp=candidates.min(axis=0)
  if j in ks:
   t=n;ends=[]
   for i in range(j,0,-1):
    ends.append(t-1);t=prev[i][t]
   assert t==0
   res[j]=list(map(int,ends[::-1]))
 return res
def error(w,ends):
 groups=np.searchsorted(ends,np.arange(len(w)))
 return int(w[groups[:,None]==groups[None,:]].sum())
def test():
 rng=np.random.default_rng(5)
 for n in range(2,10):
  for i in range(20):
   w=np.triu(rng.integers(0,5,(n,n)),1)
   for k,ends in partitions(w,range(1,n+1)).items():
    assert error(w,ends)==min(error(w,c+(n-1,)) for c in itertools.combinations(range(n-1),k-1))
def save(name,rows):
 with (R/name).open('w') as f:
  out=csv.DictWriter(f,fieldnames=rows[0]);out.writeheader();out.writerows(rows)
def main(base):
 test()
 ev=contacts(base);lo=ev[0][0]
 rng=random.Random(20261212);orders=[rng.sample(range(N),N) for _ in range(32)]
 sched=[]
 for w in range(11):
  gs=[set() for _ in range(36)]
  for t,i,j in ev:
   b=(t-lo-w*21600)//600
   if 0<=b<36:gs[b].add((i,j))
  sched.append(gs)
 eligible=np.triu(np.ones((N,N),bool),1)
 uniform={k:[i for i in range(N) if i==N-1 or i*k//N!=(i+1)*k//N] for k in KS}
 rows=[]
 for r,order in enumerate(orders):
  past=np.zeros((N,N),np.int64);last=None
  for w,gs in enumerate(sched):
   if w:
    # One equally weighted pseudo-distribution with the same total mass as history.
    prior=past*int(eligible.sum())+eligible*max(1,int(past.sum()))
    pred={'uniform':uniform,'recent':partitions(last,KS),'history':partitions(past,KS),
          'regularized':partitions(prior,KS)}
   m=path_oracle(order,gs,False);t=path_oracle(order,gs,True)
   bad=(eligible & (m<99)&(t==99)).astype(np.int64);earlier=eligible&(m<t)
   if w:
    pred['oracle']=partitions(bad,KS)
    for k in KS:
     opt=error(bad,pred['oracle'][k])
     for name,fit in pred.items():
      ends=fit[k];lost=error(bad,ends);later=error(earlier,ends)
      assert lost>=opt
      # Explicit replay for all panels of 2-bit and 5-bit policies.
      if k in (3,31):
       x=exact(order,gs,ends)
       assert int((eligible&(m<99)&(x==99)).sum())==lost and int((eligible&(m<x)).sum())==later
      rows.append(dict(window=w,order=r,method=name,bits=(k+1).bit_length()-1,k=k,reachable=int((eligible&(m<99)).sum()),
        onebit=int(bad.sum()),missed=lost,prefix=later,ends=' '.join(map(str,ends))))
   past+=bad;last=bad
 save('panels.csv',rows)
 per=[];overall=[]
 for k in KS:
  for name in pred:
   v=[x for x in rows if x['k']==k and x['method']==name]
   diffs=[]
   for w in range(1,11):
    u=[x for x in v if x['window']==w];base=sum(x['missed'] for x in rows if x['k']==k and x['method']=='uniform' and x['window']==w)
    tot=sum(x['reachable'] for x in u);val=sum(x['missed'] for x in u);diffs.append(val-base)
    per.append(dict(window=w,k=k,method=name,reachable=tot,missed=val,change=val-base))
   tot=sum(x['reachable'] for x in v);lost=sum(x['missed'] for x in v)
   assert tot==120985 and sum(x['onebit'] for x in v)==13105
   overall.append(dict(bits=v[0]['bits'],k=k,method=name,reachable=tot,missed=lost,miss_pct=round(lost*100/tot,5),
      prefix=sum(x['prefix'] for x in v),change_vs_uniform=sum(diffs),better=sum(x<0 for x in diffs),same=diffs.count(0),worse=sum(x>0 for x in diffs)))
 save('windows.csv',per);save('summary.csv',overall)
if __name__=='__main__':main(sys.argv[1])
