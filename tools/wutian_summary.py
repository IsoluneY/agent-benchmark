"""Refresh the member submission index from actual verification and live-run records."""
import json
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/members/wutian'


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def valid_score(score):
    if not isinstance(score, dict):
        return False
    checks = score.get('checks')
    if not isinstance(checks, list) or not checks:
        return False
    if not all(isinstance(check, dict) and isinstance(check.get('id'), str) and check['id']
               and type(check.get('passed')) is bool and isinstance(check.get('detail'), str)
               for check in checks):
        return False
    earned = sum(check['passed'] for check in checks)
    return (len({check['id'] for check in checks}) == len(checks)
            and type(score.get('earned')) is int and score['earned'] == earned
            and type(score.get('possible')) is int and score['possible'] == len(checks)
            and type(score.get('passed')) is bool and score['passed'] == (earned == len(checks)))


def evidence(directory, task_id):
    """Check saved metadata, without running the model or grading candidate code."""
    try:
        config, result = read(directory / 'config.json'), read(directory / 'result.json')
        if config.get('mode') != 'live' or config.get('task', {}).get('id') != task_id:
            return None, '配置不是该题的live运行'
        if not isinstance(result, dict) or not isinstance(result.get('status'), str) or not result['status']:
            return None, '结果状态无效'
        score = result.get('score')
        score_path = directory / 'score.json'
        if score is not None:
            if not valid_score(score) or read(score_path) != score:
                return None, 'result.json与score.json评分不一致或无效'
        elif score_path.exists() or result['status'] == 'completed':
            return None, '结果缺少一致的评分'
        return (config, result), None
    except (OSError, ValueError, TypeError, AttributeError):
        return None, '配置、结果或评分文件缺失或无法读取'


def record_path(root, value, prefix, task_id=None):
    """Only accept the ordinary repository-relative paths written by the runner."""
    if not isinstance(value, str) or '\\' in value:
        return None
    parts = PurePosixPath(value).parts
    expected = 3 if task_id else 2
    if (len(parts) != expected or parts[0] != prefix or any(part in {'.', '..'} for part in parts)
            or (task_id and parts[1] != task_id)):
        return None
    path = root.joinpath(*parts)
    if any(parent.is_symlink() or parent.is_junction()
           for parent in [path, *path.parents] if parent != root and root in parent.parents):
        return None
    return path


def audit_attempt(task_id, record, root=None):
    root = ROOT if root is None else root
    audit = dict(task_id=task_id, attempted=True, live_valid=False, exported=False,
                 completed=False, passed=False, score=None, status='unknown', path=None, issues=[])
    registered = record.get('result')
    if isinstance(registered, dict):
        audit['status'] = registered.get('status', 'unknown')
    source = record_path(root, record.get('run'), 'runs')
    shared = record_path(root, record.get('shared_result'), 'results', task_id)
    local_data = shared_data = None
    local_present = source is not None and source.exists()
    if source is None:
        audit['issues'].append('原始运行路径无效')
    elif local_present:
        local_data, problem = evidence(source, task_id)
        if problem:
            audit['issues'].append('本地证据：' + problem)
    if record.get('shared_result'):
        if shared is None or not shared.is_dir() or (source and shared.name != source.name):
            audit['issues'].append('共享结果路径无效或缺失')
        else:
            shared_data, problem = evidence(shared, task_id)
            if problem:
                audit['issues'].append('共享证据：' + problem)
            if record.get('export_exit_code') != 0:
                audit['issues'].append('导出退出码不是0')
                shared_data = None
    else:
        audit['issues'].append('未导出')
    data = local_data or (shared_data if not local_present else None)
    if data is None:
        if not local_present and shared_data is None:
            audit['issues'].append('无可核验的live证据')
    elif registered != data[1]:
        audit['issues'].append('登记结果与运行证据不一致')
    else:
        audit.update(live_valid=True, status=data[1]['status'], score=data[1].get('score'))
    if shared_data is not None and audit['live_valid']:
        if shared_data != data:
            audit['issues'].append('共享证据与本地证据不一致')
        elif shared_data[1] != registered:
            audit['issues'].append('登记结果与共享证据不一致')
        elif source is not None:
            audit.update(exported=True, path=shared.relative_to(root).as_posix())
    audit['completed'] = audit['exported'] and audit['status'] == 'completed'
    audit['passed'] = audit['completed'] and audit['score'] is not None and audit['score']['passed']
    return audit


def summarize(audits):
    counts = {}
    for state in ('attempted', 'live_valid', 'exported', 'completed', 'passed'):
        matching = [run for run in audits if run[state]]
        counts[state] = len(matching)
        counts[state + '_tasks'] = len({run['task_id'] for run in matching})
    scored = [run['score'] for run in audits if run['exported'] and run['score'] is not None]
    counts.update(earned=sum(score['earned'] for score in scored),
                  possible=sum(score['possible'] for score in scored), scored=len(scored))
    return counts


def collect_summary(root, manifest, task_ids):
    """Return portable counts and every attempt, including failures and evidence issues.

    ``tasks`` maps each selected ID to its audit_attempt dictionaries. ``counts``
    contains attempted/live_valid/exported/completed/passed attempt counts and
    their *_tasks unique-task counts, plus earned/possible/scored for all valid
    exported scores. Missing raw runs are allowed when the export is valid.
    """
    root = Path(root)
    tasks = {task_id: [audit_attempt(task_id, run, root) for run in manifest['runs'] if run['id'] == task_id]
             for task_id in task_ids}
    return {'counts': summarize([run for runs in tasks.values() for run in runs]), 'tasks': tasks}


def summary_lines(counts):
    return [
        f"基线尝试：{counts['attempted_tasks']}/10题、{counts['attempted']}次；"
        f"核验为live：{counts['live_valid_tasks']}/10题、{counts['live_valid']}次；"
        f"导出且证据一致：{counts['exported_tasks']}/10题、{counts['exported']}次。",
        f"有效导出中completed：{counts['completed']}次；全项通过：{counts['passed']}次"
        f"（涉及{counts['passed_tasks']}/10题）；分项累计：{counts['earned']}/{counts['possible']}"
        f"（{counts['scored']}次有效导出评分，含未完成运行的已保存评分；多次尝试全部计入）。",
        'live核验仅检查已保存配置与评分的一致性；completed表示流程完成，全项通过还要求评分全部通过。',
    ]


def attempt_text(audit, number, link_prefix):
    score = audit['score']
    text = f"第{number}次：{audit['status']}，" + (f"{score['earned']}/{score['possible']}" if score else '无有效评分')
    text += '；live已核验' if audit['live_valid'] else '；live未核验'
    if audit['exported']:
        text += f"；已导出；[{Path(audit['path']).name}]({link_prefix}{audit['path']})"
    if audit['issues']:
        text += '；' + '；'.join(audit['issues'])
    return text


def main():
    selection = read(DOCS / 'task-selection.json')
    verification = read(DOCS / 'verification.json')
    assert verification['all_verified'] and verification['tasks'] == 10
    records = {r['id']:r for r in verification['records']}
    manifest = read(DOCS / 'baseline-runs.json') if (DOCS / 'baseline-runs.json').exists() else {'runs':[]}
    summary = collect_summary(ROOT, manifest, [task['id'] for task in selection['tasks']])
    audits, counts = summary['tasks'], summary['counts']
    overview = summary_lines(counts)
    lines = ['## 吴阗个人题目（10道）', '',
             '题目与验收验证状态来自 [实际检查记录](../docs/members/wutian/verification.json)。真实模型成绩仅统计证据一致的导出live记录，参考解和模拟接口不算模型成绩。', '',
             *overview, '',
             '| 题目ID / revision | 目标能力 | 参考解 / 关键反例 | Pi/DeepSeek 基线 |', '|---|---|---|---|']
    pr = ['# 吴阗个人10题', '', '成员：吴阗（241880362）；个人分支：`members/wutian`。', '',
          '新增10道原创合成业务任务，按小组原生接口完成输入、可计算参考解、独立评分器、关键反例及回归检查。材料改编自此前本地候选池，AI辅助过程和旧预实验范围在逐题README中披露。', '',
          '## 逐题结果', '', '| ID / revision | 目标 / 交付物 | check：参考 / 反例 | live结果及共享证据 |', '|---|---|---|---|']
    for task in selection['tasks']:
        task_id = task['id']
        spec = read(ROOT / 'tasks' / task_id / 'task.json')
        report = records[task_id]['report']
        ref, neg = report['reference.py'], report['negative.py']
        scores = f"{ref['earned']}/{ref['possible']} / {neg['earned']}/{neg['possible']}（关键反例已拒绝）"
        runs = audits[task_id]
        live = '尚无基线尝试记录'
        index_live = live
        if runs:
            live = '<br>'.join(attempt_text(run, number, '../../../') for number, run in enumerate(runs, 1))
            index_live = '<br>'.join(attempt_text(run, number, '../') for number, run in enumerate(runs, 1))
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
           *overview, '',
           '保持统一Pi/模型/预算配置，未改动其他成员题目。旧Codex预实验不作为本批正式结果。', '',
           '## 合并前状态', '',
           '- [x] 10题输入、题面、参考解、反例和独立验收接口齐全。',
           '- [x] 实际check及分项评分可复核。',
           ('- [x] 每题真实尝试及共享证据齐全，完成与通过状态详见表格。' if counts['exported_tasks']==10 else '- [ ] 每题真实基线及共享证据：尚未全部完成有效导出。'),
           '- [ ] 成员最终人工复核与小组PR审核。', '']
    (DOCS/'PR.md').write_text('\n'.join(pr),encoding='utf-8')
    print('Registered ten tasks;', *overview, sep='\n')


if __name__=='__main__': main()
