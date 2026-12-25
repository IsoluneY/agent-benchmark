import { bad } from './errors.mjs'

export function natural(value, max, name) {
  if (!/^\d+$/.test(value.trim())) throw bad(name, value)
  const n = Number(value)
  if (n < 1 || n > max) throw bad(name, value)
  return n
}
