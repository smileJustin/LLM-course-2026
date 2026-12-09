"""L3-part2 第226页 小规模验证：自己实现的字符级小 Transformer 上，比较继续 SFT 与 GRPO。
任务：两位数加法 "a+b=" -> 和，以 "$" 结束。答案可由规则验证（可验证奖励）。
流程：
  阶段0  在 1000 条带标签样本上做 SFT，得到一个"会一部分"的起点模型（所有对照共用）
  阶段1  从同一起点出发，三个对照各更新 STEPS 步：
     A  SFT-same ：继续在同样 1000 条带标签样本上 SFT（不增加新信息）
     B  GRPO      ：在 8000 道新题上采样，每题 G 个回答，只用规则验证器给 0/1 奖励
     C  SFT-oracle：在同样 8000 道新题上用标准答案做 SFT（信息上限对照）
指标：留出 1000 题的贪心准确率(pass@1)、T=1 下 pass@8、平均输出长度、训练损失、墙钟时间、GRPO 的有效组比例。
只依赖 PyTorch，CPU 即可运行。用法：python tiny_sft_grpo.py 输出.json [种子...]"""
import json, math, random, sys, time
import torch, torch.nn as nn, torch.nn.functional as F
VOC = list("0123456789+=$") + ["<pad>"]; STOI = {c: i for i, c in enumerate(VOC)}
PAD, EOS = STOI["<pad>"], STOI["$"]; MAXLEN = 12
def enc(s): return [STOI[c] for c in s]
class Block(nn.Module):
    def __init__(s, d, h):
        super().__init__(); s.ln1 = nn.LayerNorm(d); s.att = nn.MultiheadAttention(d, h, batch_first=True); s.ln2 = nn.LayerNorm(d)
        s.mlp = nn.Sequential(nn.Linear(d, 4*d), nn.GELU(), nn.Linear(4*d, d))
    def forward(s, x, mask):
        h = s.ln1(x); x = x + s.att(h, h, h, attn_mask=mask, need_weights=False)[0]; return x + s.mlp(s.ln2(x))
class GPT(nn.Module):
    def __init__(s, d=128, h=4, L=3):
        super().__init__(); s.tok = nn.Embedding(len(VOC), d); s.pos = nn.Embedding(MAXLEN, d)
        s.blocks = nn.ModuleList([Block(d, h) for _ in range(L)]); s.ln = nn.LayerNorm(d); s.head = nn.Linear(d, len(VOC))
    def forward(s, idx):
        T = idx.size(1); mask = torch.triu(torch.ones(T, T, dtype=torch.bool), 1)
        x = s.tok(idx) + s.pos(torch.arange(T))
        for b in s.blocks: x = b(x, mask)
        return s.head(s.ln(x))
def batch_sft(model, probs):
    seqs = [enc(f"{a}+{b}=") + enc(f"{a+b}$") for a, b in probs]; plen = [len(f"{a}+{b}=") for a, b in probs]
    T = max(map(len, seqs)); x = torch.full((len(seqs), T), PAD); 
    for i, s in enumerate(seqs): x[i, :len(s)] = torch.tensor(s)
    logits = model(x[:, :-1]); tgt = x[:, 1:].clone()
    for i, p in enumerate(plen): tgt[i, :p-1] = PAD          # 只在答案部分计算损失
    return F.cross_entropy(logits.reshape(-1, logits.size(-1)), tgt.reshape(-1), ignore_index=PAD)
@torch.no_grad()
def generate(model, prompts, temp=0.0, maxnew=5):
    P = [enc(p) for p in prompts]; T0 = max(map(len, P))
    # 左侧补齐会改变位置编码；这里按提示长度分组生成，保证与训练一致
    outs = [None]*len(P); groups = {}
    for i, p in enumerate(P): groups.setdefault(len(p), []).append(i)
    for L, ids in groups.items():
        x = torch.tensor([P[i] for i in ids]); done = torch.zeros(len(ids), dtype=torch.bool); gen = []
        for _ in range(maxnew):
            lg = model(x)[:, -1]
            nxt = lg.argmax(-1) if temp == 0 else torch.multinomial(F.softmax(lg/temp, -1), 1).squeeze(1)
            nxt = torch.where(done, torch.full_like(nxt, EOS), nxt); gen.append(nxt); done |= nxt == EOS
            x = torch.cat([x, nxt[:, None]], 1)
            if done.all(): break
        G = torch.stack(gen, 1)
        for j, i in enumerate(ids): outs[i] = G[j].tolist()
    return outs
def decode(toks):
    s = ""
    for t in toks:
        if t == EOS: return s, True
        s += VOC[t]
    return s, False
def reward(a, b, toks):
    s, ended = decode(toks); return 1.0 if ended and s == str(a+b) else 0.0
def evaluate(model, probs, k=8):
    model.eval(); prompts = [f"{a}+{b}=" for a, b in probs]
    g = generate(model, prompts); acc = sum(reward(a, b, t) for (a, b), t in zip(probs, g)) / len(probs)
    lens = [len(decode(t)[0]) for t in g]
    hit = [0]*len(probs)
    for _ in range(k):
        s = generate(model, prompts, temp=1.0)
        for i, ((a, b), t) in enumerate(zip(probs, s)): hit[i] |= int(reward(a, b, t) > 0)
    model.train(); return dict(pass1=acc, passk=sum(hit)/len(probs), mean_len=sum(lens)/len(lens))
def seq_logp(model, prompts, comps):
    """返回每个回答逐 token 的 log 概率和掩码（只含回答部分，含结束符）"""
    seqs = [enc(p) + c for p, c in zip(prompts, comps)]; T = max(map(len, seqs))
    x = torch.full((len(seqs), T), PAD); m = torch.zeros(len(seqs), T-1)
    for i, (p, s) in enumerate(zip(prompts, seqs)):
        x[i, :len(s)] = torch.tensor(s)
        c = comps[i]; L = c.index(EOS)+1 if EOS in c else len(c)   # 只算到第一个结束符
        m[i, len(p)-1:len(p)-1+L] = 1
    lp = F.log_softmax(model(x[:, :-1]), -1).gather(-1, x[:, 1:].clamp(max=len(VOC)-1)[..., None]).squeeze(-1)
    return lp, m
def run(seed, STEPS=400, BS=64, G=8, NP=8, lr=3e-4, warm_steps=600):
    random.seed(seed); torch.manual_seed(seed)
    allp = [(a, b) for a in range(100) for b in range(100)]; random.Random(0).shuffle(allp)   # 数据切分固定，与种子无关
    lab, rlp, test = allp[:1000], allp[1000:9000], allp[9000:]
    model = GPT(); opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    for step in range(warm_steps):                                       # 阶段0：起点模型
        loss = batch_sft(model, random.sample(lab, BS)); opt.zero_grad(); loss.backward(); opt.step()
    start = {k: v.clone() for k, v in model.state_dict().items()}
    res = {"seed": seed, "start": evaluate(model, test)}
    for arm in ("SFT-same", "GRPO", "SFT-oracle"):
        model.load_state_dict(start); opt = torch.optim.AdamW(model.parameters(), lr=lr); random.seed(seed*100+1)
        log = []; t0 = time.time(); tokens = 0
        for step in range(STEPS):
            if arm == "SFT-same": loss = batch_sft(model, random.sample(lab, BS)); info = {}
            elif arm == "SFT-oracle": loss = batch_sft(model, random.sample(rlp, BS)); info = {}
            else:
                probs = random.sample(rlp, NP); prompts = [f"{a}+{b}=" for a, b in probs for _ in range(G)]
                model.eval(); comps = generate(model, prompts, temp=1.0); model.train()
                r = torch.tensor([reward(probs[i//G][0], probs[i//G][1], comps[i]) for i in range(len(comps))])
                rg = r.view(NP, G); adv = ((rg - rg.mean(1, keepdim=True)) / (rg.std(1, keepdim=True) + 1e-4)).view(-1)
                lp, m = seq_logp(model, prompts, comps); tokens += int(m.sum())
                # GRPO（num_iterations=1，在线一步，重要性比为 1，裁剪不起作用；beta=0 不加 KL，与 TRL 默认一致）
                per_seq = (lp * m).sum(1) / m.sum(1).clamp(min=1)
                loss = -(adv * per_seq).mean()
                info = dict(reward=r.mean().item(), valid_groups=(rg.std(1) > 0).float().mean().item())
            opt.zero_grad(); loss.backward(); opt.step()
            if step % 50 == 0 or step == STEPS-1:
                e = evaluate(model, test, k=4) if step % 100 == 0 or step == STEPS-1 else {}
                log.append(dict(step=step, loss=loss.item(), **info, **e))
        res[arm] = dict(final=evaluate(model, test), wall_sec=time.time()-t0, rl_completion_tokens=tokens, log=log)
        print(seed, arm, res[arm]["final"], round(res[arm]["wall_sec"], 1), flush=True)
    return res
if __name__ == "__main__":
    torch.set_num_threads(4)
    out = sys.argv[1]; seeds = [int(s) for s in sys.argv[2:]] or [1, 2, 3]
    import os; steps = int(os.environ.get("STEPS", "400"))   # 默认 400 步；长实验用 STEPS=1600
    allres = []
    for s in seeds:
        r = run(s, STEPS=steps); print(s, "start", r["start"], flush=True); allres.append(r)
        json.dump(allres, open(out, "w"), ensure_ascii=False, indent=1)
