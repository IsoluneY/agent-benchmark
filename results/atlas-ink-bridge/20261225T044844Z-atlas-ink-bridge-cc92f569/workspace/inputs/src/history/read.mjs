import {endpoint} from '../core/port.mjs'
import {parts} from './rows.mjs'
import {loadFoil} from '../internal/foil.mjs'

const convert = endpoint('load')

export function importPage(line) {
  const [ref,type,source] = parts(line)
  const value = type === 'foil' ? loadFoil(source) : convert(type,source)
  return {ref,type,value}
}

export function openBook(text) {
  return text.split(/\r?\n/).filter(s=>s && !s.startsWith('#')).map(importPage)
}
