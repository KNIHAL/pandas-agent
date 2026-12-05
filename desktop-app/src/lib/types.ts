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
  toolActivity?: (
    | { kind: "call"; data: ToolCallEvent }
    | { kind: "result"; data: ToolResultEvent }
  )[];
}
