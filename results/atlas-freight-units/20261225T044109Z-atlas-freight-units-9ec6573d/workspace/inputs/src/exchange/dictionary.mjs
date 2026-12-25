import * as library from '../index.mjs'

export function translate(tag) {
  const name = tag[0].toUpperCase() + tag.slice(1)
  const fn = library['read' + name]
  if (!fn) throw new Error('Unknown codec: ' + tag)
  return fn
}
