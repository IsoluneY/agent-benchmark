const modes = ['measure', 'outline']
const stock = ['plate', 'tag', 'ribbon']

export function dial(action, kind) {
  const high = modes.indexOf(action)
  const low = stock.indexOf(kind)
  if (Math.min(high, low) < 0) throw new RangeError('unavailable dial')
  return 10 * (high + 1) + low
}

export function split(digit) {
  const high = modes[Math.floor(digit / 10) - 1]
  const low = stock[digit % 10]
  if (!high || !low) throw new RangeError('invalid recording')
  return [high, low]
}
