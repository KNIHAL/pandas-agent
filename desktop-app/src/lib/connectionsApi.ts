import { RUNTIME_URL } from "./api";
import { parseError } from "./dataApi";

export interface ConnectionField {
  name: string;
  label: string;
  kind: "text" | "secret" | "path" | "select";
  required: boolean;
  default: string | null;
  help: string | null;
  options: string[] | null;
}

/** One thing that can be connected (from GET /connections/types). */
export interface ConnectionTypeInfo {
  id: string;
  label: string;
  description: string;
  fields: ConnectionField[];
}

/** A saved connection. Secret fields come back as SECRET_MASK, never in clear. */
export interface Connection {
  type: string;
  label: string;
  params: Record<string, string>;
  status: "connected" | "error" | "connecting";
  message: string | null;
}

/** What the runtime sends instead of a stored secret; sending it back means "keep it". */
export const SECRET_MASK = "********";

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<T>;
}

export async function listConnectionTypes(): Promise<ConnectionTypeInfo[]> {
  const res = await fetch(`${RUNTIME_URL}/connections/types`);
  return (await json<{ types: ConnectionTypeInfo[] }>(res)).types;
}

export async function listConnections(): Promise<Connection[]> {
  const res = await fetch(`${RUNTIME_URL}/connections`);
  return (await json<{ connections: Connection[] }>(res)).connections;
}

/** Tests the details and, only if they work, saves them (replacing the saved connection of this type). */
export async function saveConnection(
  type: string,
  params: Record<string, string>,
): Promise<Connection> {
  const res = await fetch(`${RUNTIME_URL}/connections/${encodeURIComponent(type)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ params }),
  });
  return json<Connection>(res);
}

export async function testConnection(
  type: string,
): Promise<{ ok: boolean; message: string | null }> {
  const res = await fetch(`${RUNTIME_URL}/connections/${encodeURIComponent(type)}/test`, {
    method: "POST",
  });
  return json(res);
}

export async function deleteConnection(type: string): Promise<void> {
  const res = await fetch(`${RUNTIME_URL}/connections/${encodeURIComponent(type)}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseError(res));
}
