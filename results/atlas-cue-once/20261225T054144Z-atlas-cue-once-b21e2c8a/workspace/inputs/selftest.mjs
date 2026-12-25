import assert from 'node:assert/strict'
import { CueDesk, bindKey, rehearse } from './src/index.mjs'

const desk = new CueDesk()
const cancel = desk.on('*', (v, cue) => cue + v)
desk.on('go', v => v + 1, { rank: 2 })
const key = bindKey(desk, 'go')
const copy = rehearse(desk)
assert.deepEqual(desk.send('go', 2), [3, 'go2'])
assert.equal(cancel(), true)
assert.deepEqual(desk.send('go', 4), [5])
assert.deepEqual(key(7), [8, 'go7'])
assert.deepEqual(copy.send('stop', 1), ['stop1'])
assert.equal(copy.clear(), 2)
assert.equal(desk.clear(), 1)
console.log('desk OK')
