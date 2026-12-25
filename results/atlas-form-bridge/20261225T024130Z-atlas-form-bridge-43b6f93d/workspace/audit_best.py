import pickle,json,collections
from opt_proto import *
results,valid=pickle.load(open('opt_results.pkl','rb'))
best=valid[0]
i,j,worst,normal,branches=best
print('best',i,j,probes[i][0],probes[j][0],'worst',worst,'normal',normal,'num branches',len(branches))
# print branches
for seen,sel,sec,cost in branches:
    ids=[probes[p][0] for p in range(36) if sel>>p&1]
    print(seen,ids,'total',sec,'secondcost',cost,'base',sec-cost)
# independent audit all constraints and sums
for seen,sel,sec,cost in branches:
    if None not in seen:
        vi,vj=seen
        C=[t for t in range(80) if pred[i][t]==vi and pred[j][t]==vj]
        r=2
    elif seen[0] is None:
        v=seen[1]
        C=[t for t in range(80) if pred[j][t]==v]
        r=1
    else:
        v=seen[0]
        C=[t for t in range(80) if pred[i][t]==v]
        r=1
    # check no first scripts selected
    assert not (sel>>i&1) and not (sel>>j&1), (seen,'reuse first')
    # check pairwise distances
    selected=[p for p in range(36) if sel>>p&1]
    for a in range(len(C)):
        for b in range(a+1,len(C)):
            diff=sum(1 for p in selected if pred[p][C[a]]!=pred[p][C[b]])
            assert diff>=r, (seen,C[a],C[b],diff,r)
    # check time
    base=secs[i]+secs[j]+ (start_load[i] if starts[i]==starts[j] else start_load[i]+start_load[j])
    used=set([starts[i],starts[j]])
    add=sum(secs[p] for p in selected)
    loads_add=sum(load[s] for s in set(starts[p] for p in selected)-used)
    assert base+add+loads_add==sec, (seen,sec,base,add,loads_add)
    assert sec<=worst
print('all branches audited')
# check all exact group times sum normal
normcalc=0
for seen,sel,sec,cost in branches:
    if None not in seen:
        vi,vj=seen
        n=sum(1 for t in range(80) if pred[i][t]==vi and pred[j][t]==vj)
        normcalc+=n*sec
print('normcalc',normcalc,'normal',normal)
assert normcalc==normal
# recompute worst
print('max',max(b[2] for b in branches))
