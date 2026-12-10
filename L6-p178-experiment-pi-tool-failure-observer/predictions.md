# 运行前预测（在写故障用例和读 validateToolArguments 实现之前记录）

记录时间：基线用例 `should prepare tool arguments for validation` 已通过之后，故障用例运行之前。
依据：只读了 packages/agent/src/agent-loop.ts 的 runLoop、executeToolCallsParallel、prepareToolCall、finalizeExecutedToolCall。

夹具：一个无副作用的 echo 工具，参数 schema 为 { value: string }（必填）。替身模型第一轮固定提出一次工具调用 tool-1，第二轮回复文本 done。

## P0 正常输入 arguments = { value: "hello" }
- execute 调用 1 次，收到 { value: "hello" }。
- 事件顺序：tool_execution_start → tool_execution_end(isError=false, 带 durationMs) → toolResult 的 message_start/message_end。
- beforeToolCall 1 次，afterToolCall 1 次。
- 替身模型被请求 2 次。

## P1 故障输入 arguments = {}（只去掉必填字段 value）
- 在 prepareToolCall 的 validateToolArguments 处抛错，被同函数的 catch 转成 immediate 错误结果。
- execute 调用 0 次。
- tool_execution_start 仍然会发出（它在校验之前 emit）。
- beforeToolCall 0 次（它排在校验之后），afterToolCall 0 次（只在 finalizeExecutedToolCall 里调用）。
- tool_execution_end 带 toolCallId=tool-1、isError=true，没有 durationMs。
- toolResult 消息 isError=true，错误文本里会提到缺失的字段名 value。
- 循环不会终止，替身模型仍被请求第 2 次，并在上下文里看到这条错误结果。
- 与正常运行相比，第一处差异（除被注入的 args 本身）是 tool_execution_end 事件；执行计数从 1 变 0。
- 只挂在 afterToolCall 上的观测器记录数为 0，漏掉这次失败。

## P2 相邻边界 arguments = { value: 123 }（类型错）
- 预测：被校验拒绝，execute 0 次，isError=true。把握不大，没看校验实现是否做类型转换。

## P3 相邻边界：工具名不存在
- execute 0 次，错误文本 "Tool nope not found"，afterToolCall 0 次，观测器 v1 同样漏掉。

## P4 相邻边界：参数合法但 execute 抛异常
- execute 1 次，afterToolCall 1 次且 isError=true，观测器 v1 能记到这次失败。

## P5 相邻边界：beforeToolCall 返回 block
- execute 0 次，afterToolCall 0 次，tool_execution_end isError=true，观测器 v1 漏掉。
