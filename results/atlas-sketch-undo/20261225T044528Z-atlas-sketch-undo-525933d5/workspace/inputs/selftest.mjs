import assert from 'node:assert/strict'
import { applyGrid, extent, register } from './src/index.mjs'
const line = {id:'arc',points:[{x:2,y:6},{x:13,y:8}]}
const editor = register([line])
applyGrid(editor,'arc',4)
assert.deepEqual(extent(line), [4,8,12,8])
assert.equal(editor.dirty.has('arc'),true)
console.log('preview ok')
