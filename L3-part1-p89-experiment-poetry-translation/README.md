# L3-part1 第 89 页 课堂及课后实验思考题：唐诗宋词英译

6 首诗词、26 个检查点，比较直接翻译、术语标准、关系保持标准、完整任务标准、边界示例、参考资料六个提示版本。

- `python gen_stimuli.py 输出目录`：生成六个版本的提示
- `python make_judge.py 模型输出目录 评审任务目录`：把译文匿名打乱，生成盲评任务
- `python score.py 模型输出目录`：汇总盲评结果
- `raw_outputs.json`：12 份原始输出；`candidates_with_judgement.json`：每份译文及评审判定；`audit.json`：人工复核意见

模型调用通过 Claude Code 子代理完成（Claude Haiku 为被试），没有可直接重跑的调用脚本；生成提示和评分的脚本只依赖 Python 标准库。

完整的设计、结果和分析见本文件夹中的《实验报告.md》。
