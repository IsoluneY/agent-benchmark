import {endpoint} from '../core/port.mjs'
import {row} from './rows.mjs'

const convert = endpoint('save')

export function pageLine({ref,type,value}) {
  return row(ref,type,convert(type,value))
}

export function saveBook(entries) {
  return entries.map(pageLine).join('\n')
}
