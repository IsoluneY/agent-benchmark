import csv, json, collections
sol=json.load(open('solutions.json'))
A='EVUS'; ai={c:i for i,c in enumerate(A)}
st={int(r['id']):int(r['lamp']) for r in csv.DictReader(open('inputs/states.csv'))}
load={int(r['id']):int(r['load_seconds']) for r in csv.DictReader(open('inputs/states.csv'))}
probes=[]
for r in csv.DictReader(open('inputs/probes.csv')):
    probes.append((r['id'],int(r['start']),tuple(ai[c] for c in r['keys']),int(r['seconds'])))
print('probes',len(probes))
# verify solutions against archive
arc=[(int(r['start']),tuple(ai[c] for c in r['keys']),int(r['lamp'])) for r in csv.DictReader(open('inputs/archive.csv'))]
for ti,nxt in enumerate(sol):
    for s,keys,l in arc:
        q=s
        for a in keys:q=nxt[q][a]
        assert st[q]==l,(ti,s,keys,l,st[q])
print('all archive verified')
# predictions
pred=[]
for p in probes:
    _,s,keys,_=p
    row=[]
    for nxt in sol:
        q=s
        for a in keys:q=nxt[q][a]
        row.append(st[q])
    pred.append(row)
# transpose table signatures per probe
print('eligible first:')
for pi,p in enumerate(probes):
    if p[3]<=11:
        cnt=collections.Counter(collections.Counter(pred[pi]).values())
        # distribution group sizes by value
        groups={v:sum(1 for x in pred[pi] if x==v) for v in set(pred[pi])}
        print(pi,p,'groups',groups, 'pred', ''.join(map(str,pred[pi])))
print('all probe info')

# save data
json.dump({'probes':probes,'pred':pred,'load':load,'st':st},open('probe_data.json','w'))
