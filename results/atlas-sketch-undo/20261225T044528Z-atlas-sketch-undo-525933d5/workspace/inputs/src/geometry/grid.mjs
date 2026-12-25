import { positive } from './validate.mjs'

function cloneValue(value) {
  if (Array.isArray(value)) return value.map(cloneValue)
  if (value !== null && typeof value === 'object') {
    const copy = {}
    for (const key of Object.keys(value)) {
      Object.defineProperty(copy, key, {
        value: cloneValue(value[key]),
        enumerable: true,
        configurable: true,
        writable: true,
      })
    }
    return copy
  }
  return value
}

export function snapPath(path, step=10, offset=0) {
  positive(step)
  const copy = cloneValue(path)
  for (const point of copy.points) {
    point.x = offset + step * Math.round((point.x - offset) / step)
    point.y = offset + step * Math.round((point.y - offset) / step)
  }
  return copy
}
