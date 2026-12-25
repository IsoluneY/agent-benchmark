import { lookup } from './store.mjs'
import { snapPath, movePath } from '../geometry/index.mjs'

export function applyGrid(store,id,step,offset) {
  const original=lookup(store,id)
  const snapped=snapPath(original,step,offset)
  for (let i=0;i<original.points.length;i++) {
    original.points[i].x=snapped.points[i].x
    original.points[i].y=snapped.points[i].y
  }
  store.dirty.add(id)
  return original
}

export function drag(store,id,dx,dy) {
  const original=lookup(store,id)
  movePath(original,dx,dy)
  store.dirty.add(id)
  return original
}
