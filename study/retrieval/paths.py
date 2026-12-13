"""Six hour windows, 36 frozen ten-minute rounds, start-of-contact clock."""
from schedules import contacts,ROOT
import csv,json,random,sys,math
import numpy as np
N=41
KS=(1,2,4,8,16,41)
def arrivals(orders,k,graphs):
    # Rows are independent initial issuers. Columns are receivers, numbered by rank.
    # A value N encodes absence. The exact and threshold endpoints use the same rule.
    n=len(orders)
    ends=[max(j for j in range(n) if j*k//n==b*k//n) for b in range(n)]
    norm=np.full((n,n+1),n,dtype=np.int16)
    for i in range(n):
        for x in range(n): norm[i,x]=min(ends[x],i) if x<=i else ends[x]
    a=np.full((n,n),n,dtype=np.int16)
    np.fill_diagonal(a,np.arange(n))
    first=np.full_like(a,99)
    for t,edges in enumerate(graphs,1):
        old=a.copy()
        for u,v in edges:
            i,j=orders[u],orders[v]
            r=old[:,i]
            first[(r<j)&(first[:,j]>t),j]=t
            a[:,j]=np.minimum(a[:,j],norm[j,r])
    return first
def path_oracle(order,gs,increasing):
    d=np.full((N,N),99,dtype=np.int16)
    np.fill_diagonal(d,0)
    for t,g in enumerate(gs,1):
        prev=d.copy()
        for u,v in g:
            i,j=order[u],order[v]
            if not increasing or i<j:d[(prev[:,i]<t)&(d[:,j]==99),j]=t
    return d
def cuts(matrix):
    c=[]
    for i,j in sorted(zip(*np.where(matrix)),key=lambda z:z[1]):
        if not c or c[-1]<i:c.append(int(j-1))
    return c
def run(path):
    records=contacts(path);lo=records[0][0];hi=records[-1][0]
    rng=random.Random(20261212)
    permutations=[rng.sample(range(N),N) for _ in range(32)]
    eligible=np.triu(np.ones((N,N),bool),1)
    samples=[]; tally={k:[] for k in KS}; deadlines=[]; end_cuts=[]
    for w in range((hi-lo)//21600):
        graph=[set() for _ in range(36)]
        for t,i,j in records:
            b=(t-lo-21600*w)//600
            if 0<=b<36:graph[b].add((i,j))
        for rep,order in enumerate(permutations):
            A=path_oracle(order,graph,False)
            T=path_oracle(order,graph,True)
            lost=eligible&(A<99)&(T==99)
            late=eligible&(A<T)
            end_cuts.append(len(cuts(lost))+1)
            deadlines.append(len(cuts(late))+1)
            ii,jj=np.indices(A.shape)
            for k in KS:
                U=arrivals(order,k,graph)
                ref=np.where(ii*k//N==jj*k//N,T,A)
                assert (ref[eligible]==U[eligible]).all()
                reach=eligible&(U<99)
                dif=U[reach]-A[reach]
                assert np.all(dif>=0)
                tally[k].append((int((eligible&(A<99)).sum()),int(reach.sum()),int(dif.sum()),int((dif>0).sum()),int(U[reach].sum())))
                samples.append([w,rep,k,sum(map(len,graph)),end_cuts[-1],deadlines[-1],*tally[k][-1]])
    with open(ROOT/'contact_windows.csv','w') as f:
        out=csv.writer(f);out.writerow('window rep buckets edges k_final k_every full reached total_extra_delay later arrival_sum'.split());out.writerows(samples)
    results=dict(nodes=N,start=lo,last=hi,events=len(records),windows=(hi-lo)//21600,rankings=len(permutations),
        stats={},eligible=len(deadlines)*int(eligible.sum()))
    for name,v in [('k_final',end_cuts),('k_every',deadlines)]:
        results[name]=dict(zip(['min','p25','median','p75','max'],np.percentile(v,[0,25,50,75,100]).tolist()))
    for k in KS:
        all_reach,r,d,l,arr=map(sum,zip(*tally[k]))
        results['stats'][k]=dict(full=all_reach,reached=r,lost=all_reach-r,lost_pct=100*(1-r/all_reach),
            late=l,avg_arrival_round=arr/r,avg_additional_delay=d/r,avg_delay_if_later=d/l if l else 0)
    (ROOT/'contact_summary.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)
if __name__=='__main__':run(sys.argv[1])
