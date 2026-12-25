import json, collections, time
scans=json.load(open('inputs/scans.json'))
matches=json.load(open('inputs/matches.json'))
mission=json.load(open('inputs/mission.json'))
ids=sorted(s['id'] for s in scans)
scan_by={s['id']:s for s in scans}
codes=['R0','R1','R2','R3','F0','F1','F2','F3']
def T(code,u,v):
    kind=code[0]; k=int(code[1])
    if kind=='F': u=-u
    for _ in range(k): u,v=-v,u
    return u,v
pair_reports=collections.defaultdict(list)
for m in matches:
    a=scan_by[m['a']]; b=scan_by[m['b']]
    rel=set()
    for ca in codes:
        for cb in codes:
            ok=True
            for pa,pb in m['pairs']:
                ua,va=T(ca,*pa); ub,vb=T(cb,*pb)
                if (a['pin'][0]+ua,a['pin'][1]+va)!=(b['pin'][0]+ub,b['pin'][1]+vb):
                    ok=False;break
            if ok: rel.add((ca,cb))
    pa,pb=m['a'],m['b']
    if pa<pb:
        pair_reports[(pa,pb)].append((m['weight'],rel))
    else:
        pair_reports[(pb,pa)].append((m['weight'],set((cb,ca) for ca,cb in rel)))
idx={x:i for i,x in enumerate(ids)}
# factors: (scope tuple var idx, table list flat base8)
factors0=[]
for (a,b),reps in pair_reports.items():
    mat=[[0]*8 for _ in range(8)]
    for i,ca in enumerate(codes):
        for j,cb in enumerate(codes):
            s=0
            for w,rel in reps:
                if (ca,cb) in rel: s+=w
            mat[i][j]=s
    tab=[mat[i][j] for i in range(8) for j in range(8)]
    factors0.append(((idx[a],idx[b]),tab))
# elimination order from minfill earlier
order_ids=['G','L','M','S','D','H','C','F','E','J','A','K','N','P','Q']
order=[idx[x] for x in order_ids]
pos={v:i for i,v in enumerate(order)}
# Buckets list of factors. factor: (scope tuple sorted maybe, table flat)
# We'll use variable ordering arbitrary in factor scope, but table aligned.
def eval_factor(scope,tab,assignment):
    # assignment dict/list values; index base8 scope[0] most significant maybe use iterative
    ind=0
    for v in scope:
        ind=ind*8+assignment[v]
    return tab[ind]
def build_message(facs, elimvar, later_vars):
    # union scope sorted by pos (all except elimvar are later); include elimvar
    us=set()
    for sc,t in facs: us.update(sc)
    assert elimvar in us
    other=sorted(us-{elimvar}, key=lambda v:pos[v])
    # combined scope = [elimvar] + other, table enumerate
    # compute max over elimvar for each combination other
    m=len(other)
    msgtab=[0]*(8**m)
    # iterate combinations of other
    for oi in range(8**m):
        # decode other assignment into dict? optimize but small
        vals={}
        x=oi
        # if table index base8 with last var least significant, decode reverse
        for j in range(m-1,-1,-1):
            vals[other[j]]=x%8; x//=8
        best=-10**9
        for ec in range(8):
            vals[elimvar]=ec
            s=0
            for sc,tab in facs:
                ind=0
                for v in sc: ind=ind*8+vals[v]
                s+=tab[ind]
            if s>best: best=s
        msgtab[oi]=best
    # sort other already by pos
    return (tuple(other), msgtab)

# bucket procedure
buckets=[[] for _ in range(15)]
for sc,tab in factors0:
    earliest=min(sc,key=lambda v:pos[v])
    buckets[pos[earliest]].append((sc,tab))
messages=[None]*15 # message created at each step (scope,tab)
# orig factors per bucket for enumeration; need preserve original factors assigned
orig_buckets=[[] for _ in range(15)]
for sc,tab in factors0:
    earliest=min(sc,key=lambda v:pos[v])
    orig_buckets[pos[earliest]].append((sc,tab))
t0=time.time()
for i in range(15):
    v=order[i]
    facs=buckets[i]
    msg=build_message(facs,v,None)
    messages[i]=msg
    sc,tab=msg
    if sc:
        earliest=min(sc,key=lambda u:pos[u])
        buckets[pos[earliest]].append((sc,tab))
    else:
        W=tab[0]
        print('message at',i,'empty W',W)
print('VE time',time.time()-t0)
print('W',W)

# Enumerate assignments with score >= W-gap
gap=mission['gap']; thresh=W-gap
solutions=[]
assign=[-1]*15
def decode_index(scope,ass):
    ind=0
    for v in scope: ind=ind*8+ass[v]
    return ind
def rec(i, accum):
    # first bound: remaining buckets <=i max = messages[i] evaluated given later assigned
    sc,tab=messages[i]
    # sc must subset later assigned
    bound=accum+tab[decode_index(sc,assign)] if sc else accum+tab[0]
    if bound < thresh:
        return
    if i<0:
        if accum>=thresh:
            solutions.append(tuple(assign))
        return
    v=order[i]
    # choose value c; add orig_buckets[i] contribution
    # precompute for each c contribution based on later assigned
    for c in range(8):
        assign[v]=c
        add=0
        for fsc,ftab in orig_buckets[i]:
            add+=ftab[decode_index(fsc,assign)]
        rec(i-1,accum+add)
    assign[v]=-1
# Wait at i=14 messages[14] empty gives W. rec checks bound then chooses v then recurses i=13.
t1=time.time()
rec(14,0)
print('num solutions',len(solutions),'enum time',time.time()-t1)
# verify scores
assert all(len(s)==15 for s in solutions)
# Check unique and score >= thresh re-eval
# Save assignments
json.dump({'W':W,'solutions':solutions,'order':order,'ids':ids}, open('part1_solutions.json','w'))
for s in solutions[:10]:
    print([ids[i] for i in range(15)])
    print([codes[s[i]] for i in range(15)])
