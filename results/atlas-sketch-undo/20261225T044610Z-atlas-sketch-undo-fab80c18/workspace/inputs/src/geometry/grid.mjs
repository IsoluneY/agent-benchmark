import { positive } from './validate.mjs'

function cloneValue(value) {
  if (Array.isArray(value)) {
    const copy = new Array(value.length)
    for (let i = 0; i < value.length; i++) {
      if (i in value) copy[i] = cloneValue(value[i])
    }
    return copy
  }
  if (value !== null && typeof value === 'object') {
    const copy = {}
    for (const key of Object.keys(value)) {
      Object.defineProperty(copy, key, {
        value: cloneValue(value[key]),
        enumerable: true,
        writable: true,
        configurable: true,
      })
    }
    return copy
  }
  return value
}

export function snapPath(path, step=10, offset=0) {
  positive(step)
  const result = cloneValue(path)
  for (const point of result.points) {
    point.x = offset + step * Math.round((point.x - offset) / step)
    point.y = offset + step * Math.round((point.y - offset) / step)
  }
  return result
}
