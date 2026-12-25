import { lineup } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const actions = lineup(desk, cue).map(row => row.handler)
  return value => actions.map(run => run(value, cue))
}
