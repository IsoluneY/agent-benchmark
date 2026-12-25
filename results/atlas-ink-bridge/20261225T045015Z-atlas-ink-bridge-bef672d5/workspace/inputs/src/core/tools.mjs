import * as catalog from '../catalog.mjs'
import {loadFoil} from '../internal/foil.mjs'

const builtIns = {loadFoil}

export function operators(verb) {
  const handlers = new Map()
  for (const [name, fn] of Object.entries({...builtIns, ...catalog})) {
    if (name.startsWith(verb) && typeof fn === 'function') {
      const family = name.slice(verb.length).toLowerCase()
      handlers.set(family,fn)
    }
  }
  return handlers
}
