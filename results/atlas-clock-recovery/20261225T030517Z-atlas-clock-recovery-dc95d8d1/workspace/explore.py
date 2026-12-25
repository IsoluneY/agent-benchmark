import csv,json,collections,itertools,time,math,sys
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
match={}
for e in range(1,T+1):
    lo,hi=pulses[e]
    ds=[0] if e in (1,T) else list(range(lo,hi+1))
    for d in ds: match[(e,d)]=enum_matchings(e,d)
def allowed_ds(e):
    lo,hi=pulses[e]
    if e in (1,T): return [0]
    return list(range(lo,hi+1))
def dp_maxmatched():
    NEG=-10**9;dp={(0,0,0):0}
    for e in range(1,T+1):
        nd={}
        for (pd,ps,pl),val in dp.items():
            for d in allowed_ds(e):
                if e>1:
                    diff=d-pd
                    if abs(diff)>1: continue
                    ns=ps+(diff!=0)
                else:
                    if d!=0: continue
                    ns=ps
                if ns>SLEW: continue
                by_l={}
                for m,emax,esum,l,p,r in match[(e,d)]:
                    if l>left_total: continue
                    if m>by_l.get(l,-1): by_l[l]=m
                for l,m in by_l.items():
                    nl=pl+l
                    if nl>left_total: continue
                    key=(d,ns,nl);nv=val+m
                    if nv>nd.get(key,NEG): nd[key]=nv
        dp=nd
    return max((v for (d,s,l),v in dp.items() if d==0 and s==SLEW and l==left_total),default=NEG)
Mstar=dp_maxmatched();print('Mstar',Mstar)
def build_loc(P):
    loc={}
    for e in range(1,T+1):
        for d in allowed_ds(e):
            by_l={}
            for m,emax,esum,l,p,r in match[(e,d)]:
                if emax>P or l>left_total: continue
                old=by_l.get(l)
                cand=(m,-esum)
                if old is None or cand>old: by_l[l]=cand
            loc[(e,d)]={l:(v[0],-v[1]) for l,v in by_l.items()}
    return loc
def dp_cap(P,loc=None):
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
    return best,dp,loc
Pstar=None
for P in range(0,6):
    b,_,_=dp_cap(P)
    print('P',P,b)
    if b and b[0]==Mstar:
        Pstar=P;Sstar=-b[1];break
print('Pstar,Sstar',Pstar,Sstar)
loc=build_loc(Pstar)
def forward(loc):
    layers=[None]*(T+1);layers[0]={(0,0,0):(0,0)}
    for e in range(1,T+1):
        nd={}
        for (pd,ps,pl),(m0,s0) in layers[e-1].items():
            for d in allowed_ds(e):
                if e==1:
                    if d!=0: continue
                    ns=ps
                else:
                    diff=d-pd
                    if abs(diff)>1: continue
                    ns=ps+(diff!=0)
                if ns>SLEW: continue
                for l,(m,s) in loc[(e,d)].items():
                    nl=pl+l
                    if nl>left_total: continue
                    key=(d,ns,nl);val=(m0+m,s0-s)
                    old=nd.get(key)
                    if old is None or val>old: nd[key]=val
        layers[e]=nd
    return layers
fwd=forward(loc)
back=[None]*(T+2)
back[T+1]={(pd,0,0):(0,0) for pd in range(-3,4)}
for e in range(T,0,-1):
    nd={}
    for pd in range(-3,4):
        for d in allowed_ds(e):
            if e==1:
                if d!=0: continue
                diff=0
            else:
                diff=d-pd
                if abs(diff)>1: continue
            dslew=1 if diff!=0 else 0
            if e==T and d!=0: continue
            for l,(m,s) in loc[(e,d)].items():
                for (p2,sr,lr),(m2,s2) in back[e+1].items():
                    if p2!=d: continue
                    ns=dslew+sr; nl=l+lr
                    if ns>SLEW or nl>left_total: continue
                    key=(pd,ns,nl); val=(m+m2,s2-s)
                    old=nd.get(key)
                    if old is None or val>old: nd[key]=val
    back[e]=nd
print('final best from back[1]', max(((v[0],-v[1]) for (pd,s,l),v in back[1].items() if pd==0 and s==SLEW and l==left_total),default=None))
allowed_ed={}
for e in range(1,T+1):
    for d in allowed_ds(e):
        ok=False
        for (pd,ps,pl),(m0,s0) in fwd[e-1].items():
            if e==1:
                if d!=0: continue
                ns=ps
            else:
                diff=d-pd
                if abs(diff)>1: continue
                ns=ps+(diff!=0)
            if ns>SLEW: continue
            for l,(m,s) in loc[(e,d)].items():
                nl=pl+l
                if nl>left_total: continue
                key=(d,SLEW-ns,left_total-nl)
                if key in back[e+1]:
                    m2,s2=back[e+1][key]
                    if m0+m+m2==Mstar and (-s0)+s-s2==Sstar:
                        ok=True;break
            if ok:break
        if ok: allowed_ed[(e,d)]=True
print('allowed d per epoch:')
for e in range(1,T+1):
    print(e,[d for d in allowed_ds(e) if allowed_ed.get((e,d))], 'loc', {d:loc[(e,d)] for d in allowed_ds(e) if allowed_ed.get((e,d))})
