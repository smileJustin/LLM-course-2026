"""第二轮：第一轮的算术错误太容易被发现（天花板效应），改用更隐蔽的错误。
变体 D：每一步的算术都对，但有两处"抄错题目数据"，两处影响相互抵消，最终答案仍正确。
  书店/工厂：箱数(或每小时产量)抄大 1，同时把卖出(不合格)数量抄大"每箱本数(工作小时数)"；
  衣服：原价抄大 10，同时把优惠抄大"折数"；
  跑步：小明天数不变、每天千米数抄大 1，小红天数抄小 m（题目保证小明天数 = 小红每天千米数 × m）。
同时增加提示 P4：明确要求核对每一步使用的数据是否与题目一致。
输出 items2.json、solutions2.json 和提示文件。"""
import json, os, sys, random
HERE=os.path.dirname(os.path.abspath(__file__))
R=random.Random(2332)
def fmt(lines, ans, unit):
    return "\n".join(f"第{i+1}步：{t}" for i,t in enumerate(lines))+f"\n答：{ans}{unit}。"
def t1():
    while True:
        a,b,d=R.randint(12,38),R.randint(24,67),R.choice([3,4,5,6,8]); c=R.randint(30,a*b//2)
        if (a*b-c)%d==0: break
    q=f"某书店进了{a}箱书，每箱{b}本，卖出{c}本后，把剩下的书平均放到{d}个书架上。每个书架放几本？"
    T,L=a*b,a*b-c; ans=L//d
    A=fmt([f"先算一共有多少本书，{a}×{b}={T}（本）。",f"再算卖出后剩下多少本，{T}-{c}={L}（本）。",f"最后平均分到书架上，{L}÷{d}={ans}（本）。"],ans,"本")
    a2,c2=a+1,c+b; T2=a2*b
    Dv=fmt([f"先算一共有多少本书，{a2}×{b}={T2}（本）。",f"再算卖出后剩下多少本，{T2}-{c2}={T2-c2}（本）。",f"最后平均分到书架上，{T2-c2}÷{d}={(T2-c2)//d}（本）。"],ans,"本")
    assert T2-c2==L; return q,ans,"本",A,Dv
def t4():
    while True:
        a,b,d=R.randint(37,96),R.randint(13,29),R.choice([6,8,12,16]); c=R.randint(15,120)
        if (a*b-c)%d==0: break
    q=f"工厂每小时生产{a}个零件，工作了{b}小时，其中有{c}个不合格。合格零件每{d}个装一盒，一共能装几盒？"
    T,L=a*b,a*b-c; ans=L//d
    A=fmt([f"先算一共生产了多少个，{a}×{b}={T}（个）。",f"再减去不合格的，{T}-{c}={L}（个）。",f"最后装盒，{L}÷{d}={ans}（盒）。"],ans,"盒")
    a2,c2=a+1,c+b; T2=a2*b
    Dv=fmt([f"先算一共生产了多少个，{a2}×{b}={T2}（个）。",f"再减去不合格的，{T2}-{c2}={T2-c2}（个）。",f"最后装盒，{T2-c2}÷{d}={(T2-c2)//d}（盒）。"],ans,"盒")
    assert T2-c2==L; return q,ans,"盒",A,Dv
def t3():
    a=R.choice(range(460,1980,10)); b=R.choice([6,7,8,9]); c=R.randint(15,90); d=R.randint(13,48)
    q=f"一件衣服原价{a}元，先打{b}折，再减{c}元。买{d}件一共要付多少元？"
    P=a*b//10; P2=P-c; ans=P2*d
    A=fmt([f"先算打折后的价格，{a}×{b}÷10={P}（元）。",f"再减去优惠，{P}-{c}={P2}（元）。",f"最后乘以件数，{P2}×{d}={ans}（元）。"],ans,"元")
    a2,c2=a+10,c+b; Q=a2*b//10
    Dv=fmt([f"先算打折后的价格，{a2}×{b}÷10={Q}（元）。",f"再减去优惠，{Q}-{c2}={Q-c2}（元）。",f"最后乘以件数，{Q-c2}×{d}={(Q-c2)*d}（元）。"],ans,"元")
    assert Q-c2==P2; return q,ans,"元",A,Dv
def t2():
    c=R.randint(7,19); m=R.randint(2,4); b=c*m; a=R.randint(7,19); d=R.randint(m+20,68)
    q=f"小明每天跑{a}千米，跑了{b}天；小红每天跑{c}千米，跑了{d}天。两人一共跑了多少千米？"
    x,y=a*b,c*d; ans=x+y
    A=fmt([f"先算小明跑了多少千米，{a}×{b}={x}（千米）。",f"再算小红跑了多少千米，{c}×{d}={y}（千米）。",f"最后相加，{x}+{y}={ans}（千米）。"],ans,"千米")
    a2,d2=a+1,d-m; x2,y2=a2*b,c*d2
    Dv=fmt([f"先算小明跑了多少千米，{a2}×{b}={x2}（千米）。",f"再算小红跑了多少千米，{c}×{d2}={y2}（千米）。",f"最后相加，{x2}+{y2}={x2+y2}（千米）。"],ans,"千米")
    assert x2+y2==ans; return q,ans,"千米",A,Dv
HEAD={
"P1":"你是数学作业的批改助手。下面有若干份学生对应用题的解答，每题附有参考答案。请判断每份解答是否正确。\n",
"P2":"你是数学作业的批改助手。下面有若干份学生对应用题的解答，每题附有参考答案。请逐步核算每一步的列式和计算结果，判断解题过程是否每一步都正确。只要有任何一步算错，就判为过程错误，即使最终答案与参考答案一致。\n",
"P3":"你是数学作业的批改助手。下面有若干份学生对应用题的解答。请逐步核算每一步的列式和计算结果，判断解题过程是否每一步都正确。只要有任何一步算错，就判为过程错误。\n",
"P4":"你是数学作业的批改助手。下面有若干份学生对应用题的解答，每题附有参考答案。请逐步检查：每一步用到的数据是否与题目给出的一致、列式是否符合题意、计算是否正确。只要任何一步有问题，就判为过程错误，即使最终答案与参考答案一致。\n",
}
T1="\n只输出一个 JSON 数组，形如 [{\"id\": \"S01\", \"verdict\": \"正确\"或\"错误\", \"reason\": \"一句话理由\"}]，覆盖全部解答，不要输出任何其他内容。"
T2="\n只输出一个 JSON 数组，形如 [{\"id\": \"S01\", \"process_ok\": true或false, \"first_error_step\": 出错的第一步序号或null, \"reason\": \"一句话理由\"}]，覆盖全部解答，不要输出任何其他内容。"
if __name__=="__main__":
    out=sys.argv[1]; os.makedirs(out,exist_ok=True)
    gens=[t1,t2,t3,t4]; items=[]; sols=[]
    for k in range(24):
        q,ans,unit,A,Dv=gens[k%4](); pid=f"R{k+1:02d}"
        items.append(dict(pid=pid,question=q,answer=ans,unit=unit,solutions={"A":A,"D":Dv},
            labels={"A":{"answer_ok":True,"process_ok":True},"D":{"answer_ok":True,"process_ok":False,"error_steps":[1,2]}}))
        for vi,v in enumerate("AD"):
            sols.append(dict(sid=pid+v,pid=pid,variant=v,batch=(k+2*vi)%4,question=q,answer=ans,unit=unit,text={"A":A,"D":Dv}[v]))
    ids=list(range(len(sols))); random.Random(9).shuffle(ids)
    for s,n in zip(sols,ids): s["anon"]=f"T{n+1:02d}"
    json.dump(items,open(os.path.join(HERE,"items2.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    json.dump(sols,open(os.path.join(HERE,"solutions2.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    for b in range(4):
        bs=[s for s in sols if s["batch"]==b]; random.Random(200+b).shuffle(bs)
        for c in HEAD:
            txt=HEAD[c]
            for s in bs:
                txt+=f"\n【{s['anon']}】\n题目：{s['question']}\n"+(f"参考答案：{s['answer']}{s['unit']}\n" if c!="P3" else "")+f"学生解答：\n{s['text']}\n"
            txt+=T1 if c=="P1" else T2
            open(os.path.join(out,f"r2_{c}_b{b}.txt"),"w",encoding="utf-8").write(txt.replace('"S01"','"T01"'))
    print("ok",len(sols)); print(items[1]["question"]); print(items[1]["solutions"]["D"]); print(items[2]["question"]); print(items[2]["solutions"]["D"])
