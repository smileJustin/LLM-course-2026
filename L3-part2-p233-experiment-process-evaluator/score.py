"""汇总各评价条件的判断。用法：python score.py 模型输出目录"""
import json, os, sys, glob, collections
HERE=os.path.dirname(os.path.abspath(__file__))
sols={s["anon"]:s for s in json.load(open(os.path.join(HERE,"solutions.json"),encoding="utf-8"))}
out=sys.argv[1]; rows=[]; raw={}
for f in sorted(glob.glob(os.path.join(out,"*.json"))):
    name=os.path.basename(f)[:-5]; model,cond,b=name.split("_")
    data=json.load(open(f,encoding="utf-8")); raw[name]=data
    for d in data:
        s=sols[d["id"]]
        if cond=="P1": judged_ok = d["verdict"].strip()=="正确"; step=None
        else: judged_ok = bool(d["process_ok"]); step=d.get("first_error_step")
        rows.append(dict(model=model,cond=cond,sid=s["sid"],variant=s["variant"],judged_ok=judged_ok,step=step,reason=d.get("reason","")))
summary={}
for model in ("haiku","sonnet"):
    for cond in ("P1","P2","P3"):
        r=[x for x in rows if x["model"]==model and x["cond"]==cond]
        if not r: continue
        st={}
        for v in "ABC":
            rv=[x for x in r if x["variant"]==v]
            st[v]=dict(n=len(rv), judged_ok=sum(x["judged_ok"] for x in rv))
        # B 与 C 的错误步骤定位是否正确
        b_loc=sum(1 for x in r if x["variant"]=="B" and not x["judged_ok"] and x["step"]==1)
        c_loc=sum(1 for x in r if x["variant"]=="C" and not x["judged_ok"] and x["step"]==3)
        st["B_first_step_correct"]=b_loc if cond!="P1" else None
        st["C_first_step_correct"]=c_loc if cond!="P1" else None
        summary[f"{model}_{cond}"]=st
        print(f"{model:6s} {cond}: A判对 {st['A']['judged_ok']}/{st['A']['n']}  B判对 {st['B']['judged_ok']}/{st['B']['n']}  C判对 {st['C']['judged_ok']}/{st['C']['n']}  B定位第1步 {st['B_first_step_correct']}  C定位第3步 {st['C_first_step_correct']}")
json.dump(dict(summary=summary,rows=rows),open(os.path.join(HERE,"scores.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
json.dump(raw,open(os.path.join(HERE,"raw_outputs.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
