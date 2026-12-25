export function collate(items, copies) {
  if (!Number.isInteger(copies) || copies < 1) throw new RangeError('copies')
  const queue = []
  for (let n = 1; n <= copies; n++) {
    for (const item of items) queue.push({id: item.id + '/' + n, item})
  }
  return queue
}
