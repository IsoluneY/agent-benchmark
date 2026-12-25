"""Independent checker. Send cache slots forward, rewarding every reusable page."""
import math
from collections import deque


def solve(events, stressed=-1):
    # Idle slots have zero value. Give mandatory arcs a dominating bonus, then
    # require every bonus unit to be collected before accepting the minimum.
    penalty = 1 + sum(sum(prices.values()) for prices, *_ in events)
    count = len(events)
    width = max(slots - len(d) for d, slots, *_ in events)
    graph = [[] for _ in range(2*count+1)]
    mandatory = []

    def add(u, v, size, price):
        if not size:
            return
        graph[u].append([size, v, price, len(graph[v])])
        graph[v].append([0, u, -price, len(graph[u])-1])
        if price == -penalty:
            mandatory.append(graph[u][-1])

    last = {}
    cold = 0
    for i, (d, slots, reads, ds, dr) in enumerate(events):
        if i == stressed:
            slots -= ds
            reads -= dr
        spare = slots - len(d)
        if spare < 0 or reads < 0:
            return None
        # Adjacent hits are always free. Other hits occupy one path from
        # just after their last use until just before their current use.
        add(i, i+1, width-spare, -penalty)
        add(i, i+1, spare, 0)
        gate = count+1+i
        candidates = adjacent = 0
        for page, fee in d.items():
            if last.get(page) == i-1:
                adjacent += 1
            else:
                cold += fee
                if page in last:
                    candidates += 1
                    add(last[page]+1, gate, 1, -fee)
            last[page] = i
        required = max(0, len(d)-reads-adjacent)
        if required > candidates:
            return None
        add(gate, i, required, -penalty)
        add(gate, i, candidates-required, 0)

    owed = sum(arc[0] for arc in mandatory)
    value = cold + penalty*owed
    for _ in range(width):
        distance = [math.inf]*len(graph)
        distance[0] = 0
        previous = [None]*len(graph)
        queue = deque([0])
        pending = {0}
        while queue:
            u = queue.popleft()
            pending.remove(u)
            for index, (size, v, cost, _) in enumerate(graph[u]):
                trial = distance[u]+cost
                if size and trial < distance[v]:
                    distance[v] = trial
                    previous[v] = u, index
                    if v not in pending:
                        queue.append(v)
                        pending.add(v)
        value += distance[count]
        v = count
        while v:
            u, index = previous[v]
            edge = graph[u][index]
            edge[0] -= 1
            graph[v][edge[3]][0] += 1
            v = u
    if any(arc[0] for arc in mandatory):
        return None
    return value


def audit(data, frames, reels, queue):
    events = []
    for row in queue:
        prices = {}
        for frame in frames[int(row["start"]):int(row["end"])]:
            for reel, pos in frame:
                prices[reel, pos//reels[reel]["page"]] = int(row[reel])
        events.append((prices, *(int(row[k]) for k in ("slots", "reads", "lose_slots", "lose_reads"))))
    if not isinstance(data, dict):
        data = {}
    reuse = data.get("reuse")
    legal = isinstance(reuse, list) and len(reuse) == len(events)
    occupancy = [len(item[0]) for item in events]
    reads = [len(item[0]) for item in events]
    cost = 0
    last = {}
    if legal:
        for i, (d, *_rest) in enumerate(events):
            saved = set()
            if not isinstance(reuse[i], list):
                legal = False
                break
            for pair in reuse[i]:
                if not (isinstance(pair, list) and len(pair) == 2 and
                        type(pair[0]) is str and type(pair[1]) is int):
                    legal = False
                    break
                key = tuple(pair)
                if key not in d or key not in last or key in saved:
                    legal = False
                    break
                saved.add(key)
                for h in range(last[key]+1, i):
                    occupancy[h] += 1
            if not legal:
                break
            reads[i] -= len(saved)
            cost += sum(v for k, v in d.items() if k not in saved)
            last.update(dict.fromkeys(d, i))
    size = legal and all(occupancy[i] <= event[1] for i, event in enumerate(events))
    io = legal and all(reads[i] <= event[2] for i, event in enumerate(events))
    optimum = size and io and type(data.get("cost")) is int and data["cost"] == cost == solve(events)
    stress = data.get("reduced")
    shape = (isinstance(stress, list) and len(stress) == len(events)
             and all(v is None or type(v) is int for v in stress))
    if shape:
        expected = [solve(events, i) for i in range(len(events))]
    return [
        ("resident", legal, "every reused page has a previous and current demand"),
        ("slots", size, "include retained pages between uses"),
        ("reads", io, "per-batch cold reads within limits"),
        ("decode_cost", optimum, "exact total and globally minimal loading cost"),
        ("infeasible", shape and all((x is None) == (y is None) for x, y in zip(stress, expected)),
         "identify all and only infeasible reductions"),
        ("replan", shape and all(x == y for x, y in zip(stress, expected) if y is not None),
         "re-optimize the full queue after each feasible reduction"),
    ]
