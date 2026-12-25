import {planSheets} from './sheets.mjs'

export function summarize(items, size, copies = 1) {
  const sheets = planSheets(items, size, copies)
  const trim = sheets.reduce((acc, sheet) => acc + size - sheet.used, 0)
  return {pieces: items.length * copies, sheets: sheets.length, trim}
}
