import { readCount, readMass } from '../codecs/quantities.mjs'
import { readWaybill, readRoute } from '../codecs/text.mjs'

export function book(ref, weight, pieces, to) {
  return { ref: readWaybill(ref), grams: readMass(weight).grams, pieces: readCount(pieces), route: readRoute(to) }
}

export function amend(order, changes) {
  const next = { ...order }
  if ('weight' in changes) next.grams = readMass(changes.weight).grams
  if ('pieces' in changes) next.pieces = readCount(changes.pieces)
  if ('to' in changes) next.route = readRoute(changes.to)
  return next
}
