export function capacity(orders) {
  return orders.reduce((sum, order) => sum + order.pieces * order.grams, 0)
}

export function plan(orders, limit) {
  const loads = []
  let load = [], used = 0
  for (const item of orders) {
    const size = capacity([item])
    if (size > limit) throw new RangeError(item.ref)
    if (used + size > limit) {
      loads.push(load)
      load = []
      used = 0
    }
    used += size
    load.push(item.ref)
  }
  if (load.length) loads.push(load)
  return loads
}
