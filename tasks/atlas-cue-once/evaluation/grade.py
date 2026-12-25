"""Independent black-box checks of observable ticket, snapshot and replay behavior."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from benchmark.esm import probe

PRELUDE = """
import { CueDesk, bindKey, rehearse } from './index.mjs'
const d = new CueDesk()
const once = { once: true }
function eq(a, b) {
  return Array.isArray(a) && Array.isArray(b) && a.length === b.length &&
    b.every((x, i) => Object.hasOwn(a, i) &&
      (Array.isArray(x) ? eq(a[i], x) : Object.is(a[i], x)))
}
function raises(run, type, message) {
  try { run() } catch (e) { return e instanceof type && e.message === message }
  return false
}
"""

CASES = {
    "live": ("单次调用、优先级、独立票据与实际返回值", """
const fn = (value, cue) => cue + value
const first = d.on('go', fn, once)
const second = d.on('go', fn, once)
const third = d.on('go', fn)
d.on('go', () => undefined, { rank: 3, once: true })
d.on('*', () => false, { rank: -1, once: false })
export default eq(d.send('other', 1), [false]) &&
  eq(d.send('go', 2), [undefined, 'go2', 'go2', 'go2', false]) &&
  eq(d.send('go', 3), ['go3', false]) &&
  first() === false && second() === false && third() === true && d.clear() === 1
"""),
    "inspection": ("核对单格式、函数身份、登记顺序及选项取值时机", """
const fn = () => 2
const opts = { rank: 1, once: true }
d.on('*', fn, opts)
opts.once = false
d.on('go', fn, {rank: 5})
const list = d.entries()
const row = list[0]
const valid = list.length === 2 && row.handler === fn && row.cue === '*' &&
  row.rank === 1 && list[1].rank === 5 &&
  list.every(x => eq(Reflect.ownKeys(x).sort(), ['cue','handler','rank']))
if (!Object.isFrozen(row)) row.handler = null
export default valid && eq(d.send('go',1),[2,2]) && d.entries().length === 1
"""),
    "keys": ("多个键与现场跨通道共享次数，重复按键没有空位", """
const seen = []
d.on('*', (v, c) => { seen.push(c); return v }, once)
d.on('go', () => null)
const a = bindKey(d, 'go'), b = bindKey(d, 'end')
const saved = bindKey(d, 'go')
const r = [b(1), a(2), b(3), d.send('go', 4), saved(5)]
d.on('go', () => 9, once)
const later = bindKey(d,'go')
export default eq(r, [[1],[null],[],[null],[null]]) && eq(seen,['end']) &&
  eq(d.send('go', 6), [null,9]) && eq(later(7), [null]) && eq(later(8), [null])
"""),
    "detached": ("手工撤销和清台保留旧键，重新登记同一函数互不占用", """
const fn = v => v
const off = d.on('A', fn, once)
const left = bindKey(d,'A'), right = bindKey(d,'A')
const removed = off()
const off2 = d.on('A',fn,once)
const armed = bindKey(d,'A')
const n = d.clear()
const off3 = d.on('A',fn,once)
export default removed === true && n === 1 && off2() === false &&
  eq(left(1), [1]) && eq(right(2), []) && eq(armed(3), [3]) &&
  eq(armed(4), []) && eq(d.send('A',5), [5]) && !off3() && !off()
"""),
    "entry": ("回调入口前完成注销，包含同笔登记经旧键重入", """
let inside, key, off, n = 0
off = d.on('A', () => {
  n++
  if (n === 1) inside = [d.entries().length, off(), d.send('A', 5), key(6)]
  return n
}, once)
key = bindKey(d, 'A')
export default eq(key(0), [1]) && eq(inside, [0,false,[],[]]) && n === 1
"""),
    "overlap": ("外层排队期间，嵌套提示可先用掉同一笔通配登记", """
const log = []
d.on('A', v => { log.push('start'); const r = d.send('B', v+1); log.push('end'); return r },
  { rank: 9 })
d.on('*', (v, cue) => { log.push(cue + v); return v }, once)
d.on('A', () => { log.push('tail'); return 0 }, { rank: -1 })
const key = bindKey(d,'A')
const first = key(5)
export default eq(log,['start','B6','end','tail']) && eq(first,[[6],0]) &&
  eq(d.send('A', 9),[[],0]) && eq(d.send('B',0),[])
"""),
    "throw": ("错误原样抛出，已调用的消耗，后续未调用的仍可用", """
const problem = {}
let caught
const off = d.on('X', () => { throw problem }, { rank: 1, once: true })
d.on('*', v => v, once)
const saved = bindKey(d,'X')
try { d.send('X', 7) } catch (e) { caught = e }
export default caught === problem && off() === false && d.entries().length === 1 &&
  eq(saved(8), [8]) && eq(saved(9), []) && d.clear() === 0
"""),
    "copy": ("独立排练台及二次复制保留单次设置、原函数和次序", """
const fn = () => 5
d.on('*', () => 2)
d.on('A', fn, {rank: 3, once: true})
const key = bindKey(d,'A')
const first = rehearse(d), second = rehearse(first)
const y = bindKey(first,'A')
const ok = first.entries()[1].handler === fn && second.entries()[1].handler === fn
export default ok && eq(y(0),[5,2]) && eq(y(0),[2]) &&
  eq(d.send('A',0),[5,2]) && eq(key(0),[2]) &&
  eq(rehearse(d).send('A',0),[2]) && eq(second.send('A',0),[5,2]) &&
  eq(second.send('A',0),[2]) && first.clear() === 1 && d.clear() === 1
"""),
    "snapshot": ("当轮名单不被手工清台或新增改写，后取的名单看到新状态", """
d.on('A', () => {
  const n = d.clear()
  d.on('*', () => 'new', once)
  return [n,d.send('B', 1)]
}, { rank: 1 })
d.on('*', () => 'old', once)
d.on('A', () => 'fixed')
const other = bindKey(d,'B')
export default eq(d.send('A',0), [[3,['new']],'old','fixed']) &&
  eq(d.send('A',0),[]) && eq(other(0),[])
"""),
    "receiver": ("灯控程序以普通函数接入，默认灯带和已绑定灯带都能工作", """
const log = []
function strip(name) {
  return { show(value, cue) { log.push([name, cue, value]); return name } }
}
const main = strip('house')
const booth = strip('booth')
function light(value, cue) {
  return (this ?? main).show(value, cue)
}
d.on('open', light)
d.on('open', light.bind(booth))
d.on('open', light, once)
const key = bindKey(d, 'open')
const copy = rehearse(d)
export default eq(key(3), ['house','booth','house']) &&
  eq(d.send('open', 6), ['house','booth']) &&
  eq(copy.send('open', 8), ['house','booth','house']) &&
  eq(log, [
    ['house','open',3],['booth','open',3],['house','open',3],
    ['house','open',6],['booth','open',6],
    ['house','open',8],['booth','open',8],['house','open',8]
  ])
"""),
    "legacy": ("常驻登记、取消、重复按键及错误约定保持兼容", """
const fn = (v, c) => c + v
const cancel = d.on('*',fn)
d.on('Z', () => 2)
const x = bindKey(d,'Z')
export default eq(d.send('Z', 3), ['Z3',2]) && cancel() === true &&
  cancel() === false && eq(d.send('Z',4), [2]) && d.clear() === 1 &&
  eq(x(0), ['Z0',2]) && eq(x(1), ['Z1',2]) &&
  raises(() => d.send('*'), TypeError, 'cue') &&
  raises(() => bindKey(d,''), TypeError,'cue') &&
  raises(() => d.on('',fn),TypeError,'cue') &&
  raises(() => d.on('A',0),TypeError,'handler') &&
  raises(() => d.on('A',fn,{ rank: 0.1 }),RangeError,'rank')
"""),
}


if __name__ == "__main__":
    modules = {k: PRELUDE + program for k, (_, program) in CASES.items()}
    outcomes = probe(Path(sys.argv[1]) / "inputs/src", modules)
    checks = [dict(id=k, passed=outcomes[k], detail=detail) for k, (detail, _) in CASES.items()]
    passed = all(c["passed"] for c in checks)
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
