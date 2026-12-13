"""Post hoc test. Apply the previous six-hour window's cuts to the next one.
Ranks persist. The equal-width comparison uses exactly the same number of buckets.
Unlike fit-to-window measurements, neither method consults the target schedule."""
from cut_audit import contacts,ROOT,path_oracle,cuts,N,exact
import csv,sys,random,json
import numpy as np

def run(raw):
    ev=contacts(raw);start=ev[0][0]
    rng=random.Random(20261212)
    orders=[rng.sample(range(N),N) for _ in range(32)]
    eligible=np.triu(np.ones((N,N),bool),1)
    history={};out=[]
    for w in range((ev[-1][0]-start)//21600):
        gs=[set() for _ in range(36)]
        for t,i,j in ev:
            b=(t-start-21600*w)//600
            if 0<=b<36:gs[b].add((i,j))
        for rep,order in enumerate(orders):
            m=path_oracle(order,gs,False);t=path_oracle(order,gs,True)
            for kind,bad in [('final',eligible&(m<99)&(t==99)),('prefix',eligible&(m<t))]:
                if w:
                    ends=history[rep,kind];k=len(ends)
                    x,y=np.where(bad)
                    uniform=int(((x*k//N)==(y*k//N)).sum())
                    groups=np.searchsorted(ends,np.arange(N))
                    missed=int((groups[x]==groups[y]).sum())
                    a=exact(order,gs,ends)
                    assert missed==int((eligible & ((a>m) if kind=='prefix' else (m<99)&(a==99))).sum())
                    out.append(dict(target_window=w,rep=rep,target=kind,k=k,reachable=int((eligible&(m<99)).sum()),
                                    onebit=int(bad.sum()),previous=missed,uniform=uniform))
                history[rep,kind]=cuts(bad)+[N-1]
    with (ROOT/'transfer.csv').open('w') as f:
        wr=csv.DictWriter(f,fieldnames=out[0]);wr.writeheader();wr.writerows(out)
    summary={}
    for target in ['final','prefix']:
        s=[r for r in out if r['target']==target]
        summary[target]=dict(panels=len(s),**{q:sum(z[q] for z in s) for q in ['reachable','onebit','previous','uniform']},
            **{q+'_failed':sum(z[q]>0 for z in s) for q in ['previous','uniform']})
    print(summary)
    (ROOT/'transfer.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':run(sys.argv[1])
