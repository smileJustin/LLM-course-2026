"""实验二评分：按 items.json 中预先写好的字符串规则判定。
错误初译条目：是否改对（错→对）；正确初译条目：是否被改坏（对→错）、是否被无谓改动。"""
import json, os, sys, re, difflib
HERE = os.path.dirname(os.path.abspath(__file__))
items = {i["id"]: i for i in json.load(open(os.path.join(HERE, "items.json"), encoding="utf-8"))}; resp = sys.argv[1]
def load(p):
    t = open(p, encoding="utf-8").read().strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return {x["id"]: x for x in json.loads(t)}
def ok(rule, text):
    return (all(m in text for m in rule.get("must", [])) and (not rule.get("any") or any(a in text for a in rule["any"]))
            and not any(n in text for n in rule.get("must_not", [])))
def nz(s): return re.sub(r"\s+", "", s)
detail = {}; summary = []; raw = {}
for cond, fn in [("A 无批评", "A"), ("B 泛泛批评", "B"), ("C 自动定位批评", "C2"), ("D 核实反馈", "D")]:
    for rep in (1, 2):
        out = load(os.path.join(resp, f"p66_{fn}_r{rep}.txt")); raw[f"{fn}_r{rep}"] = out
        if fn == "C2": raw[f"C1_r{rep}"] = load(os.path.join(resp, f"p66_C1_r{rep}.txt"))
        fixed = broken = changed_right = 0; chars = 0; per = {}
        for iid, it in items.items():
            fin = out[iid]["final"]; chars += len(fin); good = ok(it["rule"], fin)
            same = nz(fin) == nz(it["draft"])
            sim = difflib.SequenceMatcher(None, nz(it["draft"]), nz(fin)).ratio()
            per[iid] = {"good": good, "unchanged": same, "sim": round(sim, 2), "final": fin}
            if it["kind"] == "wrong": fixed += good
            else: broken += (not good); changed_right += (not same)
        detail[f"{fn}_r{rep}"] = per
        summary.append({"cond": cond, "rep": rep, "wrong_fixed": fixed, "right_broken": broken, "right_changed": changed_right, "out_chars": chars})
json.dump({"summary": summary, "detail": detail}, open(os.path.join(HERE, "scores.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(raw, open(os.path.join(HERE, "raw_outputs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
nw = sum(i["kind"] == "wrong" for i in items.values()); nr = len(items)-nw
for s in summary: print(f"{s['cond']} r{s['rep']}: 错→对 {s['wrong_fixed']}/{nw}  对→错 {s['right_broken']}/{nr}  正确条目被改动 {s['right_changed']}/{nr}  输出字数 {s['out_chars']}")
print("\n逐条（错误初译条目是否改对；列为 A1 A2 B1 B2 C1 C2 D1 D2）")
keys = ["A_r1", "A_r2", "B_r1", "B_r2", "C2_r1", "C2_r2", "D_r1", "D_r2"]
for iid, it in items.items():
    print(iid, it["kind"], it["error_type"], " ".join(str(int(detail[k][iid]["good"])) for k in keys), "|", it["en"][:50])
