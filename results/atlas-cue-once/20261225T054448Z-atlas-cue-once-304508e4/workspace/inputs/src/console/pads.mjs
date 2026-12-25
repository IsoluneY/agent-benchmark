import { lineup, deliver } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const rows = lineup(desk, cue)
  return value => deliver(desk, rows, cue, value)
}
