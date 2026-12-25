import csv, json, collections, itertools, os

BASE='inputs'
cal=json.load(open(os.path.join(BASE,'calibration.json'),encoding='utf-8'))
mod=cal['modulus']; bw=cal['band_width_ticks']; max_err=cal['max_error_us']
reads=list(csv.DictReader(open(os.path.join(BASE,'reads.csv'),encoding='utf-8')))
jobs=list(csv.DictReader(open(os.path.join(BASE,'jobs.csv'),encoding='utf-8')))

# numeric conversions
for r in reads:
    r['seq']=int(r['seq']); r['counter']=int(r['counter']); r['gap_band']=int(r['gap_band'])
for j in jobs:
    j['at_us']=int(j['at_us'])
jobs.sort(key=lambda j:(j['at_us'],j['id']))
jrank={j['id']:i for i,j in enumerate(jobs)}
jobs_by_mark=collections.defaultdict(list)
for j in jobs: jobs_by_mark[j['mark']].append(j)

# reconstruct ticks per camera sorted by numeric seq
bycam=collections.defaultdict(list)
for r in reads: bycam[r['camera']].append(r)
ticks={}
for c,rs in bycam.items():
    rs.sort(key=lambda r:r['seq'])
    prev=0
    for r in rs:
        g=r['gap_band']; target=r['counter']
        lo=prev+g*bw; hi=prev+(g+1)*bw-1
        cand=lo+((target-lo)%mod)
        if cand>hi:
            raise ValueError(('no tick',c,r))
        # uniqueness check given canonical representative; interval < modulus
        ticks[r['id']]=cand
        prev=cand

# legal clocks per camera
cams=sorted(bycam)
legal={}
for c in cams:
    opts=[]
    for p in cal['period_us']:
        for b in cal['bias_us']:
            ok=True
            for bc in cal['beacons']:
                if bc['camera']==c:
                    t=p*bc['elapsed_ticks']+b
                    if not (bc['min_us']<=t<=bc['max_us']):
                        ok=False; break
            if ok: opts.append((p,b))
    legal[c]=opts

reads_by_id={r['id']:r for r in reads}
# build conflict components and solve one clock combination
def solve_combo(clock):
    # projected times and candidate edges
    proj={}
    for r in reads:
        p,b=clock[r['camera']]
        proj[r['id']]=p*ticks[r['id']]+b
    edges=[] # (rid, jid, camera)
    for r in reads:
        t=proj[r['id']]
        for j in jobs_by_mark[r['mark']]:
            diff=abs(j['at_us']-t)
            if diff<=max_err:
                edges.append((r['id'],j['id'],r['camera'],diff))
    n=len(edges)
    parent=list(range(n))
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    def union(a,b):
        ra,rb=find(a),find(b)
        if ra!=rb: parent[ra]=rb
    by_photo=collections.defaultdict(list)
    by_job=collections.defaultdict(list)
    by_cam=collections.defaultdict(list)
    for k,(rid,jid,c,diff) in enumerate(edges):
        by_photo[rid].append(k)
        by_job[jid].append(k)
        by_cam[c].append(k)
    for groups in (by_photo,by_job):
        for arr in groups.values():
            for k in arr[1:]:
                union(arr[0],k)
    # same-camera order conflicts
    for c,arr in by_cam.items():
        arr2=sorted(arr,key=lambda k:reads_by_id[edges[k][0]]['seq'])
        # compare all pairs (components small)
        for ii in range(len(arr2)):
            k1=arr2[ii]
            r1,j1,_,_=edges[k1]
            s1=reads_by_id[r1]['seq']; jr1=jrank[j1]
            for jj in range(ii+1,len(arr2)):
                k2=arr2[jj]
                r2,j2,_,_=edges[k2]
                # s2 > s1 (unique seq per camera)
                if jrank[j2] < jr1:
                    union(k1,k2)
    comps=collections.defaultdict(list)
    for k in range(n): comps[find(k)].append(k)

    # local outcome maps per read and component info
    read_outcome={}  # rid -> dict(outcome -> count), outcome str job id or None
    read_comp_count={} # rid -> local comp optimal count
    total_matched=0
    total_error=0
    total_count=1
    for ks in comps.values():
        cedges=[edges[k] for k in ks]
        # candidate jobs per photo; preserve deterministic order
        pcands=collections.defaultdict(list)
        for rid,jid,c,diff in cedges:
            pcands[rid].append((jid,diff))
        # sort photos deterministically by camera, seq
        pids=sorted(pcands, key=lambda rid:(reads_by_id[rid]['camera'],reads_by_id[rid]['seq']))
        cand_lists=[]
        for rid in pids:
            # unique jobs (already unique per edge)
            cand_lists.append([(jid,diff) for jid,diff in pcands[rid]])
        # enumerate combinations
        best_card=-1
        best_err=None
        best_outcomes=[] # list of dict choices per photo (None or jid)
        chosen=[None]*len(pids)
        used_jobs=set()
        def valid_order():
            # check same camera order using seq (pids already sorted but grouped; check all)
            # incremental full check cheap
            cam_assign=collections.defaultdict(list)
            for idx,ch in enumerate(chosen):
                if ch is not None:
                    rid=pids[idx]; r=reads_by_id[rid]
                    cam_assign[r['camera']].append((r['seq'],jrank[ch]))
            for arr in cam_assign.values():
                # pids sorted globally by camera,seq so arr likely sorted; explicitly sort
                arr.sort()
                for q in range(1,len(arr)):
                    if arr[q][1] <= arr[q-1][1]:
                        return False
            return True
        def rec(idx,card,err):
            nonlocal best_card,best_err,best_outcomes
            if idx==len(pids):
                if not valid_order():
                    return
                if card>best_card or (card==best_card and (best_err is None or err<best_err)):
                    best_card=card; best_err=err
                    best_outcomes=[{pids[i]:chosen[i] for i in range(len(pids))}]
                elif card==best_card and err==best_err:
                    best_outcomes.append({pids[i]:chosen[i] for i in range(len(pids))})
                return
            # unmatched
            chosen[idx]=None
            rec(idx+1,card,err)
            # matched options
            for jid,diff in cand_lists[idx]:
                if jid in used_jobs: continue
                chosen[idx]=jid; used_jobs.add(jid)
                rec(idx+1,card+1,err+diff)
                used_jobs.remove(jid)
            chosen[idx]=None
        rec(0,0,0)
        comp_count=len(best_outcomes)
        total_matched+=best_card
        total_error+=best_err
        total_count*=comp_count
        for rid in pids:
            oc=collections.defaultdict(int)
            for out in best_outcomes:
                oc[out[rid]]+=1
            read_outcome[rid]=dict(oc)
            read_comp_count[rid]=comp_count
    # For reads with no candidate edges: always unmatched, local count 1
    for r in reads:
        rid=r['id']
        if rid not in read_outcome:
            read_outcome[rid]={None:1}
            read_comp_count[rid]=1
    return total_matched,total_error,total_count,read_outcome,read_comp_count

best_match=-1; best_error=None
results=[]
for combo in itertools.product(*[legal[c] for c in cams]):
    clock=dict(zip(cams,combo))
    res=solve_combo(clock)
    matched,error,count,ro,rc=res
    results.append((clock,res))
    if matched>best_match or (matched==best_match and (best_error is None or error<best_error)):
        best_match=matched; best_error=error
    print('clock',clock,'matched',matched,'error',error,'count',count)

solutions=0
clock_counts={}
agg={r['id']:{None:0} for r in reads} # None key for unmatched
for clock,res in results:
    matched,error,count,ro,rc=res
    if matched==best_match and error==best_error:
        solutions+=count
        key=tuple(clock[c] for c in cams)
        clock_counts[key]=clock_counts.get(key,0)+count
        for r in reads:
            rid=r['id']
            factor=count//rc[rid]
            for out,cnt in ro[rid].items():
                agg[rid][out]=agg[rid].get(out,0)+cnt*factor

# build output
clocks_out=[]
for key,cnt in clock_counts.items():
    if cnt>0:
        obj={c:list(pb) for c,pb in zip(cams,key)}
        obj['count']=cnt
        clocks_out.append(obj)
# sort clocks deterministic maybe by camera tuples
clocks_out.sort(key=lambda o: tuple(tuple(o[c]) for c in cams))

reads_out={}
for r in sorted(reads,key=lambda r:r['id']):
    rid=r['id']
    d=agg[rid]
    unmatched=d.get(None,0)
    jd={jid:cnt for jid,cnt in d.items() if jid is not None and cnt>0}
    # ensure keys sorted
    jd={k:jd[k] for k in sorted(jd)}
    reads_out[rid]={'ticks':ticks[rid],'jobs':jd,'unmatched':unmatched}

out={
    'matched':best_match,
    'error_us':best_error,
    'solutions':solutions,
    'clocks':clocks_out,
    'reads':reads_out,
}
os.makedirs('out',exist_ok=True)
with open('out/audit.json','w',encoding='utf-8') as f:
    json.dump(out,f,ensure_ascii=False,indent=2)
print('BEST',best_match,best_error,solutions)
print('clocks',[(clocks_out[i],) for i in range(len(clocks_out))])
print('total reads',len(reads_out))
