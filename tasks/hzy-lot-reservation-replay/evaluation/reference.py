"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from copy import deepcopy
    parameters=inputs["policy.json"]
    events=inputs["journal.json"]
    records={}
    for record in events:
        identity=record["event"][0]
        if record["posted"]<=parameters["known"] and (identity not in records or record["rev"]>records[identity]["rev"]):
            records[identity]=record
    snapshots={}
    for cutoff in parameters["days"]:
        lots={}
        live={}
        events={}
        receipts={}
        for row in sorted(records.values(),key=lambda item:(item["tick"],item["seq"])):
            day=row["tick"]
            if day>cutoff:
                break
            eid,op,*args=row["event"]
            if op=="void":
                events[eid]="void"
            elif op=="receive":
                lot,sku,site,exp,units=args
                lots[site,lot]=dict(sku=sku,expiry=exp,free=units,held=False)
                events[eid]="received"
            elif op=="hold":
                site,lot,state=args
                lots[site,lot]["held"]=state
                events[eid]="held" if state else "released"
            elif op=="transfer":
                lot,origin,dest,units=args
                source=lots[origin,lot]
                if source["held"] or source["free"]<units:
                    events[eid]="transfer_rejected"
                else:
                    source["free"]-=units
                    other=lots.setdefault((dest,lot),dict(sku=source["sku"],expiry=source["expiry"],free=0,held=False))
                    other["free"]+=units
                    events[eid]="transferred"
            elif op=="cancel":
                order,=args
                if order not in live:
                    events[eid]="not_open"
                else:
                    for key,quantity in live.pop(order).items():
                        lots[key]["free"]+=quantity
                    events[eid]="cancelled"
            else:
                order,lines=args
                working=deepcopy(lots)
                for key,number in live.get(order,{}).items():
                    working[key]["free"]+=number
                reserved={}
                fulfilled=True
                for sku,qty,required,sites in lines:
                    candidates=sorted(
                        ((site,lot) for (site,lot),entry in working.items()
                         if site in sites and entry["sku"]==sku and not entry["held"]
                         and entry["expiry"]>=max(required,day+parameters["minimum"][sku])),
                        key=lambda key:(working[key]["expiry"],sites.index(key[0]),key[1]))
                    remaining=qty
                    for key in candidates:
                        take=min(working[key]["free"],remaining)
                        if take:
                            working[key]["free"]-=take
                            reserved[key]=reserved.get(key,0)+take
                            remaining-=take
                        if not remaining:
                            break
                    if remaining:
                        fulfilled=False
                        break
                events[eid]=("replaced" if order in live else "reserved") if fulfilled else "rejected"
                if fulfilled:
                    lots=working
                    live[order]=reserved
                receipts[eid]={site+"/"+lot:n for (site,lot),n in reserved.items()} if fulfilled else None
        snapshots[str(cutoff)]={
            "event_status":events,
            "request_allocations":receipts,
            "open_orders":{o:{site+"/"+lot:n for (site,lot),n in r.items()} for o,r in live.items()},
            "ending_lots":{site+"/"+lot:{"held":i["held"],"free":i["free"]} for (site,lot),i in lots.items()}}
    return {"visible_revisions":{k:r["rev"] for k,r in records.items()},
            "close_day_6":snapshots["6"],"close_day_10":snapshots["10"]}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
