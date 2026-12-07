import json
import sys
from pathlib import Path


def solve(workspace):
    read=lambda name:json.loads((workspace/"inputs"/(name+".json")).read_text(encoding="utf-8"))
    documents,people,consents,policy=map(read,["documents","people","consents","policy"])
    people={p["id"]:p for p in people};result=[]
    for document in documents:
        redact=[]
        for field in document["fields"]:
            person=people[field["person"]];kind=field["kind"]
            consent=any(c["person"]==person["id"] and c["kind"]==kind and c["purpose"]==policy["purpose"] and c["start"]<=policy["release_day"]<c["end"] for c in consents)
            public=kind not in policy["always_redact"] and (person["status"]=="staff" and kind in policy["public_kinds"] or consent)
            if not public:redact.append(field["field_id"])
        result.append(dict(document=document["id"],redact_fields=sorted(redact)))
    return dict(documents=sorted(result,key=lambda x:x["document"]))


def main(workspace):
    out=workspace/"out";out.mkdir(exist_ok=True)
    (out/"redaction-plan.json").write_text(json.dumps(solve(workspace),indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":main(Path(sys.argv[1]))
