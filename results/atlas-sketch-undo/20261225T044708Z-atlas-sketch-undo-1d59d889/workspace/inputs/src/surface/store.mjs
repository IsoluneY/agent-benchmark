export function register(items) {
  return {layers:new Map(items.map(item=>[item.id,item])), dirty:new Set()}
}

export function lookup(store,id) {
  if (!store.layers.has(id)) throw new RangeError('missing path')
  return store.layers.get(id)
}
