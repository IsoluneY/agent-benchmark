import assert from 'node:assert/strict'
import { book, capacity, manifest, readCount, readSize, label } from './src/index.mjs'

const order = book(' nw-88 ', '1.2kg', '2', 'N-E')
assert.equal(order.grams, 1200)
assert.equal(capacity([order]), 2400)
assert.equal(readSize('12cm'), 120)
assert.equal(readCount('004'), 4)
assert.equal(label(order), 'NW-88 N-E 2 x 1200g')
assert.equal(manifest([order]).total, 2400)
console.log('desk OK')
