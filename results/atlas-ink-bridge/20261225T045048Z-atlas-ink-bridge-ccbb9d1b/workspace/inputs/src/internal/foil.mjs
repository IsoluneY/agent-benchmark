import {color} from '../stock/rgb.mjs'

const finishes = {g:'gold', s:'silver', c:'copper'}
const foilCode = /^([a-fA-F0-9]{6})@(\d{1,3}):([gsc])$/

export function loadFoil(text, limit = 100) {
  if (typeof text !== 'string') throw new TypeError('sheet')
  const parts = foilCode.exec(text)
  if (!parts || Number(parts[2]) > 100) throw new RangeError('foil code')
  if (!Number.isInteger(limit) || limit < 0 || limit > 100) throw new RangeError('limit')
  return {
    color: color(parts[1]),
    strength: Math.min(Number(parts[2]),limit),
    finish: finishes[parts[3]]
  }
}
