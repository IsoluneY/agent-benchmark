import { CueDesk } from '../desk/live.mjs'
import { settings } from '../desk/roster.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const entry of settings(desk)) {
    copy.on(entry.cue, entry.handler, { rank: entry.rank, once: entry.once })
  }
  return copy
}
