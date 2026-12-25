import { CueDesk } from '../desk/live.mjs'

export function rehearse(desk) {
  const copy = new CueDesk()
  for (const entry of desk.entries()) {
    copy.on(entry.cue, entry.handler, entry)
  }
  return copy
}
