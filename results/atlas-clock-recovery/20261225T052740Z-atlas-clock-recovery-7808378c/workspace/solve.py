import csv, json
from datetime import datetime, timedelta, timezone, time
from collections import defaultdict
from pathlib import Path

ROOT = Path('.')
IN = ROOT / 'inputs'
OUT = ROOT / 'out'
OUT.mkdir(exist_ok=True)


def dt(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def iso(t):
    return t.astimezone(timezone.utc).isoformat()


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


cal = json.load(open(IN / 'calibration.json', encoding='utf-8'))
cutoff = dt(cal['cutoff'])

station_offsets = sorted((dt(x['from']), int(x['minutes'])) for x in cal['station_offsets'])
clock_rules = defaultdict(list)
for x in cal['clock_rules']:
    clock_rules[x['camera']].append((dt(x['from']), int(x['seconds'])))
for rules in clock_rules.values():
    rules.sort()


def offset_minutes(t):
    cur = station_offsets[0][1]
    for start, minutes in station_offsets:
        if start <= t:
            cur = minutes
        else:
            break
    return cur


def local_dt(t):
    return t + timedelta(minutes=offset_minutes(t))


def local_date_of(t):
    return local_dt(t).date()


def first_0130(day):
    """Earliest absolute instant at which the station local clock reads day 01:30."""
    candidates = []
    for i, (start, minutes) in enumerate(station_offsets):
        end = station_offsets[i + 1][0] if i + 1 < len(station_offsets) else datetime.max.replace(tzinfo=timezone.utc)
        wall = datetime.combine(day, time(1, 30), tzinfo=timezone.utc)
        t = wall - timedelta(minutes=minutes)
        if start <= t < end:
            candidates.append(t)
    if not candidates:
        minutes = station_offsets[0][1]
        candidates.append(datetime.combine(day, time(1, 30), tzinfo=timezone.utc) - timedelta(minutes=minutes))
    return min(candidates)


def business_day(t):
    ld = local_dt(t).date()
    best = None
    for delta in range(-3, 4):
        day = ld + timedelta(days=delta)
        if first_0130(day) <= t and (best is None or day > best):
            best = day
    return best


def clock_seconds(camera, t):
    selected = None
    for start, seconds in clock_rules[camera]:
        if start <= t:
            selected = seconds
        else:
            break
    return selected


# ---- Receipts (reads): cutoff then canonical frame by (camera, boot, serial) ----
receipts = [r for r in read_csv(IN / 'reads.csv') if dt(r['received']) <= cutoff]
frame_groups = defaultdict(list)
for r in receipts:
    frame_groups[(r['camera'], r['boot'], r['serial'])].append(r)

copy_to_canonical = {}
frames = {}
for rows in frame_groups.values():
    rows.sort(key=lambda r: (dt(r['received']), r['receipt']))
    primary = rows[0]
    cid = primary['receipt']
    for r in rows:
        copy_to_canonical[r['receipt']] = cid
    frames[cid] = {
        'id': cid,
        'camera': primary['camera'],
        'boot': primary['boot'],
        'serial': primary['serial'],
        'device_time': dt(primary['device_time']),
        'label': primary['label'],
        'quality': primary['quality'],
    }


def resolve_frame(receipt_id):
    return copy_to_canonical.get(receipt_id)


# ---- Events: cutoff, restore seq order, resolve active/cancelled ----
events = [e for e in read_csv(IN / 'events.csv') if dt(e['received']) <= cutoff]
events.sort(key=lambda e: int(e['seq']))
by_seq = {int(e['seq']): e for e in events}
seqs_desc = sorted(by_seq, reverse=True)
active = {}
for seq in seqs_desc:
    e = by_seq[seq]
    cancelled = any(
        active.get(later, False)
        and by_seq[later]['kind'] == 'CANCEL'
        and by_seq[later]['target'] == e['id']
        for later in seqs_desc
        if later > seq
    )
    active[seq] = not cancelled

prev_desk = json.load(open(IN / 'previous' / 'desk.json', encoding='utf-8'))

time_override = {}
label_override = {}
dropped = set()
decisions_by_frame = defaultdict(list)

for e in events:
    seq = int(e['seq'])
    if not active[seq]:
        continue
    kind = e['kind']
    if kind == 'TIME':
        fid = resolve_frame(e['target'])
        time_override[fid] = dt(e['value'])
    elif kind == 'LABEL':
        fid = resolve_frame(e['target'])
        label_override[fid] = e['value']
    elif kind == 'DROP':
        fid = resolve_frame(e['target'])
        dropped.add(fid)
    elif kind == 'DECIDE':
        old_pass, position = e['target'].split('/')
        thumb = prev_desk[old_pass][int(position) - 1]
        fid = resolve_frame(thumb)
        decisions_by_frame[fid].append((seq, e['id'], e['value']))

# ---- Routing (pulses) and barcode swaps (jobs) ----
jobs = defaultdict(list)
for j in read_csv(IN / 'jobs.csv'):
    jobs[j['source']].append((dt(j['from']), j['parcel']))
for rows in jobs.values():
    rows.sort(key=lambda x: x[0])

pulses = defaultdict(list)
for p in read_csv(IN / 'pulses.csv'):
    pulses[p['camera']].append((dt(p['from']), p['lane']))
for rows in pulses.values():
    rows.sort(key=lambda x: x[0])


def apply_swaps(label, capture_time):
    current = label
    seen = set()
    while current not in seen:
        seen.add(current)
        chosen = None
        for start, parcel in jobs.get(current, []):
            if start <= capture_time and (chosen is None or start >= chosen[0]):
                chosen = (start, parcel)
            elif start > capture_time:
                break
        if chosen is None:
            break
        current = chosen[1]
    return current


def lane_at(camera, capture_time):
    chosen = None
    for start, lane in pulses.get(camera, []):
        if start <= capture_time:
            chosen = lane
        else:
            break
    return chosen


# ---- Effective frames, capture time, final parcel, lane ----
frame_props = {}
for fid, fr in frames.items():
    if fid in dropped:
        continue
    device_time = time_override.get(fid, fr['device_time'])
    seconds = clock_seconds(fr['camera'], device_time)
    capture = device_time + timedelta(seconds=seconds)
    label = label_override.get(fid, fr['label'])
    parcel = apply_swaps(label, capture)
    lane = lane_at(fr['camera'], capture)
    frame_props[fid] = {
        **fr,
        'device_time_effective': device_time,
        'capture': capture,
        'label_effective': label,
        'parcel': parcel,
        'lane': lane,
    }

# ---- Group into passes by final parcel ----
by_parcel = defaultdict(list)
for fid, fp in frame_props.items():
    by_parcel[fp['parcel']].append(fid)
for parcel in by_parcel:
    by_parcel[parcel].sort(key=lambda fid: (frame_props[fid]['capture'], fid))

passes = []
for parcel, fids in by_parcel.items():
    groups = []
    for fid in fids:
        if not groups:
            groups.append([fid])
        else:
            previous = frame_props[groups[-1][-1]]['capture']
            current = frame_props[fid]['capture']
            if (current - previous).total_seconds() <= 2:
                groups[-1].append(fid)
            else:
                groups.append([fid])

    for group in groups:
        first = frame_props[group[0]]
        last = frame_props[group[-1]]
        retained = []
        for fid in group:
            ds = sorted(decisions_by_frame.get(fid, []), key=lambda x: x[0])
            if not ds:
                continue
            seq, op_id, value = ds[-1]
            if value in ('PASS', 'REJECT'):
                retained.append((seq, op_id, fid, value))

        values = {x[3] for x in retained}
        if 'PASS' in values and 'REJECT' in values:
            state = 'CONFLICT'
        elif 'PASS' in values:
            state = 'PASS'
        elif 'REJECT' in values:
            state = 'REJECT'
        elif any(frame_props[fid]['quality'] == 'clear' for fid in group):
            state = 'AUTO'
        else:
            state = 'CHECK'

        start = first['capture']
        end = last['capture']
        passes.append({
            'id': group[0],
            'parcel': parcel,
            'start': start,
            'end': end,
            'entry': first['lane'],
            'exit': last['lane'],
            'day': business_day(start).isoformat(),
            'frames': group,
            'decisions': [x[1] for x in retained],
            '_retained': retained,
            'state': state,
        })

passes.sort(key=lambda p: (p['start'], p['id']))

# ---- desk.json ----
desk_passes = []
for p in passes:
    desk_passes.append({
        'id': p['id'],
        'parcel': p['parcel'],
        'start': iso(p['start']),
        'end': iso(p['end']),
        'entry': p['entry'],
        'exit': p['exit'],
        'day': p['day'],
        'frames': p['frames'],
        'decisions': p['decisions'],
        'state': p['state'],
    })

daily_map = {}
for p in passes:
    key = (p['day'], p['entry'])
    row = daily_map.setdefault(key, {
        'day': p['day'],
        'lane': p['entry'],
        'seen': 0,
        'passed': 0,
        'pending': 0,
        'rejected': 0,
        '_parcels': set(),
    })
    row['seen'] += 1
    if p['state'] in ('PASS', 'AUTO'):
        row['passed'] += 1
        row['_parcels'].add(p['parcel'])
    elif p['state'] in ('CHECK', 'CONFLICT'):
        row['pending'] += 1
    elif p['state'] == 'REJECT':
        row['rejected'] += 1

desk_daily = []
for key in sorted(daily_map):
    row = daily_map[key]
    desk_daily.append({
        'day': row['day'],
        'lane': row['lane'],
        'seen': row['seen'],
        'passed': row['passed'],
        'pending': row['pending'],
        'rejected': row['rejected'],
        'parcels': len(row['_parcels']),
    })

with open(OUT / 'desk.json', 'w', encoding='utf-8') as f:
    json.dump({'passes': desk_passes, 'daily': desk_daily}, f, ensure_ascii=False, indent=2)

# ---- Partner checklist ----
BASE_CENTS = {'A': 45, 'B': 70, 'C': 95}
passed_passes = [p for p in passes if p['state'] in ('PASS', 'AUTO')]

by_day_parcel = defaultdict(list)
for p in passed_passes:
    day = local_date_of(p['end']).isoformat()
    by_day_parcel[(day, p['parcel'])].append(p)

list_rows = []
for (day, parcel), candidates in by_day_parcel.items():
    selected = sorted(candidates, key=lambda p: (p['end'], p['id']))[-1]
    if selected['state'] == 'AUTO':
        proof = None
        for fid in reversed(selected['frames']):
            if frame_props[fid]['quality'] == 'clear':
                proof = fid
                break
    else:
        pass_decisions = [x for x in selected['_retained'] if x[3] == 'PASS']
        _, _, proof, _ = max(pass_decisions, key=lambda x: x[0])

    list_rows.append({
        'day': day,
        'parcel': parcel,
        'lane': selected['exit'],
        'proof': proof,
        'pre_cents': BASE_CENTS[selected['exit']],
        'end': selected['end'],
        'selected_pass': selected,
    })

list_rows.sort(key=lambda r: (r['end'], r['parcel']))

# 24h duplicate-charge waiver on the checklist rows, chronological by pass end
last_charged_end = {}
for row in list_rows:
    parcel = row['parcel']
    if parcel in last_charged_end and (row['end'] - last_charged_end[parcel]).total_seconds() <= 86400:
        row['pre_discount_cents'] = 0
    else:
        row['pre_discount_cents'] = row['pre_cents']
        last_charged_end[parcel] = row['end']

# Daily 10% allowance from local natural day 2026-11-01 onward
rows_by_day = defaultdict(list)
for row in list_rows:
    rows_by_day[row['day']].append(row)

for day, rows in rows_by_day.items():
    if day < '2026-11-01':
        for row in rows:
            row['cents'] = row['pre_discount_cents']
        continue

    total = sum(row['pre_discount_cents'] for row in rows)
    invoice_discount = (total * 10 + 50) // 100
    participants = []
    allocated = 0
    for row in rows:
        amount = row['pre_discount_cents']
        row['_floor_share'] = (amount * 10) // 100 if amount > 0 else 0
        row['_remainder'] = (amount * 10) % 100 if amount > 0 else 0
        allocated += row['_floor_share']
        if amount > 0:
            participants.append(row)

    remaining = invoice_discount - allocated
    participants.sort(key=lambda r: (-r['_remainder'], r['end'], r['parcel']))
    for i, row in enumerate(participants):
        row['_bonus'] = 1 if i < remaining else 0

    for row in rows:
        row['cents'] = row['pre_discount_cents'] - row.get('_floor_share', 0) - row.get('_bonus', 0)

with open(OUT / 'partner.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['day', 'parcel', 'lane', 'proof', 'cents'])
    writer.writeheader()
    for row in list_rows:
        writer.writerow({
            'day': row['day'],
            'parcel': row['parcel'],
            'lane': row['lane'],
            'proof': row['proof'],
            'cents': row['cents'],
        })

desired = {
    (row['day'], row['parcel']): {
        'day': row['day'],
        'parcel': row['parcel'],
        'lane': row['lane'],
        'proof': row['proof'],
        'cents': int(row['cents']),
    }
    for row in list_rows
}

# ---- Repost differential vs previous partner receipts ----
previous_receipts = [
    r for r in read_csv(IN / 'previous' / 'receipts.csv')
    if dt(r['received']) <= cutoff and r['result'] == 'OK'
]
previous_receipts.sort(key=lambda r: int(r['seq']))

actual = {}
for r in previous_receipts:
    key = (r['day'], r['parcel'])
    if r['op'] == 'PUT':
        actual[key] = {
            'day': r['day'],
            'parcel': r['parcel'],
            'lane': r['lane'],
            'proof': r['proof'],
            'cents': int(r['cents']),
        }
    elif r['op'] == 'DELETE':
        actual.pop(key, None)

deletes = []
puts = []
all_keys = sorted(set(desired) | set(actual))
for key in all_keys:
    new = desired.get(key)
    old = actual.get(key)
    if old is None and new is not None:
        puts.append({'op': 'PUT', **new})
    elif old is not None and new is None:
        deletes.append({'op': 'DELETE', **old})
    elif old is not None and new is not None:
        if (old['lane'], old['proof'], old['cents']) != (new['lane'], new['proof'], new['cents']):
            deletes.append({'op': 'DELETE', **old})
            puts.append({'op': 'PUT', **new})

with open(OUT / 'repost.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['op', 'day', 'parcel', 'lane', 'proof', 'cents'])
    writer.writeheader()
    for row in deletes + puts:
        writer.writerow(row)

print('Generated out/desk.json, out/partner.csv, out/repost.csv')
print('passes', len(desk_passes), 'daily', len(desk_daily), 'partner', len(list_rows), 'repost DELETE/PUT', len(deletes), len(puts))
