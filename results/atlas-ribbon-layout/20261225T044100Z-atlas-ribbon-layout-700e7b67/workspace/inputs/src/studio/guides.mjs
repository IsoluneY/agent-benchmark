import {preview} from './preview.mjs'

export function guideLines(text, frame, style = {}) {
  const {left, marks} = preview(text, frame, style)
  return [...new Set([left, ...marks])].filter(x => x <= frame)
}
