"""Independent, bitset path oracle vs concrete propagation over all small schedules."""
from itertools import product,permutations
from pathlib import Path
from functools import lru_cache
from collections import Counter
import json
R=Path(__file__).resolve().parent

@lru_cache(None)
def buckets(n,c):
    ends=[i for i in range(n) if i==n-1 or (1<<i)&c]
    return tuple(min(v for v in ends if v>=i) for i in range(n))
def graphs(n):
    links=list(permutations(range(n),2))
    return [tuple(e for i,e in enumerate(links) if (1<<i)&mask) for mask in range(1<<len(links))]
def oracle(n,schedule,req):
    # true origin masks, using all directed contacts vs only increasing contacts
    a=[0]*n; inc=[0]*n; sources=0
    for t,g in enumerate(schedule):
        for i in range(n):
            if not a[i] and req[t]>>i&1:
                a[i]=inc[i]=1<<i
                sources|=1<<i
        av=a[:]; iv=inc[:]
        for i,j in g:
            av[j]|=a[i]
            if i<j:iv[j]|=inc[i]
        a,inc=av,iv
        yield sources,a,inc
def predict(n,o,c):
    issued,any_path,incr=o
    holding=issued; ends=buckets(n,c)
    for j in range(n):
        for i in range(j):
            if ((any_path if ends[i]!=ends[j] else incr)[j]>>i)&1:
                holding&=~(1<<j);break
    return holding
def sim(n,schedule,req,c):
    # None of this routine's updates consult the path oracle.
    ev=[n]*n; holding=0; ends=buckets(n,c)
    for t,g in enumerate(schedule):
        for i in range(n):
            if req[t]>>i&1 and ev[i]==n:
                holding|=1<<i;ev[i]=i
        before=ev.copy()
        for i,j in g:
            x=before[i]
            if x==n:continue
            if x<j:holding&=~(1<<j)
            z=min(ends[x],j) if x<=j else ends[x]
            ev[j]=min(ev[j],z)
        yield holding
def verify(n,schedule,req):
    o=list(oracle(n,schedule,req))
    values=[list(sim(n,schedule,req,c)) for c in range(1<<(n-1))]
    for c,v in enumerate(values):
        for t,h in enumerate(v):
            a=o[t][0]
            assert (not a or h&(a&-a)) and not (h&~a)
            assert h==predict(n,o[t],c), (n,schedule,req,t,c,v,o)
            assert not (values[-1][t]&~h or h&~values[0][t])
    return values
def path_cover(n,g):
    # Independently enumerate simple paths and cover disjoint subsets by DP.
    paths=set()
    def extend(v,seen):
        paths.add(seen)
        for i,j in g:
            if i==v and not (seen>>j)&1:extend(j,seen|1<<j)
    for v in range(n):extend(v,1<<v)
    dp=[0]
    for mask in range(1,1<<n):dp.append(1+min(dp[mask^p] for p in paths if mask&p==p))
    return dp[-1]
def eval_schedule(n,gs,st):
    reqs=[(m,)+(0,)*(len(gs)-1) for m in range(1<<n)]
    eq=[(1<<(1<<(n-1)))-1 for _ in gs]
    worst=[0]*(1<<(n-1))
    for req in reqs:
        v=verify(n,gs,req)
        for c,h in enumerate(v):
            for t,val in enumerate(h):
                if val!=v[-1][t]:eq[t]&=~(1<<c)
            if st:
                assert h[-1]==h[-2]
                worst[c]=max(worst[c],h[-1].bit_count()-1)
    all_src=list(oracle(n,gs,reqs[-1]))
    for t,(_,a,b) in enumerate(all_src):
        bad=[(i,j-1) for j in range(n) for i in range(j) if ((a[j]&~b[j])>>i)&1]
        valid=[c for c in range(1<<(n-1)) if all(c&((1<<(h+1))-(1<<l)) for l,h in bad)]
        assert sum(1<<c for c in valid)==eq[t]
        last=-1; picked=0
        for l,h in sorted(bad,key=lambda x:x[1]):
            if last<l:last=h;picked|=1<<h
        assert picked in valid and picked.bit_count()==min(c.bit_count() for c in valid)
    return all(x==(1<<n)-1 for x in all_src[-1][1]),worst,eq
def main():
    out={}
    for n in (2,3,4):
        result=Counter()
        for g in graphs(n):
            result['graphs']+=1
            full,w,eq=eval_schedule(n,[g]*n,True)
            result['signed_partition_cases']+=(1<<n)*(1<<(n-1))
            result['one_bit_exact_for_all_sources']+=int(w[0]==0)
            assert (w[0]==0)==all((i,i+1) in g for i in range(n-1))
            if full:
                result['strong']+=1
                result['strong_one_bit']+=int(w[0]==0)
                result['worst_one_bit_extra']=max(result['worst_one_bit_extra'],w[0])
                for c,x in enumerate(w):
                    assert (x==0)==all(c>>i&1 or (i,i+1) in g for i in range(n-1))
                    if c:assert x<=max(Counter(buckets(n,c)).values())-1
                lo=min(1+sum((p[i],p[i+1]) not in g for i in range(n-1)) for p in permutations(range(n)))
                assert lo==path_cover(n,g)
                result['min_buckets_'+str(lo)]+=1
        assert result['worst_one_bit_extra']==n-2
        out['static_'+str(n)]=result
        print(n,result,flush=True)
    for n in (2,3):
        for length in (1,2,3):
            counts=Counter()
            for seq in product(graphs(n),repeat=length):
                _,_,eq=eval_schedule(n,seq,False)
                counts['schedules']+=1
                counts['cases']+=(1<<n)*(1<<(n-1))
                counts['threshold_matches_M_at_deadline']+=eq[-1]&1
                if n==3 and length==2:
                    for req in product(range(1<<n),repeat=2):
                        verify(n,seq,req)
                        counts['interleaved_request_sequences']+=1
            out['dynamic_%d_%d'%(n,length)]=counts
    # A direct edge arriving late after an earlier non-increasing two-hop journey.
    for D in (3,10,100,1000):
        gs=[[(0,2)],[(2,1)]]+[[]]*(D-3)+[[(0,1)]]
        v=verify(3,gs,[3]+[0]*(D-1))
        assert v[-1].index(1)==1 and v[0].index(1)==D-1
    out['temporal_delay_examples']=[1,8,98,998]
    (R/'enumeration.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
