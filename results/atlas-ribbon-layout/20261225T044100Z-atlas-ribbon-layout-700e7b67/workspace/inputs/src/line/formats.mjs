import * as tools from '../tools/index.mjs'

export function listFormats() {
  const kinds = new Set()
  for (const name of Object.keys(tools)) {
    const fields = name.match(/^([a-z]+)([A-Z].*)$/)
    if (fields) kinds.add(fields[2].toLowerCase())
  }
  return [...kinds].sort()
}

export function toolName(action, kind) {
  return action + kind.charAt(0).toUpperCase() + kind.slice(1)
}
