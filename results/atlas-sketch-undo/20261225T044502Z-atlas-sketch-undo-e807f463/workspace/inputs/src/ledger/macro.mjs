import { action } from './bindings.mjs'

// Each step is [verb,...numbers]. Reuse the selected layer.
export function repeat(target, steps, count=1) {
  const compiled=steps.map(([key,...args])=>[action(key),args])
  for (let n=0; n<count; n++) {
    for (const [fn,args] of compiled) fn(target,...args)
  }
  return target
}
