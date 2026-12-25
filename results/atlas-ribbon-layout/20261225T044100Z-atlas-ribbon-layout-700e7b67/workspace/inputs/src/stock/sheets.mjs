import {packJobs} from '../line/dispatch.mjs'
import {put} from './slot.mjs'

export function planSheets(items, size, copies = 1) {
  const result = []
  for (const job of packJobs(items, copies)) {
    if (job.advance > size) throw new RangeError('sheet too short')
    let sheet = result.at(-1)
    if (!sheet || sheet.used + job.advance > size) {
      sheet = {used: 0, cuts: []}
      result.push(sheet)
    }
    put(sheet, job)
  }
  return result
}
