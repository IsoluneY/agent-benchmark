import { open, book, lineup, enrol, perform } from './roster.mjs'

export class CueDesk {
  constructor() {
    open(this)
  }

  on(cue, handler, { rank = 0, once = false } = {}) {
    if (typeof cue !== 'string' || !cue) throw new TypeError('cue')
    if (typeof handler !== 'function') throw new TypeError('handler')
    if (!Number.isSafeInteger(rank)) throw new RangeError('rank')
    const row = enrol(this, cue, handler, rank, once === true)
    const current = book(this)
    return () => current.delete(row)
  }

  clear() {
    const current = book(this)
    const count = current.size
    current.clear()
    return count
  }

  entries() {
    return Array.from(book(this), row => ({
      cue: row.cue,
      handler: row.handler,
      rank: row.rank
    }))
  }

  send(cue, value) {
    return perform(lineup(this, cue), cue, value)
  }
}
