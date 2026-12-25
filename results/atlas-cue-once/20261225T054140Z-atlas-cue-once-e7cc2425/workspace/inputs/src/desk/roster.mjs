const books = new WeakMap()

export function open(desk) {
  books.set(desk, new Set())
}

export function book(desk) {
  return books.get(desk)
}

export function enrol(desk, cue, handler, rank, once) {
  const current = book(desk)
  const row = { cue, handler, rank, once, spent: false, book: current }
  current.add(row)
  return row
}

export function records(desk) {
  return [...book(desk)]
}

export function lineup(desk, cue) {
  if (typeof cue !== 'string' || !cue || cue === '*') throw new TypeError('cue')
  return records(desk)
    .filter(row => row.cue === cue || row.cue === '*')
    .sort((a, b) => b.rank - a.rank)
}

export function perform(rows, cue, value) {
  const results = []
  for (const row of rows) {
    if (row.once) {
      if (row.spent) continue
      row.spent = true
      row.book.delete(row)
    }
    results.push(row.handler(value, cue))
  }
  return results
}
