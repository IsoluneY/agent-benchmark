import {route} from './routing.mjs'
import {collate} from './tickets.mjs'

export function packJobs(items, copies = 1) {
  return collate(items, copies).map(({id, item}) => {
    const [advance, ticks] = route('measure', item)
    const path = route('outline', item)
    return {id, advance, ticks, path}
  })
}
