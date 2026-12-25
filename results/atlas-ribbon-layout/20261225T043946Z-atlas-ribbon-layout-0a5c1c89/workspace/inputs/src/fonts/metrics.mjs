export function emSize(char) {
  const value = char.codePointAt(0)
  if (value < 32) throw new RangeError('single line required')
  if (value >= 0x300 && value <= 0x36f) return 0
  return value <= 255 ? 1 : 2
}

export function offsetList(text, scale, gap, start) {
  if (typeof text !== 'string') throw new TypeError('text')
  let cursor = start
  const offsets = []
  for (const char of text) {
    if (offsets.length) cursor += gap
    cursor += scale * emSize(char)
    offsets.push(cursor)
  }
  return offsets
}
