import sys
import json
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from benchmark.esm import probe

FIXTURE = """
import * as kit from './index.mjs'
const path={id:'p',points:[{x:2,y:6,info:{pins:[2]}},{x:13,y:8}],style:{dash:[1,3]}}
const points=path.points, first=points[0], last=points[1], ink=path.style
const matches=(p,x,y,r,b)=>p.points[0].x===x && p.points[0].y===y && p.points[1].x===r && p.points[1].y===b
const kept=()=>path.points===points && points[0]===first && points[1]===last && ink===path.style
"""
TESTS={
    'pure':('吸附值、原稿冻结与默认步长',"""
import {snapPath} from './geometry/grid.mjs'
for (const o of [first,last,points,path]) Object.freeze(o)
const a=snapPath(path), b=kit.snapPath(path,4,1)
export default a!==path && matches(a,0,10,10,10) && matches(b,1,5,13,9) && matches(path,2,6,13,8)
"""),
    'extension':('吸附后点和图层的扩展属性独立可写',"""
const a=kit.snapPath(path,4)
a.points[0].info.pins.push(99)
a.style.dash[0]=5
a.points[1].x=20
export default kept() && a.id==='p' && first.info.pins.length===1 && a.points[0].info.pins[0]===2 &&
 a.style.dash[1]===3 && ink.dash[0]===1 && matches(path,2,6,13,8)
"""),
    'errors':('旧参数校验与其他变换',"""
function bad(n) {
  try { kit.snapPath(path,n); return false }
  catch(e) { return e instanceof RangeError && e.message==='expected positive step' }
}
export default [0,-2,Infinity,NaN].every(bad) && kit.movePath(path,1,-1)===path &&
 kit.scalePath(path,2)===path && matches(path,6,10,28,14) && kept()
"""),
    'editor':('导航器与属性面板保留引用',"""
const s=kit.register([path])
const r=kit.applyGrid(s,'p',4)
export default r===path && kit.lookup(s,'p')===path && s.dirty.has('p') && kept() && matches(path,4,8,12,8)
"""),
    'macros':('原操作记录连用和重复执行',"""
const r=kit.repeat(path,[['snap',4],['move',2,-1]],2)
export default r===path && kept() && matches(path,10,7,18,7)
"""),
    'history':('历史回放、撤销与重做',"""
const state=kit.session(path,[[['move',1,-2]],[['snap',5]]])
export default kit.forward(state) && kit.forward(state) && matches(path,5,5,15,5) &&
 kit.rewind(state) && matches(path,3,4,14,6) && kit.forward(state) && matches(path,5,5,15,5) &&
 kit.rewind(state) && kit.rewind(state) && !kit.rewind(state) && matches(path,2,6,13,8) && kept()
"""),
    'plot':('切割机按原指令出片且原稿不变',"""
const result=kit.plot(path,[['SNAP',[4]],['MOVE',[1,2]]])
export default result==='M5,10 L13,10' && kit.plot(path,[['SNAP',[]]])==='M0,10 L10,10' &&
 kept() && matches(path,2,6,13,8)
"""),
    'legacy':('其他绘图功能和旧文件导入',"""
const p=kit.readLayer('L',[[0,1],[5,3]],2)
export default kit.plot(p,[['FLIP',[2]],['MOVE',[1,3]]])==='M5,5 L-5,9' &&
 kit.span(p).height===4 && kit.extent(p).join(',')==='0,2,10,6'
""")
}


def grade(work):
    verdict=probe(work/'inputs/src',{k:FIXTURE+s for k,(_,s) in TESTS.items()})
    return [dict(id=k,detail=v[0],passed=verdict[k]) for k,v in TESTS.items()]


if __name__=='__main__':
    checks=grade(Path(sys.argv[1]))
    passed=all(c['passed'] for c in checks)
    print(json.dumps(dict(checks=checks,passed=passed)))
    sys.exit(0 if passed else 1)
