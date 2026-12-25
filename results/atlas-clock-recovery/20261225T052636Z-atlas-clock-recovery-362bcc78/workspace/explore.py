import csv, json
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from collections import defaultdict

base=Path('inputs')
cal=json.loads((base/'calibration.json').read_text(encoding='utf-8'))
cutoff=datetime.fromisoformat(cal['cutoff'])
def dt(s): return datetime.fromisoformat(s).astimezone(timezone.utc)
cutoff_u=dt(cal['cutoff'])
def days_from_date(d): return d

# read reads
rows=[]
with open(base/'reads.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        r['received_dt']=dt(r['received'])
        if r['received_dt']<=cutoff_u:
            rows.append(r)
print('reads kept', len(rows))
# group primary by (camera,boot,serial)
groups=defaultdict(list)
for r in rows: groups[(r['camera'],r['boot'],r['serial'])].append(r)
primary={}
alias={}
for k,g in groups.items():
    g.sort(key=lambda r:(r['received_dt'], r['receipt']))
    p=g[0]
    primary[p['receipt']]=p
    for r in g:
        alias[r['receipt']]=p['receipt']
print('primaries', len(primary))
for k,g in groups.items():
    if len(g)>1:
        print('dup group',k,[(x['receipt'],x['received'],x['device_time'],x['label'],x['quality']) for x in sorted(g,key=lambda r:(r['received_dt'],r['receipt']))])

# events filter
evrows=[]
with open(base/'events.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        r['received_dt']=dt(r['received'])
        if r['received_dt']<=cutoff_u:
            r['seq']=int(r['seq'])
            evrows.append(r)
evrows.sort(key=lambda r:r['seq'])
print('events kept seqs', [r['seq'] for r in evrows])

# resolve validity: process descending seq
ev_by_id={r['id']:r for r in evrows}
# cancellations targeting id: valid if cancel op itself valid
valid={}
invalid_targets=set()
# descending
for r in sorted(evrows,key=lambda x:x['seq'], reverse=True):
    if r['kind']=='CANCEL':
        # validity already determined? we need store isvalid for all ops as we go
        pass
# Better: mark canceled_by candidates; determine descending:
# For each op descending, if it's already marked invalid by a valid CANCEL processed above? We'll accumulate valid_cancels targets as we accept valid CANCELs.
# process descending: maintain set canceled_ids from valid CANCELs with higher seq.
canceled=set()
for r in sorted(evrows,key=lambda x:x['seq'], reverse=True):
    if r['id'] in canceled:
        valid[r['id']]=False
        continue
    valid[r['id']]=True
    if r['kind']=='CANCEL':
        canceled.add(r['target'])
print('event validity')
for r in evrows:
    print(r['seq'], r['id'], r['kind'], r['target'], r['value'], valid[r['id']])

# Build frame state
frames={}
for rid,p in primary.items():
    frames[rid]={
        'rid':rid,'camera':p['camera'],'boot':p['boot'],'serial':p['serial'],
        'device_time':dt(p['device_time']),'label':p['label'],'quality':p['quality'],
        'dropped':False,'decisions':[], 'aliases':[]
    }
for a,p in alias.items():
    frames[p]['aliases'].append(a)

# apply events in seq order valid only (except cancels already resolved)
# TIME/LABEL last valid wins by seq; DROP any valid drop drops; DECIDE collect per frame
for r in evrows:
    if not valid[r['id']]: continue
    kind=r['kind']
    if kind=='CANCEL': continue
    if kind=='DECIDE':
        old_pass, pos = r['target'].split('/')
        oldpos=int(pos)
        # get old desk later
        continue
    rid=alias.get(r['target'], r['target'])
    if rid not in frames:
        print('EVENT target not in frames',r)
        continue
    fr=frames[rid]
    if kind=='TIME':
        fr['device_time']=dt(r['value'])
    elif kind=='LABEL':
        fr['label']=r['value']
    elif kind=='DROP':
        fr['dropped']=True

# previous desk decisions
prev_desk=json.loads((base/'previous/desk.json').read_text(encoding='utf-8'))
# apply DECIDE valid in seq order; collect list per frame with seq,op,value
for r in evrows:
    if not valid[r['id']] or r['kind']!='DECIDE': continue
    old_pass,pos=r['target'].split('/')
    pos=int(pos)
    rid=prev_desk[old_pass][pos-1]
    prim=alias.get(rid,rid)
    if prim not in frames:
        print('DECIDE target not in frames',r,rid,prim)
        continue
    frames[prim]['decisions'].append((r['seq'], r['id'], r['value'], r['target'], rid))

# Determine frame conclusion: max seq decision per frame, if CLEAR none
for fr in frames.values():
    if fr['decisions']:
        fr['decisions'].sort(key=lambda x:x[0])
        last=fr['decisions'][-1]
        if last[2]=='CLEAR':
            fr['conclusion']=None
            fr['conclusion_op']=None
        else:
            fr['conclusion']=last[2]
            fr['conclusion_op']=last[1]
    else:
        fr['conclusion']=None
        fr['conclusion_op']=None

# clock rules: parse
rules=defaultdict(list)
for rr in cal['clock_rules']:
    rules[rr['camera']].append((dt(rr['from']), int(rr['seconds'])))
for cam in rules: rules[cam].sort()

def capture_time(fr):
    device=fr['device_time']
    cand=[(f,s) for f,s in rules[fr['camera']] if f<=device]
    f,s=max(cand,key=lambda x:x[0])
    return device+timedelta(seconds=s)

for fr in frames.values():
    fr['capture']=capture_time(fr)

# pulses
pulses=defaultdict(list)
with open(base/'pulses.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        pulses[r['camera']].append((dt(r['from']),r['lane']))
for cam in pulses: pulses[cam].sort()

def lane_at(cam,t):
    cand=[(f,l) for f,l in pulses[cam] if f<=t]
    return max(cand,key=lambda x:x[0])[1]

# jobs
jobs=defaultdict(list)
with open(base/'jobs.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        jobs[r['source']].append((dt(r['from']),r['parcel'],r['from']))
for s in jobs: jobs[s].sort()

def resolve_parcel(label,t):
    cur=label
    seen=set()
    while True:
        if cur in seen: raise Exception('loop')
        seen.add(cur)
        cand=[(f,p) for f,p,_ in jobs.get(cur,[]) if f<=t]
        if not cand: return cur
        f,p=max(cand,key=lambda x:x[0])
        cur=p

print('\nFRAMES:')
for rid,fr in sorted(frames.items(), key=lambda kv:(kv[1]['capture'],kv[0])):
    fr['lane']=lane_at(fr['camera'],fr['capture'])
    pre=fr['label']
    fr['parcel']=resolve_parcel(fr['label'],fr['capture'])
    print(f"{rid:5} cam={fr['camera']} dt={fr['device_time'].isoformat()} cap={fr['capture'].isoformat()} lane={fr['lane']} label={pre}->{fr['parcel']} q={fr['quality']} drop={fr['dropped']} concl={fr['conclusion']}({fr['conclusion_op']}) decisions={[(d[1],d[2],d[3],d[4]) for d in fr['decisions']]} aliases={fr['aliases']}")
