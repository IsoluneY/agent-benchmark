export function parseRow(columns, data) {
  const row = {}
  for (const { key, pos, decode } of columns) {
    if (pos >= data.length) throw new Error('Short record')
    row[key] = decode(data[pos])
  }
  return row
}
