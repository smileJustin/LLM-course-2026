# L3-part2 第 226 页 小实验：可验证任务上 SFT 与 GRPO 的比较

报告：课程文件夹中的 `L3-part2-Page226-实验报告-大语言模型后训练技术演进.md`

## 内容

- `tiny_sft_grpo.py`：自己实现的字符级小 GPT（约 60 万参数）。任务是两位数加法，奖励由规则验证（0/1）。文件里包括：
  - 阶段 0：在 1,000 道有标签题上 SFT，得到共同起点。
  - 阶段 1 的三个对照：
    - SFT-same：继续在原有标签上 SFT。
    - GRPO：在 8,000 道无标签题上，每题采 8 个回答，组内标准化优势，β=0，单步在线更新。
    - SFT-oracle：在同样 8,000 道题上用标准答案 SFT。
  - 评测：1,000 道留出题上的 pass@1（贪心）、pass@8（温度 1）、平均输出长度。
- `results_400steps.json`：每个对照训练 400 步，种子 1、2、3。
- `results_1600steps.json`：每个对照训练 1,600 步，种子 1、2、3。

## 运行

只依赖 PyTorch，CPU 即可。4 线程下：400 步约 1 分钟一个种子，1,600 步约 4 分钟一个种子。

```bash
pip install torch
python tiny_sft_grpo.py results_400steps.json 1 2 3
STEPS=1600 python tiny_sft_grpo.py results_1600steps.json 1 2 3
```

JSON 中每个种子包含：

- `start`：起点模型的评测结果。
- 每个对照的 `final`：最终评测结果。
- `wall_sec`：用时（秒）。
- `rl_completion_tokens`：GRPO 生成的回答 token 数。
- `log`：每 50 步记录一次损失、GRPO 平均奖励和有效组比例；每 100 步额外记录一次评测，评测用 pass@4。
