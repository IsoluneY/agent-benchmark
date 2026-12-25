import {color, raw} from './rgb.mjs'

export function loadMatte(text) {
  return {color: color(text), strength: 100, finish: 'matte'}
}

export function saveMatte(sample) {
  return raw(sample.color)
}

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

export function saveFoil(sample) {
  const letter = {gold:'g', silver:'s', copper:'c'}[sample.finish]
  if (!letter) throw new RangeError('finish')
  return raw(sample.color) + '@' + sample.strength + ':' + letter
}

export function loadPearl(text) {
  const [tone,bias] = text.split('/')
  if (!['warm','cool'].includes(bias)) throw new RangeError('bias')
  return {color: color(tone), strength: 80, finish: 'pearl', bias}
}

export function savePearl(sample) {
  return raw(sample.color) + '/' + sample.bias
}
