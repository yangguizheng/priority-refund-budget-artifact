"""Compact little-endian bit stream within the original O1 frame."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'study/system'))
import gateway as g

def width(mode,n):
 return {'union':0,'threshold':1,'minimum':(n-1).bit_length(),'bitmap':n}[mode]

def encode(rows,w):
 bits=0
 for i,(x,v) in enumerate(rows):
  assert 0<=v<1<<w
  bits|=v<<(i*w)
 return g.U32.pack(len(rows))+b''.join(g.U64.pack(x) for x,v in rows)+bits.to_bytes((len(rows)*w+7)//8,'little')

def decode(body,w):
 count=g.U32.unpack_from(body)[0];end=4+8*count
 assert len(body)==end+(count*w+7)//8
 bits=int.from_bytes(body[end:],'little');assert not bits>>(count*w)
 return [(g.U64.unpack_from(body,4+8*i)[0],(bits>>(i*w))&((1<<w)-1)) for i in range(count)]

def parse(msg):
 size,op,dom,i=g.HEADER.unpack_from(msg)
 assert size==len(msg)-4 and dom==g.DOMAIN
 return op,i,msg[g.HEADER_LEN:]

if __name__=='__main__':
 import gzip,json,random,csv
 R=Path(__file__).resolve().parent
 rng=random.Random(20261213); tests=0
 for n in [4,8,12,16,32]:
  for w in sorted({0,1,2,3,4,5,n}):
   for m in range(n*6+1):
    rows=[(rng.getrandbits(64),rng.getrandbits(w)) for _ in range(m)]
    msg=g.frame(b'M',0,encode(rows,w));op,i,body=parse(msg)
    assert rows==decode(body,w)
    assert len(msg)+len(g.frame(b'=',1,b'Y'))==49+8*m+(m*w+7)//8
    tests+=1
 print('bit round trips',tests)
 # Sender-specific rank codebooks for k3/k7/one bit. Check closure under all merges.
 checks=0
 for n in [4,8,16,32]:
  for k in {1,3,min(n,7),n}:
   ends={((u*k//n+1)*n-1)//k for u in range(n)}
   books=[sorted(ends|{i}) for i in range(n)]
   w=(min(n,k+1)-1).bit_length()
   for i,book in enumerate(books):
    rows=[(x,v) for v,x in enumerate(book)]
    for x,v in decode(encode(rows,w),w):
     assert x==book[v]
     for j in range(n):
      y=next(z for z in books[j] if z>=x)
      endpoint=((x*k//n+1)*n-1)//k
      assert y==(min(j,endpoint) if x<=j else endpoint)
      checks+=1
 print('codebook transitions',checks)
 with open(R/'legacy_cost.csv','w',newline='') as f:
  out=csv.writer(f);out.writerow(['n','seed','topology','mode','active_frames','original_bytes','packed_bytes'])
  for line in gzip.open(R.parents[1]/'study/system/raw.jsonl.gz'):
   r=json.loads(line);m=r['mode'];n=r['n']
   if m not in ('union','minimum','threshold','bitmap'):continue
   active=[row for row in r['sync'] if row[0]<=max(a[0] for a in r['requests'])]
   w=width(m,n);w0={'minimum':8,'bitmap':((n+7)//8)*8}.get(m,w)
   for t,i,j,c,b,dt in active:assert 49+8*c+(c*w0+7)//8==b
   out.writerow([n,r['seed'],r['topology'],m,len(active),sum(a[4] for a in active),sum(49+8*a[3]+(a[3]*w+7)//8 for a in active)])

