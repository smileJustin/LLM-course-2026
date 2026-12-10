# 实验报告：智能体系统的代码研读与改造（主项目 Pi）

姓名:李俊辰

学号:2601210358

对应课件：L6 第 178–194 页小组作业。代码包位置：`LLM-course-2026/L6-p178-experiment-pi-tool-failure-observer/`（下文路径不带前缀时都相对这个文件夹）。

> **小组分工:本小组只有李俊辰2601210358一人**





## 1 任务与验收条件

**研究对象。** Pi 是一个终端编程智能体。模型不能直接操作电脑，只能回复“我要调用某工具，参数是这些”，由 Pi 的循环负责校验、执行并把结果送回模型。本作业只研究这条循环里的一个切面：

> 模型提出的工具请求缺少必填参数时，Pi 在哪一层拦住它，工具有没有被执行，留下了哪些记录，下一轮模型看到什么。一个统计工具失败的观测器应该挂在哪里才不会漏掉这类失败。

**验收条件**（运行前确定）：

| 编号 | 条件 | 检查方式 |
|---|---|---|
| A1 | 正常输入下工具执行恰好 1 次，结束事件和结果消息都能按调用标识查到 | 执行计数、事件断言 |
| A2 | 只去掉必填参数后，工具执行 0 次，结束事件带同一调用标识且 `isError=true` | 执行计数、事件断言 |
| A3 | 补丁前，观测器对 A2 的失败记录数为 0（复现缺口） | 断言失败输出 |
| A4 | 补丁后，同一输入下观测器按调用标识记到这次失败，并标明工具未执行 | 断言通过 |
| A5 | 补丁后，正常输入和“工具执行中抛错”的记录与补丁前完全相同 | 轨迹文件哈希相同 |
| A6 | 上游 `agent-loop.test.ts` 原有用例全部照常通过 | 回归输出 |

## 2 版本、环境与入口

| 项目 | 值 |
|---|---|
| 仓库与版本 | `earendil-works/pi`，标签 v1.6.0，提交 `faac585884ae2c013a6b1400f3e9e77f10b34bac`，MIT 许可 |
| 被测包 | `packages/agent`（`@earendil-works/pi-agent-core` 1.6.0） |
| 运行环境 | Ubuntu 24.04 LTS x86_64，Node.js v22.23.5，npm 10.9.9，vitest 4.1.12 |
| 依赖安装 | `npm ci --ignore-scripts` |
| 模型条件 | 测试内的替身模型，固定返回预设回复。没有真实模型调用，没有费用 |
| 实验分支 | 固定提交之上的三个本地提交，以 `patch/0001`–`0003` 三个补丁文件交付 |

**替身的位置。** 被替换的只有两处：产品入口（测试直接调用 `agentLoop()`，不经过命令行）和模型（`streamFn` 返回固定回复）。循环、参数准备、校验、钩子、工具执行、事件发出和结果消息的构造，运行的都是 Pi 的真实代码。因此本报告的结论只覆盖 `packages/agent` 这一层的代码路径，不覆盖终端界面、会话文件落盘和真实模型的行为。

**一条环境限制。** `packages/agent/test/agent.test.ts` 在云端无法加载，原因是缺少生成的模型目录数据，生成脚本要访问 models.dev，被云端网络策略拒绝。这个失败在未打补丁的固定提交上同样出现，证据是 `trace/env-agent-test-missing-model-data.log`。回归范围因此限定为 `agent-loop.test.ts`、`agent-tool-typebox.test.ts` 和本作业用例。

## 3 调用路径

### 3.1 产品入口到循环

`packages/coding-agent/src/cli.ts:6` 调用 `main(process.argv.slice(2))`。`main.ts` 里依次用 `createAgentSessionServices()`（:814）、`createAgentSessionFromServices()`（:911）、`createAgentSessionRuntime()`（:941）组装服务、会话和运行时，再按命令行参数分给 `runRpcMode()`（:1031）、`InteractiveMode`（:1034）或 `runPrintMode()`（:1070）。三种模式的输入输出不同，共用同一套会话逻辑，最终都进入 `packages/agent/src/agent-loop.ts`。会话记录由 `core/session-manager.ts` 的 `appendMessage()`（:1222）写入，`buildSessionContext()`（:577）在重开会话时重建上下文。

### 3.2 循环内的五站

以下行号都指固定提交的 `packages/agent/src/agent-loop.ts`，除非另注。

| 站 | 符号与位置 | 输入 | 输出 | 异常出口 |
|---|---|---|---|---|
| 1 入口 | `agentLoop()` :47，`runAgentLoop()` :111，`runLoop()` :172 | 用户消息、上下文（含工具表）、配置、模型流函数 | 事件流 | 无 |
| 2 取模型回复 | `declareToolChanges()` :342，`streamAssistantResponse()` :390，调用处 :251 | 当前上下文 | 助手消息，可能含 `toolCall` 块 | `stopReason` 为 error 或 aborted 时发 `agent_end` 并返回（:254–265） |
| 3 校验 | `executeToolCalls()` :518，`executeToolCallsParallel()` :592，`prepareToolCall()` :708；校验实现在 `packages/ai/src/utils/validation.ts:54` | 一条 `toolCall` | `prepared`（带校验后的参数）或 `immediate`（错误结果） | 工具不存在 :726；校验抛错被 :772 的 `catch` 转成 `immediate`；`beforeToolCall` 拦截 :754 |
| 4 执行 | `executePreparedToolCall()` :824，其中 `tool.execute()` 在 :835；`finalizeExecutedToolCall()` :862 调用 `afterToolCall` :873 | 校验后的参数 | 工具结果、耗时 | `execute` 抛错被 :848 的 `catch` 转成错误结果 |
| 5 回填 | `emitToolExecutionEnd()` :922，`createToolResultMessage()` :933；`runLoop` :283–286 把结果消息加入上下文 | 最终结果 | `tool_execution_end` 事件、`toolResult` 消息 | 无 |

三个对本实验最关键的顺序事实：

1. `tool_execution_start` 在 :603 发出，早于 :610 的 `prepareToolCall()`。所以**开始事件不能证明工具真的执行了**。
2. `prepareToolCall()` 内部先校验（:736），后调用 `beforeToolCall`（:737）。校验失败时两个钩子都不会被调用。
3. `afterToolCall` 只在 `finalizeExecutedToolCall()` 里调用，而 `immediate` 分支（:611–619）直接跳到 `emitToolExecutionEnd()`。所以**凡是没进入执行的失败，`afterToolCall` 都看不到**，但 `tool_execution_end` 一定会发。

```
toolCall 块
   │  tool_execution_start（:603，校验之前）
   ▼
prepareToolCall（:708）
   ├─ 工具不存在 / 校验失败 / 被 beforeToolCall 拦截 ──► immediate 错误结果 ─┐
   ▼                                                                        │
tool.execute（:835）──► afterToolCall（:873）                                │
   ▼                                                                        ▼
tool_execution_end（:922）◄────────────────────────────────────────────────┘
   ▼
toolResult 消息进入上下文，下一轮模型读到
```

## 4 实验

### 4.1 夹具与单一变量

夹具在 `src-snapshot/tool-failure-observer.test.ts`（应用补丁后位于 `packages/agent/test/course/`）。它注册一个没有副作用的 `echo` 工具，参数是 `{ value: string }` 且必填。替身模型第一次被请求时固定返回一条标识为 `tool-1` 的工具请求，第二次返回文本 `done`。各场景之间**只改变这条工具请求的内容**，用户输入、工具注册和配置都不变。七个场景的输入见 `fixtures/scenarios.json`。

夹具另外统计四个独立于观测器的事实：`execute` 实际收到的参数、`beforeToolCall` 和 `afterToolCall` 的调用次数、替身模型每次收到的消息。

### 4.2 运行前的预测

预测写在 `predictions.md`，写于基线用例通过之后、故障用例运行之前，当时只读过 `agent-loop.ts`，没有读校验的实现。原文保留未改，SHA-256 为 `6a712a91…59ea9`。

### 4.3 预测与实际对照

第一次运行按预测原样写断言，结果是 5 项失败、3 项通过（`trace/run-1-first-predictions.log`）。其中 3 项是预期中的观测器漏记，另外 2 项是预测本身错了。

| 预测 | 内容 | 实际 | 结论 |
|---|---|---|---|
| P0 | 正常输入：执行 1 次，两个钩子各 1 次，模型被请求 2 次 | 一致 | 正确 |
| P1 | 缺必填参数：执行 0 次，两个钩子都是 0 次，仍发 `tool_execution_start`，结束事件 `isError=true` 且没有 `durationMs`，错误文本含字段名，循环继续 | 一致。错误文本为 `Validation failed for tool "echo": - value: missing` | 正确 |
| P1 的一处细节 | 第二次请求模型时的消息角色是 user、assistant、toolResult | 实际最前面多一条 system 消息 | **预测错误** |
| P2 | 把 `value` 写成数字 123 会被校验拒绝 | 没有被拒绝。工具执行了 1 次，收到的是字符串 `"123"` | **预测错误** |
| P3 | 工具名不存在：执行 0 次，`afterToolCall` 0 次 | 一致，错误文本 `Tool nope not found` | 正确 |
| P4 | 执行中抛错：执行 1 次，`afterToolCall` 1 次，观测器 v1 能记到 | 一致 | 正确 |
| P5 | 被 `beforeToolCall` 拦截：执行 0 次，`afterToolCall` 0 次，观测器 v1 漏记 | 一致 | 正确 |

**两处错误预测的原因，都回到代码核对过：**

- **多出的 system 消息。** `runLoop()` 在每次请求前调用 `declareToolChanges()`（:220、:342）。它把“可执行的工具集合”与“已向模型声明的工具集合”的差异写成一条 system 消息。第一次请求前 `echo` 尚未声明，于是插入一条带 `toolsAdded` 的 system 消息。预测时只读了工具执行部分，漏了这一步。
- **数字被转成字符串。** `validation.ts:15` 编译校验器时用了 `coerce: true`，函数注释写明这是有意的，因为模型经常把数字写成字符串或反过来。所以 123 被转换成 `"123"` 后通过校验。同时 `tool_execution_start` 事件和对话记录里保留的仍是原始的 123，工具收到的才是转换后的值，这一点在用例里加了断言。

修正后把“类型错”拆成两个场景：可转换的 `123`（执行）和不可转换的 `{ nested: 1 }`（拒绝，错误文本 `value: expected string, got object`）。修正只改断言和场景，对应 `patch/0002`。

### 4.4 正常与故障两次运行的第一处差异

把 `trace/after-patch/normal.json` 和 `missing-required.json` 的事件逐条对齐：

| 序号 | 事件 | 正常 | 缺必填参数 |
|---|---|---|---|
| 0–7 | agent_start、turn_start、system、user、assistant 的消息事件 | 相同 | 相同（assistant 消息里的参数不同，这是注入的变量本身） |
| 8 | `tool_execution_start` | `args={"value":"hello"}` | `args={}`（仍是注入的变量本身） |
| — | `tool.execute()` | 调用 1 次 | **调用 0 次** |
| 9 | `tool_execution_end` | `isError=false`，有 `durationMs` | **`isError=true`，没有 `durationMs`**，结果是校验错误文本 |
| 10–11 | toolResult 消息 | `echoed: hello` | 校验错误文本，`isError=true` |
| 12–14 | 第二轮 | 相同 | 相同 |

最后一条共同记录是序号 8 的开始事件，第一处由程序行为造成的差异是序号 9 的结束事件。两次运行的事件**类型序列完全一样**，都是 15 条。这说明只看事件序列的形状分不出工具是否执行，必须看执行计数、`isError` 和 `durationMs` 是否存在。`types.ts:549` 的注释也写明 `durationMs` “absent when the tool did not run”。

故障没有让循环停下：替身模型被请求了第二次，并在上下文里读到这条错误结果，可以据此重新提出请求。

### 4.5 复现观测缺口

观测器 v1（`src-snapshot/tool-failure-observer.v1.ts`）只挂在 `afterToolCall` 上。修正预测后、补丁前的运行结果是 4 项失败、5 项通过（`trace/run-2-before-patch.log`）：

| 场景 | 循环的真实结果 | 观测器 v1 的记录数 |
|---|---|---|
| 缺必填参数 | 失败，未执行 | 0（漏） |
| 不可转换的类型错 | 失败，未执行 | 0（漏） |
| 工具名不存在 | 失败，未执行 | 0（漏） |
| 被 `beforeToolCall` 拦截 | 失败，未执行 | 0（漏） |
| 执行中抛错 | 失败，已执行 | 1（记到） |
| 正常、可转换的类型 | 成功 | 1 |

也就是说，v1 只能看到“执行了才失败”的那一种，四种“没执行就失败”全部漏掉。

## 5 补丁与回归

### 5.1 改动

`patch/0003`（纯 diff 见 `patch/minimal-fix.diff`）只改一个文件，22 行增、20 行删：观测器不再安装 `afterToolCall` 钩子，改为在 `handleEvent()` 里处理 `tool_execution_end` 事件，按调用标识去重后记录 `toolCallId`、`toolName`、`isError`、错误文本，并用 `durationMs` 是否存在来填 `executed`。测试文件在这个补丁里没有任何改动，所以补丁前后跑的是同一组断言。

### 5.2 新旧行为

| 输入 | 补丁前（v1） | 补丁后（v2） | 是否应当变化 |
|---|---|---|---|
| 正常 | 记 1 条，成功 | 记 1 条，成功 | 否，轨迹哈希相同 |
| 可转换的类型 | 记 1 条，成功 | 记 1 条，成功 | 否，轨迹哈希相同 |
| 执行中抛错 | 记 1 条，失败，`executed=true` | 同左 | 否，轨迹哈希相同 |
| 缺必填参数 | 0 条 | 1 条，失败，`executed=false` | 是 |
| 不可转换的类型 | 0 条 | 1 条，失败，`executed=false` | 是 |
| 工具名不存在 | 0 条 | 1 条，失败，`executed=false` | 是 |
| 被钩子拦截 | 0 条 | 1 条，失败，`executed=false` | 是 |

补丁后 9 项全部通过（`trace/run-3-after-patch.log`）。前三行“不应变化”的场景，补丁前后的轨迹文件 SHA-256 完全相同（见 `trace/SHA256SUMS`），后四行的轨迹只在 `observerRecords` 一项上不同。

### 5.3 回归

`trace/run-4-regression.log`：上游 `agent-loop.test.ts` 的 40 项、`agent-tool-typebox.test.ts` 的 1 项和本作业 9 项，共 50 项全部通过。新增文件通过了项目自带的 Biome 格式与静态检查。另外用 `scripts/replay.sh` 在全新目录里从克隆开始完整重放一遍，五步结果和所有轨迹哈希都与第一次一致。

### 5.4 为什么改在这里

- **这条规则归事件所有。** “每个被了结的工具请求都有一个结束记录”是循环通过 `emitToolExecutionEnd()` 保证的，顺序模式、并行模式、截断消息三条路径都调用它。`afterToolCall` 的职责是让调用方改写已执行工具的结果，它不承诺覆盖未执行的请求。把统计挂在事件上，用的是本来就承担这个职责的边界。
- **Pi 自己的文档支持这个选择。** `packages/coding-agent/docs/extensions.md:369` 写道：未知工具或非法参数会跳过 `tool_call`，被拦截或中止的请求会跳过执行和 `tool_result`，但它们都会得到带错误结果的 `tool_execution_end`，“so use `tool_execution_end` to observe every finalized call”。产品层的 `tool_result` 扩展事件正是由 `afterToolCall` 驱动的（`core/agent-session.ts:719`、:749），所以真实的 Pi 扩展如果只监听 `tool_result` 来统计失败，会遇到和观测器 v1 完全相同的缺口。
- **没有改 Pi 的 `src/`。** 让循环在校验失败时也调用 `afterToolCall` 同样能让 v1 通过，但那会改变所有现有调用方看到的钩子语义，比如 `afterToolCall` 收到的 `args` 被文档定义为“校验后的参数”，而此时并不存在校验后的参数。这个代价与一个统计需求不相称。

### 5.5 取舍

- v2 只能观察，不能像钩子那样改写结果。对统计器来说这是合适的。
- v2 需要调用方把事件喂给它。漏接事件流就什么也记不到，而钩子是配置里装一次就生效的。
- `executed` 靠 `durationMs` 是否存在来推断。这依赖类型注释里的约定，上游如果改了约定，这个字段会悄悄失真，所以测试里对它加了断言。
- 这个补丁修的是**本作业自己写的观测器**，是课件允许的“修改本地观测器所订阅的事件”。它不说明 Pi 上游有缺陷，上游文档已经把正确用法写清楚了。

## 6 四方架构比较

共同问题：**模型提出一个参数不合法的工具请求时，系统在哪里拒绝它，工具算不算执行过，哪个观测点能看到这次失败。**

| 系统 | 证据类型与位置 | 在哪里校验 | 相对审批或前置钩子的顺序 | 能看到“未执行的失败”的观测点 |
|---|---|---|---|---|
| Pi v1.6.0（主系统，实际运行） | 本报告第 4、5 节的两次真实执行；`agent-loop.ts:708–779` | 循环内的 `prepareToolCall()`，执行之前。会做类型转换 | 先校验，后 `beforeToolCall` | `tool_execution_end` 事件能看到，`afterToolCall` 看不到 |
| OpenClaw v2026.11.7（阅读文档，未运行） | 提交 `e31bbf0`，`packages/agent-core/src/agent-loop.ts:985–1064`，`tool-call-outcome.ts:223–237`，`types.ts:155–166`，`src/agents/embedded-agent-subscribe.handlers.tools.completion.ts:441` | `validateToolCallForBatchAdmission()`，执行之前。也做类型转换 | 先校验，后 `beforeToolCall`，与 Pi 相同 | 多了一个专门的 `afterToolOutcome` 钩子，带 `executionStarted` 和 `errorKind`（如 `argument-validation`、`unknown-tool`）。插件的 `after_tool_call` 是从 `tool_execution_end` 的处理函数里触发的 |
| DeepSeek Harness dsh-v0.2.3-alpha.2（阅读文档，未运行） | 提交 `4b399c3`，`packages/core/tools/src/schema.ts:462–471`、:598–601，`pipeline.ts:191–234`、:263–294、:420 | 在 `defineTool()` 包装出的 `execute` 内部，抛 `ToolArgsError`（代码 `INVALID_ARGS`）。没有找到类型转换 | 先过 `tools/pre-execute` 审批关口，后校验，与 Pi 相反 | 校验失败被当作一次执行失败，照常经过 `tools/post-execute` 和 `tools/result`。读码看，`bodyInvoked` 在校验之前已置为真 |
| Claude Code（阅读文档，未运行） | 官方文档 Hooks reference 的 PostToolUseFailure 一节；第三方分析《Claude Code 源码深度分析》第 3 章 | 分析材料显示工具带 Zod `inputSchema` 和可选的 `validateInput`，但没有给出失败路径的顺序 | 官方文档：校验拒绝“happen before hooks run” | 官方文档明确：未知工具、校验失败不触发 `PreToolUse`，也不触发 `PostToolUseFailure`，以 `tool_use_error` 结果返回 |

**从比较中读出的取舍：**

1. **“校验”放在执行边界的哪一侧，决定了事后钩子看不看得到它。** Pi、OpenClaw 和 Claude Code 把校验放在执行之前，事后钩子天然漏掉它，于是各自需要另一个覆盖面更广的观测点。DSH 把校验放进被包装的执行体，失败自然流过同一条事后管线，观测简单，代价是“执行已开始”这个标记不再等于“用户写的工具体运行过”。
2. **OpenClaw 的做法与本作业的补丁是同一个方向。** 它既把插件的 `after_tool_call` 接在结束事件上，又增加了带 `executionStarted` 的 `afterToolOutcome`。本作业 v2 观测器的 `executed` 字段是靠 `durationMs` 推断的，OpenClaw 则把它做成了显式字段，还给出了失败类别，更稳妥。
3. **审批与校验谁先谁后。** Pi 先校验再问钩子，钩子拿到的一定是合法参数，用户不会被要求审批一个注定失败的请求。DSH 先过审批关口再校验，从读码看，一个参数非法的请求可能先触发审批。这一点只是静态推断，没有运行验证。
4. **Claude Code 的证据要分层看。** 官方文档描述的是现行公开行为，课件指定的第三方分析针对的是 CLI v2.1.88 的历史快照，两者不是同一版本。文档能支持“校验失败不触发任何工具钩子”这个判断。分析材料只能支持“工具定义里有输入模式和校验函数”，支持不了执行顺序。

## 7 结论

- 在 Pi v1.6.0 的 `packages/agent` 层，缺必填参数的工具请求在 `prepareToolCall()` 被拒绝，工具执行 0 次，两个钩子都不触发，循环发出带同一调用标识的错误结束事件并继续下一轮。六条验收条件全部满足。
- 只挂 `afterToolCall` 的统计会漏掉四类未执行的失败。改为订阅 `tool_execution_end` 后全部记到，且没有改变已执行路径的任何记录。
- 两次预测错误（system 消息、类型转换）都通过读对应代码并补充断言得到修正。


## 8 其他记录

以下三条都是实际发生的过程，其中的“预测”出自 AI，不是本人事先独立作出的。

**记录 1：一次被证伪的预测（类型转换）**
- 问题：把必填的字符串参数写成数字，会不会被拒绝。
- 预测：会被拒绝，工具不执行。当时注明把握不大。
- 检验：按预测写断言并运行，断言失败，工具执行了一次且收到 `"123"`。
- 修正：读 `validation.ts`，发现 `coerce: true`。把场景拆成可转换与不可转换两种，并加断言确认事件里保留原始值。
- 证据：`predictions.md` P2；`trace/run-1-first-predictions.log`；`patch/0002`。

**记录 2：一次被证伪的预测（system 消息）**
- 问题：故障后第二次请求模型时，上下文里有哪些消息。
- 预测：user、assistant、toolResult 三条。
- 检验：断言失败，实际最前面多一条 system。
- 修正：定位到 `declareToolChanges()`，理解到 Pi 用 system 消息向模型声明工具集合的变化，更新断言。
- 证据：`trace/run-1-first-predictions.log` 第一条失败；`agent-loop.ts:342`。

**记录 3：补丁放在哪一层**
- 备选一：改 Pi 的循环，让校验失败时也调用 `afterToolCall`。
- 备选二：不动循环，把观测器改挂到 `tool_execution_end`。
- 决定：采用备选二。理由是结束事件本来就承担“每个请求都有终态”的职责，Pi 的扩展文档也这样建议，而备选一会改变现有钩子对所有调用方的语义。
- 检验：补丁前 4 项失败，补丁后 9 项通过，三个不应变化的场景轨迹哈希不变，上游 40 项用例通过。
- 证据：`patch/minimal-fix.diff`；`trace/run-2`、`run-3`、`run-4`；`docs/extensions.md:369`。

## 9 个人自评

个人自评分：**18 / 20**（李俊辰）

## 附录 证据索引

| 结论 | 证据文件 | SHA-256 前 12 位 |
|---|---|---|
| 运行前预测 | `predictions.md` | `6a712a91e0b5` |
| 上游基线用例通过 | `trace/run-0-upstream-baseline.log` | `ad236df4c160` |
| 第一次运行，两处预测错误 | `trace/run-1-first-predictions.log` | `a35386bc1cd2` |
| 补丁前 4 项失败 | `trace/run-2-before-patch.log` | `2fb3a57e0981` |
| 补丁后 9 项通过 | `trace/run-3-after-patch.log` | `cdeb4ebab29c` |
| 回归 50 项通过 | `trace/run-4-regression.log` | `d3d84be88aa4` |
| 正常场景轨迹（补丁前后相同） | `trace/before-patch/normal.json`、`trace/after-patch/normal.json` | `94256fe11b78` |
| 故障场景轨迹，补丁前 | `trace/before-patch/missing-required.json` | `b99e0dc6c75c` |
| 故障场景轨迹，补丁后 | `trace/after-patch/missing-required.json` | `46f81c9da374` |
| `agent.test.ts` 的环境限制 | `trace/env-agent-test-missing-model-data.log` | `a4718bd080f7` |

完整哈希见 `trace/SHA256SUMS`。执行命令见 `README.md` 和 `scripts/replay.sh`。
