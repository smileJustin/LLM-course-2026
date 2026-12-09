"""实验二：生成四种反馈条件的刺激文件。固定初译，只改变“审校意见”的质量；每个条件一次修订机会。
A 无批评 / B 泛泛批评 / C 模型自动定位批评(两步) / D 经人工核实的反馈。每个条件两次重复(条目顺序不同)。"""
import json, os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__))
items = json.load(open(os.path.join(HERE, "items.json"), encoding="utf-8"))
HEAD = "你是标准文件（ISO 语言资源与术语类标准）的英译中审校助手。下面给出若干条目，每条包含英文原文和一份中文初译{extra}。\n"
TAIL_REVISE = ("\n请对每一条给出最终译文：需要修改就修改，初译没有问题就原样保留。\n"
               "只输出一个 JSON 数组，形如 [{\"id\": \"T01\", \"final\": \"最终译文\"}]，覆盖全部条目，不要输出任何其他内容。")
TAIL_CRIT = ("\n请逐条审校，指出初译相对于英文原文的具体错误（指明位置和原因）；如果没有发现错误，就写“未发现需要修改的错误”。不要给出改好的整句译文。\n"
             "只输出一个 JSON 数组，形如 [{\"id\": \"T01\", \"critique\": \"审校意见\"}]，覆盖全部条目，不要输出任何其他内容。")
GENERIC = "这条译文质量不够好，存在问题，请仔细检查并改进。"
def block(it, fb=None):
    s = f"\n【{it['id']}】\n英文原文：{it['en']}\n中文初译：{it['draft']}\n"
    if fb is not None: s += f"审校意见：{fb}\n"
    return s
def order(rep):
    xs = items[:]; random.Random(100+rep).shuffle(xs); return xs
def build(cond, rep, critiques=None):
    xs = order(rep)
    if cond == "A": return HEAD.format(extra="") + "".join(block(i) for i in xs) + TAIL_REVISE
    if cond == "B": return HEAD.format(extra="和一条审校意见") + "".join(block(i, GENERIC) for i in xs) + TAIL_REVISE
    if cond == "D": return HEAD.format(extra="和一条审校意见") + "".join(block(i, i["verified_feedback"]) for i in xs) + TAIL_REVISE
    if cond == "C1": return HEAD.format(extra="") + "".join(block(i) for i in xs) + TAIL_CRIT
    if cond == "C2": return HEAD.format(extra="和一条审校意见") + "".join(block(i, critiques[i["id"]]) for i in xs) + TAIL_REVISE
if __name__ == "__main__":
    out = sys.argv[1]; stage = sys.argv[2]   # stage: first | second
    os.makedirs(out, exist_ok=True)
    for rep in (1, 2):
        if stage == "first":
            for c in ("A", "B", "D", "C1"):
                open(os.path.join(out, f"p66_{c}_r{rep}.txt"), "w", encoding="utf-8").write(build(c, rep))
        else:  # 第二步：把 C1 的模型批评填入 C2
            resp = sys.argv[3]
            crit = {x["id"]: x["critique"] for x in json.load(open(os.path.join(resp, f"p66_C1_r{rep}.txt"), encoding="utf-8"))}
            open(os.path.join(out, f"p66_C2_r{rep}.txt"), "w", encoding="utf-8").write(build("C2", rep, crit))
    print("ok")
