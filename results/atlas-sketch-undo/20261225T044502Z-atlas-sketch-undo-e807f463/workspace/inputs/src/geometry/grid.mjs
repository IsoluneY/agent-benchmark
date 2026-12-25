import { positive } from './validate.mjs'

function cloneJson(value) {
  if (value === null || typeof value !== 'object') return value
  if (Array.isArray(value)) {
    const copy = new Array(value.length)
    for (let i = 0; i < value.length; i++) {
      if (i in value) copy[i] = cloneJson(value[i])
    }
    return copy
  }
  const copy = {}
  for (const key of Object.keys(value)) {
    Object.defineProperty(copy, key, {
      value: cloneJson(value[key]),
      enumerable: true,
      writable: true,
      configurable: true,
    })
  }
  return copy
}

export function snapPath(path, step=10, offset=0) {
  positive(step)
  const copy = cloneJson(path)
  for (const point of copy.points) {
    point.x = offset + step * Math.round((point.x - offset) / step)
    point.y = offset + step * Math.round((point.y - offset) / step)
  }
  return copy
}