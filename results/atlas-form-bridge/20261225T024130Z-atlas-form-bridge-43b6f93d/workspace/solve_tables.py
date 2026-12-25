import csv, collections, sys, time
sys.setrecursionlimit(10000)
A='EVUS'; ai={c:i for i,c in enumerate(A)}
st = {int(r['id']): int(r['lamp']) for r in csv.DictReader(open('inputs/states.csv'))}
lampmask={}
for s,l in st.items(): lampmask[l]=lampmask.get(l,0)|(1<<s)
arc = [(int(r['start']), r['keys'], int(r['lamp'])) for r in csv.DictReader(open('inputs/archive.csv'))]
# map chars to action indices
arc = [(s, tuple(ai[c] for c in keys), l) for s,keys,l in arc]
# domain D flattened 16*4
D0=[0xFFFF]*64
for s,keys,l in arc:
    if len(keys)==1:
        D0[s*4+keys[0]] &= lampmask[l]
# We'll represent domains as list of ints.
def propagate(D):
    changed=True
    while changed:
        changed=False
        for s0,keys,lamp in arc:
            F=[1<<s0]
            for a in keys:
                nm=0; m=F[-1]
                while m:
                    lb=m&-m; q=lb.bit_length()-1; m-=lb
                    nm |= D[q*4+a]
                F.append(nm)
            B=[0]*(len(keys)+1)
            B[-1]=F[-1]&lampmask[lamp]
            if not B[-1]: return None
            for i in range(len(keys)-1,-1,-1):
                a=keys[i]; bm=0; m=F[i]
                while m:
                    lb=m&-m; q=lb.bit_length()-1; m-=lb
                    if D[q*4+a]&B[i+1]: bm|=lb
                B[i]=bm
            if not B[0]: return None
            # safe pruning when F[i] singleton: transition at step i must go to B[i+1]
            for i,a in enumerate(keys):
                if F[i]&(F[i]-1)==0:
                    q=F[i].bit_length()-1
                    idx=q*4+a
                    nd=D[idx]&B[i+1]
                    if nd!=D[idx]:
                        if nd==0: return None
                        D[idx]=nd; changed=True
            # if B[i] singleton? F[i] is reachable; B[i] subset F[i]. If B[i] empty would earlier? not checked intermediate maybe if some F path dead but others alive okay.
    return D

def count_paths(s0, keys, lamp, D):
    # DP counts trajectories by states; length small, ignore repeated variable consistency first
    dp={s0:1}
    for a in keys:
        nd=collections.defaultdict(int)
        for q,cnt in dp.items():
            m=D[q*4+a]
            while m:
                lb=m&-m; r=lb.bit_length()-1; m-=lb
                nd[r]+=cnt
        dp=nd
        if not dp: return 0,None
    total=sum(cnt for q,cnt in dp.items() if st[q]==lamp)
    return total,None

def enumerate_trajs(s0,keys,lamp,D,limit=None):
    # yield (assignments dict idx->target, states)
    res=[]
    path=[s0]
    def rec(i,q):
        if limit and len(res)>=limit: return
        if i==len(keys):
            if st[q]==lamp:
                # check repeated transition consistency and return dict
                assign={}
                ok=True
                for j,a in enumerate(keys):
                    idx=path[j]*4+a; r=path[j+1]
                    if idx in assign and assign[idx]!=r: ok=False; break
                    assign[idx]=r
                if ok: res.append(assign)
            return
        a=keys[i]
        m=D[q*4+a]
        while m:
            lb=m&-m; r=lb.bit_length()-1; m-=lb
            path.append(r); rec(i+1,r); path.pop()
            if limit and len(res)>=limit: return
    rec(0,s0)
    return res

nodes=0
solutions=[]
starttime=time.time()
def search(D, depth=0):
    global nodes
    nodes+=1
    if nodes%1000==0:
        print('nodes',nodes,'depth',depth,'sols',len(solutions),'time',round(time.time()-starttime,2),file=sys.stderr)
    D=propagate(D)
    if D is None: return
    # find path counts for each obs, choose min >1; if count==1 we could assign its traj to propagate
    best=None; bestcnt=None
    for oi,(s0,keys,lamp) in enumerate(arc):
        cnt,_=count_paths(s0,keys,lamp,D)
        if cnt==0: return
        if cnt==1:
            # force trajectory assignments
            tr=enumerate_trajs(s0,keys,lamp,D,1)
            # tr should one
            if not tr: return
            assign=tr[0]
            changed=False
            for idx,r in assign.items():
                nd=D[idx]&(1<<r)
                if nd==0: return
                if D[idx]!=nd:
                    D[idx]=nd; changed=True
            if changed:
                # recursively propagate; avoid depth explosion
                return search(D,depth+1)
        else:
            if bestcnt is None or cnt<bestcnt:
                bestcnt=cnt; best=(s0,keys,lamp)
    if best is None:
        # all obs have unique traj and after propagation maybe multiple domain values not on trajectory?
        # Need ensure all domains singleton? Observations unique trajectories force transitions only along trajectories.
        # Generate solutions? If any variable domain >1 not constrained by any obs? Wait every single state/action maybe not all observed.
        # Branch remaining domains to enumerate all tables.
        uns=[i for i,x in enumerate(D) if x&(x-1)]
        if not uns:
            solutions.append(tuple(D))
            return
        idx=min(uns,key=lambda i:D[i].bit_count())
        m=D[idx]
        while m:
            lb=m&-m; m-=lb
            ND=D.copy(); ND[idx]=lb
            search(ND,depth+1)
        return
    s0,keys,lamp=best
    trajs=enumerate_trajs(s0,keys,lamp,D, bestcnt)
    # print('branch',s0,keys,lamp,'cnt',len(trajs),'domainprod',file=sys.stderr)
    for assign in trajs:
        ND=D.copy(); ok=True
        for idx,r in assign.items():
            bit=1<<r
            if not ND[idx]&bit: ok=False; break
            ND[idx]=bit
        if ok:
            search(ND,depth+1)

D=propagate(D0)
print('after initial prop sizes',collections.Counter(x.bit_count() for x in D))
search(D)
print('nodes',nodes,'solutions',len(solutions),'time',time.time()-starttime)
for sol in solutions[:5]:
    print([[sol[s*4+a].bit_length()-1 for a in range(4)] for s in range(16)])
# save
import json
out=[]
for sol in solutions:
    nxt=[[sol[s*4+a].bit_length()-1 for a in range(4)] for s in range(16)]
    out.append(nxt)
json.dump(out,open('solutions.json','w'))
