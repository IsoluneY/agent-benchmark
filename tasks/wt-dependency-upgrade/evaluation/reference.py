import json
import sys
from pathlib import Path


def solve(workspace):
    read=lambda name:json.loads((workspace/"inputs"/(name+".json")).read_text(encoding="utf-8"))
    deps,advisories,catalogue,policy=map(read,["dependencies","advisories","catalogue","policy"])
    version=lambda text:tuple(map(int,text.split(".")))
    reachable=set();todo=list(deps["production_roots"])
    while todo:
        package=todo.pop()
        if package in reachable:continue
        reachable.add(package);todo.extend(deps["edges"].get(package,[]))
    result=[]
    for package in sorted(reachable):
        installed=deps["installed"][package]
        blocking=[a for a in advisories if a["package"]==package and a["severity"] in policy["blocking_severities"]]
        current=[a for a in blocking if version(a["from"])<=version(installed)<version(a["before"])]
        if not current:continue
        candidates=[candidate for candidate in catalogue[package] if version(candidate)>=version(installed) and version(candidate)[0]==version(installed)[0] and not any(version(a["from"])<=version(candidate)<version(a["before"]) for a in blocking)]
        result.append(dict(package=package,**{"from":installed,"to":min(candidates,key=version)},advisories=sorted(a["id"] for a in current)))
    return dict(upgrades=result)


def main(workspace):
    out=workspace/"out";out.mkdir(exist_ok=True)
    (out/"upgrade-plan.json").write_text(json.dumps(solve(workspace),indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":main(Path(sys.argv[1]))
