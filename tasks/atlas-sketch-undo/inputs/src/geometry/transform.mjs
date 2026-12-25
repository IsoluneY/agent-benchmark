import { positive } from './validate.mjs'
export function scalePath(p, factor) {
  positive(factor)
  for (const v of p.points) { v.x *= factor; v.y *= factor }
  return p
}

export function movePath(p, dx, dy) {
  for (const v of p.points) { v.x += dx; v.y += dy }
  return p
}

export function flipPath(p, axis) {
  for (const v of p.points) v.x = 2 * axis - v.x
  return p
}
