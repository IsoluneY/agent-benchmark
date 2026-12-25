import * as commands from '../geometry/index.mjs'

// The recorder stores the lower-case verb, without the Path suffix.
export function action(verb) {
  const fn = commands[verb + 'Path']
  if (!fn) throw new RangeError('missing operation: ' + verb)
  if (verb === 'snap') {
    return (path,...args) => {
      const next=fn(path,...args)
      for (let i=0;i<path.points.length;i++) {
        path.points[i].x=next.points[i].x
        path.points[i].y=next.points[i].y
      }
      return path
    }
  }
  return fn
}
