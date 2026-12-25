import json,pickle,os,csv
from opt_proto import *

sol=json.load(open('solutions.json'))
assert len(sol)==80 and len({json.dumps(x) for x in sol})==80
results,valid=pickle.load(open('opt_results.pkl','rb'))
best=valid[0]
i,j,worst,normal,branches=best
assert probes[i][0]=='P05' and probes[j][0]=='P11'

# Build tables with predictions on all probes in CSV row order
tables=[]
for t_idx,nxt in enumerate(sol):
    lamps=[int(pred[p][t_idx]) for p in range(36)]
    tables.append({'next':nxt,'lamps':lamps})

# branches
out_branches=[]
for seen,sel,sec,cost in branches:
    ids=[probes[p][0] for p in range(36) if sel>>p&1]
    out_branches.append({'seen':seen,'tests':ids,'seconds':int(sec)})

obj={
    'count':len(tables),
    'tables':tables,
    'first':[probes[i][0],probes[j][0]],
    'branches':out_branches,
    'worst':int(worst),
    'normal_sum':int(normal),
}
os.makedirs('out',exist_ok=True)
with open('out/bridge.json','w',encoding='utf-8') as f:
    json.dump(obj,f,ensure_ascii=False,separators=(',',':'))
print('wrote out/bridge.json bytes',os.path.getsize('out/bridge.json'))
print('count',obj['count'],'first',obj['first'],'branches',len(obj['branches']),'worst',obj['worst'],'normal_sum',obj['normal_sum'])
# quick validate JSON reload
o=json.load(open('out/bridge.json',encoding='utf-8'))
assert o['count']==len(o['tables'])==80
assert all(len(t['next'])==16 and all(len(r)==4 for r in t['next']) and len(t['lamps'])==36 for t in o['tables'])
assert o['worst']==max(b['seconds'] for b in o['branches'])
# recompute normal sum from branches and tables by matching seen
norm=0
probe_by_id={p[0]:idx for idx,p in enumerate(probes)}
for t in o['tables']:
    seen=[t['lamps'][probe_by_id['P05']],t['lamps'][probe_by_id['P11']]]
    b=[x for x in o['branches'] if x['seen']==seen and None not in seen]
    assert len(b)==1
    norm+=b[0]['seconds']
assert norm==o['normal_sum'],(norm,o['normal_sum'])
print('final self-check ok')
