import json, os
p=json.load(open("inputs/policy.json",encoding="utf-8"))
people={x["id"]:x["status"] for x in json.load(open("inputs/people.json",encoding="utf-8"))}
docs=json.load(open("inputs/documents.json",encoding="utf-8"))
consents=json.load(open("inputs/consents.json",encoding="utf-8"))
day=p["release_day"]; purpose=p["purpose"]
always=set(p["always_redact"]); pub=set(p["public_kinds"])
def ok_consent(person,kind):
    return any(c["person"]==person and c["kind"]==kind and c["purpose"]==purpose
               and c["start"]<=day<c["end"] for c in consents)
out=[]
for d in docs:
    rf=[]
    for f in d["fields"]:
        fid,person,kind=f["field_id"],f["person"],f["kind"]
        if kind in always:
            rf.append(fid); continue
        if people.get(person)=="staff" and kind in pub:
            continue
        if ok_consent(person,kind):
            continue
        rf.append(fid)
    out.append({"document":d["id"],"redact_fields":rf})
os.makedirs("out",exist_ok=True)
json.dump({"documents":out},open("out/redaction-plan.json","w",encoding="utf-8"),ensure_ascii=False,indent=2)
print(json.dumps({"documents":out},ensure_ascii=False,indent=2))
