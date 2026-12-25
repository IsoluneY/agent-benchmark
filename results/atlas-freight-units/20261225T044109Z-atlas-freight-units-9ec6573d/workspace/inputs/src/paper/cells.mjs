import { builtins } from './names.mjs'

export function cells(template, source) {
  const names = builtins()
  return template.map(([key, reader, width]) => {
    const convert = names.get(reader)
    if (!convert) throw new Error('Unregistered: ' + reader)
    return [String(convert(source[key])), width]
  })
}
