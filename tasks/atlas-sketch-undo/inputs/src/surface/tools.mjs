import { lookup } from './store.mjs'
import { snapPath, movePath } from '../geometry/index.mjs'

export function applyGrid(store,id,step,offset) {
  const original=lookup(store,id)
  snapPath(original,step,offset)
  store.dirty.add(id)
  return original
}

export function drag(store,id,dx,dy) {
  const original=lookup(store,id)
  movePath(original,dx,dy)
  store.dirty.add(id)
  return original
}
