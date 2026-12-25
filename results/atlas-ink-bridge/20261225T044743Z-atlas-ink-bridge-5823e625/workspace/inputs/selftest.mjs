import {foilSample, tiles, estimate} from './src/index.mjs'
import {loadMatte} from './src/catalog.mjs'

function check(ok, what) {
  if (!ok) throw new Error(what)
}
const gold = foilSample('cc9900@35:g')
check(gold.color === '#CC9900' && gold.finish === 'gold', 'foil')
check(gold.strength === 35, 'pressure')
check(loadMatte('00aacd').color === '#00AACD', 'flat')
check(tiles({width:3,height:2},2,1).length === 2, 'sheet')
check(estimate([{qty:5},{qty:7}], 4) === 3, 'count')
console.log('bench OK')
