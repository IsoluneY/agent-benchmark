"""Public ES entry points run in a WASM guest against independent examples."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from benchmark.esm import probe

HEADER = """
import * as api from './index.mjs'
function eq(a,b) {
  if (a === b) return true
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object') return false
  if (Array.isArray(a)!==Array.isArray(b)) return false
  return Object.keys(a).length===Object.keys(b).length &&
    Object.keys(b).every(k=>Object.hasOwn(a,k) && eq(a[k],b[k]))
}
"""
CHECKS = {
    "object": ("条幅测量的实现和两处公开转出返回具名字段", """
import {measureRibbon as direct} from './tools/ribbon.mjs'
import {measureRibbon as published} from './tools/index.mjs'
function check(f) {
  const size = f('A门🚉', {gap:1,scale:2})
  return Object.getPrototypeOf(size) === Object.prototype &&
    Reflect.ownKeys(size).length === 2 &&
    eq(size,{width:12,stops:[2,7,12]}) &&
    eq(f(''),{width:0,stops:[]}) &&
    eq(f('a\\u0301B'),{width:2,stops:[1,1,2]})
}
export default [direct, published, api.measureRibbon].every(check)
"""),
    "errors": ("参数约束及测量异常仍可用", r"""
function raises(op, type, message) {
  try { op() } catch(e) { return e instanceof type && e.message===message }
  return false
}
const f=api.measureRibbon
export default raises(()=>f('abc',{scale:0}),RangeError,'scale') &&
  raises(()=>f('abc',{gap:-1}),RangeError,'gap') &&
  raises(()=>f('a\nb'),RangeError,'single line required') &&
  raises(()=>f(null),TypeError,'text')
"""),
    "studio": ("编辑预览、光标定位、参考线与条幅轮廓", """
export default eq(api.preview('A河',12,{align:'center',gap:1}),
                  {width:4,left:4,clipped:false,marks:[5,8]}) &&
  eq(api.preview('北岸',3),{width:4,left:0,clipped:true,marks:[2,4]}) &&
  eq(api.guideLines('A河',3),[0,1,3]) &&
  eq([-1,0,1,2,3,5].map(x=>api.locate('A河',x)),[0,0,1,1,2,2]) &&
  api.locate('ABC',2)===2 &&
  eq(api.outlineRibbon('门'),[[0,0],[2,0],[2,1],[0,1]])
"""),
    "formats": ("其他物料的返回约定、裁切和格式目录", """
export default eq(api.listFormats(),['plate','ribbon','tag']) &&
  eq(api.measurePlate('XY'),[6,[3,4]]) &&
  eq(api.measureTag('A北'),[7,[4,6]]) &&
  eq(api.outlineTag('A北'),[[0,1],[2,0],[7,0],[7,3],[2,3]]) &&
  eq(api.outlinePlate(''),[[0,0],[4,0],[4,5],[0,5]])
"""),
    "sheets": ("混合配料、重复加工与实际余纸", """
const rows = [{id:'a',kind:'ribbon',text:'河A',style:{gap:1}},
              {id:'b',kind:'plate',text:'x'}]
const expected = [
 {id:'a/1',advance:4,ticks:[2,4],path:[[0,0],[4,0],[4,1],[0,1]]},
 {id:'b/1',advance:5,ticks:[3],path:[[0,0],[5,0],[5,5],[0,5]]}
]
const cuts = api.planSheets(rows,9)
export default eq(api.packJobs(rows),expected) &&
  eq(api.summarize(rows,10,2),{pieces:4,sheets:2,trim:2}) &&
  eq(cuts,[{used:9,cuts:[
    {id:'a/1',start:0,path:expected[0].path},
    {id:'b/1',start:4,path:[[4,0],[9,0],[9,5],[4,5]]}]}])
"""),
    "tape": ("便携终端能按原协议重放已录制的测量带", r"""
const old = [['p',10,['AB',{}]],['r',12,['弯路',{gap:2}]],
             ['t',11,['A',{}]],['z',12,['',{}]]]
const fresh = api.compileTape([{id:'q',kind:'ribbon',text:'甲'}], 'measure')
const read = tape => api.replay(tape).split('\n').map(line => JSON.parse(line))
export default eq(JSON.parse(fresh),[['q',12,['甲',{}]]]) &&
   eq(read(JSON.stringify(old)),[
     ['p',[6,[3,4]]],['r',[6,[2,6]]],['t',[5,[4]]],['z',[0,[]]]]) &&
   eq(read(fresh),[['q',[2,[2]]]])
"""),
    "shape": ("便携终端的轮廓带保持兼容", """
const tape = api.compileTape([{id:'w',kind:'ribbon',text:'东',style:{scale:2}}],'outline')
export default eq(JSON.parse(tape),[['w',22,['东',{scale:2}]]]) &&
   eq(JSON.parse(api.replay(tape)),['w',[[0,0],[4,0],[4,2],[0,2]]])
"""),
}


def grade(root):
    results = probe(root / "inputs/src", {k: HEADER + code for k, (_, code) in CHECKS.items()})
    return [dict(id=k, passed=results[k], detail=text) for k, (text, _) in CHECKS.items()]


if __name__ == "__main__":
    checks = grade(Path(sys.argv[1]))
    passed = all(c["passed"] for c in checks)
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
