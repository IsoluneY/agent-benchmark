import * as operations from '../tools/index.mjs'
import {toolName} from './formats.mjs'

export function route(action, item) {
  const code = toolName(action, item.kind)
  if (!Object.hasOwn(operations, code)) throw new RangeError('unknown tool: ' + code)
  return operations[code](item.text, item.style)
}
