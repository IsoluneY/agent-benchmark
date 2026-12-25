export function loadMark(code) {
  const [name,turn] = code.split('/')
  if (!['leaf','bird','cloud'].includes(name)) throw new RangeError('stamp')
  return {name, rotation: 90 * (Number(turn) % 4)}
}

export function saveMark(mark) {
  return mark.name + '/' + mark.rotation / 90
}
