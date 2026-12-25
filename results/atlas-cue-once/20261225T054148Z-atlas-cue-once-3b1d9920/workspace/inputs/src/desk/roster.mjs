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

export function settings(desk) {
  return Array.from(book(desk), row => ({
    cue: row.cue,
    handler: row.handler,
    rank: row.rank,
    once: row.once
  }))
}

function claim(desk, row) {
  if (!row.once) return true
  if (row.done) return false
  row.done = true
  book(desk).delete(row)
  return true
}

export function dispatch(desk, rows, cue, value) {
  const results = []
  for (const row of rows) {
    if (!claim(desk, row)) continue
    results.push(row.handler(value, cue))
  }
  return results
}
