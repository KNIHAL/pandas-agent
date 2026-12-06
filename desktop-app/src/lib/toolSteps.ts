import { runtimeUrl } from "./runtime";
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

/** Runtime URL for a generated chart file, given its on-disk path. */
export function chartUrlFromPath(path: string): string | null {
  const basename = path.split(/[\\/]/).pop();
  if (!basename) return null;
  return runtimeUrl(`/charts/${encodeURIComponent(basename)}`);
}

/** Returns the runtime URL of a generated chart, if this result has one. */
export function chartUrlFromResult(content: string): string | null {
  try {
    const path = JSON.parse(content)?.html_path;
    return typeof path === "string" && path ? chartUrlFromPath(path) : null;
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
