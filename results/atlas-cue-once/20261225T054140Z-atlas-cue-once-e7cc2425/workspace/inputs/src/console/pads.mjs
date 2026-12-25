import { lineup, perform } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const actions = lineup(desk, cue)
  return value => perform(actions, cue, value)
}
