"""Stdio-only relay. One child process per durable gateway on this host."""
from codec import *
import subprocess as sp, tempfile,json,os,platform,sqlite3
def say(x):
 print(json.dumps(x,separators=(',',':')),flush=True)

def worker(path,mode,n,i,q):
 gw=g.Gateway(path,mode,n,i,q)
 w=width(mode,n)
 for line in sys.stdin:
  task,*args=json.loads(line)
  if task=='state':
   say(gw.db.execute('SELECT x,ev,debit FROM ledger ORDER BY x').fetchall())
  elif task=='freeze':
   rows=gw.db.execute('SELECT x,ev FROM ledger ORDER BY x').fetchall()
   say(g.frame(b'M',i,encode(rows,w)).hex())
  elif task=='frame':
   data,gw.crash=args
   op,peer,body=parse(bytes.fromhex(data))
   if op==b'R':
    res=gw.read(g.U64.unpack(body)[0])
   else:
    assert op==b'M'
    rows=decode(body,w)
    old=g.pack(rows,mode,n)
    assert list(g.unpack(old,mode,n))==rows
    res=gw.merge(peer,old)
   say(g.frame(b'=',i,res).hex())
  else:raise ValueError(task)
 gw.db.close()

def group(start,count):
 say(dict(os=platform.system(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,workers=count))
 procs={}
 def stop():
  for p in procs.values():p.stdin.close()
  for p in procs.values():assert p.wait()==0
  procs.clear()
 with tempfile.TemporaryDirectory(prefix='o1-gateways-') as d:
  def spawn(i):
   return sp.Popen([sys.executable,'-B',__file__,'worker',str(Path(d)/f'{trial}-{i}.db'),mode,str(n),str(i+start),str(q)],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
  try:
   for line in sys.stdin:
    batch=json.loads(line)
    if batch[0]=='reset':
     stop()
     _,trial,mode,n,q=batch
     for i in range(count):procs[i]=spawn(i)
     batch=[['state']]*count
    assert len(batch)==count
    for i,a in enumerate(batch):
     if a:print(json.dumps(a),file=procs[i].stdin,flush=True)
    results=[]
    for i,a in enumerate(batch):
     if not a:results.append(None);continue
     p=procs[i];row=p.stdout.readline()
     if not row:
      code=p.wait()
      assert a[0]=='frame' and code=={'pre':71,'post':72}[a[2]]
      procs[i]=spawn(i)
      results.append(['crash',code])
     else:results.append(json.loads(row))
    say(results)
  finally:stop()
if __name__=='__main__':
 if sys.argv[1]=='worker':worker(sys.argv[2],sys.argv[3],*map(int,sys.argv[4:]))
 else:group(*map(int,sys.argv[1:]))

