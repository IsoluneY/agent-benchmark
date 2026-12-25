import { CueDesk } from '../desk/live.mjs'
import { roster } from '../desk/roster.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const row of roster(desk)) {
    copy.on(row.cue, row.handler, { rank: row.rank, once: row.once })
  }
  return copy
}