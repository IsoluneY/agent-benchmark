import { lineup, claim } from '../desk/roster.mjs'

export function bindKey(desk, cue) {
  const rows = lineup(desk, cue)
  return value => {
    const results = []
    for (const row of rows) {
      if (!claim(desk, row)) continue
      const { handler } = row
      results.push(handler(value, cue))
    }
    return results
  }
}
