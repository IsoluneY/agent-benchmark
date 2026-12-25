import json,time,collections,itertools,pickle,sys
from opt_proto import *

elig=[i for i,p in enumerate(probes) if p[3]<=11]
cache={}
def solve_cached(C_tuple, allowed, init, r):
    key=(C_tuple,allowed,init,r)
    if key not in cache:
        cache[key]=solve_branch(list(C_tuple),allowed,init,r,time_limit=120)
    return cache[key]

t0=time.time()
results=[]
for i,j in itertools.combinations(elig,2):
    init=(1<<st_id[starts[i]]) | (1<<st_id[starts[j]])
    allowed=all_mask & ~(1<<i) & ~(1<<j)
    base=secs[i]+secs[j]
    if starts[i]!=starts[j]:
        base+=start_load[i]+start_load[j]
    else:
        base+=start_load[i]
    # exact groups
    groups=collections.defaultdict(list)
    for t in range(80):
        groups[(pred[i][t],pred[j][t])].append(t)
    branches=[]
    ok=True
    exact_total=0
    worst=base # will max
    # exact
    for (vi,vj),C in groups.items():
        res=solve_cached(tuple(C),allowed,init,2)
        if res is None or res[0]=='timeout':
            ok=False; print('FAIL exact',i,j,vi,vj,len(C),res); break
        cost,sel,nodes,dt,nreq=res
        sec=base+cost
        branches.append(([vi,vj],sel,sec,cost))
        exact_total += len(C)*sec
        if sec>worst: worst=sec
    if not ok:
        results.append((i,j,None,None,'fail')); continue
    # null branches
    for missing_pos in [0,1]:
        probe = j if missing_pos==0 else i
        vals=set(pred[probe])
        for v in vals:
            C=[t for t in range(80) if pred[probe][t]==v]
            res=solve_cached(tuple(C),allowed,init,1)
            if res is None or res[0]=='timeout':
                ok=False; print('FAIL null',i,j,missing_pos,v,len(C),res); break
            cost,sel,nodes,dt,nreq=res
            sec=base+cost
            seen=[None,v] if missing_pos==0 else [v,None]
            branches.append((seen,sel,sec,cost))
            if sec>worst: worst=sec
        if not ok: break
    if not ok:
        results.append((i,j,None,None,'fail')); continue
    results.append((i,j,worst,exact_total,branches))
    print('pair',i,j,probes[i][0],probes[j][0],'worst',worst,'normal',exact_total,'branches',len(branches),'elapsed',round(time.time()-t0,1),flush=True)

valid=[r for r in results if r[4]!='fail']
valid.sort(key=lambda r:(r[2],r[3]))
print('TOP 15')
for r in valid[:15]:
    print(r[0],r[1],probes[r[0]][0],probes[r[1]][0],'worst',r[2],'normal',r[3], 'branches',len(r[4]))
print('cache size',len(cache),'time',time.time()-t0)
pickle.dump((results,valid),open('opt_results.pkl','wb'))
