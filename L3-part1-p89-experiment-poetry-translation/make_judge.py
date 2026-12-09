"""实验三：把 12 份候选译文匿名打乱，生成盲评任务（评分者看不到版本名）。"""
import json, os, re, sys, random
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "poems.json"), encoding="utf-8"))
resp, out = sys.argv[1], sys.argv[2]
def parse(path):
    t = open(path, encoding="utf-8").read()
    parts = re.split(r"^###\s*(P\d)[^\n]*\n", t, flags=re.M)
    return {parts[i]: parts[i+1].strip() for i in range(1, len(parts)-1, 2)}
cands = {}
for f in sorted(os.listdir(resp)):
    if f.startswith("p89_V"):
        v, r = f[:-4].split("_")[1:]
        for pid, text in parse(os.path.join(resp, f)).items(): cands[(pid, v, r)] = text
key = {}; rng = random.Random(2026)
for p in D["test"]:
    ks = [k for k in cands if k[0] == p["id"]]; rng.shuffle(ks)
    s = ("你是中国古典诗词英译的评审。下面给出一首原文、若干检查点，以及多份匿名的英文候选译文。\n"
         "请对每份候选逐个检查点判断是否满足：满足记 1，不满足记 0。只依据检查点描述和原文判断，不评价文采；拿不准时从严记 0。\n"
         "译文后附的 Note 说明也算作译文的一部分。\n\n"
         f"原文（{p['title']}）：\n{p['zh']}\n\n检查点：\n" + "".join(f"- {c['id']}（{c['type']}）：{c['desc']}\n" for c in p["checks"]) + "\n候选译文：\n")
    for n, k in enumerate(ks, 1):
        cid = f"{p['id']}-C{n:02d}"; key[cid] = {"poem": k[0], "version": k[1], "rep": k[2], "text": cands[k]}
        s += f"\n[{cid}]\n{cands[k]}\n"
    ids = "、".join(c["id"] for c in p["checks"])
    s += (f"\n只输出一个 JSON 对象，键是候选编号，值是各检查点的判定和不满足时的一句理由，形如\n"
          f'{{"{p["id"]}-C01": {{"{p["checks"][0]["id"]}": 1, "{p["checks"][1]["id"]}": 0, "理由": "……"}}}}\n'
          f"每份候选都要包含全部检查点（{ids}）。不要输出任何其他内容。")
    open(os.path.join(out, f"p89_judge_{p['id']}.txt"), "w", encoding="utf-8").write(s)
json.dump(key, open(os.path.join(HERE, "blind_key.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(key), "candidates")
