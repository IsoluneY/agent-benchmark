export function overview(pages) {
  const totals = new Map()
  for (const page of pages) {
    totals.set(page.type, (totals.get(page.type) ?? 0)+1)
  }
  return Array.from(totals, ([type,count]) => ({type,count}))
}
