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
nodes=ids
idx={x:i for i,x in enumerate(nodes)}
edges=[]
for (a,b),reps in pair_reports.items():
    mat=[[0]*8 for _ in range(8)]
    for i,ca in enumerate(codes):
        for j,cb in enumerate(codes):
            s=0
            for w,rel in reps:
                if (ca,cb) in rel: s+=w
            mat[i][j]=s
    edges.append((idx[a],idx[b],mat))
# adjacency
adj=[[] for _ in range(15)]
for ei,(a,b,mat) in enumerate(edges):
    adj[a].append((b,ei)); adj[b].append((a,ei))
# mat orientations normalize endpoints order in edges created a<b, adj stores edge
# precompute edge max and max by endpoint value
edge_max=[max(max(row) for row in mat) for a,b,mat in edges]
# for edge a<b: row indexed a val, col b val. max_by_a[i]=max over b; max_by_b[j]=max over a
max_by_end=[]
for a,b,mat in edges:
    ma=[max(row) for row in mat]
    mb=[max(mat[i][j] for i in range(8)) for j in range(8)]
    max_by_end.append((ma,mb))
totalmax=sum(edge_max)
print('totalmax',totalmax, 'sum weights', sum(m['weight'] for m in matches))

# DFS branch bound with dynamic variable selection maybe static order by degree
# Let's run find max first; then collect all within gap.
order=sorted(range(15), key=lambda v:-len(adj[v]))
print('order', [nodes[v] for v in order])
# Actually dynamic choose most edges to assigned; use recursion recompute? small.
assign=[-1]*15
# precompute incident edges
best=[-1]; best_assign=None
# Upper bound compute from scratch each node (38 edges) fine maybe
def ub():
    s=0
    for ei,(a,b,mat) in enumerate(edges):
        va,vb=assign[a],assign[b]
        if va>=0 and vb>=0: s+=mat[va][vb]
        elif va>=0: s+=max_by_end[ei][0][va]
        elif vb>=0: s+=max_by_end[ei][1][vb]
        else: s+=edge_max[ei]
    return s
nodes_visited=0
# dynamic branch ordering: choose unassigned var maximizing (#assigned neighbors, degree)
def rec(depth, cur):
    global nodes_visited,best_assign
    nodes_visited+=1
    if depth==15:
        if cur>best[0]:
            best[0]=cur; best_assign=assign[:]
        return
    # compute bound incremental? ub from scratch
    u=ub()
    if u<=best[0]: return
    # choose var
    bestv=None; bestkey=None
    for v in range(15):
        if assign[v]<0:
            ass=0
            for nb,ei in adj[v]:
                if assign[nb]>=0: ass+=1
            key=(ass,len(adj[v]))
            if bestkey is None or key>bestkey:
                bestkey=key;bestv=v
    v=bestv
    # order values by local potential with assigned neighbors descending
    vals=[]
    for c in range(8):
        s=0
        for nb,ei in adj[v]:
            if assign[nb]>=0:
                a,b,mat=edges[ei]
                if a==v: s+=mat[c][assign[b]]
                else: s+=mat[assign[a]][c]
        vals.append((s,c))
    vals.sort(reverse=True)
    for _,c in vals:
        assign[v]=c
        rec(depth+1,cur) # cur ignored
        assign[v]=-1
t0=time.time()
rec(0,0)
print('best',best[0], 'time',time.time()-t0,'visited',nodes_visited)
print('best_assign', [codes[c] for c in best_assign])
# score check
sc=sum(edges[ei][2][best_assign[edges[ei][0]]][best_assign[edges[ei][1]]] for ei in range(len(edges)))
print('scorecheck',sc)
