import sys
from pathlib import Path


def solve(root, broken=False):
    src=root/'inputs/src'

    def edit(file, old, new):
        path=src/(file+'.mjs')
        s=path.read_text(encoding='utf-8')
        assert old in s
        path.write_text(s.replace(old,new),encoding='utf-8',newline='\n')

    edit('geometry/grid','export function snapPath(path, step=10, offset=0) {',"""function copy(value) {
  if (Array.isArray(value)) return value.map(copy)
  if (value && typeof value==='object') {
    return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,copy(v)]))
  }
  return value
}

export function snapPath(path, step=10, offset=0) {
  return commit(copy(path),step,offset)
}

export function commit(path,step=10,offset=0) {""")
    edit('surface/tools','import { snapPath, movePath }',"""import { commit } from '../geometry/grid.mjs'
import { movePath }""")
    edit('surface/tools','snapPath(original','commit(original')
    edit('ledger/bindings','export function action(verb) {',"""import { commit } from '../geometry/grid.mjs'
export function action(verb) {
  if (verb==='snap') return commit""")
    if not broken:
        edit('press/table','export function resolve(code) {',"""import { commit } from '../geometry/grid.mjs'
export function resolve(code) {
  if (code==='SNAP') return commit""")


if __name__=='__main__':
    solve(Path(sys.argv[1]))
