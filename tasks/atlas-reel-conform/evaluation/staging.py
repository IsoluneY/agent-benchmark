"""Plan cold reloads as paid return arcs in a circulation with lower bounds."""
from collections import deque


def route(demand, bounds, rates, restricted=None):
    n = len(bounds)
    graph = [[] for _ in range(2*n+2)]
    balance = [0]*n
    jumps, seen = {}, {}
    compulsory = 0
    outside = [0]*n

    def edge(a, b, capacity, cost):
        fwd = [b, capacity, cost, len(graph[b])]
        graph[b].append([a, 0, -cost, len(graph[a])])
        graph[a].append(fwd)
        return fwd

    for t, pages in enumerate(demand):
        slots, io, cut_slots, cut_io = bounds[t]
        if t == restricted:
            slots -= cut_slots
            io -= cut_io
        if len(pages) > slots:
            return None
        for key in sorted(pages):
            rate = rates[t][key[0]]
            if key not in seen:
                compulsory += rate
                io -= 1
            else:
                last = seen[key]
                if last + 1 < t:
                    jumps[t, key] = edge(t+n, last+1, 1, rate)
                    for k in range(last+1, t):
                        outside[k] += 1
                else:
                    jumps[t, key] = None  # An adjacent hit needs no spare slot.
            seen[key] = t
        if io < 0:
            return None
        edge(t, t+n, io, 0)

    # At time t the flow through the forward arc counts discarded gaps spanning t.
    for t in range(n-1):
        capacity = bounds[t][0] - (bounds[t][2] if t == restricted else 0)
        lower = max(0, outside[t]+len(demand[t])-capacity)
        balance[t] -= lower
        balance[t+1] += lower
        edge(t, t+1, len(jumps), 0)

    src, sink = 2*n, 2*n+1
    owed = 0
    for i, quantity in enumerate(balance):
        if quantity > 0:
            edge(src, i, quantity, 0)
            owed += quantity
        if quantity < 0:
            edge(i, sink, -quantity, 0)

    cost = compulsory
    while owed:
        dist = [float("inf")]*len(graph)
        previous = [None]*len(graph)
        dist[src] = 0
        q, active = deque([src]), {src}
        while q:
            u = q.popleft()
            active.remove(u)
            for arc in graph[u]:
                v, cap, c, _ = arc
                if cap and dist[u]+c < dist[v]:
                    previous[v] = u, arc
                    dist[v] = dist[u]+c
                    if v not in active:
                        q.append(v)
                        active.add(v)
        if previous[sink] is None:
            return None
        amount = owed
        v = sink
        while v != src:
            v, arc = previous[v]
            amount = min(amount, arc[1])
        cost += amount * dist[sink]
        owed -= amount
        v = sink
        while v != src:
            u, arc = previous[v]
            arc[1] -= amount
            graph[v][arc[3]][1] += amount
            v = u

    reuse = [[] for _ in range(n)]
    for (t, key), arc in jumps.items():
        if arc is None or arc[1]:
            reuse[t].append(key)
    return cost, reuse


def allocate(frames, reels, queue):
    demand, bounds, rates = [], [], []
    for row in queue:
        lo, hi, *limits = map(int, row[:6])
        bounds.append(limits)
        demand.append({(r, f//reels[r][2]) for frame in frames[lo:hi] for r, f in frame})
        rates.append(dict(zip(["lights", "pier", "wall", "sign"], map(int, row[6:]))))
    cost, reuse = route(demand, bounds, rates)
    alternatives = []
    for t in range(len(queue)):
        result = route(demand, bounds, rates, t)
        alternatives.append(result[0] if result else None)
    return dict(reuse=reuse, cost=cost, reduced=alternatives)
