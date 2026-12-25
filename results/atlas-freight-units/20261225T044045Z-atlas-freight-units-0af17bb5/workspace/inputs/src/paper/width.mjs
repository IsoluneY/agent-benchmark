export function pad(text, width) {
  if (!Number.isInteger(width) || width < 0) throw new RangeError('width')
  return text.padStart(width)
}
