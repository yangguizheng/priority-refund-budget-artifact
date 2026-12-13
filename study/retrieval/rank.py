"""Build deterministic four-worker requests from two public BEIR test sets."""
from pathlib import Path
import hashlib, zipfile, json, sys, gzip, time, platform
import numpy as np
import onnxruntime as ort
from sklearn.feature_extraction.text import CountVectorizer,TfidfVectorizer
from tokenizers import Tokenizer
from scipy import sparse
from collections import defaultdict

here=Path(__file__).resolve().parent
raw=Path(sys.argv[1])
for line in (here/'inputs.sha256').read_text().splitlines():
    sha,name=line.split()
    assert hashlib.sha256((raw/name).read_bytes()).hexdigest()==sha
opts=ort.SessionOptions()
opts.intra_op_num_threads=4
opts.inter_op_num_threads=1
sess=ort.InferenceSession(str(raw/'model.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
tokenizer=Tokenizer.from_file(str(raw/'tokenizer.json'))
tokenizer.enable_truncation(max_length=256)
tokenizer.enable_padding()

def embed(lines):
    parts=[]
    ix=np.argsort([len(x) for x in lines],kind='stable')
    for b in range(0,len(ix),24):
        enc=tokenizer.encode_batch([lines[i] for i in ix[b:b+24]])
        ids=np.array([e.ids for e in enc],np.int64)
        mask=np.array([e.attention_mask for e in enc],np.int64)
        features=sess.run(None,{'input_ids':ids,'attention_mask':mask,'token_type_ids':np.zeros_like(ids)})[0]
        m=mask[:,:,None].astype(np.float32)
        mean=(features*m).sum(axis=1)/m.sum(axis=1)
        parts.append(mean/np.linalg.norm(mean,axis=1,keepdims=True))
        if b%960==0: print("embed",b, len(ix), flush=True)
    return np.concatenate(parts)[np.argsort(ix)]

def top(scores):
    assert np.isfinite(scores).all()
    return [[int(j) for j in np.argsort(-row,kind='stable')[:30] if row[j]>0] for row in scores]

def generate(name):
    with zipfile.ZipFile(raw/(name+'.zip')) as z:
        def readfile(k):return z.read(name+'/'+k).decode('utf-8').splitlines()
        test=defaultdict(set)
        for l in readfile('qrels/test.tsv')[1:]:
            a,b,c=l.split('\t')
            if int(c)>0:test[a].add(b)
        qr={x['_id']:x['text'] for x in map(json.loads,readfile('queries.jsonl'))}
        docs={x['_id']:(x.get('title','')+' '+x['text']).strip() for x in map(json.loads,readfile('corpus.jsonl'))}
    di={k:i for i,k in enumerate(sorted(docs))}
    keys=sorted(test)
    questions=[qr[x] for x in keys]
    corpus=[docs[k] for k in di]
    print(name,len(corpus),len(keys),flush=True)
    v=CountVectorizer()
    rawtf=v.fit_transform(corpus).astype(float)
    lens=np.asarray(rawtf.sum(axis=1)).ravel()
    df=rawtf.getnnz(axis=0)
    idf=np.log1p((len(corpus)-df+0.5)/(df+0.5))
    k=1.2*(.25+.75*lens/lens.mean())
    rawtf.data=rawtf.data*2.2/(rawtf.data+np.repeat(k,np.diff(rawtf.indptr)))
    bm=v.transform(questions).sign().multiply(idf)
    orders=[top((bm@rawtf.T).toarray())]
    for tok,ng in [('word',(1,2)),('char_wb',(3,5))]:
        vec=TfidfVectorizer(analyzer=tok,ngram_range=ng,min_df=1,sublinear_tf=True)
        A=vec.fit_transform(corpus)
        orders.append(top((vec.transform(questions)@A.T).toarray()))
        del vec,A
    orders.append(top(embed(questions)@embed(corpus).T))
    rows=[]
    for idx,x in enumerate(keys):
        rows.append({'id':x,'rel':sorted(di[d] for d in test[x]),'rank':[m[idx] for m in orders]})
    # Store only ordinal IDs, qids, positive labels and ranks. Never include text.
    (here/(name+'.json.gz')).write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    info={'corpus':len(di),'queries':len(rows),'positive_pairs':sum(len(r['rel']) for r in rows),
          'requests':sum(len(s) for r in rows for s in r['rank']),
          'by_worker':[sum(len(s) for s in m) for m in orders],
          'union':sum(len(set().union(*r['rank'])) for r in rows),
          'all_positive_recall':np.mean([len(set().union(*r['rank'])&set(r['rel']))/len(r['rel']) for r in rows])}
    print(info,flush=True)
    return info

info={n:generate(n) for n in ['scifact','nfcorpus']}
(here/'ranking.json').write_text(json.dumps(info,indent=2)+'\n')
