import * as kit from '../index.mjs'

export function builtins() {
  const names = new Map()
  for (const [key, value] of Object.entries(kit)) {
    if (!key.startsWith('read')) continue
    names.set(key.slice(4).toUpperCase(), key === 'readMass' ? text => value(text).grams : value)
  }
  names.set('LITERAL', value => value)
  return names
}
