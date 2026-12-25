import { decode } from './rows.mjs'
import { scalePath } from '../geometry/index.mjs'
export function readLayer(id, data, zoom=1) {
  return scalePath({id,points:data.map(decode)},zoom)
}
