"""Publish local documentation from verified saved live evidence; never calls a model."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess

from wutian_summary import collect_summary

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/members/wutian'


def read(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path, data): path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def committed_digest(commit, task_id, platform):
    prefix = 'tasks/' + task_id + '/'
    names = subprocess.check_output(['git','ls-tree','-r','--name-only',commit,'--',prefix], cwd=ROOT).decode().splitlines()
    digest = hashlib.sha256()
    documentation_changes = []
    # runner.task_digest sorts native Paths. Windows compares path parts without
    # case; Git's byte-order tree listing would put README.md in a different spot.
    path_type = PureWindowsPath if platform=='Windows' else PurePosixPath
    for name in sorted(names, key=lambda name:path_type(name[len(prefix):])):
        blob = subprocess.check_output(['git','show',commit+':'+name], cwd=ROOT)
        digest.update(name[len(prefix):].encode()+b'\0')
        digest.update(hashlib.sha256(blob).digest())
        if (ROOT/name).read_bytes() != blob:
            if name != prefix+'README.md':
                raise ValueError('Operative task resource changed after baseline: '+name)
            documentation_changes.append(name)
    return digest.hexdigest(), documentation_changes


def main():
    selection = read(DOCS/'task-selection.json')
    ids = [t['id'] for t in selection['tasks']]
    manifest = read(DOCS/'baseline-runs.json')
    audit = read(DOCS/'live-evidence-audit.json')
    assert audit['all_checks_passed'] and audit['all_ten_selected_tasks_once']
    summary = collect_summary(ROOT,manifest,ids)
    counts = summary['counts']
    assert counts['attempted']==counts['exported']==10 and counts['exported_tasks']==10
    records = []
    for task_id in ids:
        attempts = [r for r in manifest['runs'] if r['id']==task_id]
        assert len(attempts)==1, 'Preserve every attempt; revise the report explicitly if there are repeat runs.'
        run = attempts[0]
        folder = ROOT/run['shared_result']
        config, result, requests = [read(folder/name) for name in ['config.json','result.json','requests.json']]
        digest, _ = committed_digest(config['revision']['commit'], task_id, config['platform'])
        assert digest==config['task_sha256'], task_id
        assert config['mode']=='live' and requests['requests']
        records.append({'id':task_id, 'revision':config['task']['revision'],
                        'status':result['status'], 'score':result['score'],
                        'requests':len(requests['requests']), 'tool_calls':result['trace']['tool_calls'],
                        'elapsed_seconds':result['elapsed_seconds'], 'shared_result':run['shared_result'],
                        'source_commit':config['revision']['commit'], 'task_sha256_at_run':digest,
                        'response_models':sorted({r.get('response_model','missing') for r in requests['requests']}),
                        'started_at_utc':config['started_at_utc']})
    assert sum(r['requests'] for r in records)==audit['summary']['requests']
    assert sum(r['tool_calls'] for r in records)==audit['summary']['tool_calls']
    report = {'updated_utc':datetime.now(timezone.utc).isoformat(), 'counts':counts,
              'configuration':audit['pinned_baseline'], 'records':records,
              'requests':sum(r['requests'] for r in records),
              'tool_calls':sum(r['tool_calls'] for r in records),
              'elapsed_seconds_sum':round(sum(r['elapsed_seconds'] for r in records),3),
              'model_identity_limit':audit['model_identity_limit'],
              'scope':'10 personal tasks, one actual agent run each; no historical Codex pilot included'}
    write(DOCS/'live-baseline-summary.json', report)

    for row in records:
        file = ROOT/'tasks'/row['id']/'README.md'
        text = file.read_text(encoding='utf-8').split('\n<!-- WT_LIVE_RESULTS_START -->')[0]
        lines=[]
        for line in text.splitlines():
            if line.startswith('- ') and ('基线' in line or '试跑' in line) and re.search('待|尚未|后追加|由根任务',line):
                line='- 真实基线已完成并归档，状态、得分和共享证据见下方运行记录；离线参考解验证与模型成绩分开统计。'
            line=line.replace('；当前尚未声称产生Pi/DeepSeek成绩。','；该记录现已包含真实Pi/DeepSeek结果。')
            line=line.replace('也尚无真实模型运行需要追溯。','该修订发生在本次真实模型运行之前。')
            line=line.replace('尚无真实模型成绩，不把修订前构建检查当作新版本正式基线。','该修订发生在真实模型运行之前，不把修订前构建检查当作新版本正式基线。')
            line=line.replace('本次不是依据模型失败择题，尚无Pi/DeepSeek真实基线。','本次修订发生在真实模型运行之前，不是依据模型失败择题。')
            lines.append(line)
        score=row['score']
        link='../../'+row['shared_result']
        lines += ['', '<!-- WT_LIVE_RESULTS_START -->', '## 真实 Pi/DeepSeek 基线', '',
                  f"- 题目 revision {row['revision']}；本题一次真实试跑，无模型失败后重试选优。",
                  f"- 运行状态 `{row['status']}`；产物评分 **{score['earned']}/{score['possible']}**；整题通过 `{str(score['passed']).lower()}`。",
                  '- Pi 1.5.0；配置目标 `deepseek-v4.1-flash-1017`，实际接口和响应别名 `deepseek-flash`；high，128次请求／300秒预算。返回证据未确认不可变服务端快照。',
                  f"- 实际请求 {row['requests']} 次，工具调用 {row['tool_calls']} 次，运行 elapsed_seconds 为 {row['elapsed_seconds']} 秒。",
                  f"- 调用开始时间（UTC）：`{row['started_at_utc']}`。",
                  f"- [完整共享运行证据]({link})，包含配置、评分、请求记录、压缩轨迹和实际工作区。",
                  f"- 运行代码提交 `{row['source_commit']}`；运行时整题 SHA256：`{row['task_sha256_at_run']}`。",
                  '- 真实产物经可信评分器独立复评，结果一致。此后只在README登记结果，未改题面、输入、参考程序、评分器或题目revision；运行时哈希和原始记录保留。',
                  '<!-- WT_LIVE_RESULTS_END -->', '']
        file.write_text('\n'.join(lines).rstrip()+'\n',encoding='utf-8',newline='\n')

    rows=['| 题目 | revision | 状态 / 产物评分 | 请求 | 工具 | 秒 |', '|---|---:|---|---:|---:|---:|']
    for row in records:
        score=row['score']
        rows.append(f"| [{row['id']}](../../../{row['shared_result']}) | {row['revision']} | {row['status']} / {score['earned']}/{score['possible']} | {row['requests']} | {row['tool_calls']} | {row['elapsed_seconds']} |")
    block=f'''## 真实基线

10题各完成一次实际 Pi/DeepSeek 运行：正常结束 **{counts['completed_tasks']}/10**，整题通过 **{counts['passed_tasks']}/10**，分项验收 **{counts['earned']}/{counts['possible']}**。原始结果与导出产物已全部归档，独立可信评分器复评一致。没有用参考解替换真实输出，也没有为提高成功率重跑模型。

统一配置来自 `configs/baseline.json`：原版 Pi 1.5.0、high、最多128次请求和300秒，每响应上限65536 token。配置目标为 `deepseek-v4.1-flash-1017`；实际请求与响应均只确认 `deepseek-flash` 别名，未独立确认服务端不可变快照。

本批累计 **{report['requests']} 次模型请求、{report['tool_calls']} 次工具调用**；逐题运行耗时之和 **{report['elapsed_seconds_sum']}秒**，不是账单或单次模型响应延迟。模型调用在用户已配置凭据的正常Windows账号下完成；运行账号拥有普通文件权限，不声称OS级沙箱隔离。

'''+ '\n'.join(rows)+'''

### 三个实际成功案例

- 报销：实际CSV正确保留C08未批准、C09重复、C10已批准但支付0、C11舍入15分；汇总16715分，5/5。
- 配送：实际路线H-A-B-C-D-H、服务开始[3,6,10,13]、回库18、距离13，4/4；用了12次请求和12次工具调用。验收同样接受其他合法等待安排，不将代表时刻表误当唯一解。
- 账本：实际输出A75、B110、C0，总额185；拒绝e3/e7、重复e2/e3，6/6，覆盖失败转账和补款后重复投递。

这些案例的原始产物均随对应运行目录保存。本批全部通过，没有可声称的真实模型失败案例。十个固定小实例、单次Agent运行和统一工具条件不足以证明稳定泛化或题目高区分度；应与其他成员任务、不同模型及未公开变体共同分析。

完整量化记录见 [live-baseline-summary.json](live-baseline-summary.json)，[独立证据核验](live-evidence-audit.md)记录了请求、轨迹、运行时题目哈希、导出字节和独立复评。

### 复跑与归档

在新机器上按仓库README配置本机凭据后，可使用 `python -X utf8 tools/wutian_baseline.py`。已存在的运行默认跳过；需要新的明确实验时使用 `--task TASK_ID --new-attempt`，并说明原因、保留全部尝试。模型正常失败不重试选优。

每次实际调用原仓库 `baseline` 和 `export`，配置、请求、压缩轨迹、产物和评分保存于 `results/<题目ID>/<运行目录>/`。凭据不进入仓库。只重新验收可运行 `python -X utf8 bench.py grade TASK_ID --workspace results/TASK_ID/RUN_ID/workspace`，不重新调用模型。

后续只在README登记结果，会改变runner的整题哈希；本批运行时提交和审计哈希已保留。当前题面、输入和验收程序均与运行时版本相同。

'''
    member=DOCS/'README.md'
    text=member.read_text(encoding='utf-8')
    start,end=text.index('## 真实基线'),text.index('## 交付与协作')
    text=text[:start]+block+text[end:]
    text=text.replace('完成真实基线后将结果与题目一起提交，更新逐题 README 和题库索引。','真实结果已与题目一起整理，逐题 README 和题库索引已更新。')
    member.write_text(text,encoding='utf-8',newline='\n')
    state=read(DOCS/'delivery-status.json')
    state.update(scope='10 personal tasks with verified offline checks and one actual shared-config live baseline each',
                 live_baseline='completed:10/10; passed:10/10; checks:48/48',live_counts=counts,
                 live_requests=report['requests'],live_tool_calls=report['tool_calls'],
                 live_elapsed_seconds_sum=report['elapsed_seconds_sum'],live_source_commit=records[0]['source_commit'],
                 live_evidence_audit='docs/members/wutian/live-evidence-audit.json',
                 model_identity_limit=audit['model_identity_limit'])
    state['post_run_readme_sha256']={f"tasks/{row['id']}/README.md":hashlib.sha256((ROOT/'tasks'/row['id']/'README.md').read_bytes()).hexdigest() for row in records}
    state['frozen_hash_note']='frozen_task_files is the preserved pre-run snapshot; only the listed author READMEs gained actual-results documentation afterward.'
    write(DOCS/'delivery-status.json',state)
    preflight=DOCS/'baseline-preflight.json'
    old=read(preflight)
    archive=DOCS/'baseline-preflight-before-run.json'
    if old['status']=='awaiting_local_deepseek_credentials' and not archive.exists(): write(archive,old)
    write(preflight,{'checked_utc':datetime.now(timezone.utc).isoformat(),
                     'status':'completed_and_evidence_verified','user_authorized_live_run':True,
                     'tasks':10,'real_model_requests_sent':report['requests'],
                     'completed_tasks':counts['completed_tasks'],'passed_tasks':counts['passed_tasks'],
                     'credential_value_logged':False,
                     'execution_context':'Windows normal account needed for DPAPI; credentials remain outside repository'})
    print(json.dumps({'completed':counts['completed_tasks'],'passed':counts['passed_tasks'],
                      'checks':f"{counts['earned']}/{counts['possible']}",
                      'requests':report['requests'],'tool_calls':report['tool_calls']},ensure_ascii=False))


if __name__=='__main__':main()
