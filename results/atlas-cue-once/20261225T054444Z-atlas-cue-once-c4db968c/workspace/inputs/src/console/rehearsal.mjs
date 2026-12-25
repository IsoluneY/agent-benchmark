import { CueDesk } from '../desk/live.mjs'
import { copySettings } from '../desk/roster.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const entry of copySettings(desk)) {
    copy.on(entry.cue, entry.handler, entry)
  }
  return copy
}
