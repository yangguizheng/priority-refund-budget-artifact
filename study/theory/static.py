"""Supplementary table. Matching M at the final round allows both to fail."""
from pathlib import Path
import json
from enumerate import graphs,oracle
dst=Path(__file__).resolve().parent
counts={}
for n in range(2,5):
    count=0
    for g in graphs(n):
        _,a,b=list(oracle(n,[g]*n,[(1<<n)-1]+[0]*(n-1)))[-1]
        count+=all(not ((a[j]&~b[j])&((1<<j)-1)) for j in range(n))
    counts[n]=count
(dst/'static.json').write_text(json.dumps(counts,indent=2)+'\n')
