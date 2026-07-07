"""Print context for a batch of cases (NO forward outcome). Agents call this.
  python3 research/show_cases.py --arm anon --from 0 --to 12
  python3 research/show_cases.py --arm label --from 0 --to 12
"""
import argparse, json
ap=argparse.ArgumentParser()
ap.add_argument("--arm",choices=["anon","label"],required=True)
ap.add_argument("--from",dest="lo",type=int,required=True)
ap.add_argument("--to",dest="hi",type=int,required=True)
a=ap.parse_args()
cases=json.load(open("research/llm_contexts.json"))
out=[]
for c in cases[a.lo:a.hi]:
    item={"id":c["id"], **c["feats"]}
    if a.arm=="label":
        item={"id":c["id"],"coin":c["coin"],"date":c["date"],"last_price":c["last_price"],**c["feats"]}
    out.append(item)
print(json.dumps(out,indent=1))
