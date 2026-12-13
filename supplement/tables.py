"""Fill the supplementary LaTeX tables from the checked CSV files."""
from pathlib import Path
from statistics import mean
import csv,decimal
R=Path(__file__).resolve().parent
T=R/'tables';T.mkdir(exist_ok=True)
def get(name):
 with open(R/name) as f:return list(csv.DictReader(f))
def export(name,rows):
 text='\n'.join(a if isinstance(a,str) else ' & '.join(a)+r' \\' for a in rows)
 (T/(name+'.tex')).write_text(text+'\n')
def fmt(x):return str(decimal.Decimal(str(x)).quantize(decimal.Decimal("0.01"),rounding=decimal.ROUND_HALF_UP))
a=get('closed/summary.csv'); b=get('network/macro.csv'); c=get('adaptive/summary.csv');d=get('systems/per_run.csv')
names=dict(threshold='One bit',minimum='Minimum',home='Home',bitmap='Bitmap',union='Union',k7='Seven buckets',k3='Three buckets',center='Center')
out=[]
for net in ['ring','contact']:
 if out:out.append(r'\addlinespace[3pt]')
 for i,m in enumerate(['threshold','minimum','home','center']):
  x=[r for r in a if r['net']==net and r['method']==m]
  assert [r['model'] for r in x]==['4','7']
  out.append([('Ring' if net=='ring' else 'Contact') if not i else '',names[m]]+[fmt(float(r[k])*100) for r in x for k in ('util','support_both','joint','em')])
export('qa',out)
out=[]
for m in ['threshold','k3','k7','minimum','bitmap']:
 x=sorted([r for r in b if r['n']=='32' and r['method']==m],key=lambda r:-int(r['cap']) if int(r['cap']) else -10000)
 out.append([names[m],str(int(float(x[0]['bits'])))]+[fmt(float(r[k])/fac) for r in x for k,fac in [('util_pct',1),('bytes',1000)]])
export('budget',out)
out=[]
for h in ['2','3','4','5']:
 x={r['method']:r for r in c if r['bits']==h};reg=x['regularized']
 out.append([h,reg['k']]+[f"{int(x[m]['missed']):,}" for m in ['uniform','recent','history','regularized','oracle']]+['/'.join(reg[t] for t in ['better','same','worse'])])
export('window',out)
out=[]
for m in ['union','threshold','minimum','bitmap']:
 x=[r for r in d if r['fault']=='0' and r['method']==m]
 assert len(x)==3
 out.append([names[m]]+[fmt(mean(float(r[k]) for r in x)/fac) for k,fac in [('util_pct',1),('accepted',1),('extra',1),('active_bytes',1000),('drain_bytes',1000),('read_wave_ms',1),('sync_wave_ms',1)]])
export('process',out)

