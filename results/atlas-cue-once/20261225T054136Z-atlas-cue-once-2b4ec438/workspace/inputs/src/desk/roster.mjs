const books = new WeakMap()

export function open(desk) {
  books.set(desk, new Set())
}

export function book(desk) {
  return books.get(desk)
}

export function rows(desk) {
  return [...book(desk)]
}

export function lineup(desk, cue) {
  if (typeof cue !== 'string' || !cue || cue === '*') throw new TypeError('cue')
  return rows(desk)
    .filter(row => row.cue === cue || row.cue === '*')
    .sort((a, b) => b.rank - a.rank)
}

export function claim(desk, row) {
  if (!row.once) return true
  if (row.spent) return false
  row.spent = true
  book(desk).delete(row)
  return true
}
