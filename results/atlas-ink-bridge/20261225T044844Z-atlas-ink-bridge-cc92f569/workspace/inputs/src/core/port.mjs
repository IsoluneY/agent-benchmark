import {operators} from './tools.mjs'

export function endpoint(direction) {
  const plugins = operators(direction)
  return function process(key, data) {
    const fn = plugins.get(key)
    if (!fn) throw new RangeError('unknown material ' + key)
    return fn(data)
  }
}
