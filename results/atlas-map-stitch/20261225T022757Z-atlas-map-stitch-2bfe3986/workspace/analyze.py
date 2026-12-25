import json, collections
scans=json.load(open('inputs/scans.json'))
matches=json.load(open('inputs/matches.json'))
ids=[s['id'] for s in scans]
pin={s['id']:tuple(s['pin']) for s in scans}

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

# compute valid pair sets per report
valid_pairs={}
for rep in matches:
    a,b=rep['a'],rep['b']
    vp=set()
    for ca in codes:
        for cb in codes:
            ok=True
            for (pa,pb) in rep['pairs']:
                ga=(pin[a][0]+trans(ca,*pa)[0], pin[a][1]+trans(ca,*pa)[1])
                gb=(pin[b][0]+trans(cb,*pb)[0], pin[b][1]+trans(cb,*pb)[1])
                if ga!=gb:
                    ok=False;break
            if ok: vp.add((ca,cb))
    valid_pairs[rep['id']]=vp

print('reports with any valid',sum(1 for v in valid_pairs.values() if v),'of',len(matches))
cnt=collections.Counter(len(v) for v in valid_pairs.values())
print('valid pair count dist',sorted(cnt.items()))

# aggregate edge factors
edge_reps=collections.defaultdict(list)
for rep in matches:
    a,b=rep['a'],rep['b']
    edge_reps[tuple(sorted((a,b)))].append(rep)
# factor dict per unordered edge: value for ordered? store canonical (a,b sorted) and check orientation
# Build adjacency
adj=collections.defaultdict(set)
for a,b in edge_reps:
    adj[a].add(b);adj[b].add(a)
for i in ids:
    print(i,sorted(adj[i]))

# min fill ordering
nodes=set(ids)
remaining=set(nodes)
order=[]
while remaining:
    # choose min fill then degree
    best=None
    for v in remaining:
        nb=adj[v]&remaining
        # fill count
        fill=0
        nbl=list(nb)
        for ii in range(len(nbl)):
            for jj in range(ii+1,len(nbl)):
                if nbl[jj] not in adj[nbl[ii]]:
                    fill+=1
        score=(fill,len(nb),v)
        if best is None or score<best[0]: best=(score,v,nb)
    score,v,nb=best
    order.append(v)
    remaining.remove(v)
    nbl=list(nb)
    for ii in range(len(nbl)):
        for jj in range(ii+1,len(nbl)):
            adj[nbl[ii]].add(nbl[jj]);adj[nbl[jj]].add(nbl[ii])
    # width track
    print('elim',v,'degree',len(nb),'fill',score[0])
