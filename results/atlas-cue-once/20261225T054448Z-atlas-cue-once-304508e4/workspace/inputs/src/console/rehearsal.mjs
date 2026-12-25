import { CueDesk } from '../desk/live.mjs'
import { book } from '../desk/roster.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const row of book(desk)) {
    copy.on(row.cue, row.handler, { rank: row.rank, once: row.once })
  }
  return copy
}
