import {measureRibbon} from '../tools/ribbon.mjs'
import {justify} from '../fonts/bounds.mjs'

export function preview(text, frame, style = {}) {
  const [width, stops] = measureRibbon(text, style)
  const left = justify(Math.max(frame - width, 0), style.align ?? 'start')
  return {width, left, clipped: width > frame, marks: stops.map(x => x + left)}
}

export function locate(text, x, style = {}) {
  const [, stops] = measureRibbon(text, style)
  const pos = stops.findIndex(end => end > x)
  return pos === -1 ? stops.length : pos
}
