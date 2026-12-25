export function extent(path) {
  const xs=path.points.map(p=>p.x), ys=path.points.map(p=>p.y)
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
}

export function span(path) {
  const [x,y,r,b]=extent(path)
  return {width:r-x,height:b-y}
}
