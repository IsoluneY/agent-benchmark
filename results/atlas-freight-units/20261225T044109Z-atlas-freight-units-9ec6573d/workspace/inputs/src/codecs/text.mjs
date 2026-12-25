import { bad } from './errors.mjs'

export function readWaybill(value) {
  const key = value.trim().toUpperCase()
  if (!/^[A-Z]{2}-\d{2,8}$/.test(key)) throw bad('waybill', value)
  return key
}

export function readRoute(value) {
  const parts = value.trim().toUpperCase().split('-')
  if (parts.length < 2 || parts.some(x => !/^[A-Z]{1,4}$/.test(x))) throw bad('route', value)
  return parts.join('-')
}
