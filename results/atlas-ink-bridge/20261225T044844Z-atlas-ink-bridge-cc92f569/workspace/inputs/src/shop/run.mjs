import {cutPlan} from './count.mjs'
import {tiles} from '../desk/tiles.mjs'
import {loadPaper} from '../stock/papers.mjs'

export function runOrder(order, stock, stamp) {
  const {width,height} = loadPaper(stock)
  const grid = tiles(stamp, Math.floor(width/stamp.width), Math.floor(height/stamp.height))
  return cutPlan(order,grid.length).map(sheet =>
    sheet.map((id,j) => ({id,slot:grid[j]}))
  )
}
