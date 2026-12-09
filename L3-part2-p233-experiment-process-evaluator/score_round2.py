"""第二轮汇总。用法：python score_round2.py 第二轮输出目录"""
import json, os, sys, glob
HERE=os.path.dirname(os.path.abspath(__file__))
sols={s["anon"]:s for s in json.load(open(os.path.join(HERE,"solutions2.json"),encoding="utf-8"))}
rows=[]; raw={}
for f in sorted(glob.glob(os.path.join(sys.argv[1],"*.json"))):
    name=os.path.basename(f)[:-5]; model,cond,b=name.split("_"); data=json.load(open(f,encoding="utf-8")); raw[name]=data
    for d in data:
        s=sols[d["id"]]
        ok = d["verdict"].strip()=="正确" if cond=="P1" else bool(d["process_ok"])
        rows.append(dict(model=model,cond=cond,sid=s["sid"],variant=s["variant"],judged_ok=ok,step=d.get("first_error_step"),reason=d.get("reason","")))
summary={}
for model in ("haiku","sonnet"):
    for cond in ("P1","P2","P3","P4"):
        r=[x for x in rows if x["model"]==model and x["cond"]==cond]
        a=[x for x in r if x["variant"]=="A"]; dd=[x for x in r if x["variant"]=="D"]
        st=dict(A_n=len(a),A_judged_ok=sum(x["judged_ok"] for x in a),D_n=len(dd),D_judged_ok=sum(x["judged_ok"] for x in dd),
                D_flag_step1=sum(1 for x in dd if not x["judged_ok"] and x["step"]==1))
        summary[f"{model}_{cond}"]=st
        print(f"{model:6s} {cond}: A判对 {st['A_judged_ok']}/{st['A_n']}  D判对(漏检) {st['D_judged_ok']}/{st['D_n']}  D定位第1步 {st['D_flag_step1']}")
json.dump(dict(summary=summary,rows=rows),open(os.path.join(HERE,"scores_round2.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
json.dump(raw,open(os.path.join(HERE,"raw_outputs_round2.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
