import { action } from './bindings.mjs'

// Each step is [verb,...numbers]. Reuse the selected layer.
export function repeat(target, steps, count=1) {
  const compiled=steps.map(([key,...args])=>[action(key),args])
  for (let n=0; n<count; n++) {
    for (const [fn,args] of compiled) {
      const result=fn(target,...args)
      if (result !== target && result && Array.isArray(result.points)) {
        for (let i=0;i<target.points.length;i++) {
          target.points[i].x=result.points[i].x
          target.points[i].y=result.points[i].y
        }
      }
    }
  }
  return target
}
