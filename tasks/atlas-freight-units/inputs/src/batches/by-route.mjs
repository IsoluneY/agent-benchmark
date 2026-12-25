export function groupByRoute(orders) {
  const bins = new Map()
  for (const order of orders) {
    if (!bins.has(order.route)) bins.set(order.route, [])
    bins.get(order.route).push(order)
  }
  return [...bins].sort(([a],[b]) => a < b ? -1 : a > b ? 1 : 0)
}
