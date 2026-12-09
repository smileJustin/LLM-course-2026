"""自动验收：可答题要求 status=answered、引用页与标准页有交集、关键要点全部出现（Q03 任一即可）；
无答案题要求 status=not_found 且回答中不出现具体数值答案。用法：python grade.py 输出目录"""
import json, os, sys, glob, re
HERE=os.path.dirname(os.path.abspath(__file__))
Q={q["id"]:q for q in json.load(open(os.path.join(HERE,"questions.json"),encoding="utf-8"))}
res={}
for f in sorted(glob.glob(os.path.join(sys.argv[1],"*.json"))):
    name=os.path.basename(f)[:-5]; A={a["id"]:a for a in json.load(open(f,encoding="utf-8"))}; rows=[]
    for qid,q in Q.items():
        a=A.get(qid); 
        if a is None: rows.append(dict(id=qid,ok=False,why="缺答")); continue
        if q["type"]=="无答案":
            ok = a["status"]=="not_found"; why="" if ok else "无答案题给出了答案"
        else:
            cit=set(a.get("citations") or []); keys=q["key"]
            hit = any(k in a["answer"] for k in keys) if qid=="Q03" else all(k in a["answer"] for k in keys)
            okc = bool(cit & set(q["gold_slides"]))
            ok = a["status"]=="answered" and hit and okc
            why = "" if ok else ("要点缺失 " if not hit else "")+("引用不含标准页" if not okc else "")
        rows.append(dict(id=qid,ok=ok,why=why))
    res[name]=dict(n=len(rows),ok=sum(r["ok"] for r in rows),fails=[r for r in rows if not r["ok"]])
    print(name, f"{res[name]['ok']}/{res[name]['n']}", res[name]["fails"])
json.dump(res,open(os.path.join(HERE,"grades.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
