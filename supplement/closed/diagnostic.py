"""Post hoc decomposition and sensitivity only. Do not select the study sample with this script."""
import csv,gzip
from pathlib import Path
R=Path(__file__).resolve().parent
rows={}
for a in csv.DictReader(gzip.open(R/'per_query.csv.gz','rt')):
 rows.setdefault((a['model'],a['net'],a['id']),{})[a['method']]={k:float(v) for k,v in a.items() if k not in ('model','net','stratum','id','method')}
out=[]
for s in ['4','7']:
 for n in ['ring','contact']:
  for mode in ['all','at_least_one_edge','no_edges','below_token_limit']:
   if n=='ring' and mode in ['at_least_one_edge','no_edges']:continue
   data=[(a['minimum'],a['threshold'],a['home']) for (m,k,i),a in rows.items() if (m,k)==(s,n)]
   if mode=='at_least_one_edge':data=[x for x in data if x[0]['contact_edges']]
   if mode=='no_edges':data=[x for x in data if not x[0]['contact_edges']]
   if mode=='below_token_limit':data=[x for x in data if not (x[0]['at_limit'] or x[1]['at_limit'])]
   if mode=='no_edges':assert all(x['util']==y['util'] and x['joint']==y['joint'] for x,y,z in data)
   r=dict(model=s,net=n,subset=mode,n=len(data),
        changed_set=sum(int(x['different_set_vs_T']) for x,y,z in data),
        changed_answer=sum(int(x['different_answer_vs_T']) for x,y,z in data),
        gained_both=sum(x['support_both']>y['support_both'] for x,y,z in data),
        gained_both_and_em=sum(x['support_both']>y['support_both'] and x['em']>y['em'] for x,y,z in data),
        gained_both_but_lost_em=sum(x['support_both']>y['support_both'] and x['em']<y['em'] for x,y,z in data))
   for k in ['util','em','joint','support_both']:
    for i,m in enumerate(['minimum','threshold','home']):
     r[k+'_'+m]=round(sum(x[i][k] for x in data)/len(data)*100,5)
   out.append(r)
with (R/'diagnostic.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=out[0],lineterminator='\n');w.writeheader();w.writerows(out)

