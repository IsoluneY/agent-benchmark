export function parts(line) {
  const cells = line.split('\t')
  if (cells.length!==3 || !cells[0] || !cells[1]) throw new RangeError('three cells required')
  return cells
}

export function row(ref, type, payload) {
  const cells = [ref,type,payload]
  if (cells.some(c => /[\r\n\t]/.test(c))) throw new RangeError('invalid cell')
  return cells.join('\t')
}
