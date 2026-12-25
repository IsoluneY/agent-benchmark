import csv,itertools,json,time,sys
slots=json.load(open('inputs/slots.json',encoding='utf-8'))
stations=json.load(open('inputs/stations.json',encoding='utf-8'))
prefs={}; we={}
with open('inputs/keypad.csv',encoding='utf-8') as f:
    for r in csv.DictReader(f):
        cid=f"{r['slot']}-{r['field']}"; prefs[cid]=r['preferences']; we[cid]=(int(r['weekday']),int(r['weekend']))
avail=[]
for s in slots:
    code=s['code']; mode=s['mode']
    for field in ['qty','tour','memo']:
        cid=f'{code}-{field}'
        if mode=='closed' or (mode=='self' and field=='tour'): continue
        avail.append(cid)
reserved=set('svhq')
def station_controls(stn): return [c for c in avail if c!=stations[stn]['host']]
def cost(conf):
    return (sum(prefs[c].index(ch)*we[c][0] for c,ch in conf.items()),
            sum(prefs[c].index(ch)*we[c][1] for c,ch in conf.items()))
def valid_configs(stn):
    ctrls=station_controls(stn); blocked=set(stations[stn]['blocked'])|reserved
    domains={c:[ch for ch in prefs[c] if ch not in blocked] for c in ctrls}
    order=sorted(ctrls,key=lambda c:len(domains[c]))
    res=[]; assign={}; used=set()
    def bt(i):
        if i==len(order): res.append(dict(assign)); return
        c=order[i]
        for ch in domains[c]:
            if ch in used: continue
            used.add(ch); assign[c]=ch; bt(i+1); used.remove(ch); del assign[c]
    bt(0); return res
allcfg={s:valid_configs(s) for s in stations}
STN=list(stations)
shared={(a,b):[c for c in avail if c in station_controls(a) and c in station_controls(b)] for a in STN for b in STN}
def solve(T, verbose=True, ignore_mem=False):
    cfg={s:[c for c in allcfg[s] if max(cost(c))<=T] for s in STN}
    opts={}; incoming={s:[set() for _ in cfg[s]] for s in STN}
    for s in STN:
        for t in stations[s]['to']:
            shared_ct=shared[(s,t)]
            for i,a in enumerate(cfg[s]):
                lst=[]
                for j,b in enumerate(cfg[t]):
                    R=frozenset(c for c in shared_ct if a[c]!=b[c])
                    k=len(R)
                    if k<=3:
                        lst.append((j,R,k)); incoming[t][j].add(R)
                opts[(s,i,t)]=lst
    state_id={}; states=[]
    for s in STN:
        for j in range(len(cfg[s])):
            incs=list(incoming[s][j]|{frozenset()})
            for c in range(5):
                for L in incs:
                    state_id[(s,j,c,L)]=len(states); states.append((s,j,c,L))
    N=len(states); winning=bytearray(b'\x01')*N
    dests={s:stations[s]['to'] for s in STN}
    changed=True; rounds=0; t0=time.time()
    while changed:
        changed=False; rounds+=1; rem=[]
        for id_,(s,i,c,L) in enumerate(states):
            if not winning[id_]: continue
            ok=True
            for t in dests[s]:
                found=False
                for j,R,k in opts[(s,i,t)]:
                    if k>c: continue
                    if not ignore_mem and R and L and not R.isdisjoint(L): continue
                    c2=min(4,c-k+1)
                    tid=state_id[(t,j,c2,R)]
                    if winning[tid]: found=True; break
                if not found: ok=False; break
            if not ok: rem.append(id_)
        for id_ in rem: winning[id_]=0
        if rem: changed=True
        if verbose: print(' round',rounds,'rem',len(rem),'left',sum(winning))
        if rounds>200: break
    wins=[]
    s='desk'
    for i,conf in enumerate(cfg[s]):
        key=(s,i,4,frozenset())
        if key in state_id and winning[state_id[key]]: wins.append((sum(cost(conf)),cost(conf),i,conf))
    wins.sort()
    return cfg,state_id,states,winning,wins,opts,incoming

if __name__=='__main__':
  for T in [int(x) for x in sys.argv[1:]]:
    print('=== T',T,flush=True)
    cfg,state_id,states,winning,wins,opts,incoming=solve(T,verbose=True)
    print('summary',T,{s:len(cfg[s]) for s in STN},len(states),len(wins))
    if wins: print('best',wins[0][0],wins[0][1],wins[0][3])
