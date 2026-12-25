import {spacing, pad} from '../fonts/style.mjs'
import {offsetList} from '../fonts/metrics.mjs'
import {box} from '../fonts/bounds.mjs'

export function measurePlate(text, style = {}) {
  const [scale, gap] = spacing(style)
  const side = pad(style.pad, 2)
  const stops = offsetList(text, scale, gap, side)
  return [(stops.at(-1) ?? side) + side, stops]
}

export function outlinePlate(text, style = {}) {
  const [width] = measurePlate(text, style)
  return box(width, (style.scale ?? 1) + 2 * pad(style.pad, 2))
}
