import { lineup, claim } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const actions = lineup(desk, cue)
  return value => {
    const results = []
    for (const row of actions) {
      if (!claim(desk, row)) continue
      results.push(row.handler(value, cue))
    }
    return results
  }
}
