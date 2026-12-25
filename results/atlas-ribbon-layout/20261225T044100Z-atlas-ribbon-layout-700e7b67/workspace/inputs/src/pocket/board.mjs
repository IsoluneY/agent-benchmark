import * as kit from '../tools/index.mjs'
import {split} from './modes.mjs'

const panel = new Map(Object.entries(kit).map(([key, fn]) => [key.toUpperCase(), fn]))

export function stroke(code, input) {
  const name = split(code).join('').toUpperCase()
  return panel.get(name)(...input)
}
