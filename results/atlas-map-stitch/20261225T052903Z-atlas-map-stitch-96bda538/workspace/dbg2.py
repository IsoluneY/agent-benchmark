import json
src=open('solve_part1.py').read()
src=src.split("# Enumerate assignments")[0]
exec(src)
assign=[-1]*15
def decode_index(scope,ass):
    ind=0
    for v in scope: ind=ind*8+ass[v]
    return ind
maxleaf=[-1,-1]
count=[0]
def rec2(i,accum):
    if i<0:
        count[0]+=1
        if accum>maxleaf[0]: maxleaf[0]=accum; maxleaf[1]=assign[:]
        return
    v=order[i]
    for c in range(8):
        assign[v]=c
        add=0
        for fsc,ftab in orig_buckets[i]:
            add+=ftab[decode_index(fsc,assign)]
        # bound check using messages[i-1] for next? not now
        rec2(i-1,accum+add)
    assign[v]=-1
rec2(14,0)
print('count',count[0],'maxleaf',maxleaf[0],[codes[c] for c in maxleaf[1]])
print('midx',decode_index(messages[0][0],maxleaf[1]), messages[0][1][decode_index(messages[0][0],maxleaf[1])])
