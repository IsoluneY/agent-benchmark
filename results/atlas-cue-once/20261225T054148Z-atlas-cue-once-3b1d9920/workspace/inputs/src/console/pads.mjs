import { lineup, dispatch } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const rows = lineup(desk, cue)
  return value => dispatch(desk, rows, cue, value)
}
