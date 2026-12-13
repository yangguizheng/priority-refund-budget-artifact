"""Verify frozen pilots on temporary copies so that the original outputs stay intact."""
import tempfile,shutil,hashlib,subprocess,sys,json,os
from pathlib import Path
here=Path(__file__).resolve().parent
p=here.parents[1]/'pilots/o1'
def hashfile(path):return hashlib.sha256(path.read_bytes()).hexdigest()
report={}
with tempfile.TemporaryDirectory() as root:
    dest=Path(root)/'o1'
    shutil.copytree(p,dest)
    for script,out in [('symbolic','symbolic_result'),('state_check','state_result'),('durable_demo','durable_result'),('relay_example','relay_example')]:
        subprocess.run([sys.executable,'-B',str(dest/(script+'.py'))],cwd=dest,check=True,stdout=subprocess.DEVNULL)
        assert hashfile(dest/(out+'.json'))==hashfile(p/(out+'.json'))
        report[script]=hashfile(p/(out+'.json'))
    subprocess.run([sys.executable,'-B',str(dest/'check_evidence.py')],check=True)
(here/'pilots.json').write_text(json.dumps(report,indent=2)+'\n')
