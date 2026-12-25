import { positive } from './validate.mjs'

export function snapPath(path, step=10, offset=0) {
  positive(step)
  for (const point of path.points) {
    point.x = offset + step * Math.round((point.x - offset) / step)
    point.y = offset + step * Math.round((point.y - offset) / step)
  }
  return path
}
