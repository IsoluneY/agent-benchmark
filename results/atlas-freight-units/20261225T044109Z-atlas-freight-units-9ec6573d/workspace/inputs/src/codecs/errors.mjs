export function bad(field, value) {
  const error = new RangeError('Invalid ' + field + ': ' + value)
  error.field = field
  return error
}
