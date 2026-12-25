export function put(sheet, job) {
  const shift = sheet.used
  const path = job.path.map(([x, y]) => [x + shift, y])
  sheet.cuts.push({id: job.id, start: shift, path})
  sheet.used += job.advance
}
