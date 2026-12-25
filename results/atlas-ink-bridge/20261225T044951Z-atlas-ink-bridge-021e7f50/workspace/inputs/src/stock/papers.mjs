const sizes = {square:[120,120], postcard:[140,90], slim:[60,120]}

export function loadPaper(name) {
  if (!Object.hasOwn(sizes,name)) throw new RangeError('stock')
  const [width,height] = sizes[name]
  return {name,width,height}
}

export function savePaper(stock) {
  return loadPaper(stock.name).name
}
