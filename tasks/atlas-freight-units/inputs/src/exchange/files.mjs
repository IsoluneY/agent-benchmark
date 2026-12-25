import { arrange } from './columns.mjs'
import { parseRow } from './row.mjs'

// The first line supplies headers. Incomplete rows stay in the error list.
export function accept(layout, lines) {
  const columns = arrange(layout, lines[0])
  const accepted = [], rejected = []
  for (let i = 1; i < lines.length; i++) {
    try {
      accepted.push(parseRow(columns, lines[i]))
    } catch (error) {
      rejected.push({ line: i + 1, message: error.message })
    }
  }
  return { accepted, rejected }
}
