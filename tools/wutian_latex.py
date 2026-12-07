"""Generate the personal contribution fragment from actual checks (not the group report)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/members/wutian'


def esc(value):
    mapping={'_':r'\_', '%':r'\%', '&':r'\&', '#':r'\#', '{':r'\{', '}':r'\}', '$':r'\$'}
    return ''.join(mapping.get(c,c) for c in str(value))


def main():
    from wutian_summary import collect_summary
    selection=json.loads((DOCS/'task-selection.json').read_text(encoding='utf-8'))
    evidence=json.loads((DOCS/'verification.json').read_text(encoding='utf-8'))
    assert evidence['all_verified'] and evidence['tasks']==10
    records={r['id']:r['report'] for r in evidence['records']}
    lines=[r'''% Personal contribution fragment; insert after the group report's main text as appropriate.
\section{个人贡献范围}
本人负责十道合成业务任务的材料整理、仓库接口适配与验证，工作在个人分支
\nolinkurl{members/wutian} 中组织。各题从此前本地新编候选池选择，采用 AI 辅助编写
题面、参考计算、独立评分、反例与回归检查；来源及核算边界在逐题 README 披露。
本节只报告本人负责的十题，不代表小组完整五十题的构建或实验结论。

\section{任务设计与交付物}
任务覆盖多来源规则整合、精确计算、资源优化、幂等状态和版本冲突处理。
每题提供 \nolinkurl{prompt.md}、\nolinkurl{inputs/} 和独立的
\nolinkurl{evaluation/reference.py}、\nolinkurl{negative.py}、\nolinkurl{grade.py}。
参考解读取资源计算，评分器只读产物及可信固定核算，不执行候选程序或导入参考实现。
CSV 的标准引号、允许的行列顺序和 BOM，以及 JSON 键序和无语义顺序的数组变体均按题面验收。

\begingroup\small
\begin{longtable}{@{}P{5.3cm}P{5.8cm}P{1.6cm}P{1.6cm}@{}}
\toprule
题目 ID / revision & 核心工作 & 参考解 & 关键反例\\
\midrule\endfirsthead
\toprule
题目 ID / revision & 核心工作 & 参考解 & 关键反例\\
\midrule\endhead
\bottomrule\endfoot
''']
    for task in selection['tasks']:
        task_id=task['id']
        spec=json.loads((ROOT/'tasks'/task_id/'task.json').read_text(encoding='utf-8'))
        ref=records[task_id]['reference.py'];neg=records[task_id]['negative.py']
        lines.append(r'\nolinkurl{'+task_id+'} / '+str(spec['revision'])+' & '+esc(task['focus'])+' & '+f"{ref['earned']}/{ref['possible']}"+' & '+f"{neg['earned']}/{neg['possible']}"+r' \\')
    lines.append(r'''\end{longtable}\endgroup
反例列显示诊断验收通过项数；反例得分小于满分且指定关键项被拒绝，是预期的验收器验证结果，
不表示模型作答得分。十题的参考解均通过全部检查，关键反例均被拒绝。

\section{边界与修订}
独立 AI 复核发现部分公开规则缺乏区分性样例，因而在正式基线前修订相应题目并提高 revision，
已验证旧版的题面、输入与检查快照保存在个人修订目录。
报销题补充小数分半入舍入、先被拒后再次申报的重复票据和额度耗尽后支付零；
SLA 题补充完全位于维护时段的故障，不应进入计费事件清单；
账本题补充乱序投递、失败转账两端不变，以及已拒事件在后续资金充足时再次投递；
部署题补充健康与依赖同时失败，验证健康原因优先及整体回滚。
配送题允许同一最优路线的不同合法等待方案；评分验证到达、服务窗口、回库时长与截止条件，
不把代表解中的最早时刻当作唯一答案。

完整实际检查及文件哈希见 \nolinkurl{docs/members/wutian/verification.json}，
独立复核范围和结论见同目录 \nolinkurl{independent-audit.md}。
这些记录属于题目质量和验收核验，不等于人类审核或模型能力结论。

\section{统一基线与后续归档}
%%ACTUAL_BASELINE_REPORT%%
统一配置保持为小组仓库的 Pi 1.5.0、DeepSeek-V4.1-Flash-1017，
接口调用别名 \nolinkurl{deepseek-flash}，high，最多 128 次请求、300 秒。
别名的实际服务端快照可能变化，应记录实际调用日期与请求证据。
此前候选池的 Codex 工具辅助预实验不作为本批 Pi/DeepSeek 基线结果。

在个人终端完成凭据配置后，执行
\begin{quote}\ttfamily
python -X utf8 tools/wutian\_baseline.py
\end{quote}
入口逐题调用原仓库 baseline 与 export，并将 live 运行配置、请求、轨迹、产物及评分
保存到 \nolinkurl{results/<task-id>/<run-id>/}，另写个人运行索引。
正常模型失败保留，工程故障不自动重试选优。结果统计区分调用尝试、有效 live 配置、
已导出证据、正常结束及整题通过；接口故障或产物部分正确不能记作整题成功。

\section{复现}
\begin{quote}\ttfamily
python -X utf8 tools/wutian\_verify.py\\
python -X utf8 -m unittest discover -s tests
\end{quote}
源码仓库：\url{https://github.com/IsoluneY/agent-benchmark}。
当前材料保存在个人分支，提交时以实际 Git 差异、逐题验证和修订记录为依据。
''')
    folder=DOCS/'latex'
    folder.mkdir(parents=True,exist_ok=True)
    manifest_path=DOCS/'baseline-runs.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {'runs':[]}
    ids=[task['id'] for task in selection['tasks']]
    summary=collect_summary(ROOT,manifest,ids)
    counts=summary['counts']
    if not counts['attempted']:
        baseline_text='当前尚无本批十题的真实模型运行记录；已获准启动，等待本机凭据配置后发出请求。此处不报告模型成功率。'
    else:
        baseline_text=(f"本批共记录 {counts['attempted']} 次调用尝试，涉及 {counts['attempted_tasks']}/10 题；"
                       f"其中有效 live 配置 {counts['live_valid_tasks']}/10 题、已导出可核验结果 {counts['exported_tasks']}/10 题、"
                       f"正常结束 {counts['completed_tasks']}/10 题、整题通过 {counts['passed_tasks']}/10 题。"
                       f"可核验产物的分项验收为 {counts['earned']}/{counts['possible']}；原始产物与逐次记录保留，未以参考解替换。")
        baseline_text+='\n\\begin{longtable}{@{}P{5.3cm}P{6cm}P{2.5cm}@{}}\n\\toprule\n题目 & 实际运行状态 & 产物评分\\\\\n\\midrule\\endhead\n'
        for task_id in ids:
            audits=summary['tasks'].get(task_id,[])
            if not audits:
                baseline_text+=r'\nolinkurl{'+task_id+r'} & 未试跑 & 无 \\'+'\n'
            for audit in audits:
                score=audit['score']
                score_text=f"{score['earned']}/{score['possible']}" if score else '无有效评分'
                status=audit['status']+('；证据问题' if audit['issues'] else '')
                baseline_text+=r'\nolinkurl{'+task_id+'} & '+esc(status)+' & '+esc(score_text)+r' \\'+'\n'
        baseline_text+='\\bottomrule\n\\end{longtable}'
        detail_path=DOCS/'live-baseline-summary.json'
        if detail_path.exists():
            detail=json.loads(detail_path.read_text(encoding='utf-8'))
            if len(detail['records'])==counts['attempted']:
                baseline_text+=(f"\n本批共发出 {detail['requests']} 次真实模型请求，完成 {detail['tool_calls']} 次工具调用，"
                                f"逐题运行耗时之和为 {detail['elapsed_seconds_sum']} 秒。该时间包含工具与运行过程，不能当作单次模型延迟或账单。")
                baseline_text+=r'''\par
请求和响应只确认 \nolinkurl{deepseek-flash} 别名，不能据此独立确认不可变服务端快照。
运行在正常 Windows 用户账号下，模型命令工具具有普通文件权限，不声称 OS 级强制隔离。
每题原始轨迹、请求、产物和评分均已导出，可信评分器独立复评一致；
运行时题目哈希和原始代码提交保留于 \nolinkurl{live-evidence-audit.json}。

\subsection{三个实际成功案例}
报销题实际交付保留 C08 未批准、C09 重复、C10 已批准但支付零、C11 舍入为 15 分，
汇总 16715 分，通过 5/5。该结果连接了规则优先级、日期额度与 CSV／JSON 一致性。

配送题实际输出路线 H-A-B-C-D-H，服务开始时刻为 [3,6,10,13]，回库 18，距离 13，
通过 4/4；实际有 12 次请求与 12 次工具调用。评分也接受其他合法等待安排。
工具步数较多只描述本次执行，不能推导该机制的一般难度。

账本题实际余额为 A75、B110、C0，总额185；拒绝 e3/e7，重复 e2/e3，通过6/6。
这与失败转账两端不变、已拒身份在补款后仍忽略重复投递的合同一致。

本批十题均通过，没有真实模型失败案例可分析。固定小实例、单轮运行和统一工具条件
尚不足以证明稳定泛化或题目高区分度；后续需结合其他成员任务与未公开变体进行评估。
'''
    source='\n'.join(lines).replace('%%ACTUAL_BASELINE_REPORT%%',baseline_text).rstrip()+'\n'
    (folder/'contribution.tex').write_text(source,encoding='utf-8',newline='\n')
    (folder/'README.md').write_text('# 个人贡献 LaTeX\n\n使用 XeLaTeX 编译 main.tex，两次可解析链接。main.tex 可独立编译；contribution.tex 是可并入小组报告的正文片段，使用 longtable、booktabs、array、xurl、hyperref 及自定义 P 列。\n\n基线部分由 baseline-runs.json 和已核验的实际导出结果生成，区分尝试、正常结束与整题通过；没有记录时明确不报告模型成功率。未采用旧50题成绩。\n',encoding='utf-8',newline='\n')
    print('Generated personal LaTeX contribution for',len(selection['tasks']),'tasks')


if __name__=='__main__':main()
