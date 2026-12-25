import { lineup, perform } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const rows = lineup(desk, cue)
  return value => perform(desk, rows, value, cue)
}
