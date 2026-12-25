"""Synthesize a winning station relay by solving minimum required credit per lock mask."""


def enumerate_keys(options, station):
    candidates = [(0, 0, "")]
    for ident, r in options.items():
        if station["host"] == ident:
            candidates = [(w, e, keys + "-") for w, e, keys in candidates]
            continue
        choices = [(j * int(r["weekday"]), j * int(r["weekend"]), key)
                   for j, key in enumerate(r["preferences"]) if key not in "svhq" + station["blocked"]]
        candidates = [(w + dw, e + de, keys + k) for w, e, keys in candidates
                      for dw, de, k in choices if k not in keys]
    return sorted((max(w, e), w + e, keys) for w, e, keys in candidates)


def network(stations, domains, bound):
    candidates = {s: [k for peak, _, k in values if peak <= bound] for s, values in domains.items()}
    edges = {}
    for source, names in candidates.items():
        for a in names:
            routes = edges[source, a] = {}
            for dest in stations[source]["to"]:
                choices = routes[dest] = []
                for b in candidates[dest]:
                    changes = sum(1 << i for i, (x, y) in enumerate(zip(a, b))
                                  if x != y and "-" not in (x, y))
                    if changes.bit_count() <= 3:
                        choices.append((b, changes))
    return edges


def win(domains, edges, peak):
    # need[(station,keys)][last change mask] is the least start credit for a safe continuation.
    need = {(s, k): {0: 0} for s, values in domains.items() for c, _, k in values if c <= peak}
    for vertex in need:
        for dest, choices in edges[vertex].items():
            for keys, mask in choices:
                if (dest, keys) in need:
                    need[dest, keys][mask] = 0

    def cost(station, keys, mask):
        # Pay before recharging. A 0-credit successor still requires the full immediate payment.
        minimum = need.get((station, keys), {}).get(mask, 6)
        return mask.bit_count() + max(0, minimum - 1)

    while True:
        previous = need
        updated = {}
        for vertex, locks in previous.items():
            good = dict(locks)
            for dest, choices in edges[vertex].items():
                moves = sorted((cost(dest, k, mask), mask) for k, mask in choices)
                for lock in list(good):
                    required = next((n for n, mask in moves if not lock & mask), 5)
                    if required > 4:
                        del good[lock]
                    else:
                        good[lock] = max(good[lock], required)
                if not good:
                    break
            if good:
                updated[vertex] = good
        need = updated
        if need == previous:
            break
    roots = [(total, k) for _, total, k in domains["desk"] if ("desk", k) in need]
    if not roots:
        return None

    queue = [("desk", min(roots)[1], 0)]
    labels = {queue[0]: "0"}
    result = {}
    for pos in queue:
        s, k, lock = pos
        routes = {}
        for dest, choices in edges[s, k].items():
            follow = next((dest, keys, mask) for keys, mask in choices
                          if not lock & mask and cost(dest, keys, mask) <= need[s, k][lock])
            if follow not in labels:
                labels[follow] = str(len(labels))
                queue.append(follow)
            routes[dest] = labels[follow]
        result[labels[pos]] = (s, k, routes)
    return result


def build(rows, slots, stations):
    fields = {s["code"] + "-" + field for s in slots if s["mode"] != "closed"
              for field in ("qty", "tour", "memo") if field != "tour" or s["mode"] != "self"}
    options = {r["slot"] + "-" + r["field"]: r for r in rows if r["slot"] + "-" + r["field"] in fields}
    domains = {s: enumerate_keys(options, station) for s, station in stations.items()}
    low = max(values[0][0] for values in domains.values()) - 1
    high = low + 16
    while True:
        edges = network(stations, domains, high)
        best = win(domains, edges, high)
        if best:
            break
        low, high = high, high + 16
    while high - low > 1:
        mid = (high + low) // 2
        solution = win(domains, edges, mid)
        if solution:
            best, high = solution, mid
        else:
            low = mid
    states = {}
    for label, (station, keys, routes) in best.items():
        mapping = {ident: key for ident, key in zip(options, keys) if key != "-"}
        states[label] = {"station": station, "bind": mapping, "to": routes}
    return {"start": "0", "states": states}
