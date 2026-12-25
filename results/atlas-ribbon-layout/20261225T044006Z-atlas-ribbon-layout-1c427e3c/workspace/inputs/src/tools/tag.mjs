import {spacing, pad} from '../fonts/style.mjs'
import {offsetList} from '../fonts/metrics.mjs'

export function measureTag(text, style = {}) {
  const [scale, gap] = spacing(style)
  const lead = pad(style.pad, 1) + 2
  const stops = offsetList(text, scale, gap, lead)
  return [(stops.at(-1) ?? lead) + lead - 2, stops]
}

export function outlineTag(text, style = {}) {
  const [length] = measureTag(text, style)
  const rise = (style.scale ?? 1) + 2
  const mid = Math.floor(rise / 2)
  return [[0, mid], [2, 0], [length, 0], [length, rise], [2, rise]]
}
