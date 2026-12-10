/**
 * Course exercise (L6): reproduce Pi's tool-failure path with a fixed model reply.
 *
 * One fixture, one variable: only the tool call block issued by the mock model changes
 * between scenarios. The loop, argument validation, hooks and execution are Pi's real code.
 *
 * Set PI_COURSE_TRACE_DIR to write one normalized event trace per scenario.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
	type AssistantMessage,
	createAssistantMessageEventStream,
	type Message,
	type Model,
	type UserMessage,
} from "@earendil-works/pi-ai";
import { obj, str } from "@earendil-works/pi-schema";
import { describe, expect, it } from "vitest";
import { agentLoop } from "../../src/agent-loop.ts";
import type { AgentContext, AgentEvent, AgentLoopConfig, AgentMessage, AgentTool } from "../../src/types.ts";
import { ToolFailureObserver } from "./tool-failure-observer.ts";

const TOOL_CALL_ID = "tool-1";

interface Scenario {
	name: string;
	toolName: string;
	args: Record<string, unknown>;
	executeThrows?: boolean;
	blockInBeforeHook?: boolean;
}

const SCENARIOS = {
	normal: { name: "normal", toolName: "echo", args: { value: "hello" } },
	missingRequired: { name: "missing-required", toolName: "echo", args: {} },
	coercibleType: { name: "coercible-type", toolName: "echo", args: { value: 123 } },
	uncoercibleType: { name: "uncoercible-type", toolName: "echo", args: { value: { nested: 1 } } },
	unknownTool: { name: "unknown-tool", toolName: "nope", args: { value: "hello" } },
	executeThrows: { name: "execute-throws", toolName: "echo", args: { value: "hello" }, executeThrows: true },
	blocked: { name: "blocked-by-hook", toolName: "echo", args: { value: "hello" }, blockInBeforeHook: true },
} satisfies Record<string, Scenario>;

function createUsage() {
	return {
		input: 0,
		output: 0,
		cacheRead: 0,
		cacheWrite: 0,
		totalTokens: 0,
		cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 },
	};
}

function createModel(): Model<"openai-responses"> {
	return {
		id: "mock",
		name: "mock",
		api: "openai-responses",
		provider: "openai",
		baseUrl: "https://example.invalid",
		reasoning: false,
		input: ["text"],
		cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
		contextWindow: 8192,
		maxTokens: 2048,
	};
}

function createAssistantMessage(
	content: AssistantMessage["content"],
	stopReason: AssistantMessage["stopReason"] = "stop",
): AssistantMessage {
	return {
		role: "assistant",
		content,
		api: "openai-responses",
		provider: "openai",
		model: "mock",
		usage: createUsage(),
		stopReason,
		timestamp: 0,
	};
}

function identityConverter(messages: AgentMessage[]): Message[] {
	return messages.filter(
		(m) => m.role === "system" || m.role === "user" || m.role === "assistant" || m.role === "toolResult",
	) as Message[];
}

/** Drop wall-clock fields so traces of the same scenario hash identically across runs. */
function normalize(value: unknown): unknown {
	return JSON.parse(
		JSON.stringify(value, (key, inner) => {
			if (key === "timestamp") return undefined;
			if (key === "durationMs") return "<ms>";
			return inner;
		}),
	);
}

interface ScenarioRun {
	events: AgentEvent[];
	executeArgs: unknown[];
	beforeHookCalls: number;
	afterHookCalls: number;
	/** Messages the mock model received on each request. */
	modelRequests: Message[][];
	observer: ToolFailureObserver;
}

async function runScenario(scenario: Scenario): Promise<ScenarioRun> {
	const schema = obj({ value: str() });
	const run: ScenarioRun = {
		events: [],
		executeArgs: [],
		beforeHookCalls: 0,
		afterHookCalls: 0,
		modelRequests: [],
		observer: new ToolFailureObserver(),
	};

	const echo: AgentTool<typeof schema, { echoed: string }> = {
		name: "echo",
		label: "Echo",
		description: "Echo a string. No side effects.",
		parameters: schema,
		async execute(_toolCallId, params) {
			run.executeArgs.push(params);
			if (scenario.executeThrows) throw new Error("echo exploded");
			return { content: [{ type: "text", text: `echoed: ${params.value}` }], details: { echoed: params.value } };
		},
	};

	const context: AgentContext = { messages: [], tools: [echo] };
	const userPrompt: UserMessage = { role: "user", content: "echo something", timestamp: 0 };
	const baseConfig: AgentLoopConfig = {
		model: createModel(),
		convertToLlm: identityConverter,
		beforeToolCall: async () => {
			run.beforeHookCalls++;
			return scenario.blockInBeforeHook ? { block: true, reason: "blocked by policy" } : undefined;
		},
		afterToolCall: async () => {
			run.afterHookCalls++;
			return undefined;
		},
	};
	const config = run.observer.install(baseConfig);

	const stream = agentLoop([userPrompt], context, config, undefined, (_model, llmContext) => {
		run.modelRequests.push([...llmContext.messages]);
		const mockStream = createAssistantMessageEventStream();
		const requestIndex = run.modelRequests.length - 1;
		queueMicrotask(() => {
			if (requestIndex === 0) {
				const message = createAssistantMessage(
					[{ type: "toolCall", id: TOOL_CALL_ID, name: scenario.toolName, arguments: scenario.args }],
					"toolUse",
				);
				mockStream.push({ type: "done", reason: "toolUse", message });
			} else {
				mockStream.push({
					type: "done",
					reason: "stop",
					message: createAssistantMessage([{ type: "text", text: "done" }]),
				});
			}
		});
		return mockStream;
	});

	for await (const event of stream) {
		run.events.push(event);
		run.observer.handleEvent(event);
	}

	const traceDir = process.env.PI_COURSE_TRACE_DIR;
	if (traceDir) {
		mkdirSync(traceDir, { recursive: true });
		const trace = {
			scenario,
			executeCount: run.executeArgs.length,
			executeArgs: run.executeArgs,
			beforeHookCalls: run.beforeHookCalls,
			afterHookCalls: run.afterHookCalls,
			modelRequestCount: run.modelRequests.length,
			secondModelRequestRoles: run.modelRequests[1]?.map((m) => m.role),
			observerRecords: run.observer.records,
			events: run.events.filter((e) => e.type !== "agent_end" && e.type !== "turn_end"),
		};
		writeFileSync(join(traceDir, `${scenario.name}.json`), `${JSON.stringify(normalize(trace), null, 2)}\n`);
	}
	return run;
}

function toolEnd(run: ScenarioRun) {
	const ends = run.events.filter((e) => e.type === "tool_execution_end");
	expect(ends).toHaveLength(1);
	return ends[0];
}

function toolResultMessage(run: ScenarioRun) {
	const results = run.events.filter((e) => e.type === "message_end" && e.message.role === "toolResult");
	expect(results).toHaveLength(1);
	const event = results[0];
	if (event.type !== "message_end" || event.message.role !== "toolResult") throw new Error("unreachable");
	return event.message;
}

function eventTypes(run: ScenarioRun): string[] {
	return run.events.map((e) =>
		e.type === "message_start" || e.type === "message_end" ? `${e.type}:${e.message.role}` : e.type,
	);
}

describe("course: tool failure path", () => {
	it("baseline: valid arguments execute the tool once", async () => {
		const run = await runScenario(SCENARIOS.normal);

		expect(run.executeArgs).toEqual([{ value: "hello" }]);
		expect(run.beforeHookCalls).toBe(1);
		expect(run.afterHookCalls).toBe(1);
		const end = toolEnd(run);
		expect(end).toMatchObject({ toolCallId: TOOL_CALL_ID, toolName: "echo", isError: false });
		expect(end).toHaveProperty("durationMs");
		expect(toolResultMessage(run)).toMatchObject({ toolCallId: TOOL_CALL_ID, isError: false });
		expect(run.modelRequests).toHaveLength(2);
		const types = eventTypes(run);
		expect(types.indexOf("tool_execution_start")).toBeLessThan(types.indexOf("tool_execution_end"));
		expect(types.indexOf("tool_execution_end")).toBeLessThan(types.indexOf("message_start:toolResult"));
	});

	it("fault: a missing required argument is rejected before the tool runs", async () => {
		const run = await runScenario(SCENARIOS.missingRequired);

		expect(run.executeArgs).toHaveLength(0);
		expect(run.beforeHookCalls).toBe(0);
		expect(run.afterHookCalls).toBe(0);
		// The start event fires before validation, so it cannot prove the tool ran.
		expect(run.events.filter((e) => e.type === "tool_execution_start")).toHaveLength(1);
		const end = toolEnd(run);
		expect(end).toMatchObject({ toolCallId: TOOL_CALL_ID, toolName: "echo", isError: true });
		expect(end).not.toHaveProperty("durationMs");
		const result = toolResultMessage(run);
		expect(result).toMatchObject({ toolCallId: TOOL_CALL_ID, isError: true });
		expect(JSON.stringify(result.content)).toContain("value");
		// The loop keeps going: the model is asked again and sees the error result.
		expect(run.modelRequests).toHaveLength(2);
		// First prediction missed the leading system message: declareToolChanges() declares the
		// tool loadout to the model as a system message before the first request.
		expect(run.modelRequests[1].map((m) => m.role)).toEqual(["system", "user", "assistant", "toolResult"]);
	});

	it("observer: records the validation failure under its tool call id", async () => {
		const run = await runScenario(SCENARIOS.missingRequired);

		expect(run.observer.records).toHaveLength(1);
		expect(run.observer.failureFor(TOOL_CALL_ID)).toMatchObject({
			toolCallId: TOOL_CALL_ID,
			toolName: "echo",
			isError: true,
			executed: false,
		});
	});

	it("observer: records the successful call once and not as a failure", async () => {
		const run = await runScenario(SCENARIOS.normal);

		expect(run.observer.records).toEqual([
			{ toolCallId: TOOL_CALL_ID, toolName: "echo", isError: false, executed: true },
		]);
		expect(run.observer.failures).toHaveLength(0);
	});

	it.each([
		{ scenario: SCENARIOS.unknownTool, executeCount: 0, afterHookCalls: 0, errorIncludes: "not found" },
		{ scenario: SCENARIOS.executeThrows, executeCount: 1, afterHookCalls: 1, errorIncludes: "echo exploded" },
		{ scenario: SCENARIOS.blocked, executeCount: 0, afterHookCalls: 0, errorIncludes: "blocked by policy" },
	])(
		"neighbor: $scenario.name fails and the observer records it",
		async ({ scenario, executeCount, afterHookCalls, errorIncludes }) => {
			const run = await runScenario(scenario);

			expect(run.executeArgs).toHaveLength(executeCount);
			expect(run.afterHookCalls).toBe(afterHookCalls);
			expect(toolEnd(run)).toMatchObject({ toolCallId: TOOL_CALL_ID, isError: true });
			expect(run.observer.records).toHaveLength(1);
			const failure = run.observer.failureFor(TOOL_CALL_ID);
			expect(failure).toMatchObject({ isError: true, executed: executeCount === 1 });
			expect(failure?.errorText).toContain(errorIncludes);
		},
	);

	it("neighbor: a coercible wrong type (number for string) is coerced and executed", async () => {
		const run = await runScenario(SCENARIOS.coercibleType);

		// First prediction (rejected) was wrong: validateToolArguments() compiles the schema with
		// `coerce: true`, so 123 reaches the tool as "123". The transcript keeps the raw 123.
		expect(run.executeArgs).toEqual([{ value: "123" }]);
		expect(toolEnd(run)).toMatchObject({ toolCallId: TOOL_CALL_ID, isError: false });
		const start = run.events.find((e) => e.type === "tool_execution_start");
		expect(start).toMatchObject({ args: { value: 123 } });
		expect(run.observer.records).toEqual([
			{ toolCallId: TOOL_CALL_ID, toolName: "echo", isError: false, executed: true },
		]);
	});

	it("neighbor: an uncoercible wrong type (object for string) is rejected and recorded", async () => {
		const run = await runScenario(SCENARIOS.uncoercibleType);

		expect(run.executeArgs).toHaveLength(0);
		expect(run.afterHookCalls).toBe(0);
		expect(toolEnd(run)).toMatchObject({ toolCallId: TOOL_CALL_ID, isError: true });
		expect(run.observer.failureFor(TOOL_CALL_ID)).toMatchObject({ isError: true, executed: false });
	});
});
