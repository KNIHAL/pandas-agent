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
  toolActivity?: (
    | { kind: "call"; data: ToolCallEvent }
    | { kind: "result"; data: ToolResultEvent }
  )[];
}
