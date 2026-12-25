import json,time,collections,sys
D=json.load(open('probe_data.json'))
probes=D['probes']; pred=D['pred']; load={int(k):v for k,v in D['load'].items()}
starts=[p[1] for p in probes]; secs=[p[3] for p in probes]
st_id={s:i for i,s in enumerate(sorted(load))}
start_bits=[1<<st_id[s] for s in starts]
start_load=[load[s] for s in starts]
all_mask=(1<<36)-1

def build_req(C, allowed_mask):
    # C list table ids; build unique separating masks over allowed probes
    masks=set()
    n=len(C)
    # precompute pred rows for allowed probes
    ap=[p for p in range(36) if allowed_mask>>p&1]
    vals=[[pred[p][t] for p in ap] for t in C]
    for i in range(n):
        vi=vals[i]
        for j in range(i+1,n):
            vj=vals[j]
            m=0
            for k,p in enumerate(ap):
                if vi[k]!=vj[k]: m|=1<<p
            masks.add(m)
    if 0 in masks:
        return None
    # filter minimal inclusion
    lm=sorted(masks,key=lambda x:x.bit_count())
    minimal=[]
    for m in lm:
        redundant=False
        for u in minimal:
            if u & m == u: # u subset m
                redundant=True;break
        if not redundant:
            minimal.append(m)
    return minimal

def solve_branch(C, allowed_mask, init_start_mask, r=1, time_limit=60):
    t0=time.time()
    reqs=build_req(C, allowed_mask)
    if reqs is None:
        return None
    # initial reqs all cover count 0
    # We'll maintain req list tuples (mask, count) maybe; simpler recursively remaining deficits as list of masks?
    # Search: state selected probe set implied by avail/excl and cover counts. Use req masks with counts.
    nreq=len(reqs)
    # Precompute for each req list of probe bits? masks themselves.
    # Initial greedy solution for UB: iterative choose probe maximizing covered deficit / cost maybe.
    all_allowed_avail=allowed_mask
    # cost helpers
    def inc_cost(p, used):
        return secs[p] + (0 if (used & start_bits[p]) else start_load[p])
    # greedy randomized deterministic try several orders to find UB
    best_cost=[10**9]; best_sel=[None]
    # selected mask bits for req coverage (counts)
    # A greedy: track counts per req; choose probe that contributes to most unmet requirements per cost
    for mode in range(5):
        avail=allowed_mask; used=init_start_mask; cost=0; sel=0
        counts=[0]*nreq
        while True:
            unmet=[i for i,c in enumerate(counts) if c<r]
            if not unmet: break
            bestp=None; bestscore=None
            for p in range(36):
                if not (avail>>p&1): continue
                gain=sum(1 for i in unmet if reqs[i]>>p&1)
                if gain==0: continue
                ic=secs[p]+(0 if used&start_bits[p] else start_load[p])
                # modes score
                if mode==0: score=gain/ic
                elif mode==1: score=gain/(secs[p]+1)
                elif mode==2: score=-ic/gain
                elif mode==3: score=gain*1000-ic
                else: score=gain/(ic*ic)
                if bestscore is None or score>bestscore:
                    bestscore=score; bestp=p
            if bestp is None:
                break
            p=bestp
            avail &= ~(1<<p); sel|=1<<p
            cost += inc_cost(p,used); used|=start_bits[p]
            for i in range(nreq):
                if counts[i]<r and (reqs[i]>>p&1): counts[i]+=1
        if all(c>=r for c in counts) and cost<best_cost[0]:
            best_cost[0]=cost; best_sel[0]=sel
    # maybe also simple cheapest-only order
    init_best=best_cost[0]
    # B&B state needs counts of reqs; can represent for r=1 covered req bitmask, for r=2 maybe two masks c1,c2 over req indices.
    # reqs count maybe maybe hundreds; Python ints good.
    # Precompute for each probe req_cover bitmask over req indices
    req_cover=[0]*36
    for p in range(36):
        m=0
        for i,R in enumerate(reqs):
            if R>>p&1:m|=1<<i
        req_cover[p]=m
    full_req=(1<<nreq)-1
    # For r=1: covered req mask.
    # For r=2: c1,c2 req masks.
    # Need get candidate probes for chosen req: its R mask & avail. Choose unmet req with min avail coverage.
    nodes=0
    def dfs(avail, used, cost, sel, c1, c2):
        nonlocal best_cost,best_sel,nodes
        nodes+=1
        if time.time()-t0>time_limit:
            raise TimeoutError
        if cost>=best_cost[0]: return
        # determine unmet reqs
        if r==1:
            unmet=full_req & ~c1
        else:
            unmet=full_req & ~c2
        if not unmet:
            if cost<best_cost[0]:
                best_cost[0]=cost;best_sel[0]=sel
            return
        # choose unmet req with min available separating probes count (consider deficiency?)
        # iterate bits of unmet; maybe sample all
        bestR=None; bestL=0; bestcnt=999; bestdef=0
        m=unmet
        while m:
            lb=m&-m; i=lb.bit_length()-1; m-=lb
            R=reqs[i]
            # need count deficiency
            if r==2:
                d = 0 if not (c1>>i&1) else 1 # since c2 unmet, if c1 not set need 2 else need1
            else: d=1
            L=R & avail
            cnt=L.bit_count()
            if cnt<d:
                return
            # MRV maybe score cnt/d? choose min cnt then max deficiency
            if cnt<bestcnt or (cnt==bestcnt and d>bestdef):
                bestcnt=cnt;bestR=R;bestL=L;bestdef=d
                if cnt==d and d==1:
                    pass
        # Lower bound: for selected req? compute max over unmet pairs required min probe costs maybe
        # simple lower bound: need at least bestdef probes from bestL; min sec sum
        # Could do global bound: gather min inc costs among bestL
        # candidate list from bestL sort heuristic
        cand=[]
        L=bestL
        while L:
            lb=L&-L; p=lb.bit_length()-1; L-=lb
            # score gain across unmet / inc cost
            if r==1:
                gain=(req_cover[p] & unmet).bit_count()
            else:
                gain=(req_cover[p] & unmet).bit_count() + (req_cover[p]&unmet&c1).bit_count() # deficient cover
            ic=secs[p]+(0 if used&start_bits[p] else start_load[p])
            cand.append((p,ic,gain))
        # sort by ic/(gain+small) maybe cost per utility
        cand.sort(key=lambda x:(x[1]/max(1,x[2]), x[1]))
        # Branch: partition by first selected probe from cand, excluding before
        # maintain prefix excluded mask ex
        ex=0
        for idx,(p,ic,gain) in enumerate(cand):
            # branch include p, exclude earlier (in cand order)
            # Note: ex removed from avail; p available since not earlier
            av2 = avail & ~ex & ~(1<<p)
            # incremental cost exact
            addc = secs[p] + (0 if used&start_bits[p] else start_load[p])
            if cost+addc < best_cost[0]:
                RC=req_cover[p]
                if r==1:
                    nc1=c1|RC; nc2=c2
                else:
                    nc1=c1|RC; nc2=c2|(c1&RC)
                dfs(av2, used|start_bits[p], cost+addc, sel|(1<<p), nc1, nc2)
            ex |= (1<<p)
            # if all requirements requiring earlier? no just continue
        # Wait branch excludes all cand? If solution must select at least d from L, for d=1 exclude all invalid; for d=2 after selecting first, second selected later recursion. The loop with include p and exclude earlier covers solutions with at least one from L. Good.
    try:
        # initial c1/c2 from none =0; avail allowed
        dfs(allowed_mask, init_start_mask, 0, 0, 0, 0)
        dt=time.time()-t0
        return best_cost[0],best_sel[0],nodes,dt,len(reqs)
    except TimeoutError:
        return 'timeout',best_cost[0],nodes,time.time()-t0,len(reqs)

if __name__=='__main__':
    # Test branches from first pair P02,P05 maybe
    i,j=1,4
    # build candidate sets
    Cexact=[t for t in range(80) if pred[i][t]==pred[i][0] and pred[j][t]==pred[j][0]]
    # use largest null branch for j value
    vals=collections.Counter(pred[j])
    v=vals.most_common(1)[0][0]
    Cnull=[t for t in range(80) if pred[j][t]==v]
    init=(1<<st_id[0]) # dummy? first starts 7 and 8 => need
    init=(1<<st_id[starts[i]]) | (1<<st_id[starts[j]])
    allowed=all_mask & ~(1<<i) & ~(1<<j)
    for name,C,r in [('nullmax',Cnull,1),('exactmax',Cexact,2)]:
        # choose largest exact group
        print(name,'len',len(C),'r',r)
        res=solve_branch(C,allowed,init,r,time_limit=30)
        print('RESULT',name,res)
