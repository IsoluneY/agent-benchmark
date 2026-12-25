import csv, collections

st = {int(r['id']): int(r['lamp']) for r in csv.DictReader(open('inputs/states.csv'))}
arc = list(csv.DictReader(open('inputs/archive.csv')))
print(collections.Counter(len(r['keys']) for r in arc))
print('single:', [(r['start'], r['keys'], r['lamp']) for r in arc if len(r['keys']) == 1])
print('start counts', collections.Counter(int(r['start']) for r in arc))
print('lamp classes', {l: [s for s in st if st[s] == l] for l in sorted(set(st.values()))})
# print rows grouped start
for s in range(16):
    rows = [(r['keys'], int(r['lamp'])) for r in arc if int(r['start']) == s]
    print(s, len(rows), rows[:20])
