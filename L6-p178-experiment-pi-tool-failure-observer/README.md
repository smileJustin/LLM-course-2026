# L6 小组作业：Pi 工具失败路径的研读、故障注入与观测器补丁

主项目是 Pi coding agent v1.6.0（提交 `faac585884ae2c013a6b1400f3e9e77f10b34bac`，MIT）。研究的问题是：模型提出一个缺少必填参数的工具请求时，Pi 在哪里拦住它，留下什么记录，一个只挂在执行后回调上的失败统计器为什么会漏掉它，以及怎样改才不漏。

全部实验使用测试内的替身模型，不调用真实模型，不需要 API 密钥。

## 一条命令重放全部实验

```bash
bash scripts/replay.sh
```

需要 git、Node.js 22.19 以上（自带 npm），并能访问 github.com 和 npm registry。脚本会把 Pi 浅克隆到 `_replay/pi`，依次执行下面五步，日志写到 `_replay/out/`。

| 步骤 | 内容 | 预期结果 |
|---|---|---|
| 0 | 上游既有用例 `should prepare tool arguments for validation`，不打任何补丁 | 1 项通过 |
| 1 | 打上补丁 0001（夹具、测试、观测器 v1），断言按运行前的预测原样写 | 5 项失败、3 项通过。其中 2 项失败是预测本身错了，3 项是观测器漏记 |
| 2 | 再打上补丁 0002（按实际结果修正那两处预测） | 4 项失败、5 项通过，失败的都是观测器漏记 |
| 3 | 再打上补丁 0003（观测器 v2） | 9 项全部通过 |
| 4 | 回归：上游 `agent-loop.test.ts`、`agent-tool-typebox.test.ts` 和本作业用例 | 50 项通过 |

脚本最后会打印每个场景轨迹文件的 SHA-256，应与 `trace/SHA256SUMS` 中 `before-patch/`、`after-patch/` 的条目一致。轨迹里的时间戳和耗时已被归一化，所以哈希可以跨机器比较。

该脚本已在云端 Linux 的全新目录里完整跑通一次，哈希全部一致。

### Windows 上手动重放

下面的 PowerShell 命令与脚本等价。

```powershell
git clone --depth 1 --branch v1.6.0 https://github.com/earendil-works/pi.git
cd pi
git rev-parse HEAD        # 应为 faac585884ae2c013a6b1400f3e9e77f10b34bac
npm ci --ignore-scripts
npm test --workspace "@earendil-works/pi-agent-core" -- test/agent-loop.test.ts -t "should prepare tool arguments for validation"
git apply ..\patch\0001-course-add-tool-failure-observer-v1-afterToolCall-on.patch
npm test --workspace "@earendil-works/pi-agent-core" -- test/course/tool-failure-observer.test.ts   # 预期 5 项失败
git apply ..\patch\0002-course-correct-two-predictions-system-message-argume.patch
npm test --workspace "@earendil-works/pi-agent-core" -- test/course/tool-failure-observer.test.ts   # 预期 4 项失败
git apply ..\patch\0003-course-observer-records-from-tool_execution_end-so-p.patch
npm test --workspace "@earendil-works/pi-agent-core" -- test/course/tool-failure-observer.test.ts   # 预期 9 项通过
```

把 `..\patch\` 换成本文件夹里 `patch` 目录的实际路径。想保存轨迹文件，可以先执行 `$env:PI_COURSE_TRACE_DIR = "某个目录"`。

## 文件说明

| 路径 | 内容 |
|---|---|
| `manifest.json` | 仓库、提交、运行环境、模型条件、静态对读材料的版本、已知环境限制 |
| `predictions.md` | 运行故障用例之前写下的预测，原样保留，包含后来被证伪的两条 |
| `fixtures/scenarios.json` | 七个场景的固定输入和预期 |
| `patch/0001-*.patch` | 夹具、测试和观测器 v1（只挂 `afterToolCall`），断言按最初预测写 |
| `patch/0002-*.patch` | 按实际运行结果修正两处预测 |
| `patch/0003-*.patch` | 最小补丁：观测器改为从 `tool_execution_end` 事件记录 |
| `patch/minimal-fix.diff` | 0003 的纯 diff，只改一个文件 |
| `src-snapshot/` | 观测器 v1、v2 和测试文件的完整副本，方便直接阅读 |
| `trace/run-0-upstream-baseline.log` | 上游基线用例输出 |
| `trace/run-1-first-predictions.log` | 第一次运行，按最初预测写的断言，5 项失败 |
| `trace/run-2-before-patch.log` | 修正预测后、补丁前，4 项失败 |
| `trace/run-3-after-patch.log` | 补丁后，9 项通过 |
| `trace/run-4-regression.log` | 回归，50 项通过 |
| `trace/before-patch/`、`trace/after-patch/` | 每个场景的归一化事件轨迹 |
| `trace/env-agent-test-missing-model-data.log` | 环境限制的证据，见下 |
| `trace/SHA256SUMS` | `trace/` 下所有文件的哈希 |
| `report.md` | 实验报告副本 |

## 已知限制

- 观测器和测试放在 `packages/agent/test/course/`，是本作业新增的代码。补丁没有修改 Pi 的 `src/`，也不代表 Pi 上游存在缺陷。
- OpenClaw、DeepSeek Harness 和 Claude Code 材料只做了静态阅读，没有运行。

