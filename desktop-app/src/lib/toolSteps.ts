import { RUNTIME_URL } from "./api";
import type { ChatTurn, ToolCallEvent, ToolResultEvent } from "./types";

export interface ToolStepData {
  call: ToolCallEvent;
  result?: ToolResultEvent;
}

/** Pairs each tool_call with its tool_result (same name, in order). */
export function pairToolSteps(
  activity: NonNullable<ChatTurn["toolActivity"]>,
): ToolStepData[] {
  const steps: ToolStepData[] = [];

  for (const a of activity) {
    if (a.kind === "call") {
      steps.push({ call: a.data });
      continue;
    }
    const open = steps.find((s) => !s.result && s.call.name === a.data.name);
    if (open) open.result = a.data;
  }

  return steps;
}

/** Returns the runtime URL of a generated chart, if this result has one. */
export function chartUrlFromResult(content: string): string | null {
  try {
    const parsed = JSON.parse(content);
    const path = parsed?.html_path;
    if (typeof path !== "string" || !path) return null;
    const basename = path.split(/[\\/]/).pop();
    if (!basename) return null;
    return `${RUNTIME_URL}/charts/${encodeURIComponent(basename)}`;
  } catch {
    return null;
  }
}

export function prettyJson(value: unknown): string {
  if (typeof value === "string") {
    try {
      return JSON.stringify(JSON.parse(value), null, 2);
    } catch {
      return value;
    }
  }
  return JSON.stringify(value, null, 2);
}
