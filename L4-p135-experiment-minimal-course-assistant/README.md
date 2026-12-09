# L4 第 135 页 落地练习：课程助理最小系统

依据指定页码范围的 L4 课件回答学生问题，每个回答给出页码，材料中没有就输出 not_found。

- `python build_prompts.py L4.pptx 输出目录`：基线 B0（材料为第 35–53 页）
- `python build_prompts.py --full L4.pptx 输出目录`：F0（材料扩大到第 17–77 页，其他不变）
- `python build_prompts.py --verify-full 输出目录 F0结果.json 轮次`：F1（对 F0 回答加一次核查）
- `python grade.py 输出目录`：按验收表自动评分
- `questions.json`：24 道留出测试题；`outputs/`：全部原始输出；`grades_v1.json`、`grades.json`：修正验收规则前、后的评分

模型调用通过 Claude Code 子代理完成（Claude Haiku），没有可直接重跑的调用脚本。

完整的设计、结果和分析见本文件夹中的《实验报告.md》。
