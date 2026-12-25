import { repeat } from './macro.mjs'
import { restore } from './snapshot.mjs'

export function session(target, entries) {
  return {target,entries,pos:0,undo:[]}
}

export function forward(state) {
  if (state.pos===state.entries.length) return false
  const snapshot=state.target.points.map(({x,y})=>[x,y])
  repeat(state.target,state.entries[state.pos])
  state.undo.push(snapshot)
  state.pos++
  return true
}

export function rewind(state) {
  if (!state.pos) return false
  restore(state.target,state.undo.pop())
  state.pos--
  return true
}
