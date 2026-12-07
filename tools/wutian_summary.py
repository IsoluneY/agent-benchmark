"""Refresh the member submission index from actual verification and live-run records."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/members/wutian'


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def main():
    selection = read(DOCS / 'task-selection.json')
    verification = read(DOCS / 'verification.json')
    assert verification['all_verified'] and verification['tasks'] == 10
    records = {r['id']:r for r in verification['records']}
    manifest = read(DOCS / 'baseline-runs.json') if (DOCS / 'baseline-runs.json').exists() else {'runs':[]}
    lines = ['## 吴阗个人题目（10道）', '',
             '题目与验收验证状态来自 [实际检查记录](../docs/members/wutian/verification.json)。真实模型结果只登记导出的 live 记录，参考解和模拟接口不算模型成绩。', '',
             '| 题目ID / revision | 目标能力 | 参考解 / 关键反例 | Pi/DeepSeek 基线 |', '|---|---|---|---|']
    pr = ['# 吴阗个人10题', '', '成员：吴阗（241880362）；个人分支：`members/wutian`。', '',
          '新增10道原创合成业务任务，按小组原生接口完成输入、可计算参考解、独立评分器、关键反例及回归检查。材料改编自此前本地候选池，AI辅助过程和旧预实验范围在逐题README中披露。', '',
          '## 逐题结果', '', '| ID / revision | 目标 / 交付物 | check：参考 / 反例 | live结果及共享证据 |', '|---|---|---|---|']
    live_count=0
    for task in selection['tasks']:
        task_id = task['id']
        spec = read(ROOT / 'tasks' / task_id / 'task.json')
        report = records[task_id]['report']
        ref, neg = report['reference.py'], report['negative.py']
        scores = f"{ref['earned']}/{ref['possible']} / {neg['earned']}/{neg['possible']}（关键反例已拒绝）"
        runs = [r for r in manifest['runs'] if r['id']==task_id]
        live = '待配置凭据后实际运行'
        index_live = live
        if runs:
            live_count+=1
            live_parts=[]
            for run in runs:
                result=run.get('result') or {}
                score=result.get('score')
                score_text=f"{score['earned']}/{score['possible']}" if score else '无有效评分'
                path=run.get('shared_result')
                live_parts.append(f"{result.get('status','unknown')}，{score_text}" + (f"；[{Path(path).name}](../../../{path})" if path else '；未导出'))
            live='<br>'.join(live_parts)
            index_live=live.replace('](../../../results/','](../results/')
        lines.append(f"| [{task_id}](./{task_id}) / {spec['revision']} | {task['focus']} | {scores} | {index_live} |")
        pr.append(f"| `{task_id}` / {spec['revision']} | {task['focus']}；{spec['deliverable']} | {scores} | {live} |")
    lines += ['', '核算、边界与格式等价检查详见各题 README。个人范围和来源映射见 [个人材料](../docs/members/wutian/README.md)。']
    index_path=ROOT/'tasks/README.md'
    original=index_path.read_text(encoding='utf-8')
    marker='\n<!-- WUTIAN_TASKS_START -->'
    if marker in original: original=original.split(marker)[0]
    index_path.write_text(original.rstrip()+marker+'\n'+'\n'.join(lines)+'\n<!-- WUTIAN_TASKS_END -->\n',encoding='utf-8')
    pr += ['', '## 运行与验证', '',
           '- `python -X utf8 tools/wutian_verify.py`：10题参考全通过、关键反例均被拒绝。',
           '- `python -X utf8 -m unittest discover -s tests`：详细运行结果见个人目录的 `test-results.json`。',
           '- `python -X utf8 tools/wutian_baseline.py`：原版Pi与共享DeepSeek配置，正常模型失败保留，不自动重试挑选。',
           '- `python -X utf8 tools/wutian_package.py`：打包可独立运行的框架与个人题目。', '',
           f'当前已有真实运行记录的个人题数：{live_count}/10。'+('全部10题已有live记录；请逐条检查状态与得分。' if live_count==10 else '其余题目的正式基线尚未完成，当前材料不宣称已满足该项。'), '',
           '保持统一Pi/模型/预算配置，未改动其他成员题目。旧Codex预实验不作为本批正式结果。', '',
           '## 合并前状态', '',
           '- [x] 10题输入、题面、参考解、反例和独立验收接口齐全。',
           '- [x] 实际check及分项评分可复核。',
           ('- [x] 每题真实基线均有记录，结果状态详见表格。' if live_count==10 else '- [ ] 每题真实基线及共享轨迹：等待本机凭据后补跑。'),
           '- [ ] 成员最终人工复核与小组PR审核。', '']
    (DOCS/'PR.md').write_text('\n'.join(pr),encoding='utf-8')
    print('Registered ten tasks; live tasks:',live_count)


if __name__=='__main__': main()
