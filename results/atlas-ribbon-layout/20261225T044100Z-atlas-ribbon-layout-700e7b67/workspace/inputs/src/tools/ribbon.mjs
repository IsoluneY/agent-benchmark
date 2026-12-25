import {spacing} from '../fonts/style.mjs'
import {offsetList} from '../fonts/metrics.mjs'
import {box} from '../fonts/bounds.mjs'

export function measureRibbon(text, style = {}) {
  const [scale, gap] = spacing(style)
  const stops = offsetList(text, scale, gap, 0)
  const width = stops.at(-1) ?? 0
  return {width, stops}
}

export function outlineRibbon(text, style = {}) {
  const {width} = measureRibbon(text, style)
  return box(width, style.scale ?? 1)
}
