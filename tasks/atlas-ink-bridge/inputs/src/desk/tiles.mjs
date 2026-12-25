export function tiles(stamp, columns, rows) {
  const out = []
  for (let i=0; i<rows; i++) {
    for (let j=0; j<columns; j++) {
      out.push({x:j*stamp.width, y:i*stamp.height, ...stamp})
    }
  }
  return out
}

export function bounds(layout) {
  let width = 0, height = 0
  for (const part of layout) {
    width = Math.max(width,part.x+part.width)
    height = Math.max(height,part.y+part.height)
  }
  return {width,height}
}
