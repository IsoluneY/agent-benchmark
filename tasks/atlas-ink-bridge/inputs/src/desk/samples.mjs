import {loadFoil} from '../stock/colors.mjs'
import {contrast} from './contrast.mjs'

export function foilSample(code, ceiling = 100) {
  return loadFoil(code, ceiling)
}

export function compare(codes, background, ceiling = 100) {
  return codes.map(code => {
    const sample = foilSample(code,ceiling)
    return {sample, difference: contrast(sample.color,background)}
  })
}
