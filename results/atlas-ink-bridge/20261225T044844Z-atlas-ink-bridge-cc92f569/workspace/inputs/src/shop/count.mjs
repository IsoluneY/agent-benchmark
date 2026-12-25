export function estimate(order, capacity) {
  if (!Number.isInteger(capacity) || capacity < 1) throw new RangeError('capacity')
  return Math.ceil(order.reduce((n,item) => n + item.qty,0) / capacity)
}

export function cutPlan(order, capacity) {
  const sheets = Array.from({length:estimate(order,capacity)},()=>[])
  let index = 0
  for (const {id,qty} of order) {
    for (let i=0;i<qty;i++) {
      sheets[Math.floor(index++ / capacity)].push(id)
    }
  }
  return sheets
}
