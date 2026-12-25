"""Probe ES modules in memory, in a fresh QuickJS WASM instance for each test."""
import json
from pathlib import Path
import subprocess

from benchmark.tasks import tool_env


def probe(source, tests):
    runner = Path(__file__).resolve().with_name('esm.mjs')
    failed = dict.fromkeys(tests, False)
    sources = {}
    size = 0
    try:
        if source.is_symlink() or source.is_junction() or not source.is_dir():
            return failed
        for f in source.rglob('*'):
            if f.is_symlink() or f.is_junction():
                return failed
            if f.suffix != '.mjs' or not f.is_file():
                continue
            size += f.stat().st_size
            if size > 2_000_000:
                return failed
            sources[f.relative_to(source).as_posix()] = f.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError):
        return failed
    data = json.dumps(dict(sources=sources, tests=tests)).encode('ascii')
    try:
        proc = subprocess.run(['node', str(runner)], cwd=runner.parent, env=tool_env(),
                              input=data, capture_output=True, timeout=22)
    except subprocess.TimeoutExpired:
        return failed
    if proc.returncode:
        raise RuntimeError('无法启动 QuickJS 隔离评分，请检查 Node 和 pnpm install --frozen-lockfile。'
                           + proc.stderr.decode('utf-8', errors='replace')[:400])
    result = json.loads(proc.stdout)
    if result.keys()!=tests.keys() or any(type(v) is not bool for v in result.values()):
        raise RuntimeError('QuickJS 未返回完整的测试结果。')
    return result
