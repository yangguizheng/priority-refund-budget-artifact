"""Post hoc witness for lack of workload dominance. Rank A < B < C for all IDs."""
import json
from pathlib import Path
def simulate(ends):
    ev=[{} for i in range(3)]
    paid=[set() for i in range(3)]
    output=[]
    def event(op,i,j):
        if op=='request':
            if j in ev[i]:result='known'
            elif paid[i]:result='deny'
            else:
                paid[i].add(j);ev[i][j]=i;result='issue'
        else:
            result='merge'
            for f,x in ev[i].items():
                if x<j:paid[j].discard(f)
                rounded=min(v for v in set(ends)|{j} if v>=x)
                ev[j][f]=min(ev[j].get(f,3),rounded)
        ids=sorted(set().union(*ev))
        assert ids==sorted(set().union(*paid)) and all(len(x)<=1 for x in paid)
        output.append(dict(op=op,args=[i,j],result=result,covered=ids,bills=[sorted(v) for v in paid]))
    for e in [('request',0,'X'),('request',1,'X'),('send',0,2),('send',2,1),
              ('request',1,'Y'),('send',0,1),('request',2,'Y'),('request',1,'Z')]:
        event(*e)
    return output
trace=dict(minimum=simulate([0,1,2]),threshold=simulate([2]))
assert trace['minimum'][-1]['covered']==['X','Y']
assert trace['threshold'][-1]['covered']==['X','Y','Z']
Path(__file__).with_suffix('.json').write_text(json.dumps(trace,indent=2)+'\n')
