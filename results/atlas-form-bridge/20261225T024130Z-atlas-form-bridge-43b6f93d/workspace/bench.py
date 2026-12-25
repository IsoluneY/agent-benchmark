import json,time,collections,itertools
from opt_proto import *

# test a few hard branches
cases=[((1,25),'nullmax',1),((9,22),'exactmax',2),((22,25),'nullmax',1),((9,25),'nullmax',1)]
for (i,j),kind,r in cases:
    init=(1<<st_id[starts[i]]) | (1<<st_id[starts[j]])
    allowed=all_mask & ~(1<<i) & ~(1<<j)
    if kind=='nullmax':
        # max group for either probe
        vi=max(collections.Counter(pred[i]).values())
        vj=max(collections.Counter(pred[j]).values())
        if vi>=vj:
            v=collections.Counter(pred[i]).most_common(1)[0][0]
            C=[t for t in range(80) if pred[i][t]==v]
        else:
            v=collections.Counter(pred[j]).most_common(1)[0][0]
            C=[t for t in range(80) if pred[j][t]==v]
    else:
        groups=collections.Counter((pred[i][t],pred[j][t]) for t in range(80))
        key=groups.most_common(1)[0][0]
        C=[t for t in range(80) if (pred[i][t],pred[j][t])==key]
    print('CASE',i,j,kind,'len',len(C),'r',r,flush=True)
    res=solve_branch(C,allowed,init,r,time_limit=30)
    print(' ->',res,flush=True)
