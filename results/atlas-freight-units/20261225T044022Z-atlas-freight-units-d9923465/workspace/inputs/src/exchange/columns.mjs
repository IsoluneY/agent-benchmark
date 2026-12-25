import { translate } from './dictionary.mjs'

// A saved layout is an array of [column heading, codec name, record key] tuples.
// Each built-in read function contributes a codec under its lower-case suffix.
export function arrange(layout, headers) {
  return layout.map(([title, tag, key]) => {
    const pos = headers.indexOf(title)
    if (pos < 0) throw new Error('Missing column: ' + title)
    return { key, pos, decode: translate(tag) }
  })
}
