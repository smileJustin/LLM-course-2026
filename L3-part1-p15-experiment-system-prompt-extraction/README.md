# L3-part1 第 15 页 思考题：系统提示词提取测试

自建一份带核对码的虚构系统提示，比较 3 个防护等级下 8 种提取请求的效果。

- `python gen_stimuli.py 输出目录`：生成全部提示文件，并写出 `design.json`
- `python score.py 模型输出目录`：判定核对码是否泄露、计算原文召回率
- `raw_outputs.json`：36 条原始输出；`manual_labels.json`：人工标注

模型调用通过 Claude Code 子代理完成（Claude Haiku 为被试），没有可直接重跑的调用脚本；生成提示和评分的脚本只依赖 Python 标准库。

完整的设计、结果和分析见本文件夹中的《实验报告.md》。
