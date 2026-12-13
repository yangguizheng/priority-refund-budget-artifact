import io,csv,zipfile,hashlib,random,sys,json,gzip
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
def contacts(folder):
    path=Path(folder)/'contact.csv.zip'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==(ROOT/'inputs.sha256').read_text().split()[0]
    with zipfile.ZipFile(path) as z:
        def tab(name):
            return list(csv.reader(io.StringIO(z.read(name+'.csv').decode())))[1:]
        nodes=sorted(int(i) for i,flag,_ in tab('nodes') if int(flag))
        edges=sorted((int(t),int(i),int(j)) for i,j,t,*_ in tab('edges') if int(i) in nodes and int(j) in nodes and i!=j)
    assert nodes==list(range(41))
    return edges

def main(folder):
    edges=contacts(folder)
    times=defaultdict(list)
    start,end=edges[0][0],edges[-1][0]
    for t,i,j in edges:times[i,j].append(t)
    rng=random.Random(20261212)
    for name in ['scifact','nfcorpus']:
        rows=json.loads(gzip.decompress((ROOT/(name+'.json.gz')).read_bytes()))
        for ix,row in enumerate(rows):
            unique=sorted(set().union(*row['rank']))
            ids={x:i for i,x in enumerate(unique)}
            shift=[int.from_bytes(hashlib.sha256((name+'/'+str(x)).encode()).digest()[:8],'little')%4 for x in unique]
            ranks=[[ids[x] for x in r]+[-1]*(30-len(r)) for r in row['rank']]
            print(name,ix,len(ids),len(row['rel']), *shift, *(int(x in row['rel']) for x in unique))
            for l in ranks:print(*l)
            for rep in range(12):
                perm=rng.sample(range(4),4)
                ring=[]
                for r in range(10):
                    order=rng.sample(range(4),4)
                    ring.append(sum(1<<(i*4+j) for i,j in zip(order,order[1:]+order[:1])))
                # Independent 4-device contact panels, no conditioning on connectivity.
                actors=rng.sample(range(41),4)
                base=rng.randint(start,end-36000)
                contact=[0]*10
                for i,x in enumerate(actors):
                    for j,y in enumerate(actors):
                        for t in times[x,y]:
                            b=(t-base)//3600
                            if 0<=b<10:contact[b] |= 1<<(i*4+j)
                print(*perm,*ring,*contact)
if __name__=='__main__':main(sys.argv[1])
