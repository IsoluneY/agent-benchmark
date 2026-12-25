import json,collections
sol=json.load(open('solutions.json'))
A='EVUS'
for s in range(16):
    for a in range(4):
        vals=collections.Counter(sol[t][s][a] for t in range(80))
        if len(vals)>1:
            print(f'state {s} {A[a]}:',dict(vals))
# distinct signatures as tuple of differing cells
cells=[(s,a) for s in range(16) for a in range(4) if len(set(sol[t][s][a] for t in range(80)))>1]
print('diff cells',len(cells))
# factor grouping by signatures? print first 20 table diff vectors
for t in range(10):
    print(t,[sol[t][s][a] for s,a in cells])
# find equivalence classes of tables sharing probe patterns maybe
D=json.load(open('probe_data.json')); pred=D['pred']
sigs=[tuple(pred[p][t] for p in range(36)) for t in range(80)]
print('unique probe sigs',len(set(sigs)))
# check tables identical predictions?
cnt=collections.Counter(sigs)
print('sig duplicates',[v for v in cnt.values() if v>1][:20], 'num dup groups', sum(1 for v in cnt.values() if v>1))
# group by sig
groups=collections.defaultdict(list)
for t,sig in enumerate(sigs):groups[sig].append(t)
print('max group',max(map(len,groups.values())))
for g in groups.values():
    if len(g)>1: print(g)
