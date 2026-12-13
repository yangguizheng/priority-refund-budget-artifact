"""From a clean unpack or original project run python -B supplement/verify.py."""
import sys,hashlib,shutil,gzip,subprocess,csv,math,os,tempfile,argparse
from pathlib import Path
R=Path(__file__).resolve().parent;root=R.parent
p=argparse.ArgumentParser()
p.add_argument('--inputs',type=Path,help='directory containing contact.csv.zip')
p.add_argument('--qa',type=Path,help='directory containing hotpot.parquet (also give --inputs)')
p.add_argument('--grid',action='store_true',help='compile the grid from C++17 and replay')
opt=p.parse_args()
assert __debug__ and (not opt.qa or opt.inputs)
digest=lambda x:hashlib.sha256(x).hexdigest()
assert digest((R/'PLAN.md').read_bytes())==(R/'PLAN.sha256').read_text().split()[0]
for s in (R/'checks/hosts.log').read_text().splitlines()[-32:]:
 h,f=s.split();assert digest((R/'closed'/f).read_bytes())==h
def read(x):return gzip.decompress(x.read_bytes()) if x.suffix=='.gz' else x.read_bytes()
def match(a,b):
 if read(a)==read(b):return
 if '.csv' not in a.name:raise AssertionError(a)
 # Tolerate roundoff from CPU reduction order only.
 for x,y in zip(csv.reader(read(a).decode().splitlines()),csv.reader(read(b).decode().splitlines()),strict=True):
  for u,v in zip(x,y,strict=True):
   if u!=v:assert math.isclose(float(u),float(v),abs_tol=1.1e-8,rel_tol=1e-7),(a,u,v)
with tempfile.TemporaryDirectory(prefix='o1-check-') as temp:
 base=Path(temp);S=base/'supplement';shutil.copytree(R,S)
 for f in ('retrieval/inputs.sha256','retrieval/paths.py','retrieval/cut_audit.py','retrieval/schedules.py','system/gateway.py','system/raw.jsonl.gz'):
  dest=base/'study'/f;dest.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(root/'study'/f,dest)
 def run(name,*args):
  subprocess.run([sys.executable,'-B',str(S/name),*map(str,args)],check=True,cwd=S,stdout=subprocess.DEVNULL)
 def check(*paths):
  for f in paths:match(R/f,S/f)
 if opt.qa:
  d=base/'qa';d.mkdir();os.symlink((opt.qa/'hotpot.parquet').resolve(),d/'hotpot.parquet')
  run('closed/prepare.py',d,opt.inputs.resolve());check('closed/design.json.gz')
  run('closed/score.py',d/'gold.json.gz');check('closed/reference.json.gz')
  print('A input regeneration OK')
 run('closed/score.py');run('closed/diagnostic.py')
 check(*['closed/'+x for x in ('summary.csv','compute.csv','per_query.csv.gz','pairs.csv','no_evidence.csv.gz','by_stratum.csv','diagnostic.csv')])
 print('A 32 raw blocks, 6144 trajectories and paired answer scoring OK')
 if opt.grid:
  exe=base/'grid'
  subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-O3',str(S/'network/grid.cpp'),'-o',str(exe)],check=True)
  assert subprocess.check_output([str(exe)])==read(S/'network/grid.csv.gz')
  print('B C++ simulation identical')
 run('network/summary.py');check(*['network/'+f.name for f in (R/'network').glob('*.csv')])
 print('B 95200 grid rows and seed contrasts OK')
 with (S/'adaptive/panels.csv').open() as f:rows=list(csv.DictReader(f))
 assert len(rows)==6400
 with (S/'adaptive/summary.csv').open() as f:stats=list(csv.DictReader(f))
 assert len(stats)==20
 for a in stats:
  subset=[v for v in rows if v['method']==a['method'] and v['bits']==a['bits']]
  assert len({(v['order'],v['window']) for v in subset})==len(subset)==320
  for k in ['reachable','missed','prefix']:assert sum(int(v[k]) for v in subset)==int(a[k])
 print('C 6400 partition records and panel totals OK')
 if opt.inputs:
  run('adaptive/rolling.py',opt.inputs.resolve());check('adaptive/summary.csv','adaptive/panels.csv','adaptive/windows.csv')
  print('C contact replay, partition DP and window results OK')
 run('systems/codec.py');run('systems/check.py');check('systems/per_run.csv','systems/legacy_cost.csv')
 print('D 13 process runs, including injected failures, and frame length checks OK')
 run('tables.py');check(*['tables/'+f.name for f in (R/'tables').glob('*.tex')])
 print('S1-S4 LaTeX table sources OK')

