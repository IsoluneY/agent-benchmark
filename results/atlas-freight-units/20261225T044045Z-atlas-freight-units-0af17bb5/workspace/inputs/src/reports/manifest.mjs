import { groupByRoute } from '../batches/by-route.mjs'
import { capacity } from '../batches/limit.mjs'

export function manifest(orders) {
  const rows = groupByRoute(orders).map(([route, list]) => ({
    route, bills: list.map(x => x.ref), grams: capacity(list)
  }))
  return { rows, total: capacity(orders) }
}
