const books = new WeakMap()
const rows = new WeakMap()

export function open(desk) {
  books.set(desk, new Set())
}

export function book(desk) {
  return books.get(desk)
}

export function makeRow(cue, handler, rank, once) {
  const row = { cue, handler, rank }
  rows.set(row, { once, used: false })
  return row
}

export function claim(desk, row) {
  const state = rows.get(row)
  if (!state.once) return true
  if (state.used) return false
  state.used = true
  book(desk).delete(row)
  return true
}

export function settings(desk) {
  return Array.from(book(desk), row => {
    const { once } = rows.get(row)
    return { cue: row.cue, handler: row.handler, rank: row.rank, once }
  })
}

export function lineup(desk, cue) {
  if (typeof cue !== 'string' || !cue || cue === '*') throw new TypeError('cue')
  return [...book(desk)]
    .filter(row => row.cue === cue || row.cue === '*')
    .sort((a, b) => b.rank - a.rank)
}
