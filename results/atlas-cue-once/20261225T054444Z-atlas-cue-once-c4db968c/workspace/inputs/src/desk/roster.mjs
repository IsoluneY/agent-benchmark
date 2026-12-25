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

export function checklist(desk) {
  return [...book(desk)].map(({ cue, handler, rank }) => ({ cue, handler, rank }))
}

export function copySettings(desk) {
  return [...book(desk)].map(({ cue, handler, rank, once }) => ({
    cue,
    handler,
    rank,
    once,
  }))
}

export function perform(desk, rows, cue, value) {
  const current = book(desk)
  const results = []
  for (const row of rows) {
    if (row.once) {
      if (row.fired) continue
      row.fired = true
      current.delete(row)
    }
    results.push(row.handler(value, cue))
  }
  return results
}
