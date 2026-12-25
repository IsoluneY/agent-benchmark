import { open, book, lineup } from './roster.mjs'

export class CueDesk {
  constructor() {
    open(this)
  }

  on(cue, handler, { rank = 0 } = {}) {
    if (typeof cue !== 'string' || !cue) throw new TypeError('cue')
    if (typeof handler !== 'function') throw new TypeError('handler')
    if (!Number.isSafeInteger(rank)) throw new RangeError('rank')
    const row = { cue, handler, rank }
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
    return lineup(this, cue).map(({ handler }) => handler(value, cue))
  }
}
