import * as catalog from '../catalog.mjs'

export function operators(verb) {
  const handlers = new Map()
  for (const [name, fn] of Object.entries(catalog)) {
    if (name.startsWith(verb) && typeof fn === 'function') {
      const family = name.slice(verb.length).toLowerCase()
      handlers.set(family,fn)
    }
  }
  return handlers
}
