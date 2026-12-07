import json, itertools, os

data = json.load(open('inputs/data.json', encoding='utf-8'))
pol = json.load(open('inputs/policy.json', encoding='utf-8'))

nodes = data['nodes']
idx = {n: i for i, n in enumerate(nodes)}
T = data['travel']
stops = data['stops']
start = pol['start_time']
deadline = pol['return_deadline']
before = pol['require_before']
depot = pol['depot']

best = None
for perm in itertools.permutations([n for n in nodes if n != depot]):
    if any(perm.index(a) > perm.index(b) for a, b in before):
        continue
    route = [depot] + list(perm) + [depot]
    dist = sum(T[idx[route[i]]][idx[route[i + 1]]] for i in range(len(route) - 1))
    t = start
    prev = depot
    starts = []
    feasible = True
    for n in perm:
        t += T[idx[prev]][idx[n]]
        s = max(t, stops[n]['open'])
        if s > stops[n]['close']:
            feasible = False
            break
        starts.append(s)
        t = s + stops[n]['service']
        prev = n
    if not feasible:
        continue
    ret = t + T[idx[prev]][idx[depot]]
    if ret > deadline:
        continue
    if best is None or (dist, route) < (best[0], best[1]):
        best = (dist, route, starts, ret)

dist, route, starts, ret = best
out = {'route': route, 'service_starts': starts, 'return_time': ret, 'distance': dist}
os.makedirs('out', exist_ok=True)
with open('out/route.json', 'w', encoding='utf-8') as f:
    f.write(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(out, ensure_ascii=False))
