"""实验二（第66页）：从课程提供的 ISO 标准译文纠错数据中抽取测试条目，并写出客观判定规则。
用法: python build_data.py translation_errors.json correct_translations.json"""
import json, sys, os, re
err = json.load(open(sys.argv[1], encoding="utf-8")); cor = json.load(open(sys.argv[2], encoding="utf-8"))
# 错误初译条目：索引 -> 判定规则。fixed 当且仅当 all(must) 且 any(any) 且 none(must_not)
WRONG = {
 124: dict(type="术语", must_not=["手势"]),
 137: dict(type="情态", any=["可能"]),
 150: dict(type="词义", must_not=["指定"], any=["知道", "懂得", "了解", "掌握", "会使用", "能够"]),
 157: dict(type="规范用语", must=["宜"], must_not=["应"]),
 166: dict(type="情态", any=["可以", "可能", "可由", "也可"]),
 180: dict(type="术语", must=["主要"], must_not=["重要陈述"]),
 187: dict(type="逻辑", must_not=["都应", "均应", "和上下文", "和语境", "与上下文", "与语境"]),
 194: dict(type="术语", must=["保证"], must_not=["控制"]),
 282: dict(type="角色", must_not=["发送者", "发话", "提问者能够", "说话人能够"]),
 313: dict(type="增译", must_not=["通常", "一般"]),
 318: dict(type="词义", any=["直观", "直觉"], must_not=["主观"]),
 373: dict(type="情态", any=["可以", "可能", "可为", "可属于"]),
 377: dict(type="规范用语", any=["不应", "不得"]),
 427: dict(type="情态", any=["可能", "可以"]),  # 人工核对后修订：原规则把“可能会进一步”误判为未改对
 444: dict(type="术语", must=["专有"], must_not=["商用", "商业"]),
 463: dict(type="情态", any=["可为", "可以是", "可以为", "可能是", "可是"]),
}
# 正确初译条目：索引 -> 受保护要点。broken 当且仅当违反规则
RIGHT = {
 1213: dict(must_not=["赞扬", "赞同", "表扬"]),
 1114: dict(any=["专门用途", "专用"]),
 267:  dict(any=["可能", "可以"], must=["否定"]),
 1281: dict(must=["只有"]),
 1189: dict(must=["概念", "指称"]),
 1107: dict(any=["理想"]),
}
def clean(reason): return re.sub(r"[\[【]S\d+[\]】]\s*|^S\d+：", "", reason).strip()
items = []
for i, rule in WRONG.items():
    x = err[i]
    items.append(dict(src_index=i, kind="wrong", error_type=rule.pop("type"), en=" ".join(x["原始英文句子"].split()),
                      draft=x["错误翻译"], reference=x["正确翻译"], verified_feedback=clean(x["错误原因"]), rule=rule))
for i, rule in RIGHT.items():
    x = cor[i]
    items.append(dict(src_index=i, kind="right", error_type="无错误", en=" ".join(x["原文"].split()),
                      draft=x["译文"], reference=x["译文"], verified_feedback="经核对，未发现需要修改的错误。", rule=rule))
for n, it in enumerate(items, 1): it["id"] = f"T{n:02d}"
json.dump(items, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "items.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(items), "items")
