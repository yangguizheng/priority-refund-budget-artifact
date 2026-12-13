"""Supplementary, offline. Fit a partition to a known schedule; not a forecast."""
from paths import contacts,ROOT,path_oracle,cuts,N
import sys,random,csv,math,json
import numpy as np
def exact(order,graphs,ends):
    n=len(order)
    table=np.full((n,n+1),n,dtype=np.int16)
    for j in range(n):
        code=set(ends+[j])
        for x in range(n):table[j,x]=min(a for a in code if a>=x)
    view=np.full((n,n),n,dtype=np.int16)
    np.fill_diagonal(view,np.arange(n))
    arrival=np.full_like(view,99)
    for t,edges in enumerate(graphs,1):
        old=view.copy()
        for a,b in edges:
            i,j=order[a],order[b]
            m=old[:,i]
            arrival[m<j,j]=np.minimum(arrival[m<j,j],t)
            view[:,j]=np.minimum(view[:,j],table[j,m])
    return arrival
def run(raw):
    ev=contacts(raw);start=ev[0][0]
    rng=random.Random(20261212)
    orders=[rng.sample(range(N),N) for _ in range(32)]
    eligible=np.triu(np.ones((N,N),bool),1)
    out=[]
    for w in range((ev[-1][0]-start)//21600):
        gs=[set() for _ in range(36)]
        for t,i,j in ev:
            b=(t-start-21600*w)//600
            if 0<=b<36:gs[b].add((i,j))
        for idx,order in enumerate(orders):
            m=path_oracle(order,gs,False);t=path_oracle(order,gs,True)
            for kind,bad in [('final',eligible&(m<99)&(t==99)),('prefix',eligible&(m<t))]:
                ends=cuts(bad)+[N-1]
                sim=exact(order,gs,ends)
                if kind=='prefix':assert (sim[eligible]==m[eligible]).all()
                else:assert ((sim[eligible]<99)==(m[eligible]<99)).all()
                k=len(ends)
                bits=math.ceil(math.log2(min(k+1,N)))
                # Same number of equal-width buckets as the offline lower requirement.
                x,y=np.where(bad)
                missed=int(np.sum((x*k//N)==(y*k//N)))
                out.append([w,idx,kind,int((eligible&(m<99)).sum()),int(bad.sum()),k,bits,missed,','.join(map(str,ends))])
    with (ROOT/'cut_details.csv').open('w') as f:
        wr=csv.writer(f);wr.writerow('window rep target reachable bad_pairs min_k bits uniform_misses chosen_ends'.split());wr.writerows(out)
    summary={}
    for k in ['final','prefix']:
        s=[x for x in out if x[2]==k];active=[x for x in s if x[3]>0]
        summary[k]=dict(active=len(active),panels=len(s),uniform_failed=sum(x[7]>0 for x in s),uniform_missed_pairs=sum(x[7] for x in s),
             fitted_failures=0,median_bits=float(np.median([x[6] for x in s])),median_k_active=float(np.median([x[5] for x in active])),
             bit_hist={int(b):sum(x[6]==b for x in s) for b in range(1,7)})
    print(summary)
    (ROOT/'cut_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':run(sys.argv[1])
