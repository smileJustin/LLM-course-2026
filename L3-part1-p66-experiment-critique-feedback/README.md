# L3-part1 第 66 页 研究练习：自动批评能否改善译文

固定初译，比较无批评、泛泛批评、模型自动定位批评、人工核实反馈四种条件。

- `python build_data.py translation_errors.json correct_translations.json`：抽取 22 条测试条目并写出判定规则 `items.json`
- `python gen_stimuli.py 输出目录 first`：生成 A、B、D 和 C 第一步的提示；`python gen_stimuli.py 输出目录 second 模型输出目录`：把模型批评填入 C 第二步
- `python score.py 模型输出目录`：按规则统计错→对、对→错和无谓改动
- `raw_outputs.json`：全部原始输出，含 C 条件的模型批评

模型调用通过 Claude Code 子代理完成（Claude Haiku 为被试），没有可直接重跑的调用脚本；生成提示和评分的脚本只依赖 Python 标准库。

完整的设计、结果和分析见本文件夹中的《实验报告.md》。
