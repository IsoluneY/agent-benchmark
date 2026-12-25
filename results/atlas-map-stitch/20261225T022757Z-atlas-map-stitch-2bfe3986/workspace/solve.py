import json, collections, heapq, math, itertools, os

scans=json.load(open('inputs/scans.json'))
mission=json.load(open('inputs/mission.json'))
matches=json.load(open('inputs/matches.json'))
ids=[s['id'] for s in scans]
pin={s['id']:tuple(s['pin']) for s in scans}
scan_by_id={s['id']:s for s in scans}

def rot(u,v,k):
    for _ in range(k):
        u,v=-v,u
    return u,v

def trans(code,u,v):
    flip=code[0]=='F'
    k=int(code[1])
    if flip:
        u=-u
    return rot(u,v,k)

codes=[f'R{k}' for k in range(4)]+[f'F{k}' for k in range(4)]

# Report validity as function of poses
rep_valid={}
for rep in matches:
    a,b=rep['a'],rep['b']
    valid=set()
    for ia,ca in enumerate(codes):
        for ib,cb in enumerate(codes):
            ok=True
            for pa,pb in rep['pairs']:
                ta=trans(ca,*pa); tb=trans(cb,*pb)
                ga=(pin[a][0]+ta[0],pin[a][1]+ta[1])
                gb=(pin[b][0]+tb[0],pin[b][1]+tb[1])
                if ga!=gb:
                    ok=False; break
            if ok:
                valid.add((ia,ib))
    rep_valid[rep['id']]=valid

# Build pairwise factors (canonical var order ids sorted by index? just tuple sorted by ids order)
index={v:i for i,v in enumerate(ids)}
edge_reports=collections.defaultdict(list)
for rep in matches:
    a,b=rep['a'],rep['b']
    if index[a]>index[b]:
        a,b=b,a
    edge_reports[(a,b)].append(rep)

def build_edge_factor(a,b):
    # table dict (ia,ib)-> total weight
    table={}
    for ia in range(8):
        for ib in range(8):
            s=0
            for rep in edge_reports[(a,b)]:
                # orientation in rep may be reversed relative to a,b
                if rep['a']==a:
                    pair=(ia,ib)
                else:
                    pair=(ib,ia)
                if pair in rep_valid[rep['id']]:
                    s+=rep['weight']
            table[(ia,ib)]=s
    return ((a,b),table)

base_factors=[]
for (a,b) in sorted(edge_reports):
    base_factors.append(build_edge_factor(a,b))

NEG=-10**18

def solve_ve(forbid=None, need_assignment=False):
    # forbid = (var_id, pose_index) unary constraint forcing !=
    factors=[]
    for scope,table in base_factors:
        factors.append((tuple(scope),dict(table)))
    if forbid is not None:
        v,pi=forbid
        factors.append(((v,),{(i,):(NEG if i==pi else 0) for i in range(8)}))
    # eliminate variables one by one using fixed min-fill order computed fresh maybe
    # compute order by min-fill on scopes
    # simplified: use predetermined order from graph or dynamic min width
    vars_left=set(ids)
    # adjacency based on factor scopes
    adj={v:set() for v in ids}
    for scope,_ in factors:
        for x in scope:
            for y in scope:
                if x!=y: adj[x].add(y)
    order=[]
    rem=set(ids)
    while rem:
        best=None
        for v in rem:
            nb=adj[v]&rem
            nbl=list(nb); fill=0
            for i in range(len(nbl)):
                for j in range(i+1,len(nbl)):
                    if nbl[j] not in adj[nbl[i]]: fill+=1
            sc=(fill,len(nb),index[v])
            if best is None or sc<best[0]: best=(sc,v,nb)
        _,v,nb=best
        order.append(v)
        rem.remove(v)
        nbl=list(nb)
        for i in range(len(nbl)):
            for j in range(i+1,len(nbl)):
                adj[nbl[i]].add(nbl[j]); adj[nbl[j]].add(nbl[i])
    arg_records={}
    for v in order:
        containing=[(scope,tab) for scope,tab in factors if v in scope]
        factors=[f for f in factors if v not in f[0]]
        if not containing:
            if need_assignment:
                arg_records[v]=((),{():0})
            continue
        union=set()
        for scope,_ in containing: union.update(scope)
        rest=tuple(sorted(union-{v}, key=lambda x:index[x]))
        newtab={}
        argtab={} if need_assignment else None
        # generate assignments for rest and v
        # Precompute factor indexed lookup
        vpos_maps=[]
        for scope,tab in containing:
            vpos_maps.append((scope,tab))
        if rest:
            for rvals in itertools.product(range(8), repeat=len(rest)):
                rd=dict(zip(rest,rvals))
                bestval=NEG; bestv=0
                for vi in range(8):
                    ass=dict(rd); ass[v]=vi
                    total=0
                    for scope,tab in vpos_maps:
                        key=tuple(ass[x] for x in scope)
                        total+=tab[key]
                    if total>bestval:
                        bestval=total; bestv=vi
                newtab[rvals]=bestval
                if need_assignment: argtab[rvals]=bestv
        else:
            bestval=NEG; bestv=0
            for vi in range(8):
                ass={v:vi}
                total=0
                for scope,tab in vpos_maps:
                    key=tuple(ass[x] for x in scope)
                    total+=tab[key]
                if total>bestval:
                    bestval=total; bestv=vi
            newtab[()]=bestval
            if need_assignment: argtab[()]=bestv
        factors.append((rest,newtab))
        if need_assignment:
            arg_records[v]=(rest,argtab)
    # combine remaining factors (should all scalar)
    total_value=0
    for scope,tab in factors:
        if scope:
            # shouldn't happen if all vars eliminated; but if variable missing? all vars processed
            raise RuntimeError('non-scalar factor remains: '+repr(scope))
        total_value+=tab[()]
    if not need_assignment:
        return total_value,None
    assign={}
    for v in reversed(order):
        rest,argtab=arg_records[v]
        key=tuple(assign[x] for x in rest)
        assign[v]=argtab[key]
    return total_value,assign

W,assign=solve_ve(need_assignment=True)
print('W=',W)
poses={v:codes[assign[v]] for v in ids}
print('poses=',poses)

# margins
margins={}
for v in ids:
    Wv,_=solve_ve(forbid=(v,assign[v]),need_assignment=False)
    margins[v]=W-Wv
    print('margin',v,margins[v],'Wv',Wv)

# rejected
rejected=[]
for rep in matches:
    a,b=rep['a'],rep['b']
    if rep['a']==a:
        pair=(assign[a],assign[b])
    else:
        pair=(assign[b],assign[a])
    if pair not in rep_valid[rep['id']]:
        rejected.append(rep['id'])
print('rejected count',len(rejected),rejected)

# map merge
width=mission['width']; height=mission['height']
# obs[global cell][pass_id] -> list of signed ints
obs=collections.defaultdict(lambda: collections.defaultdict(list))
for s in scans:
    code=poses[s['id']]
    px,py=s['pin']
    pid=s['pass_id']; wt=s['weight']
    for row_idx,row in enumerate(s['rows']):
        for col_idx,ch in enumerate(row):
            if ch=='?': continue
            u=col_idx-7; v=7-row_idx
            tu,tv=trans(code,u,v)
            gx=px+tu; gy=py+tv
            if 0<=gx<width and 0<=gy<height:
                val=wt if ch=='.' else -wt
                obs[(gx,gy)][pid].append(val)

grid_values=[[0]*width for _ in range(height)] # indexed [y][x] south-up
for (gx,gy),passmap in obs.items():
    total=0
    for pid,vals in passmap.items():
        m=max(abs(v) for v in vals)
        tied=[v for v in vals if abs(v)==m]
        signs=set(1 if v>0 else -1 for v in tied)
        if len(signs)==1:
            total += tied[0]  # all same sign and same abs
        else:
            total += 0
    grid_values[gy][gx]=total

# Build output grid north-to-south
grid_out=[[grid_values[y][x] for x in range(width)] for y in range(height-1,-1,-1)]
os.makedirs('out',exist_ok=True)
# we'll write after route

# accessible function
def passable(x,y):
    return 0<=x<width and 0<=y<height and grid_values[y][x]>=3

# pathfinding
dirs={'N':(0,1),'E':(1,0),'S':(0,-1),'W':(-1,0)}
orient_order=['N','E','S','W']  # clockwise
dir_idx={'N':0,'E':1,'S':2,'W':3}

def body_cells(x,y,o):
    dx,dy=dirs[o]
    return [(x,y),(x+dx,y+dy),(x-dx,y-dy)]

def state_valid(x,y,o):
    return all(passable(cx,cy) for cx,cy in body_cells(x,y,o))

def turn3x3_valid(x,y):
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            if not passable(x+dx,y+dy):
                return False
    return True

def action_cost(x,y,o):
    extra=0
    for cx,cy in body_cells(x,y,o):
        v=grid_values[cy][cx]
        if v==3 or v==4:
            extra+=4
    return extra

start=mission['start']; goal=mission['goal']
sx,sy,so=start; gx,gy,go=goal
start_state=(sx,sy,so)
goal_state=(gx,gy,go)
print('start valid',state_valid(sx,sy,so),'goal valid',state_valid(gx,gy,go))
print('start grid', [grid_values[sy][sx+dx] if 0<=sx+dx<width else None for dx in (-1,0,1)])
assert state_valid(sx,sy,so), 'start invalid'
assert state_valid(gx,gy,go), 'goal invalid'

# Dijkstra
dist={start_state:0}
prev={}
pq=[(0,start_state)]
while pq:
    d,st=heapq.heappop(pq)
    if d!=dist.get(st): continue
    if st==goal_state: break
    x,y,o=st
    oi=dir_idx[o]
    dx,dy=dirs[o]
    candidates=[]
    # F
    nx,ny=x+dx,y+dy
    if state_valid(nx,ny,o):
        cost=10+action_cost(nx,ny,o)
        candidates.append((cost,(nx,ny,o),'F'))
    # B
    nx,ny=x-dx,y-dy
    if state_valid(nx,ny,o):
        cost=14+action_cost(nx,ny,o)
        candidates.append((cost,(nx,ny,o),'B'))
    # L
    no=orient_order[(oi-1)%4]
    if turn3x3_valid(x,y) and state_valid(x,y,no):
        cost=17+action_cost(x,y,no)
        candidates.append((cost,(x,y,no),'L'))
    # R
    no=orient_order[(oi+1)%4]
    if turn3x3_valid(x,y) and state_valid(x,y,no):
        cost=17+action_cost(x,y,no)
        candidates.append((cost,(x,y,no),'R'))
    for cost,nst,act in candidates:
        nd=d+cost
        if nd<dist.get(nst,10**18):
            dist[nst]=nd
            prev[nst]=(st,act)
            heapq.heappush(pq,(nd,nst))

assert goal_state in dist, 'no path'
# reconstruct
actions=[]
st=goal_state
while st!=start_state:
    pst,act=prev[st]
    actions.append(act)
    st=pst
actions=''.join(reversed(actions))
energy=dist[goal_state]
print('energy',energy,'actions',actions)

out={
    'poses':poses,
    'weight':W,
    'rejected':rejected,
    'margins':margins,
    'grid':grid_out,
    'actions':actions,
    'energy':energy
}
with open('out/map.json','w',encoding='utf-8') as f:
    json.dump(out,f,ensure_ascii=False,indent=2)
print('wrote out/map.json')
