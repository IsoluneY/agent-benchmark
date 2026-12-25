const books = new WeakMap()

export function open(desk) {
  books.set(desk, new Set())
}

export function book(desk) {
  return books.get(desk)
}

export function lineup(desk, cue) {
  if (typeof cue !== 'string' || !cue || cue === '*') throw new TypeError('cue')
  return [...book(desk)]
    .filter(row => row.cue === cue || row.cue === '*')
    .sort((a, b) => b.rank - a.rank)
}

export function records(desk) {
  return [...book(desk)]
}

export function perform(desk, rows, value, cue) {
  const results = []
  for (const row of rows) {
    if (row.once) {
      if (row.used) continue
      row.used = true
      book(desk).delete(row)
    }
    const { handler } = row
    results.push(handler(value, cue))
  }
  return results
}
