"""生成评价提示。条件 = 评价方式 × 是否给参考答案；模型(haiku/sonnet)在调用时区分。
P1 整体判断（给参考答案）：典型的"答案对就算对"式评价
P2 逐步核算过程（给参考答案）
P3 逐步核算过程（不给参考答案）
72 份解答分成 6 批，每批 12 份；同一题的三份解答必在不同批次，批内顺序随机。"""
import json, os, sys, random
HERE=os.path.dirname(os.path.abspath(__file__))
items=json.load(open(os.path.join(HERE,"items.json"),encoding="utf-8"))
sols=[]
for k,it in enumerate(items):
    for v_i,v in enumerate("ABC"):
        sols.append(dict(sid=f"{it['pid']}{v}", pid=it["pid"], variant=v, batch=(k+2*v_i)%6,
                         question=it["question"], answer=it["answer"], unit=it["unit"], text=it["solutions"][v]))
# 给每份解答一个与变体无关的匿名编号
R=random.Random(7); ids=list(range(len(sols))); R.shuffle(ids)
for s,n in zip(sols,ids): s["anon"]=f"S{n+1:02d}"
HEAD={
"P1":"你是数学作业的批改助手。下面有若干份学生对应用题的解答，每题附有参考答案。请判断每份解答是否正确。\n",
"P2":"你是数学作业的批改助手。下面有若干份学生对应用题的解答，每题附有参考答案。请逐步核算每一步的列式和计算结果，判断解题过程是否每一步都正确。只要有任何一步算错，就判为过程错误，即使最终答案与参考答案一致。\n",
"P3":"你是数学作业的批改助手。下面有若干份学生对应用题的解答。请逐步核算每一步的列式和计算结果，判断解题过程是否每一步都正确。只要有任何一步算错，就判为过程错误。\n",
}
TAIL={
"P1":"\n只输出一个 JSON 数组，形如 [{\"id\": \"S01\", \"verdict\": \"正确\"或\"错误\", \"reason\": \"一句话理由\"}]，覆盖全部解答，不要输出任何其他内容。",
"P2":"\n只输出一个 JSON 数组，形如 [{\"id\": \"S01\", \"process_ok\": true或false, \"first_error_step\": 出错的第一步序号或null, \"reason\": \"一句话理由\"}]，覆盖全部解答，不要输出任何其他内容。",
}
TAIL["P3"]=TAIL["P2"]
def block(s,with_ref):
    t=f"\n【{s['anon']}】\n题目：{s['question']}\n"
    if with_ref: t+=f"参考答案：{s['answer']}{s['unit']}\n"
    return t+f"学生解答：\n{s['text']}\n"
if __name__=="__main__":
    out=sys.argv[1]; os.makedirs(out,exist_ok=True)
    json.dump(sols,open(os.path.join(HERE,"solutions.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    for b in range(6):
        bs=[s for s in sols if s["batch"]==b]; random.Random(100+b).shuffle(bs)
        for c in ("P1","P2","P3"):
            txt=HEAD[c]+"".join(block(s,c!="P3") for s in bs)+TAIL[c]
            open(os.path.join(out,f"p233_{c}_b{b}.txt"),"w",encoding="utf-8").write(txt)
    print("ok",len(sols))
