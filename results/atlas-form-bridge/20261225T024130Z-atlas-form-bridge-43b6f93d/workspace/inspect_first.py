import json,collections,itertools
D=json.load(open('probe_data.json'))
probes=D['probes']; pred=D['pred']; load={int(k):v for k,v in D['load'].items()}
elig=[i for i,p in enumerate(probes) if p[3]<=11]
print('eligible',[(i,probes[i][0],probes[i][3],probes[i][1]) for i in elig])
print('all probes:')
for i,p in enumerate(probes):
    print(i,p[0],'start',p[1],'sec',p[3],'load',load[p[1]],'uniqvals',len(set(pred[i])))
print('starts load',load)
# pair stats
for i,j in itertools.combinations(elig,2):
    # exact pair candidate groups
    groups=collections.Counter((pred[i][t],pred[j][t]) for t in range(80))
    sizes=sorted(groups.values(),reverse=True)
    # null candidates sizes: groups of j and i
    ci=collections.Counter(collections.Counter(pred[i]).values())
    # max null size
    maxnull=max(sizes) # wait exact group <= null group actually exact <= corresponding null
    # max null group = max count of individual value
    ni=max(collections.Counter(pred[i]).values()); nj=max(collections.Counter(pred[j]).values())
    print(i,j,probes[i][0],probes[j][0],'exact groups',len(groups),'max',maxnull,'nullmax',max(ni,nj),'sizes',sizes)
