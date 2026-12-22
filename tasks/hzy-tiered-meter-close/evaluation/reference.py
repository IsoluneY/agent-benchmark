"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    cfg=inputs["close.json"]
    plans=inputs["plans.json"]
    readings=inputs["meter.json"]
    access=inputs["membership.json"]
    reports={}
    for name,cutoff in cfg["snapshots"].items():
        visible={}
        for eid,rev,arrival,account,utc,units,status in readings:
            if arrival<=cutoff and (eid not in visible or visible[eid][0]<rev):
                visible[eid]=(rev,account,utc,units,status)
        groups={}
        for eid,(rev,account,utc,units,status) in visible.items():
            p=plans[account]
            local=utc+p["offset"] if utc<p["switch_at"] else utc+p["after_offset"]
            if not cfg["local_range"][0]<=local<cfg["local_range"][1]:
                continue
            memberships=[r for r in access if r[0]==account and r[2]<=utc<r[3] and r[4]<=cutoff]
            pool=min(memberships,key=lambda r:(-r[4],-r[5],r[1]))[1] if memberships else account
            groups.setdefault((pool,local//24),[]).append((utc,eid,account,local,units,status))
        per_event={}
        subtotals={}
        audit={}
        previous={}
        for (pool,day),events in sorted(groups.items()):
            prior_day,left=previous.get(pool,(-1,0))
            carry = min(left,cfg["carry_limit"][pool]) if prior_day==day-1 else 0
            allowance=cfg["pool_tier_units"][pool]+carry
            remaining=allowance
            for utc,eid,account,local,units,status in sorted(events):
                p=plans[account]
                if status=="void":
                    units=0
                base=min(units,remaining)
                overflow=units-base
                remaining-=base
                surcharge=p["peak_millicents"]*units if cfg["peak"][0]<=local%24<cfg["peak"][1] else 0
                charge=p["low_millicents"]*base+p["high_millicents"]*overflow+surcharge
                per_event[eid]=dict(revision=visible[eid][0],pool=pool,local_day=day,
                                    base_units=base,overflow_units=overflow,surcharge=surcharge,charge=charge)
                subtotals[account,pool]=subtotals.get((account,pool),0)+charge
            previous[pool]=(day,remaining)
            audit.setdefault(pool,{})[str(day)]=dict(allowance=allowance,carry=carry,remaining=remaining)
        charged={}
        bill={}
        for (account,pool),amount in subtotals.items():
            charged.setdefault(pool,{})[account]=amount
        for pool,accounts in sorted(charged.items()):
            pool_amount=sum(accounts.values())
            rounded=(pool_amount+500)//1000
            cents={account:value//1000 for account,value in accounts.items()}
            pennies=rounded-sum(cents.values())
            largest=sorted(cents,key=lambda a:(-(accounts[a]%1000),a))
            for account in largest[:pennies]:
                cents[account]+=1
            net={a:v for a,v in cents.items()}
            remaining=cfg["pool_credit_cents"][pool]
            for account in sorted(net,key=lambda a:(-cents[a],a)):
                offset=min(remaining,net[account])
                net[account]-=offset
                remaining-=offset
            bill[pool]=dict(precredit_cents=cents,payable_cents=net,unallocated_credit=remaining,
                            subtotal_millicents=pool_amount)
        reports[name]=dict(visible_revisions={eid:r[0] for eid,r in visible.items()},events=per_event,pools=bill,tier_ledger=audit)
    a=reports["preclose"]
    b=reports["final"]
    pool_changes={}
    for pool in sorted(set(a["pools"])|set(b["pools"])):
        before=a["pools"].get(pool,{}).get("payable_cents",{})
        after=b["pools"].get(pool,{}).get("payable_cents",{})
        pool_changes[pool]={account:after.get(account,0)-before.get(account,0) for account in sorted(before.keys()|after.keys())}
    return {"preclose":a,"final":b,"payable_delta":pool_changes}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
