import { cells } from './cells.mjs'
import { pad } from './width.mjs'

// Template rows use [key, reader, min width]. All registered reader names
// are supported, including the ones provided by the standard library.
export function formatSlip(template, source) {
  const values = cells(template, source)
  return values.map(([text,width]) => pad(text,width)).join('|')
}
