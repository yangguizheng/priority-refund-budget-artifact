"""Equal-query averages, paired bootstrap over queries. All ratios expressed in percent."""
from pathlib import Path
import csv,gzip,json
import numpy as np
root=Path(__file__).resolve().parent
topos=['ring','contact','none','mesh','aligned']
methods=['union','direct','threshold','bucket2','minimum','bitmap','home','center']
qs=[3,6,10,18,30]
metrics=['util','recall','pass','extra','avoidable','records','recover_util','recover_recall']
def store(name,data):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=data[0]);w.writeheader();w.writerows(data)
def stats():
    rng=np.random.default_rng(20261212)
    summary=[];differences=[];bands=[];report={}
    r=json.loads((root/'ranking.json').read_text())
    with gzip.open(root/'measurements.csv.gz','rt') as inp:
        data=csv.reader(inp);next(data)
        for name in ('scifact','nfcorpus'):
            n=r[name]['queries']
            count=n*12*5*5*8
            raw=np.empty((count,12),dtype=np.int32)
            for h in range(count):
                row=next(data)
                assert row[0]==name and int(row[1])==h//2400 and int(row[2])==h//200%12
                assert row[3]==topos[h//40%5] and int(row[4])==qs[h//8%5] and row[5]==methods[h%8]
                raw[h]=row[6:]
            x=raw.reshape(n,12,5,5,8,12)
            req,uni,rel,links,dist,hits,acc,over,avoid,recs,healed,healedhit=np.moveaxis(x,-1,0)
            assert np.array_equal(x[:,:,:,:,4],x[:,:,:,:,5])
            assert (dist+over<=4*np.array(qs)[:,None]).all() and (over>=0).all()
            assert (healed>=0).all() and (healed<=4*np.array(qs)[:,None]).all()
            assert (acc+avoid<=req).all() and (dist<=uni).all() and (hits<=rel).all()
            B=4*np.array(qs)[:,None]
            v=np.stack((100*dist/B,100*hits/rel,100*acc/req,over,100*avoid/req,recs,100*healed/B,100*healedhit/rel),axis=-1)
            means=v.mean(axis=1)
            dup=1-uni[:,0,0,0,0]/req[:,0,0,0,0]
            windows=links[:,:,1,0,0]
            report[name]=dict(rows=count,no_contacts=int((windows==0).sum()),windows=int(windows.size),mean_edges=float(windows.mean()),
                 mean_dup=float(dup.mean()),median_dup=float(np.median(dup)),min_dup=float(dup.min()),max_dup=float(dup.max()))
            ix=rng.integers(0,n,(5000,n))
            w=np.stack([np.bincount(i,minlength=n) for i in ix])/n
            for t,net in enumerate(topos):
                for qi,q in enumerate(qs):
                    keys={'dataset':name,'network':net,'q':q}
                    a=means[:,t,qi]
                    for k,method in enumerate(methods):
                        summary.append(dict(**keys,method=method,**dict(zip(metrics,a[:,k].mean(axis=0).round(7)))))
                        if k==4:continue
                        delta=a[:,4]-a[:,k]
                        ci=np.percentile(w@delta,[2.5,97.5],axis=0)
                        for m,label in enumerate(metrics):
                            z=delta[:,m]
                            differences.append(dict(**keys,versus=method,metric=label,difference=round(z.mean(),7),lo=round(ci[0,m],7),hi=round(ci[1,m],7),
                                    higher=sum(z>1e-10),tied=sum(abs(z)<=1e-10),lower=sum(z< -1e-10)))
                    for b,ids in enumerate(np.array_split(np.argsort(dup,kind='stable'),3)):
                        bands.append(dict(**keys,tertile=b+1,count=len(ids),min_dup=dup[ids].min(),max_dup=dup[ids].max(),
                          gain_vs_union=(a[ids,4,0]-a[ids,0,0]).mean(),gain_vs_bit=(a[ids,4,0]-a[ids,2,0]).mean()))
            del v,x,means
        assert next(data,None) is None
    store('summary.csv',summary);store('paired.csv',differences);store('overlap.csv',bands)
    (root/'panels.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)
    for d in differences:
        if d['network'] in ['contact','ring'] and d['q']==6 and d['versus'] in ['threshold','union'] and d['metric'] in ['util','recall']:
            print(*d.values())
if __name__=='__main__':stats()
