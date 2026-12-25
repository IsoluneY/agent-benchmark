import json, collections
out=json.load(open('out/map.json',encoding='utf-8'))
scans=json.load(open('inputs/scans.json'))
mission=json.load(open('inputs/mission.json'))
matches=json.load(open('inputs/matches.json'))
ids=[s['id'] for s in scans]
pin={s['id']:tuple(s['pin']) for s in scans}
def rot(u,v,k):
    for _ in range(k): u,v=-v,u
    return u,v
def trans(code,u,v):
    if code[0]=='F': u=-u
    return rot(u,v,int(code[1]))
# reports
W=0; rej=[]
for rep in matches:
    ca=out['poses'][rep['a']]; cb=out['poses'][rep['b']]
    ok=True
    for pa,pb in rep['pairs']:
        ta=trans(ca,*pa);tb=trans(cb,*pb)
        ga=(pin[rep['a']][0]+ta[0],pin[rep['a']][1]+ta[1])
        gb=(pin[rep['b']][0]+tb[0],pin[rep['b']][1]+tb[1])
        if ga!=gb: ok=False;break
    if ok: W+=rep['weight']
    else: rej.append(rep['id'])
assert W==out['weight'],(W,out['weight'])
assert sorted(rej)==sorted(out['rejected'])
assert len(set(out['rejected']))==len(out['rejected'])
print('report check ok W',W,'rejected',len(rej))
# grid recompute using output poses
w=mission['width'];h=mission['height']
obs=collections.defaultdict(lambda: collections.defaultdict(list))
for s in scans:
    code=out['poses'][s['id']]
    for ri,row in enumerate(s['rows']):
        for ci,ch in enumerate(row):
            if ch=='?': continue
            tu,tv=trans(code,ci-7,7-ri)
            gx=pin[s['id']][0]+tu;gy=pin[s['id']][1]+tv
            if 0<=gx<w and 0<=gy<h:
                obs[(gx,gy)][s['pass_id']].append(s['weight'] if ch=='.' else -s['weight'])
gval=[[0]*w for _ in range(h)]
for (gx,gy),pm in obs.items():
    t=0
    for vals in pm.values():
        m=max(abs(x) for x in vals)
        tied=[x for x in vals if abs(x)==m]
        if len(set(1 if x>0 else -1 for x in tied))==1: t+=tied[0]
    gval[gy][gx]=t
# compare grid output north-to-south (y=h-1..0)
for i,y in enumerate(range(h-1,-1,-1)):
    assert out['grid'][i]==[gval[y][x] for x in range(w)], ('grid mismatch row',i,y)
print('grid check ok')
# replay
def passable(x,y): return 0<=x<w and 0<=y<h and gval[y][x]>=3
dirs={'N':(0,1),'E':(1,0),'S':(0,-1),'W':(-1,0)}
order=['N','E','S','W']
def body(x,y,o):
    dx,dy=dirs[o];return [(x,y),(x+dx,y+dy),(x-dx,y-dy)]
def valid(x,y,o): return all(passable(a,b) for a,b in body(x,y,o))
def cost_extra(x,y,o):
    return sum(4 for a,b in body(x,y,o) if gval[b][a] in (3,4))
x,y,o=mission['start']
assert valid(x,y,o),'invalid start'
energy=0
for ch in out['actions']:
    if ch in 'FB':
        dx,dy=dirs[o]
        if ch=='F': x,y=x+dx,y+dy;base=10
        else: x,y=x-dx,y-dy;base=14
        assert valid(x,y,o),('invalid move',ch,x,y,o)
        energy+=base+cost_extra(x,y,o)
    else:
        for ax in (-1,0,1):
            for ay in (-1,0,1):
                assert passable(x+ax,y+ay),('bad turn',ch,x,y,o)
        i=order.index(o)
        o=order[(i-1)%4] if ch=='L' else order[(i+1)%4]
        assert valid(x,y,o),('invalid turn body',ch,x,y,o)
        energy+=17+cost_extra(x,y,o)
assert [x,y,o]==mission['goal'],([x,y,o],mission['goal'])
assert energy==out['energy'],(energy,out['energy'])
print('route check ok actions',len(out['actions']),'energy',energy,'end',[x,y,o])
print('top keys',list(out.keys()))
