import { natural } from './numbers.mjs'
import { bad } from './errors.mjs'

export function readCount(text) {
  return natural(text, 9999, 'count')
}

export function readMass(text) {
  const m = /^(\d{1,6})(?:\.(\d{1,3}))? *(kg|g)$/i.exec(text.trim())
  if (!m) throw bad('mass', text)
  const kg = m[3].toLowerCase() === 'kg'
  if (!kg && m[2]) throw bad('mass', text)
  const n = Number(m[1]) * (kg ? 1000 : 1) + Number((m[2] ?? '').padEnd(3, '0'))
  if (n < 1 || n > 50000) throw bad('mass', text)
  return { grams: n, unit: m[3].toLowerCase() }
}

export function readSize(text) {
  const m = /^(\d{1,4}) *(mm|cm)$/i.exec(text.trim())
  if (!m) throw bad('size', text)
  return natural(m[1], 4000, 'size') * (m[2].toLowerCase() === 'mm' ? 1 : 10)
}
