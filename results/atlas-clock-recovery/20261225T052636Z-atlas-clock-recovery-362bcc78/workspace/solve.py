# Build final outputs using complete logic, with diagnostics
import csv, json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict

base=Path('inputs')
out=Path('out'); out.mkdir(exist_ok=True)
cal=json.loads((base/'calibration.json').read_text(encoding='utf-8'))
def dt(s): return datetime.fromisoformat(s).astimezone(timezone.utc)
cutoff_u=dt(cal['cutoff'])

# --- reads / primaries ---
rows=[]
with open(base/'reads.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        r['received_dt']=dt(r['received'])
        if r['received_dt']<=cutoff_u:
            rows.append(r)
groups=defaultdict(list)
for r in rows: groups[(r['camera'],r['boot'],r['serial'])].append(r)
primary={}; alias={}
for k,g in groups.items():
    g.sort(key=lambda r:(r['received_dt'], r['receipt']))
    p=g[0]; primary[p['receipt']]=p
    for r in g: alias[r['receipt']]=p['receipt']

# --- events readiness ---
evrows=[]
with open(base/'events.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        r['received_dt']=dt(r['received'])
        if r['received_dt']<=cutoff_u:
            r['seq']=int(r['seq']); evrows.append(r)
evrows.sort(key=lambda r:r['seq'])
canceled=set(); valid={}
for r in sorted(evrows,key=lambda x:x['seq'],reverse=True):
    if r['id'] in canceled:
        valid[r['id']]=False; continue
    valid[r['id']]=True
    if r['kind']=='CANCEL': canceled.add(r['target'])

# --- frames ---
frames={}
for rid,p in primary.items():
    frames[rid]={'rid':rid,'camera':p['camera'],'device_time':dt(p['device_time']),
                 'label':p['label'],'quality':p['quality'],'dropped':False,'decisions':[]}
for r in evrows:
    if not valid[r['id']] or r['kind']=='DECIDE' or r['kind']=='CANCEL': continue
    rid=alias.get(r['target'],r['target'])
    if rid not in frames: continue
    fr=frames[rid]
    if r['kind']=='TIME': fr['device_time']=dt(r['value'])
    elif r['kind']=='LABEL': fr['label']=r['value']
    elif r['kind']=='DROP': fr['dropped']=True

prev_desk=json.loads((base/'previous/desk.json').read_text(encoding='utf-8'))
for r in evrows:
    if not valid[r['id']] or r['kind']!='DECIDE': continue
    old_pass,pos=r['target'].split('/'); pos=int(pos)
    rid=prev_desk[old_pass][pos-1]
    prim=alias.get(rid,rid)
    if prim not in frames: continue
    frames[prim]['decisions'].append((r['seq'],r['id'],r['value']))
for fr in frames.values():
    if fr['decisions']:
        fr['decisions'].sort(key=lambda x:x[0])
        last=fr['decisions'][-1]
        if last[2]=='CLEAR': fr['conclusion']=None; fr['conclusion_op']=None
        else: fr['conclusion']=last[2]; fr['conclusion_op']=last[1]
    else:
        fr['conclusion']=None; fr['conclusion_op']=None

# clock rules, pulses, jobs
rules=defaultdict(list)
for rr in cal['clock_rules']: rules[rr['camera']].append((dt(rr['from']),int(rr['seconds'])))
for c in rules: rules[c].sort()
pulses=defaultdict(list)
with open(base/'pulses.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f): pulses[r['camera']].append((dt(r['from']),r['lane']))
for c in pulses: pulses[c].sort()
jobs=defaultdict(list)
with open(base/'jobs.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f): jobs[r['source']].append((dt(r['from']),r['parcel']))
for s in jobs: jobs[s].sort()

def latest(cands):
    return max(cands,key=lambda x:x[0])[1]
def capture(fr):
    f,s=max((x for x in rules[fr['camera']] if x[0]<=fr['device_time']),key=lambda x:x[0])
    return fr['device_time']+timedelta(seconds=s)
def lane_at(cam,t):
    return latest([(f,l) for f,l in pulses[cam] if f<=t])
def parcel_at(label,t):
    cur=label
    while True:
        cand=[(f,p) for f,p in jobs.get(cur,[]) if f<=t]
        if not cand: return cur
        cur=latest(cand)

for fr in frames.values():
    fr['capture']=capture(fr); fr['lane']=lane_at(fr['camera'],fr['capture']); fr['parcel']=parcel_at(fr['label'],fr['capture'])

# business day
station_offsets=sorted((dt(x['from']),int(x['minutes'])) for x in cal['station_offsets'])
def offset_at(t): return max((x for x in station_offsets if x[0]<=t),key=lambda x:x[0])[1]
def local_dt(t): return t+timedelta(minutes=offset_at(t))
def local_date(t): return local_dt(t).date()
possible_offsets=sorted(set(m for _,m in station_offsets))
def first_0130(d):
    cands=[]
    for m in possible_offsets:
        local_naive=datetime(d.year,d.month,d.day,1,30,0)
        utc=(local_naive-timedelta(minutes=m)).replace(tzinfo=timezone.utc)
        if offset_at(utc)==m: cands.append(utc)
    return min(cands)
def business_day(t):
    ld=local_date(t)
    return ld if t>=first_0130(ld) else ld-timedelta(days=1)

# grouping
active={rid:fr for rid,fr in frames.items() if not fr['dropped']}
by_parcel=defaultdict(list)
for rid,fr in active.items(): by_parcel[fr['parcel']].append(fr)
pass_objs=[]
for parcel,fl in by_parcel.items():
    fl.sort(key=lambda fr:(fr['capture'],fr['rid']))
    groups_frames=[]; cur=[]
    for fr in fl:
        if cur and (fr['capture']-cur[-1]['capture']).total_seconds()>2:
            groups_frames.append(cur); cur=[]
        cur.append(fr)
    if cur: groups_frames.append(cur)
    for flist in groups_frames:
        first,last=flist[0],flist[-1]
        concl=[(fr['conclusion'],fr['conclusion_op'],fr) for fr in flist if fr['conclusion']]
        kinds={c[0] for c in concl}
        if kinds:
            state='CONFLICT' if ('PASS' in kinds and 'REJECT' in kinds) else ('PASS' if 'PASS' in kinds else 'REJECT')
        else:
            state='AUTO' if any(fr['quality']=='clear' for fr in flist) else 'CHECK'
        pass_objs.append({
            'id':first['rid'],'parcel':parcel,'start':first['capture'],'end':last['capture'],
            'entry':first['lane'],'exit':last['lane'],'day':business_day(first['capture']),
            'frames':[fr['rid'] for fr in flist],'decisions':[c[1] for c in concl],
            'state':state,'_frames':flist,'end_day':local_date(last['capture'])})
pass_objs.sort(key=lambda p:(p['start'],p['id']))

# desk output
passes_out=[]
for p in pass_objs:
    passes_out.append({
        'id':p['id'],'parcel':p['parcel'],'start':p['start'].isoformat(),'end':p['end'].isoformat(),
        'entry':p['entry'],'exit':p['exit'],'day':p['day'].isoformat(),
        'frames':p['frames'],'decisions':p['decisions'],'state':p['state']})
daily_map=defaultdict(lambda:{'seen':0,'passed':0,'pending':0,'rejected':0,'parcels':set()})
for p in pass_objs:
    d=daily_map[(p['day'].isoformat(),p['entry'])]
    d['seen']+=1
    if p['state'] in ('PASS','AUTO'):
        d['passed']+=1; d['parcels'].add(p['parcel'])
    elif p['state'] in ('CHECK','CONFLICT'): d['pending']+=1
    else: d['rejected']+=1
daily_out=[]
for (day,lane),d in sorted(daily_map.items()):
    daily_out.append({'day':day,'lane':lane,'seen':d['seen'],'passed':d['passed'],
                      'pending':d['pending'],'rejected':d['rejected'],'parcels':len(d['parcels'])})
(out/'desk.json').write_text(json.dumps({'passes':passes_out,'daily':daily_out},ensure_ascii=False,indent=2),encoding='utf-8')

# partner selection
passed=[p for p in pass_objs if p['state'] in ('PASS','AUTO')]
by_dp=defaultdict(list)
for p in passed: by_dp[(p['end_day'],p['parcel'])].append(p)
selected=[]
for k,pl in by_dp.items():
    pl.sort(key=lambda p:(p['end'],p['id']))
    selected.append(pl[-1])
selected.sort(key=lambda p:(p['end'],p['id']))
# proof
for p in selected:
    if p['state']=='AUTO':
        proof=[fr['rid'] for fr in p['_frames'] if fr['quality']=='clear'][-1]
    else:
        # max-seq valid PASS conclusion across pass frames
        best=None
        for fr in p['_frames']:
            for seq,op,val in fr['decisions']:
                if val=='PASS' and (best is None or seq>best[0]):
                    best=(seq,op,fr['rid'])
        proof=best[2]
    p['proof']=proof

# pricing anti-dup
last_base={}
for p in selected:
    base_cents={'A':45,'B':70,'C':95}[p['exit']]
    if p['parcel'] not in last_base:
        prelim=base_cents; last_base[p['parcel']]=p['end']
    else:
        delta=(p['end']-last_base[p['parcel']]).total_seconds()
        if delta<=86400:
            prelim=0
        else:
            prelim=base_cents; last_base[p['parcel']]=p['end']
    p['prelim']=prelim

# discount per day >= 2026-11-01
by_day=defaultdict(list)
for p in selected: by_day[p['end_day'].isoformat()].append(p)
for day,pl in by_day.items():
    if day<'2026-11-01':
        for p in pl: p['final']=p['prelim']; p['discount']=0
        continue
    total=sum(p['prelim'] for p in pl)
    ticket=(total+5)//10
    for p in pl:
        p['floor10']=p['prelim']//10
        p['rem']=p['prelim']%10
    chargeable=[p for p in pl if p['prelim']>0]
    extra=ticket-sum(p['floor10'] for p in chargeable)
    order=sorted(chargeable,key=lambda p:( -p['rem'], p['end'], p['parcel']))
    for p in pl:
        p['extra']=0
    for p in order[:extra]:
        p['extra']=1
    for p in pl:
        if p['prelim']>0:
            p['discount']=p['floor10']+p['extra']
            p['final']=p['prelim']-p['discount']
        else:
            p['discount']=0; p['final']=0
    print(f'DAY {day} total={total} ticket_disc={ticket} sum_floor={sum(p["floor10"] for p in chargeable)} extra={extra} chargeable={len(chargeable)}')
    for p in sorted(pl,key=lambda x:x['parcel']):
        print(f"  {p['parcel']:7} prelim={p['prelim']:3} floor={p['floor10']:2} rem={p['rem']} extra={p['extra']} disc={p['discount']:2} final={p['final']:3} end={p['end'].isoformat()}")

print('\nPARTNER TABLE')
for p in selected:
    print(p['end_day'].isoformat(),p['parcel'],p['exit'],p['proof'],p['prelim'],p['final'])

partner_rows=[]
for p in selected:
    partner_rows.append({'day':p['end_day'].isoformat(),'parcel':p['parcel'],'lane':p['exit'],'proof':p['proof'],'cents':p['final']})
with open(out/'partner.csv','w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['day','parcel','lane','proof','cents']); w.writeheader(); w.writerows(partner_rows)

# previous receipts replay
prev_rows=[]
with open(base/'previous/receipts.csv', encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        r['received_dt']=dt(r['received'])
        if r['received_dt']<=cutoff_u and r['result']=='OK':
            r['seq']=int(r['seq']); prev_rows.append(r)
prev_rows.sort(key=lambda r:r['seq'])
state={}
for r in prev_rows:
    key=(r['day'],r['parcel'])
    if r['op']=='PUT':
        state[key]={'day':r['day'],'parcel':r['parcel'],'lane':r['lane'],'proof':r['proof'],'cents':int(r['cents'])}
    elif r['op']=='DELETE':
        state.pop(key,None)
print('\nACTUAL STATE')
for k in sorted(state): print(state[k])
desired={(r['day'],r['parcel']):r for r in partner_rows}
repost=[]
for key in sorted(set(state)|set(desired)):
    old=state.get(key); new=desired.get(key)
    if old is None and new is not None:
        repost.append({'op':'PUT',**new})
    elif old is not None and new is None:
        repost.append({'op':'DELETE',**old})
    elif old!=new:
        repost.append({'op':'DELETE',**old})
        repost.append({'op':'PUT',**new})
with open(out/'repost.csv','w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['op','day','parcel','lane','proof','cents']); w.writeheader(); w.writerows(repost)
print('\nREPOST')
for r in repost: print(r)
