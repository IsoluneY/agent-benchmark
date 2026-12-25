export function color(text) {
  if (typeof text !== 'string') throw new TypeError('color')
  if (!/^[0-9a-f]{6}$/i.test(text)) throw new RangeError('rgb')
  return '#' + text.toUpperCase()
}

export function raw(value) {
  return color(value.slice(1)).slice(1)
}
