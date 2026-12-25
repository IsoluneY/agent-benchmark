import { CueDesk } from '../desk/live.mjs'
import { records } from '../desk/roster.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const { cue, handler, rank, once } of records(desk)) {
    copy.on(cue, handler, { rank, once })
  }
  return copy
}
