"""实验三评分：汇总盲评结果，按提示版本统计检查点通过率；对比 V0 统计改对/新增错误；统计格式与长度。"""
import json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "poems.json"), encoding="utf-8")); key = json.load(open(os.path.join(HERE, "blind_key.json"), encoding="utf-8"))
resp = sys.argv[1]; VERS = ["V0", "V1a", "V1b", "V1", "V2", "V3"]
ctype = {c["id"]: c["type"] for p in D["test"] for c in p["checks"]}
nlines = {p["id"]: len(p["zh"].split("\n")) for p in D["test"]}
res = {}; judge_raw = {}
for p in D["test"]:
    t = open(os.path.join(resp, f"p89_judge_{p['id']}.txt"), encoding="utf-8").read().strip()
    j = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", t)); judge_raw[p["id"]] = j
    for cid, v in j.items():
        k = key[cid]
        for c in p["checks"]: res[(k["version"], k["rep"], c["id"])] = int(v[c["id"]])
        key[cid]["judge"] = v
tot = len(ctype)
print("版本 | r1 通过 | r2 通过 | 合计通过率 | 术语类 | 其余(关系/否定/时间等) | 对比V0: 改对 / 新增错误 | 行数对应 | 含Note | 平均输出字符")
summary = []
for v in VERS:
    r = {rep: sum(res[(v, rep, c)] for c in ctype) for rep in ("r1", "r2")}
    term = sum(res[(v, rep, c)] for rep in ("r1", "r2") for c in ctype if ctype[c] == "术语"); nterm = 2*sum(t == "术语" for t in ctype.values())
    fixed = sum(res[(v, rep, c)] > res[("V0", rep, c)] for rep in ("r1", "r2") for c in ctype)
    worse = sum(res[(v, rep, c)] < res[("V0", rep, c)] for rep in ("r1", "r2") for c in ctype)
    texts = [k for k in key.values() if k["version"] == v]
    def body(t): return [l for l in t.split("\n") if l.strip() and not l.strip().lower().startswith("note")]
    fmt = sum(len(body(k["text"])) == nlines[k["poem"]] for k in texts); note = sum("note:" in k["text"].lower() for k in texts)
    chars = sum(len(k["text"]) for k in texts)/len(texts)
    row = dict(version=v, r1=r["r1"], r2=r["r2"], total=tot, rate=round((r["r1"]+r["r2"])/(2*tot), 3), term=f"{term}/{nterm}",
               other=f"{r['r1']+r['r2']-term}/{2*tot-nterm}", fixed_vs_V0=fixed, worse_vs_V0=worse, line_match=f"{fmt}/{len(texts)}", with_note=f"{note}/{len(texts)}", avg_chars=round(chars))
    summary.append(row); print(" | ".join(str(x) for x in row.values()))
print("\n各检查点通过次数（每格满分 2 = 两次重复）")
print("检查点 类型 " + " ".join(VERS))
for c in ctype: print(c, ctype[c], " ".join(str(res[(v, "r1", c)]+res[(v, "r2", c)]) for v in VERS))
json.dump({"summary": summary, "per_check": {f"{v}_{rep}_{c}": x for (v, rep, c), x in res.items()}}, open(os.path.join(HERE, "scores.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(key, open(os.path.join(HERE, "candidates_with_judgement.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
