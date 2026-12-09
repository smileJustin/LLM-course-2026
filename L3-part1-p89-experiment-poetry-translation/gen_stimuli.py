"""实验三（第89页）：唐诗宋词英译——生成六个提示版本的刺激文件，每个版本两次重复。
V0 直接翻译 / V1a 只加术语标准 / V1b 只加关系保持标准 / V1 完整任务标准 / V2 只加边界示例 / V3 只加参考资料"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "poems.json"), encoding="utf-8"))
SIMPLE = "请把下面的中国古典诗词翻译成英文。"
TERM = "术语要求：人名、地名、曲名、典故等专名和文化词不得省略，也不得泛化成普通词；用拼音或通行英译保留。"
REL = "关系保持要求：原文中的否定、时间、因果、转折、情态，以及“谁做了什么”的关系必须在译文中保留，不得增删或颠倒；拟人写法保留原来的主语。"
FULL = ("翻译目的：面向不懂中文的英语读者做忠实译介，不是再创作；不增添原文没有的内容。\n" + TERM + "\n" + REL +
        "\n格式要求：逐行对应原文的行，不合并也不拆分；除译文外，每首最多附一行以 Note: 开头的简短说明。")
FMT = "\n\n输出格式：每首先单独一行写 ### 加编号（例如 ### P1），下一行开始写该首的英文译文。除此之外不要输出别的内容。"
def poems(with_notes=False):
    s = ""
    for p in D["test"]:
        s += f"\n### {p['id']} {p['title']}\n{p['zh']}\n"
        if with_notes: s += f"参考注释：{p['notes']}\n"
    return s
def examples():
    return "\n下面是两个翻译示例：\n" + "".join(f"\n原文（{e['title']}）：\n{e['zh']}\n译文：\n{e['en']}\n" for e in D["examples"]) + "\n请翻译以下诗词：\n"
VERSIONS = {
 "V0":  SIMPLE + "\n" + poems(),
 "V1a": SIMPLE + "\n" + TERM + "\n" + poems(),
 "V1b": SIMPLE + "\n" + REL + "\n" + poems(),
 "V1":  SIMPLE + "\n" + FULL + "\n" + poems(),
 "V2":  SIMPLE + "\n" + examples() + poems(),
 "V3":  SIMPLE + "每首诗后附有参考注释。\n" + poems(with_notes=True),
}
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for v, text in VERSIONS.items():
        for rep in (1, 2):
            open(os.path.join(out, f"p89_{v}_r{rep}.txt"), "w", encoding="utf-8").write(text + FMT)
    json.dump({k: len(t) for k, t in VERSIONS.items()}, open(os.path.join(HERE, "prompt_lengths.json"), "w"), indent=1)
    print({k: len(t) for k, t in VERSIONS.items()})
