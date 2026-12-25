export function emit(page) {
  return page.points.map(({x,y},i)=>(i ? 'L' : 'M')+x+','+y).join(' ')
}
