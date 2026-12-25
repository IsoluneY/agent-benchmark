import csv, collections, sys
A='EVUS'
ai={c:i for i,c in enumerate(A)}
st = {int(r['id']): int(r['lamp']) for r in csv.DictReader(open('inputs/states.csv'))}
lampmask={}
for s,l in st.items(): lampmask[l]=lampmask.get(l,0)|(1<<s)
arc = [(int(r['start']), r['keys'], int(r['lamp'])) for r in csv.DictReader(open('inputs/archive.csv'))]
# initial domains from len1
D=[[0xFFFF for a in range(4)] for s in range(16)]
# actually need single constraints
for s,k,l in arc:
    if len(k)==1:
        D[s][ai[k]] &= lampmask[l]
# check no empty
print('init sizes', collections.Counter(D[s][a].bit_count() for s in range(16) for a in range(4)))
# propagation per observation
changed=True
rounds=0
while changed:
    changed=False; rounds+=1
    for s0,keys,target_lamp in arc:
        tmask=lampmask[target_lamp]
        F=[1<<s0]
        for c in keys:
            a=ai[c]
            nm=0
            m=F[-1]
            while m:
                lb=m&-m; q=lb.bit_length()-1; m-=lb
                nm |= D[q][a]
            F.append(nm)
        B=[0]*(len(keys)+1)
        B[-1]=F[-1]&tmask
        for i in range(len(keys)-1,-1,-1):
            a=ai[keys[i]]
            # states q at level i such that D[q][a] intersects B[i+1]
            bm=0
            m=F[i]
            while m:
                lb=m&-m; q=lb.bit_length()-1; m-=lb
                if D[q][a] & B[i+1]:
                    bm |= lb
            B[i]=bm
        if not B[0]:
            print('INCONSISTENT obs',s0,keys,target_lamp,'round',rounds); sys.exit()
        # prune transitions at each step from states in F[i]
        for i,c in enumerate(keys):
            a=ai[c]
            m=F[i]
            while m:
                lb=m&-m; q=lb.bit_length()-1; m-=lb
                nd=D[q][a]&B[i+1]
                if nd != D[q][a]:
                    if nd==0:
                        print('EMPTY prune',q,A[a],s0,keys); sys.exit()
                    D[q][a]=nd; changed=True
print('rounds',rounds)
for s in range(16):
    print(s, [''.join(str(t) for t in range(16) if D[s][a]>>t&1) for a in range(4)], [D[s][a].bit_count() for a in range(4)])
print('total sizes',collections.Counter(D[s][a].bit_count() for s in range(16) for a in range(4)))
print('prod', eval('*'.join(str(D[s][a].bit_count()) for s in range(16) for a in range(4))))
