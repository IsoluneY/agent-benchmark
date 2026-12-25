export function decode(pair) {
  if (!Array.isArray(pair) || pair.length!==2 || !pair.every(Number.isFinite)) {
    throw new Error('invalid vertex')
  }
  return {x:pair[0],y:pair[1]}
}
