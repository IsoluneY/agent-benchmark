import csv,json,collections,itertools,time,sys
# load and reconstruct
cal=json.load(open('inputs/calibration.json'))
M=cal['modulus']; BW=cal['band_width_ticks']; tu=cal['tick_us']; bias=cal['bias_ticks']; maxerr=cal['max_error_us']; left_total=cal['left_total']; SLEW=cal['slew_steps']
reads=list(csv.DictReader(open('inputs/reads.csv')))
jobs=list(csv.DictReader(open('inputs/jobs.csv')))
pulses={int(r['epoch']):(int(r['lo']),int(r['hi'])) for r in csv.DictReader(open('inputs/pulses.csv'))}
for r in reads:
    r['seq']=int(r['seq']);r['epoch']=int(r['epoch']);r['counter']=int(r['counter']);r['gap_band']=int(r['gap_band'])
for j in jobs:
    j['epoch']=int(j['epoch']);j['at_us']=int(j['at_us'])
bycam=collections.defaultdict(list)
for r in reads: bycam[r['camera']].append(r)
for cam,rs in bycam.items():
    rs.sort(key=lambda r:r['seq']);u=0
    for r in rs:
        k=r['gap_band'];lo=k*BW
        base=(r['counter']-u)%M; n=(lo-base+M-1)//M
        delta=base+n*M; assert lo<=delta<lo+BW
        u+=delta;r['u']=u
T=42
jobs_by_e={e:sorted([j for j in jobs if j['epoch']==e],key=lambda j:(j['at_us'],j['id'])) for e in range(1,T+1)}
reads_by_e={e:[r for r in reads if r['epoch']==e] for e in range(1,T+1)}
def allowed_ds(e):
    lo,hi=pulses[e]
    if e in (1,T): return [0]
    return list(range(lo,hi+1))
def enum_matchings(e,d):
    js=jobs_by_e[e]; rs=reads_by_e[e]
    cand=[]
    for j in js:
        cs=[]
        for r in rs:
            if r['mark']!=j['mark']: continue
            err=abs((r['u']+bias[r['camera']]+d)*tu - j['at_us'])
            if err<=maxerr: cs.append((r,err//tu))
        cand.append(cs)
    res=[];assign=[None]*len(js);used=set();lastseq={c:-1 for c in 'LCR'}
    def rec(i,m,emax,esum,l):
        if i==len(js):
            res.append((m,emax,esum,l,tuple(a['id'] if a else '-' for a in assign),tuple(a['camera'] if a else '-' for a in assign)))
            return
        assign[i]=None;rec(i+1,m,emax,esum,l)
        for r,err in cand[i]:
            if r['id'] in used: continue
            c=r['camera']
            if r['seq']<=lastseq[c]: continue
            old=lastseq[c];lastseq[c]=r['seq'];used.add(r['id']);assign[i]=r
            rec(i+1,m+1,max(emax,err),esum+err,l+(c=='L'))
            used.remove(r['id']);assign[i]=None;lastseq[c]=old
    rec(0,0,0,0,0)
    return res
t0=time.time()
match={}
for e in range(1,T+1):
    for d in allowed_ds(e): match[(e,d)]=enum_matchings(e,d)
def build_loc(P):
    loc={}
    for e in range(1,T+1):
        for d in allowed_ds(e):
            by_l={}
            for m,emax,esum,l,p,r in match[(e,d)]:
                if emax>P or l>left_total: continue
                cand=(m,-esum)
                old=by_l.get(l)
                if old is None or cand>old: by_l[l]=cand
            loc[(e,d)]={l:(v[0],-v[1]) for l,v in by_l.items()}
    return loc
# find Mstar ignoring cap using all matchings
def dp_opt(P,loc=None):
    if loc is None: loc=build_loc(P)
    NEG=(-10**9,10**9);dp={(0,0,0):(0,0)}
    for e in range(1,T+1):
        nd={}
        for (pd,ps,pl),(m0,s0) in dp.items():
            for d in allowed_ds(e):
                if e>1:
                    diff=d-pd
                    if abs(diff)>1: continue
                    ns=ps+(diff!=0)
                else:
                    if d!=0: continue
                    ns=ps
                if ns>SLEW: continue
                for l,(m,s) in loc[(e,d)].items():
                    nl=pl+l
                    if nl>left_total: continue
                    key=(d,ns,nl);val=(m0+m,s0-s)
                    old=nd.get(key)
                    if old is None or val>old: nd[key]=val
        dp=nd
    best=None
    for (d,s,l),val in dp.items():
        if d==0 and s==SLEW and l==left_total:
            if best is None or val>best: best=val
    return best,loc
Mstar=dp_opt(10**9,build_loc(10**9))[0][0]
Pstar=Sstar=None
for P in range(0,6):
    b,loc=dp_opt(P)
    if b and b[0]==Mstar:
        Pstar=P;Sstar=-b[1];break
loc=build_loc(Pstar)
print('opt',Mstar,Pstar,Sstar,'loc entries',sum(len(v) for v in loc.values()))
# Build feature groups
def build_groups(kind):
    # kind 'photo' or 'route'
    allgroups={}
    for e in range(1,T+1):
        sym={} # key mapping -> dict d:(m,l,s)
        for d in allowed_ds(e):
            ldict=loc[(e,d)]
            for m,emax,esum,l,p,r in match[(e,d)]:
                if emax>Pstar: continue
                if l not in ldict: continue
                bm,bs=ldict[l]
                if m!=bm or esum!=bs: continue
                key = p if kind=='photo' else r
                ent=sym.setdefault(key,{})
                # same key same d should have same (m,l,s)
                val=(m,l,esum)
                if d in ent and ent[d]!=val:
                    print('CONFLICT',kind,e,d,key,ent[d],val)
                ent[d]=val
        # group by feature
        grp=collections.Counter()
        for key,ent in sym.items():
            # ensure m,l same all d
            vals=set((v[0],v[1]) for v in ent.values())
            if len(vals)!=1:
                print('ML DIFF',kind,e,key,ent)
            m,l=next(iter(vals))
            feat=(m,l,tuple(sorted((d,v[2]) for d,v in ent.items())))
            grp[feat]+=1
        allgroups[e]=list((feat,cnt) for feat,cnt in grp.items())
        print(kind,'e',e,'symbols',len(sym),'groups',len(grp),'sizes',sorted(grp.values(),reverse=True)[:10])
    return allgroups
pgroups=build_groups('photo')
rgroups=build_groups('route')
# DFA count
def count_tables(groups, verbose=True, forced=None):
    # state key (M,L,frozenset((d,slew,sum))) -> count
    start=frozenset([(0,0,0)])
    dp={(0,0,start):1}
    layers=[None]*(T+1);layers[0]=dp
    for e in range(1,T+1):
        nd={}
        glist=groups[e]
        # optional forced at e: restrict d=forced[0] value
        fd = forced.get(e) if forced else None
        for (cm,cl,S),cnt in dp.items():
            for feat,mult in glist:
                m,l,dmap_t=feat
                nm=cm+m; nl=cl+l
                if nm>Mstar or nl>left_total: continue
                ns_set=set()
                for pd,ps,ss in S:
                    for d,s in dmap_t:
                        if fd is not None and d!=fd: continue
                        if e==1:
                            if d!=0: continue
                            diff=0
                        else:
                            diff=d-pd
                            if abs(diff)>1: continue
                        nsl=ps+(diff!=0)
                        if nsl>SLEW: continue
                        nss=ss+s
                        if nss>Sstar: continue
                        ns_set.add((d,nsl,nss))
                if not ns_set: continue
                key=(nm,nl,frozenset(ns_set))
                nd[key]=nd.get(key,0)+cnt*mult
        dp=nd
        if verbose: print(' layer',e,'states',len(dp))
        if not dp: break
        # optional prune using remaining min/max m,l? later
    total=0
    for (cm,cl,S),cnt in dp.items():
        if cm==Mstar and cl==left_total and (0,SLEW,Sstar) in S:
            total+=cnt
    return total
print('COUNT photos...')
t=time.time();pc=count_tables(pgroups,True);print('photo_count',pc,'time',time.time()-t)
print('COUNT routes...')
t=time.time();rc=count_tables(rgroups,True);print('route_count',rc,'time',time.time()-t)
print('total time',time.time()-t0)


