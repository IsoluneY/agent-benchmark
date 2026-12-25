import { open, book, lineup, claim } from './roster.mjs'

export class CueDesk {
  constructor() {
    open(this)
  }

  on(cue, handler, { rank = 0, once = false } = {}) {
    if (typeof cue !== 'string' || !cue) throw new TypeError('cue')
    if (typeof handler !== 'function') throw new TypeError('handler')
    if (!Number.isSafeInteger(rank)) throw new RangeError('rank')
    const row = { cue, handler, rank, once: once === true, spent: false }
    const current = book(this)
    current.add(row)
    return () => current.delete(row)
  }

  clear() {
    const current = book(this)
    const count = current.size
    current.clear()
    return count
  }

  entries() {
    return Array.from(book(this), row => ({ ...row }))
  }

  send(cue, value) {
    const results = []
    for (const row of lineup(this, cue)) {
      if (!claim(this, row)) continue
      results.push(row.handler(value, cue))
    }
    return results
  }
}
