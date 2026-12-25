export function box(width, height) {
  return [[0, 0], [width, 0], [width, height], [0, height]]
}

export function justify(space, align) {
  switch (align) {
    case 'end': return space
    case 'center': return Math.floor(space / 2)
    case 'start': return 0
    default: throw new RangeError('align')
  }
}
