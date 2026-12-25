import json,collections
sol=json.load(open('solutions.json'))
A='EVUS'
cells=[(0,0),(1,0),(4,0),(5,0),(8,3),(10,1),(13,0)]
print('cells',[(s,A[a]) for s,a in cells])
params=[tuple(sol[t][s][a] for s,a in cells) for t in range(80)]
print('unique params',len(set(params)))
for t in range(80):
    print(t,params[t])
