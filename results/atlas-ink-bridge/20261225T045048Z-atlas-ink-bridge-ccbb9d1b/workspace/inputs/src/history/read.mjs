import {endpoint} from '../core/port.mjs'
import {parts} from './rows.mjs'

const convert = endpoint('load')

export function importPage(line) {
  const [ref,type,source] = parts(line)
  return {ref,type,value:convert(type,source)}
}

export function openBook(text) {
  return text.split(/\r?\n/).filter(s=>s && !s.startsWith('#')).map(importPage)
}
