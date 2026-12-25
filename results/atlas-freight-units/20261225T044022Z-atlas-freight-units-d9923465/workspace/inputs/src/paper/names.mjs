import * as kit from '../index.mjs'

export function builtins() {
  const names = new Map()
  for (const [key, value] of Object.entries(kit)) {
    if (key.startsWith('read')) names.set(key.slice(4).toUpperCase(), value)
  }
  names.set('LITERAL', value => value)
  return names
}
