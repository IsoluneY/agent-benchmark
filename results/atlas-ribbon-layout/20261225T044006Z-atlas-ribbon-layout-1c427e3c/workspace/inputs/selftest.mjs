import {preview, locate, measurePlate, outlineRibbon} from './src/index.mjs'

function same(actual, expected) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(JSON.stringify({actual, expected}))
  }
}

same(preview('A河', 12, {align: 'center', gap: 1}), {
  width: 4, left: 4, clipped: false, marks: [5, 8]
})
same(locate('ABC', 2), 2)
same(measurePlate('XY'), [6, [3, 4]])
same(outlineRibbon('门'), [[0, 0], [2, 0], [2, 1], [0, 1]])
console.log('studio OK')
