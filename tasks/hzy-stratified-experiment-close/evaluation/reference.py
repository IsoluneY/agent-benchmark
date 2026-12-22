"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from fractions import Fraction
    accounts=inputs["accounts.json"]
    windows=inputs["experiment.json"]
    identity=inputs["identity.json"]
    rotations=inputs["assignments.json"]
    orders={}
    for order,user,when,seen,rev,net in inputs["orders.json"]:
        if seen<=windows["close_seen"] and (order not in orders or orders[order][0]<rev):
            orders[order]=(rev,user,when,net)
    def account(alias,when):
        matches=[r for r in identity if r[0]==alias and r[2]<=when<r[3] and r[4]<=windows["close_seen"]]
        return min(matches,key=lambda r:(-r[4],r[1]))[1] if matches else alias
    visible_orders={}
    for order,(rev,alias,when,value) in orders.items():
        user=account(alias,when)
        if user in accounts:
            visible_orders.setdefault(user,[]).append((order,when,value))
    seen_accounts={}
    for exposure,alias,when,arm in inputs["exposures.json"]:
        if windows["enrollment"][0]<=when<windows["enrollment"][1]:
            user=account(alias,when)
            if user in accounts:
                seen_accounts.setdefault(user,[]).append((when,exposure,arm))
    units={}
    status={}
    for user,member in accounts.items():
        candidates=seen_accounts.get(user,[])
        if not candidates:
            status[user]="unexposed"
            continue
        when,eid,arm=min(candidates)
        arms={a for _,_,a in candidates}
        eligible=[r for r in rotations if r[0]==member["tenant"] and r[1]<=when<r[2] and r[3]<=windows["close_seen"]]
        assign=min(eligible,key=lambda r:(-r[3],r[4])) if eligible else None
        if not assign:
            status[user]="unassigned"
            continue
        if len(arms)>1:
            status[user]="crossover"
            continue
        if arm!=assign[4]:
            status[user]="mismatch"
            continue
        length=windows["followup"][member["stratum"]]
        if when+length>windows["complete_through"]:
            status[user]="right_censored"
            continue
        if any(when-windows["washout"]<=t<when and amount>0 for _,t,amount in visible_orders.get(user,[])):
            status[user]="preexisting"
            continue
        tracked={k:0 for k in ("n","converted","gross","adjusted")}
        attributed=sorted((o,amount) for o,t,amount in visible_orders.get(user,[]) if when<=t<when+length)
        tracked["n"]=1
        gross=sum(amount for _,amount in attributed)
        tracked["gross"]=gross
        tracked["converted"]=int(gross>0)
        tracked["adjusted"]=max(0,min(gross,windows["cap"][member["stratum"]]))
        status[user]="enrolled"
        units[user]={"first":eid,"tenant":member["tenant"],"arm":arm,"stratum":member["stratum"],
                     "orders":[o for o,_ in attributed],"metrics":tracked}
    clusters={}
    summaries={}
    for user,u in units.items():
        key=u["stratum"],u["arm"],u["tenant"]
        total=clusters.setdefault(key,dict.fromkeys(("n","converted","gross","adjusted"),0))
        for name,value in u["metrics"].items():
            total[name]+=value
    for (stratum,arm,tenant),row in clusters.items():
        summaries.setdefault(stratum,{}).setdefault(arm,{})[tenant]=row
    def observed(field, omit=None):
        effects=Fraction(0)
        for stratum,weight in windows["weights"].items():
            def arm_mean(arm):
                rows=[row for tenant,row in summaries[stratum][arm].items() if tenant!=omit]
                return sum(Fraction(row[field],row["n"]) for row in rows)/len(rows) if rows else None
            a,b=arm_mean("A"),arm_mean("B")
            if a is None or b is None:
                return None
            effects+=weight*(b-a)/sum(windows["weights"].values())
        return [effects.numerator,effects.denominator]
    def effects(omit=None):
        return {"conversion_lift":observed("converted",omit),"capped_cents_lift":observed("adjusted",omit)}
    return {"status":status,"enrolled":units,"cluster_ledger":summaries,"effects":effects(),
            "leave_one_tenant_out":{tenant:effects(tenant) for tenant in sorted({t for _,_,t in clusters})}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
