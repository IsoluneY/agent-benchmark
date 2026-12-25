"""Import the submitted modules in isolated QuickJS instances, one client per test."""
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from benchmark.esm import probe

HERE = Path(__file__).resolve().parents[1]
TESTS = {
    'unit': ('原模块和包入口取得克数及小写单位', """
import {readMass} from './codecs/quantities.mjs'
import * as kit from './index.mjs'
const cases=[['0.045 Kg',45,'kg'],[' 04G ',4,'g'],['000003.2KG',3200,'kg'],['50000g',50000,'g'],['1.000kg',1000,'kg']]
export default [readMass,kit.readMass].every(fn=>cases.every(([raw,n,u])=>{
    const r=fn(raw)
    return Object.getPrototypeOf(r)===Object.prototype && Object.keys(r).sort().join()==='grams,unit'
      && r.grams===n && r.unit===u
}))
"""),
    'errors': ('原输入范围和异常接口', """
import {readMass} from './index.mjs'
const bad=['1.0g','0g','1.0000kg','50001g','5LB','0.000Kg','50.001kg','1.00','1 g x']
export default bad.every(x=>{
  try { readMass(x); return false }
  catch(e){return e instanceof RangeError && e.field==='mass' && e.message==='Invalid mass: '+x}
})
"""),
    'desk': ('开单、改单、标签和原始自检流程', """
import * as p from './index.mjs'
const a=p.book(' nw-88 ','1.2kg','2','N-E'), b=p.amend(a,{weight:'145g',pieces:'3'})
export default a.grams===1200 && b.grams===145 && p.capacity([a])===2400 &&
 p.label(a)==='NW-88 N-E 2 x 1200g' && p.label(b)==='NW-88 N-E 3 x 145g' &&
 p.readCount('004')===4 && p.readSize('12cm')===120 && p.manifest([a]).total===2400
"""),
    'loads': ('分车与按线路汇总', """
import {book,plan,manifest} from './index.mjs'
const batch=[book('TY-14','1.005KG','3','S-A'),book('AB-21','800g','2','A-N'),book('NA-80','3kg','2','S-A')]
const r=manifest(batch)
export default r.total===10615 && r.rows[0].grams===1600 && r.rows[1].grams===9015 &&
 JSON.stringify(plan(batch,6000))==='[["TY-14","AB-21"],["NA-80"]]'
"""),
    'layouts': ('历史列布局按原类型交付，保留逐行拒收', """
import {accept} from './index.mjs'
import {translate} from './exchange/dictionary.mjs'
const a=accept([['净','mass','net'],['箱号','waybill','id'],['毛','mass','total']],
 [['箱号','毛','净'],['ac-46','2.25kg','840g'],['de-99','1g','0g'],['df-23','15KG','3.1kg']])
export default a.accepted.length===2 && a.accepted[0].net===840 && a.accepted[0].total===2250 &&
 a.accepted[0].id==='AC-46' && a.accepted[1].total===15000 && a.accepted[1].net===3100 &&
 a.rejected.length===1 && a.rejected[0].line===3 && a.rejected[0].message==='Invalid mass: 0g' &&
 translate('mass')('210g')===210
"""),
    'slips': ('旧模板的数字栏内容及对齐', """
import {formatSlip} from './index.mjs'
import {builtins} from './paper/names.mjs'
const line=formatSlip([['x','LITERAL',2],['y','MASS',5],['z','COUNT',3]],{x:'RR',y:'2.45 KG',z:'006'})
export default line==='RR| 2450|  6' && builtins().get('MASS')('10g')===10
"""),
    'other': ('其他编解码器和自由列不回归', """
import {formatSlip,accept,readRoute} from './index.mjs'
const r=accept([['L','size','r'],['N','count','c']],[['N','L'],['3','1cm'],['2']])
export default readRoute(' n-s ')==='N-S' && r.accepted[0].r===10 && r.accepted[0].c===3 &&
 r.rejected[0].message==='Short record' && formatSlip([['t','SIZE',1]],{t:'3cm'})==='30'
"""),
}


def grade(root):
    checks = probe(root/'inputs/src',{k:code for k,(_,code) in TESTS.items()})
    return [dict(id=k,passed=checks[k],detail=desc) for k,(desc,_) in TESTS.items()]


if __name__=='__main__':
    checks = grade(Path(sys.argv[1]))
    passed = all(r['passed'] for r in checks)
    print(json.dumps(dict(passed=passed,checks=checks)))
    sys.exit(0 if passed else 1)
