import * as tools from '../geometry/index.mjs'
const table=new Map()
for (const [name,fn] of Object.entries(tools)) {
  if (name.endsWith('Path')) table.set(name.slice(0,-4).toUpperCase(), fn)
}
export function resolve(code) {
  const item=table.get(code)
  if (!item) throw new Error('bad tape')
  return item
}
