function brightness(hex) {
  const n = parseInt(hex.slice(1),16)
  return Math.round((3*(n>>16) + 6*((n>>8)&255) + (n&255)) / 10)
}

export function contrast(a,b) {
  return Math.abs(brightness(a)-brightness(b))
}
