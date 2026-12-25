import json, itertools, collections
scans=json.load(open('inputs/scans.json'))
matches=json.load(open('inputs/matches.json'))
mission=json.load(open('inputs/mission.json'))
ids=sorted(s['id'] for s in scans)
scan_by={s['id']:s for s in scans}
print('ids', ids, len(scans), 'matches',len(matches))

def T(code,u,v):
    # code like Rk/Fk
    kind=code[0]; k=int(code[1])
    if kind=='F':
        u=-u
    for _ in range(k):
        u,v=-v,u
    return u,v

codes=[kind+str(k) for kind in 'RF' for k in range(4)]
# Actually rotations: R1 (u,v)->(-v,u) consistent loop u,v=-v,u yes.

# For each match relation pairs
rels=[]
for m in matches:
    a=scan_by[m['a']]; b=scan_by[m['b']]
    rel=[]
    for ca in codes:
        for cb in codes:
            ok=True
            for pa,pb in m['pairs']:
                ua,va=T(ca,*pa); ub,vb=T(cb,*pb)
                if (a['pin'][0]+ua,a['pin'][1]+va)!=(b['pin'][0]+ub,b['pin'][1]+vb):
                    ok=False;break
            if ok: rel.append((ca,cb))
    rels.append(rel)
    if not rel:
        print('NO REL',m['id'])
# Graph / stats
deg=collections.Counter()
for m,rel in zip(matches,rels):
    deg[m['a']]+=1;deg[m['b']]+=1
print('degrees',deg)
print('relation sizes',collections.Counter(len(r) for r in rels))
print('sample rels', [len(r) for r in rels[:20]])
# group multiple reports same pair
pair_weights=collections.defaultdict(list)
for m,rel in zip(matches,rels):
    a,b=sorted([m['a'],m['b']])
    # normalize rel to sorted a,b
    if a==m['a']:
        rr=rel
    else:
        rr=[(cb,ca) for ca,cb in rel]
    pair_weights[(a,b)].append((m['id'],m['weight'],rr))
print('unique pairs',len(pair_weights))
for p,rs in pair_weights.items():
    print(p, len(rs), [(r[0],r[1],len(r[2])) for r in rs])
