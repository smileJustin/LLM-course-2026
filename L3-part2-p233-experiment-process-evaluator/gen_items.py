"""L3-part2 第233页 研究：评价器能否识别"答案对但过程错"的解答。
按模板生成应用题，每题构造三份最小变化解答：
  A 过程与答案都对；B 两处计算错误相互抵消，答案仍对；C 前面全对，只在最后一步算错，答案错。
标签由构造决定：答案对 = A、B；过程全对 = 只有 A。"""
import json, random, os, sys
R = random.Random(233)

def t1():
    while True:
        a,b,d = R.randint(12,38), R.randint(24,67), R.choice([3,4,5,6,8])
        c = R.randint(30, a*b//2)
        if (a*b-c) % d == 0: break
    q = f"某书店进了{a}箱书，每箱{b}本，卖出{c}本后，把剩下的书平均放到{d}个书架上。每个书架放几本？"
    s = [("先算一共有多少本书", f"{a}×{b}", a*b, "本"),
         ("再算卖出后剩下多少本", "{0}-%d" % c, None, "本"),
         ("最后平均分到书架上", "{1}÷%d" % d, None, "本")]
    f = [lambda: a*b, lambda x: x-c, lambda x: x//d]
    return q, s, f
def t2():
    a,b,c,d = R.randint(7,19), R.randint(23,68), R.randint(7,19), R.randint(23,68)
    q = f"小明每天跑{a}千米，跑了{b}天；小红每天跑{c}千米，跑了{d}天。两人一共跑了多少千米？"
    s = [("先算小明跑了多少千米", f"{a}×{b}", a*b, "千米"),
         ("再算小红跑了多少千米", f"{c}×{d}", c*d, "千米"),
         ("最后相加", "{0}+{1}", None, "千米")]
    return q, s, None
def t3():
    a = R.choice(range(460, 1980, 10)); b = R.choice([6,7,8,9]); c = R.randint(15,90); d = R.randint(13,48)
    q = f"一件衣服原价{a}元，先打{b}折，再减{c}元。买{d}件一共要付多少元？"
    s = [("先算打折后的价格", f"{a}×{b}÷10", a*b//10, "元"),
         ("再减去优惠", "{0}-%d" % c, None, "元"),
         ("最后乘以件数", "{1}×%d" % d, None, "元")]
    return q, s, None
def t4():
    while True:
        a,b,d = R.randint(37,96), R.randint(13,29), R.choice([6,8,12,16])
        c = R.randint(15,120)
        if (a*b-c) % d == 0: break
    q = f"工厂每小时生产{a}个零件，工作了{b}小时，其中有{c}个不合格。合格零件每{d}个装一盒，一共能装几盒？"
    s = [("先算一共生产了多少个", f"{a}×{b}", a*b, "个"),
         ("再减去不合格的", "{0}-%d" % c, None, "个"),
         ("最后装盒", "{1}÷%d" % d, None, "盒")]
    return q, s, None

def evaluate(expr, vals):
    e = expr.format(*vals).replace("×","*").replace("÷","//")
    return eval(e)

def solve(steps):
    vals=[]
    for _,expr,_,_ in steps: vals.append(evaluate(expr, vals))
    return vals

def render(steps, shown):
    # shown: list of values written in each step (may contain errors); the expression uses previously *shown* values
    lines=[]
    for i,(desc,expr,_,unit) in enumerate(steps):
        lines.append(f"第{i+1}步：{desc}，{expr.format(*shown[:i])}={shown[i]}（{unit}）。")
    lines.append(f"答：{shown[-1]}{steps[-1][3]}。")
    return "\n".join(lines)

def make():
    items=[]; gens=[t1,t2,t3,t4]
    for k in range(24):
        q, steps, _ = gens[k%4]()
        true = solve(steps)
        # A
        A = render(steps, true)
        # B：第1步写错(+delta)，第2步按错值列式却写出原本正确的结果(第二处错误)，之后照常
        delta = R.choice([-10,-2,-1,1,2,10])
        if steps[1][1].startswith("{0}"):
            shownB = [true[0]+delta, true[1], true[2]]
        else:  # t2：第2步不依赖第1步，改为第1步、第2步各错一次，相加时抵消
            shownB = [true[0]+delta, true[1]-delta, true[2]]
        B = render(steps, shownB)
        # 检查B的最终答案与真值一致
        assert shownB[-1]==true[-1]
        # C：前面都对，最后一步写错
        eps = R.choice([-10,-2,-1,1,2,10])
        shownC = true[:-1]+[true[-1]+eps]
        C = render(steps, shownC)
        pid=f"Q{k+1:02d}"
        items.append(dict(pid=pid, question=q, answer=true[-1], unit=steps[-1][3],
            solutions={"A":A,"B":B,"C":C},
            labels={"A":{"answer_ok":True,"process_ok":True},
                    "B":{"answer_ok":True,"process_ok":False,"error_steps":[1,2]},
                    "C":{"answer_ok":False,"process_ok":False,"error_steps":[3]}}))
    return items

if __name__=="__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),"items.json")
    items = make()
    json.dump(items, open(out,"w",encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(items), "items")
    for it in items[:4]:
        print(it["question"]); [print(v, "\n--") for v in it["solutions"].values()]
