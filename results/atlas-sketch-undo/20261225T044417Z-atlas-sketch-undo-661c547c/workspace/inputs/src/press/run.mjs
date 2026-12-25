import { resolve } from './table.mjs'
import { emit } from './stream.mjs'

// The plotter receives a list of [uppercase verb, numeric arguments].
export function plot(path,ticket) {
  let page = {points:path.points.map(({x,y})=>({x,y}))}
  for (const [key,params] of ticket) {
    const visit=resolve(key)
    const next=visit(page,...params)
    if (next) page=next
  }
  return emit(page)
}
