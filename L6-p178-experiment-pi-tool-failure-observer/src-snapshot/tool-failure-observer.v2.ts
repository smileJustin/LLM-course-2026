/**
 * Course exercise: a small observer that counts finished tool calls and their failures.
 *
 * Version 2: it records from the `tool_execution_end` event. The loop emits that event for
 * every tool call it finalizes, including calls that never reach `tool.execute()` (unknown
 * tool, argument validation failure, `beforeToolCall` block, abort, truncated message).
 * Version 1 listened on `afterToolCall`, which only runs after `tool.execute()`.
 */
import type { AgentEvent, AgentLoopConfig } from "../../src/types.ts";

export interface ToolCallRecord {
	toolCallId: string;
	toolName: string;
	isError: boolean;
	/** True when `tool.execute()` actually ran for this call. */
	executed: boolean;
	errorText?: string;
}

function firstText(result: { content?: Array<{ type: string; text?: string }> } | undefined): string | undefined {
	return result?.content?.find((part) => part.type === "text")?.text;
}

export class ToolFailureObserver {
	readonly records: ToolCallRecord[] = [];
	private readonly seen = new Set<string>();

	/** Kept for callers of version 1. The observer no longer needs a hook, so the config is returned as is. */
	install(config: AgentLoopConfig): AgentLoopConfig {
		return config;
	}

	/** Feed every loop event to the observer. Only `tool_execution_end` is recorded, once per tool call id. */
	handleEvent(event: AgentEvent): void {
		if (event.type !== "tool_execution_end") return;
		if (this.seen.has(event.toolCallId)) return;
		this.seen.add(event.toolCallId);
		this.records.push({
			toolCallId: event.toolCallId,
			toolName: event.toolName,
			isError: event.isError,
			// `durationMs` is only present when `execute()` ran (see AgentEvent in types.ts).
			executed: event.durationMs !== undefined,
			...(event.isError ? { errorText: firstText(event.result) } : {}),
		});
	}

	get failures(): ToolCallRecord[] {
		return this.records.filter((record) => record.isError);
	}

	failureFor(toolCallId: string): ToolCallRecord | undefined {
		return this.failures.find((record) => record.toolCallId === toolCallId);
	}
}
