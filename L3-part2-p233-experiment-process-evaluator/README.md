# L3-part2 第 233 页 研究：评价器能否识别"答案对、过程错"的解答

低资源路线：不训练模型，研究作为过程评价器的大模型能否识别最终答案正确、但过程有错的解答。

- `python gen_items.py`：第一轮出 24 道题，每题构造 A（全对）/B（两处算术错误抵消）/C（最后一步算错）三份解答，写出 `items.json`
- `python gen_prompts.py 输出目录`：分 6 批、匿名编号，生成 P1（整体判断）、P2（逐步核算+参考答案）、P3（逐步核算无参考答案）提示，写出 `solutions.json`
- `python gen_round2.py 输出目录`：第二轮 24 道新题，A / D（每步算术对但两处抄错数据相互抵消），额外生成 P4（核对数据）提示
- `python score.py 第一轮输出目录`、`python score_round2.py 第二轮输出目录`：统计漏检、误报和错误定位
- `raw_outputs*.json`：全部模型原始输出；`scores*.json`：逐条判断与汇总

模型调用通过 Claude Code 子代理完成（Claude Haiku、Claude Sonnet 为评价器），没有可直接重跑的调用脚本；其余脚本只依赖 Python 标准库。

完整的设计、结果和分析见本文件夹中的《实验报告.md》。
