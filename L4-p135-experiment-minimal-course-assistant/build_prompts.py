"""L4 第135页 落地练习：课程助理最小系统。
材料：L4 课件第 35–53 页（第04节多次生成、第05节前半验证）的幻灯片文字与备注。
B0 直接调用：材料 + 24 个问题，一次调用作答，要求每个回答给出引用页码，材料没有就说“材料中未找到”。
B1 = B0 + 一项验证机制：把 B0 的回答交给第二次调用，逐条对照所引页码核查，必要时修改。
用法：python build_prompts.py L4.pptx 输出目录 ；python build_prompts.py --verify 输出目录 B0结果.json 轮次"""
import json, os, sys, random
HERE=os.path.dirname(os.path.abspath(__file__))
Q=json.load(open(os.path.join(HERE,"questions.json"),encoding="utf-8"))
def material(pptx, lo=35, hi=53):
    from pptx import Presentation
    p=Presentation(pptx); out=[]
    for i,s in enumerate(p.slides,1):
        if lo<=i<=hi:
            t="\n".join(sh.text_frame.text.strip() for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip())
            n=s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ""
            out.append(f"=== 第{i}页 ===\n{t}\n[备注]\n{n}\n")
    return "\n".join(out)
RULES=("你是《大语言模型与应用实践》课程的课程助理。只能依据下面给出的课件材料（{scope}）回答学生问题，不得使用材料以外的知识。\n"
"要求：\n1. 每个回答都要写明依据的页码（可以多页）。\n2. 题目里带有条件、否定或“一定”“绝对”之类说法时，回答要明确表态并保留条件。\n"
"3. 如果材料中没有足够信息，status 写 not_found，answer 写“材料中未找到”并简要说明缺什么，citations 留空；不要凭记忆补充。\n")
def order(rep):
    xs=Q[:]; random.Random(500+rep).shuffle(xs); return xs
def answer_prompt(mat,rep,scope="第 35–53 页"):
    qs="\n".join(f"【{q['id']}】{q['q']}" for q in order(rep))
    return (RULES.format(scope=scope)+"\n# 课件材料\n"+mat+"\n# 学生问题\n"+qs+
      "\n\n只输出一个 JSON 数组，形如 [{\"id\":\"Q01\",\"status\":\"answered\"或\"not_found\",\"answer\":\"回答\",\"citations\":[页码]}]，覆盖全部问题，不要输出其他内容。")
def verify_prompt(mat,b0,rep,scope="第 35–53 页"):
    qmap={q["id"]:q["q"] for q in Q}
    items="\n".join(f"【{a['id']}】问题：{qmap[a['id']]}\n初稿状态：{a['status']}\n初稿回答：{a['answer']}\n初稿引用：{a.get('citations')}\n" for a in b0)
    return (RULES.format(scope=scope)+"\n现在你要做核查：下面是另一位助理给出的初稿。请逐条对照课件材料检查：\n"
      "(a) 所引页码里是否真的有支持该回答的内容；(b) 数字和结论是否与材料一致；(c) 条件、否定、量词是否保留；(d) 材料中没有的内容是否被凭记忆编出来了，或者材料中有的却答成了未找到。\n"
      "有问题就修改回答和引用，没有问题就原样保留。\n\n# 课件材料\n"+mat+"\n# 初稿\n"+items+
      "\n只输出一个 JSON 数组，形如 [{\"id\":\"Q01\",\"status\":\"answered\"或\"not_found\",\"answer\":\"最终回答\",\"citations\":[页码],\"changed\":true或false,\"check_note\":\"一句话核查说明\"}]，覆盖全部问题，不要输出其他内容。")
if __name__=="__main__":
    if sys.argv[1]=="--verify":
        out,b0f,rep=sys.argv[2],sys.argv[3],sys.argv[4]; mat=open(os.path.join(out,"material.txt"),encoding="utf-8").read()
        open(os.path.join(out,f"B1_verify_r{rep}.txt"),"w",encoding="utf-8").write(verify_prompt(mat,json.load(open(b0f,encoding="utf-8")),rep))
    elif sys.argv[1]=="--full":
        # 条件 F：只改变一项约束——材料范围从第 35–53 页扩大到第 17–77 页（第02–06节），加入解码、中间计算与前缀搜索等相邻内容
        pptx,out=sys.argv[2],sys.argv[3]; os.makedirs(out,exist_ok=True); mat=material(pptx,17,77)
        open(os.path.join(out,"material_full.txt"),"w",encoding="utf-8").write(mat)
        for rep in (1,2): open(os.path.join(out,f"F0_r{rep}.txt"),"w",encoding="utf-8").write(answer_prompt(mat,rep,"第四讲第 17–77 页"))
    elif sys.argv[1]=="--verify-full":
        out,b0f,rep=sys.argv[2],sys.argv[3],sys.argv[4]; mat=open(os.path.join(out,"material_full.txt"),encoding="utf-8").read()
        open(os.path.join(out,f"F1_verify_r{rep}.txt"),"w",encoding="utf-8").write(verify_prompt(mat,json.load(open(b0f,encoding="utf-8")),rep,"第四讲第 17–77 页"))
    else:
        pptx,out=sys.argv[1],sys.argv[2]; os.makedirs(out,exist_ok=True); mat=material(pptx)
        open(os.path.join(out,"material.txt"),"w",encoding="utf-8").write(mat)
        for rep in (1,2): open(os.path.join(out,f"B0_r{rep}.txt"),"w",encoding="utf-8").write(answer_prompt(mat,rep))
    print("ok")
