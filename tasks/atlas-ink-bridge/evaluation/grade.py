"""Independent consumer calls in separate in-memory QuickJS WASM instances."""
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from benchmark.esm import probe


COMMON = """
function eq(a,b) {
  if (a===b) return true
  if (!a || !b || typeof a!=='object' || typeof b!=='object') return false
  if (Array.isArray(a)!==Array.isArray(b)) return false
  return Object.keys(a).length===Object.keys(b).length &&
         Object.keys(b).every(k=>Object.hasOwn(a,k) && eq(a[k],b[k]))
}
function error(op,name,message) {
  try { op() } catch(e) { return e.name===name && e.message===message }
  return false
}
"""
CHECKS = {
    'internal': ('内部具名导入、三种箔色及压力上限', """
import {loadFoil as f} from './internal/foil.mjs'
export default
  eq(f('fc08Ab@7:g'),{color:'#FC08AB',strength:7,finish:'gold'}) &&
  eq(f('0000aa@100:s',35),{color:'#0000AA',strength:35,finish:'silver'}) &&
  eq(f('1043ff@073:c',0),{color:'#1043FF',strength:0,finish:'copper'}) &&
  eq(f('ffCC00@0:g'),{color:'#FFCC00',strength:0,finish:'gold'})
"""),
    'errors': ('原来的无效输入与报错顺序', """
import {loadFoil as f} from './internal/foil.mjs'
export default error(()=>f(null),'TypeError','sheet') &&
  error(()=>f('123456@101:g'),'RangeError','foil code') &&
  error(()=>f('XYZ@0:g',-1),'RangeError','foil code') &&
  error(()=>f('ffffff@20:k'),'RangeError','foil code') &&
  [101,1.1,-1,'1'].every(n => error(()=>f('FF0000@7:s',n),'RangeError','limit'))
"""),
    'public': ('原模块与插件目录不再暴露读取器，仍可写出烫箔色样', """
import * as palette from './stock/colors.mjs'
import * as plugin from './catalog.mjs'
export default [palette,plugin].every(mod => !Object.hasOwn(mod,'loadFoil') &&
  mod.saveFoil({color:'#F5B345',strength:83,finish:'gold'})==='F5B345@83:g' &&
  mod.saveMatte(mod.loadMatte('aB21Df'))==='AB21DF' &&
  mod.savePearl(mod.loadPearl('0088bb/cool'))==='0088BB/cool')
"""),
    'desk': ('试印、对比和排版', """
import {foilSample, compare, tiles, bounds} from './index.mjs'
const result = compare(['FFFFFF@70:s'],'#000000',50)
export default eq(foilSample('cc9900@35:g'),{color:'#CC9900',strength:35,finish:'gold'}) &&
  eq(result,[{sample:{color:'#FFFFFF',strength:50,finish:'silver'},difference:255}]) &&
  eq(bounds(tiles({width:3,height:2},2,1)),{width:6,height:2})
"""),
    'restore': ('从以往色卡恢复烫箔记录，保留材料和压力', r"""
import {importPage, openBook} from './index.mjs'
const page = {ref:'B3',type:'foil',value:{color:'#B34710',strength:85,finish:'copper'}}
const mark = {ref:'C1',type:'mark',value:{name:'cloud',rotation:90}}
const other = {ref:'A0',type:'foil',value:{color:'#F0F0F0',strength:0,finish:'silver'}}
const row = 'B3\tfoil\tB34710@85:c'
export default eq(importPage(row),page) &&
  eq(openBook('# Expo\r\n'+row+'\r\nC1\tmark\tcloud/1\r\nA0\tfoil\tf0f0f0@0:s'),[page,mark,other]) &&
  error(()=>importPage('D\tfoil\tabc123@101:g'),'RangeError','foil code')
"""),
    'book': ('色卡写回、其他材料、汇总和未支持类型', r"""
import {openBook,saveBook,pageLine,overview} from './index.mjs'
const page={ref:'B3',type:'foil',value:{color:'#B34710',strength:85,finish:'copper'}}
const text='A1\tpaper\tsquare\nD2\tframe\tline:2\nA2\tmatte\tABCDEF\nB4\tpearl\tFFFFFF/warm'
const pages = openBook(text)
export default pageLine(page)==='B3\tfoil\tB34710@85:c' && saveBook(pages)===text &&
  eq(overview([page,pages[0],page]),[{type:'foil',count:2},{type:'paper',count:1}]) &&
  error(()=>openBook('X\tinvalid\ttest'),'RangeError','unknown material invalid')
"""),
    'press': ('工单排版、容量和跨页分配', """
import {estimate,runOrder,cutPlan} from './index.mjs'
const order=[{id:'w',qty:1},{id:'z',qty:2}]
const left={width:60,height:120,x:0,y:0},right={...left,x:60}
export default estimate(order,2)===2 && eq(cutPlan(order,2),[['w','z'],['z']]) &&
  eq(runOrder(order,'square',{width:60,height:120}),
    [[{id:'w',slot:left},{id:'z',slot:right}],[{id:'z',slot:left}]])
"""),
}


def grade(root):
    tests={k:COMMON+body for k,(_,body) in CHECKS.items()}
    ok=probe(root/'inputs/src',tests)
    return [dict(id=k,passed=ok[k],detail=text) for k,(text,_) in CHECKS.items()]


if __name__=='__main__':
    checks=grade(Path(sys.argv[1]))
    passed=all(row['passed'] for row in checks)
    print(json.dumps(dict(passed=passed,checks=checks)))
    sys.exit(0 if passed else 1)
