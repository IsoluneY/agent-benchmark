import json, csv, math, os
from collections import defaultdict
from fractions import Fraction

BASE = os.path.dirname(os.path.abspath(__file__))
INP = os.path.join(BASE, 'inputs')
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)

with open(os.path.join(INP, 'cut.json'), encoding='utf-8') as f:
    cut = json.load(f)

reels = {}
reel_order = []
with open(os.path.join(INP, 'reels.csv'), encoding='utf-8', newline='') as f:
    for row in csv.DictReader(f):
        r = row['reel']
        reel_order.append(r)
        reels[r] = {k: int(row[k]) for k in ['frames','handle','page','limit','setup','rate']}

# Compute contributions for each sequence, all frames, bottom-to-top.
seq_contrib = {}

def compute_seq(name):
    if name in seq_contrib:
        return seq_contrib[name]
    spec = cut[name]
    L = spec['length']
    # recursively compute source sequences first
    for layer in spec['layers']:
        src = layer[0]
        if src in cut:
            compute_seq(src)
    frames_contrib = []
    for t in range(L):
        B = {}
        for layer in spec['layers']:
            src, ent, ext, sstart, num, den, op0, op1 = layer
            if not (ent <= t < ext):
                continue
            n = ext - ent
            i = t - ent
            # floor(i*num/den) toward -inf
            samp = sstart + (i * num) // den
            if src in cut:
                slen = cut[src]['length']
                if 0 <= samp < slen:
                    U = seq_contrib[src][samp]
                else:
                    U = {}
            else:
                if 0 <= samp < reels[src]['frames']:
                    U = {(src, samp): Fraction(1)}
                else:
                    U = {}
            # opacity a in [0,1]
            a = Fraction(op0 * (n - 1) + (op1 - op0) * i, 100 * (n - 1))
            sumU = sum(U.values(), Fraction(0))
            # new = a*U + (1-a*sumU)*B
            factorB = Fraction(1) - a * sumU
            newB = {}
            if factorB != 0:
                for k, v in B.items():
                    nv = v * factorB
                    if nv != 0:
                        newB[k] = nv
            if a != 0:
                for k, v in U.items():
                    nv = v * a
                    if nv != 0:
                        newB[k] = newB.get(k, Fraction(0)) + nv
            B = {k:v for k,v in newB.items() if v != 0}
        frames_contrib.append(B)
    seq_contrib[name] = frames_contrib
    return frames_contrib

master = compute_seq('master')
master_len = cut['master']['length']

mix_out = []
for t in range(master_len):
    items = []
    for (reel, fr), val in sorted(master[t].items()):
        if val > 0:
            items.append([reel, fr, val.numerator, val.denominator])
    mix_out.append(items)
with open(os.path.join(OUT, 'mix.json'), 'w', encoding='utf-8') as f:
    json.dump(mix_out, f, ensure_ascii=False, separators=(',', ':'))

# review
flags = defaultdict(lambda: defaultdict(list))
flag_order = []
with open(os.path.join(INP, 'flags.csv'), encoding='utf-8', newline='') as f:
    for row in csv.DictReader(f):
        fid = row['flag']
        if fid not in flag_order:
            flag_order.append(fid)
        flags[fid][row['reel']].append((int(row['start']), int(row['end'])))

review_out = {}
quarter = Fraction(1, 4)
for fid in flag_order:
    # build allowed frame sets per reel
    allowed = {}
    for reel, ivs in flags[fid].items():
        s = set()
        for a,b in ivs:
            s.update(range(a,b))
        allowed[reel] = s
    hit = [False]*master_len
    for t in range(master_len):
        total = Fraction(0)
        for (reel, fr), val in master[t].items():
            if reel in allowed and fr in allowed[reel] and val > 0:
                total += val
        if total >= quarter:
            hit[t] = True
    intervals = []
    t = 0
    while t < master_len:
        if hit[t]:
            s = t
            while t < master_len and hit[t]:
                t += 1
            intervals.append([s, t])
        else:
            t += 1
    review_out[fid] = intervals
with open(os.path.join(OUT, 'review.json'), 'w', encoding='utf-8') as f:
    json.dump(review_out, f, ensure_ascii=False, separators=(',', ':'))

# pull
present_frames = defaultdict(set)
for t in range(master_len):
    for (reel, fr), val in master[t].items():
        if val > 0:
            present_frames[reel].add(fr)

orders = []
total_pull_cost = 0
for reel in reel_order:
    info = reels[reel]
    pg = info['page']; frames = info['frames']; handle = info['handle']
    total_pages = (frames + pg - 1)//pg
    req_pages = set()
    for fr in present_frames[reel]:
        lo = max(0, fr - handle)
        hi = min(frames - 1, fr + handle)
        p0 = lo // pg
        p1 = hi // pg
        for p in range(p0, p1+1):
            req_pages.add(p)
    ps = sorted(req_pages)
    if not ps:
        continue
    limit = info['limit']; setup = info['setup']; rate = info['rate']
    m = len(ps)
    INF = 10**30
    dp = [INF]*(m+1)
    prev = [None]*(m+1)
    dp[0] = 0
    for j in range(1, m+1):
        lastp = ps[j-1]
        for i in range(j-1, -1, -1):
            firstp = ps[i]
            length = lastp - firstp + 1
            if length > limit:
                break
            cost = dp[i] + setup + length*rate
            if cost < dp[j]:
                dp[j] = cost
                prev[j] = (i, firstp, lastp)
    # reconstruct
    groups = []
    j = m
    while j > 0:
        i, firstp, lastp = prev[j]
        groups.append((firstp, lastp))
        j = i
    for firstp, lastp in groups:
        orders.append([reel, firstp*pg, min(frames, (lastp+1)*pg)])
        total_pull_cost += setup + (lastp-firstp+1)*rate
with open(os.path.join(OUT, 'pull.json'), 'w', encoding='utf-8') as f:
    json.dump({'orders': orders, 'cost': total_pull_cost}, f, ensure_ascii=False, separators=(',', ':'))

# Cache demand computation
queue_rows = []
with open(os.path.join(INP, 'queue.csv'), encoding='utf-8', newline='') as f:
    for row in csv.DictReader(f):
        d = {}
        for k,v in row.items():
            if k in ('start','end','slots','reads','lose_slots','lose_reads'):
                d[k] = int(v)
            else:
                d[k] = int(v)
        queue_rows.append(d)
T = len(queue_rows)
frame_pages = []
for t in range(master_len):
    s = set()
    for (reel, fr), val in master[t].items():
        if val > 0:
            s.add((reel, fr // reels[reel]['page']))
    frame_pages.append(s)
batch_pages = []
for row in queue_rows:
    s = set()
    for t in range(row['start'], row['end']):
        s |= frame_pages[t]
    batch_pages.append(s)

print('T=',T)
print('demand sizes:', [len(s) for s in batch_pages])
print('slots:', [r['slots'] for r in queue_rows])
print('reads:', [r['reads'] for r in queue_rows])
print('cap slots-demand:', [queue_rows[t]['slots'] - len(batch_pages[t]) for t in range(T)])
print('req reuse demand-reads:', [max(0, len(batch_pages[t]) - queue_rows[t]['reads']) for t in range(T)])
# occurrences
occ = defaultdict(list)
reel_of_page = {}
for t, s in enumerate(batch_pages):
    for (reel,p) in s:
        occ[(reel,p)].append(t)
print('num pages ever:', len(occ))
edges_total = 0; zero_total = 0
for page, times in occ.items():
    for a,b in zip(times, times[1:]):
        if b-a==1: zero_total += 1
        else: edges_total += 1
print('zero-gap', zero_total, 'positive-gap edges', edges_total)
print('total occurrences', sum(len(v) for v in occ.values()))

# ----------------- cache min-cost-flow solver -----------------
import heapq

class MCF:
    def __init__(self):
        self.g = []
    def add_nodes(self, n):
        while len(self.g) < n:
            self.g.append([])
    def add_edge(self, u, v, cap, cost):
        # returns (u, index)
        gu = self.g[u]; gv = self.g[v]
        gu.append([v, cap, cost, len(gv)])
        gv.append([u, 0, -cost, len(gu)-1])
        return (u, len(gu)-1)

def solve_cache(slots, reads, track=False):
    T = len(queue_rows)
    costs = []
    for row in queue_rows:
        costs.append({'lights':row['lights'], 'pier':row['pier'], 'wall':row['wall'], 'sign':row['sign']})
    demand_sizes = [len(batch_pages[t]) for t in range(T)]
    # basic feasibility
    cap = [slots[t] - demand_sizes[t] for t in range(T)]
    if any(c < 0 for c in cap):
        return (None, None) if track else None
    if any(reads[t] < 0 for t in range(T)):
        return (None, None) if track else None
    K = max(1, max(cap))

    # occurrences and edges
    # occ already maps (reel,page)->sorted batch list
    zero_reuse_at = [0]*T
    zero_savings = 0
    # list positive edges: (a,b,reel,page)
    pos_edges = []
    end_edge_count = [0]*T
    baseline = 0
    for t in range(T):
        for (reel,p) in batch_pages[t]:
            baseline += costs[t][reel]
    for (reel,p), times in occ.items():
        for a,b in zip(times, times[1:]):
            if b == a+1:
                zero_reuse_at[b] += 1
                zero_savings += costs[b][reel]
            else:
                pos_edges.append((a,b,reel,p))
                end_edge_count[b] += 1

    req = [max(0, demand_sizes[t] - reads[t] - zero_reuse_at[t]) for t in range(T)]
    if any(req[t] > end_edge_count[t] for t in range(T)):
        return (None, None) if track else None

    # node ids
    # timeline 0..T
    # aux end_b = T+1+b for b=0..T-1
    def aux(b): return T+1+b
    V0 = (T+1) + T
    SS = V0
    TT = V0+1
    V = V0+2
    mcf = MCF(); mcf.add_nodes(V)

    # We will collect lower bounds and demands
    d = [0]*V0
    d[0] = -K
    d[T] = K
    lower_cost_const = 0
    # function to add orig edge with lower/upper and update d from lower
    def add_lb_edge(u, v, lower, upper, cost):
        nonlocal lower_cost_const
        if lower > upper:
            raise RuntimeError('bad lb')
        if upper > lower:
            mcf.add_edge(u, v, upper-lower, cost)
        lower_cost_const += lower*cost
        d[u] += lower
        d[v] -= lower

    # timeline edges: cut k = gap batch k
    for k in range(T):
        Lk = max(0, K - cap[k])
        add_lb_edge(k, k+1, Lk, K, 0)

    # end_b -> node b with lower req[b], upper end_edge_count[b]
    for b in range(T):
        add_lb_edge(aux(b), b, req[b], end_edge_count[b], 0)

    # interval edges with reference
    edge_refs = []
    for (a,b,reel,p) in pos_edges:
        ref = mcf.add_edge(a+1, aux(b), 1, -costs[b][reel])
        if track:
            edge_refs.append((ref, a, b, reel, p))

    # lower transform: dprime[v] = d[v] - (sum_in l - sum_out l)
    # We updated d as original demand minus lower net? Let's see:
    # Initially d = required net in-out for x.
    # For x=l+y: in_x-out_x = (in_l-out_l)+(in_y-out_y)=d
    # => in_y-out_y = d - (in_l-out_l).
    # Our updates d[u]-=l, d[v]+=l produce Lnet? At tail subtract l, head add l, so d becomes d - Lnet. Good.
    supply_total = 0
    for v in range(V0):
        if d[v] < 0:
            cap_ss = -d[v]
            mcf.add_edge(SS, v, cap_ss, 0)
            supply_total += cap_ss
        elif d[v] > 0:
            mcf.add_edge(v, TT, d[v], 0)

    # Bellman-Ford feasible potentials from virtual source (all 0 initial)
    pot = [0]*V
    # relax all residual edges V-1 times
    for _ in range(V-1):
        changed = False
        for u in range(V):
            pu = pot[u]
            for e in mcf.g[u]:
                if e[1] > 0:
                    v = e[0]; nd = pu + e[2]
                    if nd < pot[v]:
                        pot[v] = nd
                        changed = True
        if not changed:
            break

    total_flow = 0
    total_cost = 0
    INF = 10**18
    while total_flow < supply_total:
        dist = [INF]*V
        pv = [-1]*V
        pe = [-1]*V
        dist[SS] = 0
        pq = [(0, SS)]
        while pq:
            du, u = heapq.heappop(pq)
            if du != dist[u]:
                continue
            gu = mcf.g[u]
            pu = pot[u]
            for idx, e in enumerate(gu):
                if e[1] > 0:
                    v = e[0]
                    rc = e[2] + pu - pot[v]
                    nd = du + rc
                    if nd < dist[v]:
                        dist[v] = nd
                        pv[v] = u
                        pe[v] = idx
                        heapq.heappush(pq, (nd, v))
        if dist[TT] == INF:
            return (None, None) if track else None
        for v in range(V):
            if dist[v] < INF:
                pot[v] += dist[v]
        aug = supply_total - total_flow
        v = TT
        path_cost = 0
        while v != SS:
            u = pv[v]
            if u < 0:
                return (None, None) if track else None
            e = mcf.g[u][pe[v]]
            if e[1] < aug:
                aug = e[1]
            path_cost += e[2]
            v = u
        v = TT
        while v != SS:
            u = pv[v]
            e = mcf.g[u][pe[v]]
            e[1] -= aug
            rev = mcf.g[v][e[3]]
            rev[1] += aug
            v = u
        total_flow += aug
        total_cost += aug * path_cost

    opt_cost = baseline - zero_savings + lower_cost_const + total_cost
    if not track:
        return opt_cost

    # determine reuse lists
    selected = set()
    for ref, a, b, reel, p in edge_refs:
        u, idx = ref
        e = mcf.g[u][idx]
        # initial cap was 1; if residual forward cap is 0 (flow 1) selected
        if e[1] == 0:
            selected.add((a,b,reel,p))
    reuse = []
    for t in range(T):
        lst = []
        for (reel,p) in sorted(batch_pages[t]):
            times = occ[(reel,p)]
            # find index of t in times
            # occurrence at t is demanded; previous occurrence if any
            # build previous map maybe precompute
            pass
        reuse.append(lst)
    # easier precompute prev occurrence
    prev_occ = {}
    for (reel,p), times in occ.items():
        for a,b in zip(times, times[1:]):
            prev_occ[(reel,p,b)] = a
    for t in range(T):
        lst = []
        for (reel,p) in batch_pages[t]:
            a = prev_occ.get((reel,p,t))
            if a is None:
                continue
            if t == a+1:
                lst.append([reel,p])
            elif (a,t,reel,p) in selected:
                lst.append([reel,p])
        reuse[t] = sorted(lst)
    return opt_cost, reuse

# quick check original
orig_cost, orig_reuse = solve_cache([r['slots'] for r in queue_rows], [r['reads'] for r in queue_rows], track=True)
print('orig cache cost', orig_cost)
# verify reuse lists
for t in range(T):
    assert len(orig_reuse[t]) == len({tuple(x) for x in orig_reuse[t]})
    assert all(tuple(x) in batch_pages[t] for x in orig_reuse[t])
    # compute cold count
    cold = len(batch_pages[t]) - len(orig_reuse[t])
    assert cold <= queue_rows[t]['reads'], (t,cold,queue_rows[t]['reads'])
    # slots occupancy: demanded + retained extras
    # extras: pages with prev<t<next and next reused
    # derive from selected reuse occurrence at next?
# Let's just check by reconstructing cost
calc_cost = 0
occupied = set()
# Simulate per page occurrence
# determine for each page demand t whether reused from prev
reuse_sets = [set(map(tuple, r)) for r in orig_reuse]
# For each page times, each interval between consecutive demands occupies gap batches if reused at b
for (reel,p), times in occ.items():
    for a,b in zip(times, times[1:]):
        if (reel,p) in reuse_sets[b]:
            # occupies a..b plus gap
            pass
# occupancy per batch = demand plus gap retained edges
occ_count = [len(batch_pages[t]) for t in range(T)]
for (reel,p), times in occ.items():
    for a,b in zip(times, times[1:]):
        if (reel,p) in reuse_sets[b]:
            for g in range(a+1,b):
                occ_count[g]+=1
for t in range(T):
    assert occ_count[t] <= queue_rows[t]['slots'], (t,occ_count[t],queue_rows[t]['slots'])
# cold cost
for t in range(T):
    for (reel,p) in batch_pages[t]:
        if (reel,p) not in reuse_sets[t]:
            # cold
            calc_cost += queue_rows[t][reel]
print('verified calc cost', calc_cost, 'matches', calc_cost==orig_cost)

reduced = []
for idx in range(T):
    sl = [r['slots'] for r in queue_rows]
    rd = [r['reads'] for r in queue_rows]
    sl[idx] -= queue_rows[idx]['lose_slots']
    rd[idx] -= queue_rows[idx]['lose_reads']
    val = solve_cache(sl, rd, track=False)
    reduced.append(val)
print('reduced', reduced)

cache_out = {'reuse': orig_reuse, 'cost': int(orig_cost), 'reduced': [None if x is None else int(x) for x in reduced]}
with open(os.path.join(OUT, 'cache.json'), 'w', encoding='utf-8') as f:
    json.dump(cache_out, f, ensure_ascii=False, separators=(',', ':'))
print('wrote cache.json')
