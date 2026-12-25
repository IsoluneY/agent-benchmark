import {color, raw} from './rgb.mjs'

export function loadMatte(text) {
  return {color: color(text), strength: 100, finish: 'matte'}
}

export function saveMatte(sample) {
  return raw(sample.color)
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
