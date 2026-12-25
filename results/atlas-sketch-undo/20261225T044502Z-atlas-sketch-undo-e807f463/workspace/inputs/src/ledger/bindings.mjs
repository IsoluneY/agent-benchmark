import * as commands from '../geometry/index.mjs'

// The recorder stores the lower-case verb, without the Path suffix.
export function action(verb) {
  const fn = commands[verb + 'Path']
  if (!fn) throw new RangeError('missing operation: ' + verb)
  return fn
}
