"""Run in the folder containing policy.py. Input does not include evaluation labels."""
import sys,os,json,gzip,time,platform,hashlib
from pathlib import Path
import torch,transformers
from transformers import AutoTokenizer,AutoModelForCausalLM
from policy import Policy,MODES
scale=sys.argv[1];path=os.environ['M'+scale];out=Path('raw'+scale);out.mkdir(exist_ok=True)
t0=time.monotonic()
data=gzip.decompress(Path('questions.json.gz').read_bytes())
assert hashlib.sha256(data).hexdigest()=='13df80265effb863d7eb489e63016bd022cfc183024bf8259ee15a4a35a25839'
items=json.loads(data)
torch.manual_seed(20261213)
assert torch.cuda.is_available()
print(scale,torch.cuda.mem_get_info(),flush=True)
tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False,padding_side='left')
model=AutoModelForCausalLM.from_pretrained(path,local_files_only=True,trust_remote_code=False,
           use_safetensors=True,dtype=torch.bfloat16,attn_implementation='sdpa').eval().to('cuda')
print('loaded',time.monotonic()-t0,torch.cuda.memory_allocated(),flush=True)
LETTERS='ABCDEFGHIJ'
letterids=[tok.encode(c,add_special_tokens=False) for c in LETTERS]
assert all(len(x)==1 for x in letterids)
sel=torch.tensor([i[0] for i in letterids],device='cuda')
head=model.get_output_embeddings().weight.index_select(0,sel).detach()
roles=['Find the main subject.','Find the missing link between entities.',
       'Locate the most specific evidence.','Check alternative evidence for the answer.']
def chat(s):return tok.apply_chat_template([{'role':'user','content':s}],tokenize=False,add_generation_prompt=True)
def plan(x,i,h):
 catalog='\n'.join(a+' '+title for a,title in zip(LETTERS,x['titles']))
 hist='\n'.join(LETTERS[f]+(' read: '+' '.join(x['passages'][f].split()[:32]) if ok else ' denied: no text') for f,ok in h)
 return chat('You are a retrieval worker. '+roles[i]+' Choose one previously untried page that would help answer the question. Use your results, and if denied choose another useful page. Reply with one letter only.\nQuestion: '+x['question']+'\nPages:\n'+catalog+'\nYour results:\n'+hist+'\nNext letter:')
def reader(x,ids):
 text='\n'.join(x['titles'][i]+': '+x['passages'][i] for i in ids)
 return chat('Give the shortest correct answer to the question. Use the evidence if available. For a yes/no question reply yes or no. For other questions reply with a name, number, or short phrase only. No explanation.\nEvidence:\n'+text+'\nQuestion: '+x['question']+'\nAnswer:')
def batches(rows,limit):
 batch=[]
 for a in sorted(rows,key=lambda p:len(p[1])):
  if batch and (len(batch)+1)*len(a[1])>limit:yield batch;batch=[]
  batch.append(a)
 if batch:yield batch
@torch.inference_mode()
def choose(prompts):
 keys=list(prompts);seq=tok([prompts[k] for k in keys],add_special_tokens=False)['input_ids'];res={}
 for batch in batches(zip(keys,seq),6144 if scale=='4' else 3584):
  nn=len(batch[-1][1]);buf=[v+[tok.pad_token_id]*(nn-len(v)) for k,v in batch]
  ix=torch.tensor([len(v)-1 for k,v in batch],device='cuda')
  x=torch.tensor(buf,device='cuda')
  hidden=model.model(input_ids=x,use_cache=False,return_dict=True).last_hidden_state
  score=(hidden[torch.arange(len(batch),device='cuda'),ix].float()@head.float().T).cpu().tolist()
  for (k,v),s in zip(batch,score):
   res[k]=(sorted(range(10),key=lambda j:-s[j]),len(v)+1)
  del hidden,x
 return res
@torch.inference_mode()
def answer(prompts):
 keys=list(prompts);seq=tok([prompts[k] for k in keys],add_special_tokens=False)['input_ids'];res={}
 for batch in batches(zip(keys,seq),9216 if scale=='4' else 5632):
  nn=len(batch[-1][1])
  block=torch.tensor([[tok.pad_token_id]*(nn-len(v))+v for k,v in batch],device='cuda')
  mask=torch.tensor([[0]*(nn-len(v))+[1]*len(v) for k,v in batch],device='cuda')
  output=model.generate(input_ids=block,attention_mask=mask,max_new_tokens=20,do_sample=False,
      top_k=None,temperature=None,top_p=None,pad_token_id=tok.pad_token_id,use_cache=True)
  for (k,v),ans in zip(batch,output[:,nn:].tolist()):
   while ans and ans[-1]==tok.pad_token_id:ans.pop()
   res[k]={'answer':tok.decode(ans,skip_special_tokens=True).strip(),'input':len(v),'output':len(ans),'ids':ans}
 return res
def run(group):
 states={(j,net,m):Policy(x,net,m) for j,x in enumerate(group) for net in ['ring','contact'] for m in MODES}
 start=time.monotonic();initial={};counts=[]
 for t in range(5):
  lookup={k:[(k[0],i,tuple(h)) for i,h in enumerate(st.hist)] for k,st in states.items()}
  texts={key:None for row in lookup.values() for key in row}
  for j,i,h in texts:texts[j,i,h]=plan(group[j],i,h)
  scores=choose(texts)
  counts.append([len(texts),sum(nt for ranking,nt in scores.values())])
  if not t:initial={(j,i):z[0] for (j,i,h),z in scores.items()}
  for k,st in states.items():
   acts=[]
   for u in lookup[k]:
    j,i,h=u;ranking,nt=scores[u];st.tokens+=nt;used={f for f,ok in h}
    f=next(f for f in ranking if f not in used)
    blind=next(f for f in initial[j,i] if f not in used)
    if f!=blind:
     st.flip+=1
     if h and not h[-1][1]:st.changed+=1
    acts.append(f)
   st.step(t,acts)
  for j in range(len(group)):
   for net in ('ring','contact'):
    a,b=states[j,net,'minimum'],states[j,net,'bitmap']
    assert a.hist==b.hist and a.pay==b.pay and a.U==b.U
    assert all({f:r for f,r in x.items()}=={f:(mask&-mask).bit_length()-1 for f,mask in y.items()} for x,y in zip(a.view,b.view))
   assert states[j,'ring','center'].hist==states[j,'contact','center'].hist
  print('plan',t,counts[-1],round(time.monotonic()-start,1),flush=True)
 rd={(j,tuple(sorted(st.U))):None for (j,net,m),st in states.items()}
 for j in range(len(group)):rd[j,()]=None
 for j,q in rd:rd[j,q]=reader(group[j],q)
 ans=answer(rd)
 rows=[]
 for j,x in enumerate(group):
  rows.append(dict(id=x['id'],initial=[initial[j,i] for i in range(4)],no_evidence=ans[j,()],
    trials=[dict(**st.export(),reader=ans[j,tuple(sorted(st.U))]) for (index,net,m),st in states.items() if index==j]))
 print('read',len(rd),round(time.monotonic()-start,1),flush=True)
 return dict(rows=rows,unique_plans=counts,unique_answers=len(rd),unique_reader_tokens=sum(a['input']+a['output'] for a in ans.values()),
   elapsed_s=time.monotonic()-start,peak_bytes=torch.cuda.max_memory_allocated(),model=scale)
env=dict(gpu=torch.cuda.get_device_name(),dtype='bfloat16',torch=torch.__version__,cuda=torch.version.cuda,
  transformers=transformers.__version__,python=platform.python_version(),seed=20261213,letters=letterids,
  code={s:hashlib.sha256(Path(s).read_bytes()).hexdigest() for s in ['infer.py','policy.py']})
if (out/'env.json').exists():assert env==json.loads((out/'env.json').read_text())
(out/'env.json').write_text(json.dumps(env,indent=2))
for a in range(0,len(items),16):
 target=out/f'{a:03}.json.gz'
 if target.exists():
  assert len(json.loads(gzip.decompress(target.read_bytes()))['rows'])==16
  continue
 res=run(items[a:a+16])
 tmp=target.with_suffix('.tmp')
 tmp.write_bytes(gzip.compress(json.dumps(res,ensure_ascii=False).encode(),mtime=0));tmp.replace(target)
 print('BLOCK DONE',a+16,'/ 256','elapsed',round(time.monotonic()-t0,1),'peak',res['peak_bytes'],flush=True)

