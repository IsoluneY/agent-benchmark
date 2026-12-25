export function loadFrame(spec) {
  const [pattern,w] = spec.split(':')
  if (!['line','dots','none'].includes(pattern)) throw new RangeError('frame')
  const weight = Number(w)
  if (!Number.isInteger(weight) || weight<0) throw new RangeError('weight')
  return {pattern,weight}
}

export function saveFrame(frame) {
  return frame.pattern + ':' + frame.weight
}
