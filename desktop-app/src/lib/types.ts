export type Role = "user" | "assistant" | "tool";

export interface ToolCallEvent {
  name: string;
  arguments: Record<string, unknown>;
}

export interface ToolResultEvent {
  name: string;
  content: string;
}

export interface ChatTurn {
  id: string;
  role: Role;
  content: string;
  /** True when content is an error message from the runtime. */
  error?: boolean;
  /** True when the user pressed Stop before the answer arrived. */
  stopped?: boolean;
  /** Text of the current model reply is still arriving (shown as a live draft). */
  streaming?: boolean;
  /** Some of this answer arrived live, so it should not be re-typed when it completes. */
  streamed?: boolean;
  toolActivity?: (
    | { kind: "call"; data: ToolCallEvent }
    | { kind: "result"; data: ToolResultEvent }
  )[];
}
