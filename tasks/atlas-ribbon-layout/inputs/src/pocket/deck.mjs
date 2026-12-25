import {dial} from './modes.mjs'
import {stroke} from './board.mjs'

export function compileTape(items, action) {
  return JSON.stringify(items.map(({id, kind, text, style}) =>
    [id, dial(action, kind), [text, style ?? {}]]
  ))
}

// A cartridge produces one line of JSON for each label on the roll.
export function replay(cartridge) {
  return JSON.parse(cartridge).map(([id, code, args]) =>
    JSON.stringify([id, stroke(code, args)])
  ).join('\n')
}
