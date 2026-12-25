# Extend by importing explore? Better rerun concise by exec existing then add
exec(open('explore.py',encoding='utf-8').read())

from functools import lru_cache

# station offset function
station_offsets=[(dt(x['from']), int(x['minutes'])) for x in cal['station_offsets']]
station_offsets.sort()
def offset_at(t):
    cand=[(f,m) for f,m in station_offsets if f<=t]
    return max(cand,key=lambda x:x[0])[1]
def local_dt(t):
    return t+timedelta(minutes=offset_at(t))
def local_date(t):
    return local_dt(t).date()

# first local 01:30 for a date
possible_offsets=sorted(set(m for _,m in station_offsets))
def first_0130(d):
    cands=[]
    for m in possible_offsets:
        # local = utc + m, want local 01:30 on d -> utc = d 01:30 - m
        local_naive=datetime(d.year,d.month,d.day,1,30,0)
        utc_naive=local_naive - timedelta(minutes=m)
        utc=utc_naive.replace(tzinfo=timezone.utc)
        if offset_at(utc)==m:
            cands.append(utc)
    assert cands, d
    return min(cands)

def business_day(t):
    ld=local_date(t)
    if t>=first_0130(ld):
        return ld
    else:
        return ld-timedelta(days=1)

# filter dropped frames
active={rid:fr for rid,fr in frames.items() if not fr['dropped']}
# group per parcel
by_parcel=defaultdict(list)
for rid,fr in active.items():
    by_parcel[fr['parcel']].append(fr)
passes=[]
for parcel, fl in by_parcel.items():
    fl.sort(key=lambda fr:(fr['capture'],fr['rid']))
    cur=[]
    for fr in fl:
        if not cur:
            cur=[fr]
        else:
            gap=(fr['capture']-cur[-1]['capture']).total_seconds()
            if gap<=2:
                cur.append(fr)
            else:
                passes.append((parcel,cur))
                cur=[fr]
    if cur: passes.append((parcel,cur))

# construct pass objects
pass_objs=[]
for parcel, fl in passes:
    first,last=fl[0],fl[-1]
    conclusions=[(fr['conclusion'],fr['conclusion_op'],fr) for fr in fl if fr['conclusion']]
    kinds=set(c[0] for c in conclusions)
    if kinds:
        if 'PASS' in kinds and 'REJECT' in kinds: state='CONFLICT'
        elif 'PASS' in kinds: state='PASS'
        else: state='REJECT'
    else:
        state='AUTO' if any(fr['quality']=='clear' for fr in fl) else 'CHECK'
    decisions=[c[1] for c in conclusions]
    p={
        'id':first['rid'],'parcel':parcel,
        'start':first['capture'],'end':last['capture'],
        'entry':first['lane'],'exit':last['lane'],
        'day':business_day(first['capture']),
        'frames':[fr['rid'] for fr in fl],
        'decisions':decisions,'state':state,
        '_frames':fl,'_conclusions':conclusions,
        'end_day':local_date(last['capture'])
    }
    pass_objs.append(p)

pass_objs.sort(key=lambda p:(p['start'],p['id']))
print('\nPASSES:')
for p in pass_objs:
    print(p['id'],p['parcel'],'start',p['start'].isoformat(),'end',p['end'].isoformat(),
          'entry',p['entry'],'exit',p['exit'],'day',p['day'],'end_day',p['end_day'],
          'frames',p['frames'],'dec',p['decisions'],'state',p['state'])

# daily
daily_map=defaultdict(lambda: {'seen':0,'passed':0,'pending':0,'rejected':0,'parcels':set()})
for p in pass_objs:
    key=(p['day'],p['entry'])
    d=daily_map[key]
    d['seen']+=1
    if p['state'] in ('PASS','AUTO'):
        d['passed']+=1
        d['parcels'].add(p['parcel'])
    elif p['state'] in ('CHECK','CONFLICT'):
        d['pending']+=1
    elif p['state']=='REJECT':
        d['rejected']+=1
print('\nDAILY:')
for (day,lane),d in sorted(daily_map.items()):
    print(day,lane,d['seen'],d['passed'],d['pending'],d['rejected'],len(d['parcels']), sorted(d['parcels']))

# partner rows before pricing
passed=[p for p in pass_objs if p['state'] in ('PASS','AUTO')]
by_day_parcel=defaultdict(list)
for p in passed:
    by_day_parcel[(p['end_day'],p['parcel'])].append(p)
selected=[]
for k,plist in by_day_parcel.items():
    plist.sort(key=lambda p:(p['end'],p['id']))
    selected.append(plist[-1])
selected.sort(key=lambda p:(p['end'],p['id']))
print('\nSELECTED PARTNER:')
for p in selected:
    print(p['end_day'],p['parcel'],p['id'],p['state'],'end',p['end'].isoformat(),'exit',p['exit'],'dec',p['decisions'])

# compute proofs
for p in selected:
    if p['state']=='AUTO':
        clears=[fr for fr in p['_frames'] if fr['quality']=='clear']
        proof=clears[-1]['rid']
    else:
        # human PASS: valid PASS ops seq max pointed frame among frames in pass
        # use raw decisions list all valid PASS
        pas=[d for fr in p['_frames'] for d in fr['decisions'] if d[2]=='PASS']
        pas.sort(key=lambda x:x[0])
        # map seq-> op id and frame rid: fr['rid']
        # choose max
        maxd=max(pas,key=lambda x:x[0])
        # find frame
        for fr in p['_frames']:
            if any(d[0]==maxd[0] for d in fr['decisions']):
                proof=fr['rid']; break
    p['proof']=proof
    print('proof',p['end_day'],p['parcel'],p['state'],proof)
