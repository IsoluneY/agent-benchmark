export function positive(n) {
  if (!Number.isFinite(n) || n <= 0) throw new RangeError('expected positive step')
}
