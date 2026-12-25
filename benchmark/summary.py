"""Report author runs without treating slow runs as ordinary losses or wins."""
from benchmark.tasks import ROOT, read_json

FORMAL_SECONDS = 300


def classify(config, result, current, baseline):
    seconds = result.get("elapsed_seconds")
    if type(seconds) not in (int, float) or not 0 <= seconds < float("inf"):
        return "excluded", "invalid_time"
    if seconds > FORMAL_SECONDS:
        return "over_budget", "elapsed_seconds"
    if config.get("mode") != "live":
        return "excluded", "not_live"
    if current is None or config.get("task") != current:
        return "excluded", "other_revision"
    if current["id"].startswith("demo-"):
        return "excluded", "demo"
    if config.get("baseline") != baseline:
        return "excluded", "other_config"
    if result.get("status") != "completed":
        return "excluded", "not_completed"
    score = result.get("score")
    if not isinstance(score, dict) or type(score.get("passed")) is not bool:
        return "excluded", "missing_score"
    return "formal", None


def summarize(root=ROOT):
    baseline = read_json(root / "configs/baseline.json")
    roster = root / "tasks/candidates.json"
    candidates = read_json(roster) if roster.exists() else []
    if (not isinstance(candidates, list) or not all(isinstance(t, str) and t for t in candidates)
            or len(set(candidates)) != len(candidates)):
        raise ValueError("tasks/candidates.json 需要不重复的题目 ID 数组。")
    groups = {"formal": [], "candidates": [], "over_budget": [], "excluded": []}
    for folder in sorted((root / "results").glob("*/*")):
        if not folder.is_dir():
            continue
        # Git can leave nested empty workspace directories after switching branches.
        # Still report incomplete exports when any files are present.
        if not (folder / "config.json").exists() and not any(p.is_file() for p in folder.rglob("*")):
            continue
        config = read_json(folder / "config.json")
        result = read_json(folder / "result.json")
        task_id = folder.parent.name
        spec = root / "tasks" / task_id / "task.json"
        current = read_json(spec) if spec.is_file() else None
        group, reason = classify(config, result, current, baseline)
        if group == "formal" and task_id in candidates:
            group = "candidates"
        score = result.get("score") or {}
        entry = dict(task=task_id, revision=config["task"].get("revision"),
                     run=folder.name, status=result.get("status"),
                     elapsed_seconds=None if reason == "invalid_time" else result.get("elapsed_seconds"),
                     passed=score.get("passed"), earned=score.get("earned"),
                     possible=score.get("possible"))
        if reason:
            entry["reason"] = reason
        groups[group].append(entry)
    formal = groups["formal"]
    return dict(limit_seconds=FORMAL_SECONDS, formal_runs=len(formal),
                candidate_tasks=len(candidates), candidate_runs=len(groups["candidates"]),
                formal_tasks=len({r["task"] for r in formal}),
                passed_runs=sum(r["passed"] for r in formal), **groups)
