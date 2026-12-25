import json, collections
scans=json.load(open('inputs/scans.json')); matches=json.load(open('inputs/matches.json'))
ids=sorted(s['id'] for s in scans)
# graph unique pairs
pairs=set()
for m in matches:
    pairs.add(tuple(sorted((m['a'],m['b']))))
adj={x:set() for x in ids}
for a,b in pairs: adj[a].add(b);adj[b].add(a)
# min-fill greedy
def sim(order_type='minfill'):
    g={x:set(adj[x]) for x in ids}
    order=[]; width=0
    while g:
        best=None;bestcost=None
        for v in g:
            fill=0
            ns=list(g[v])
            for i in range(len(ns)):
                for j in range(i+1,len(ns)):
                    if ns[j] not in g[ns[i]]: fill+=1
            cost=(fill,len(g[v])) if order_type=='minfill' else (len(g[v]),fill)
            if bestcost is None or cost<bestcost:
                bestcost=cost;best=v
        order.append(best); width=max(width,len(g[best]))
        ns=list(g[best])
        for i in range(len(ns)):
            for j in range(i+1,len(ns)):
                g[ns[i]].add(ns[j]);g[ns[j]].add(ns[i])
        for u in ns: g[u].discard(best)
        del g[best]
    return order,width
for typ in ['minfill','mindeg']:
    o,w=sim(typ)
    print(typ,w,o)
