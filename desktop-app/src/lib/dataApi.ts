import { RUNTIME_URL } from "./api";

/** Shape of GET/PUT /data-folder. `csv_files` lists the CSV connector's entities. */
export interface DataFolder {
  path: string | null;
  csv_files: string[];
}

async function parseError(res: Response): Promise<string> {
  const text = await res.text().catch(() => "");
  try {
    const body = JSON.parse(text);
    if (typeof body?.detail === "string") return body.detail;
  } catch {
    /* not JSON */
  }
  return text || `Request failed (${res.status})`;
}

/** Turns a thrown fetch/API error into a message fit for the UI. */
export function describeError(e: unknown): string {
  if (e instanceof TypeError) {
    return "Can't reach the runtime. Make sure it is running on port 8765.";
  }
  return e instanceof Error ? e.message : "Something went wrong.";
}

export async function getDataFolder(): Promise<DataFolder> {
  const res = await fetch(`${RUNTIME_URL}/data-folder`);
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<DataFolder>;
}

export async function setDataFolder(path: string): Promise<DataFolder> {
  const res = await fetch(`${RUNTIME_URL}/data-folder`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<DataFolder>;
}

/** Last segment of a Windows or POSIX path. */
export function baseName(path: string): string {
  const parts = path.split(/[\\/]/).filter(Boolean);
  return parts[parts.length - 1] ?? path;
}

export function askAboutFilePrompt(name: string): string {
  return `Load "${name}" and give me an overview: columns, types, missing values and anything unusual.`;
}
