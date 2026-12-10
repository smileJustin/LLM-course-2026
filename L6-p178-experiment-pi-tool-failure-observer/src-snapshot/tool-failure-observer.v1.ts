/**
 * Course exercise: a small observer that counts finished tool calls and their failures.
 *
 * Version 1 (observation gap): it only listens on the `afterToolCall` hook, which the loop
 * calls from `finalizeExecutedToolCall()` after `tool.execute()` returned or threw.
 */
import type { AfterToolCallContext, AgentEvent, AgentLoopConfig } from "../../src/types.ts";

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

	/** Wire the observer into a loop config. Existing hooks keep running. */
	install(config: AgentLoopConfig): AgentLoopConfig {
		const previous = config.afterToolCall;
		return {
			...config,
			afterToolCall: async (context: AfterToolCallContext, signal?: AbortSignal) => {
				this.records.push({
					toolCallId: context.toolCall.id,
					toolName: context.toolCall.name,
					isError: context.isError,
					executed: true,
					...(context.isError ? { errorText: firstText(context.result) } : {}),
				});
				return previous?.(context, signal);
			},
		};
	}

	/** Feed every loop event to the observer. Version 1 ignores events. */
	handleEvent(_event: AgentEvent): void {}

	get failures(): ToolCallRecord[] {
		return this.records.filter((record) => record.isError);
	}

	failureFor(toolCallId: string): ToolCallRecord | undefined {
		return this.failures.find((record) => record.toolCallId === toolCallId);
	}
}
