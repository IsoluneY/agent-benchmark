export function label(order) {
  const { ref, route, pieces, grams } = order
  return ref + ' ' + route + ' ' + pieces + ' x ' + grams + 'g'
}
