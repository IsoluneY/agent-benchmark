import { open, book, lineup, perform } from './roster.mjs'

export class CueDesk {
  constructor() {
    open(this)
  }

  on(cue, handler, { rank = 0, once = false } = {}) {
    if (typeof cue !== 'string' || !cue) throw new TypeError('cue')
    if (typeof handler !== 'function') throw new TypeError('handler')
    if (!Number.isSafeInteger(rank)) throw new RangeError('rank')
    const row = { cue, handler, rank, once: Boolean(once), used: false }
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
    return Array.from(book(this), ({ cue, handler, rank }) => ({ cue, handler, rank }))
  }

  send(cue, value) {
    return perform(this, lineup(this, cue), value, cue)
  }
}
