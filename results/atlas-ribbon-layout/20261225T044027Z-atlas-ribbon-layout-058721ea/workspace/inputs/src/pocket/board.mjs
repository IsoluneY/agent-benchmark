import * as kit from '../tools/index.mjs'
import {split} from './modes.mjs'

const panel = new Map(Object.entries(kit).map(([key, fn]) => [key.toUpperCase(), fn]))

export function stroke(code, input) {
  const [action, kind] = split(code)
  const name = action + kind.charAt(0).toUpperCase() + kind.slice(1)
  const result = panel.get(name.toUpperCase())(...input)
  if (action === 'measure' && kind === 'ribbon') return [result.width, result.stops]
  return result
}
