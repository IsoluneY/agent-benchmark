function integer(n, min, label) {
  if (!Number.isSafeInteger(n) || n < min || n > 1000) throw new RangeError(label)
  return n
}

export function spacing({scale = 1, gap = 0}) {
  return [integer(scale, 1, 'scale'), integer(gap, 0, 'gap')]
}

export function pad(value, fallback) {
  return integer(value === undefined ? fallback : value, 0, 'pad')
}
