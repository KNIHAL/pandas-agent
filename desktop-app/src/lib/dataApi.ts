import { RUNTIME_URL, runtimeFetch, runtimeHeaders } from "./runtime";

/** Shape of GET/PUT /data-folder (kept for the folder picker; lists CSV names only). */
export interface DataFolder {
  path: string | null;
  csv_files: string[];
}

/** One CSV file or one Excel sheet from GET /data-folder/files. */
export interface DataFile {
  name: string;
  /** What the agent loads: `file.csv` or `file.xlsx#Sheet`. */
  entity: string;
  kind: "csv" | "excel";
  sheet: string | null;
  size_bytes: number | null;
  modified: string | null;
}

export interface DataFileList {
  path: string;
  files: DataFile[];
}

export interface FilePreview {
  entity: string;
  columns: string[];
  dtypes: Record<string, string>;
  rows: Record<string, unknown>[];
}

export type UploadResult = DataFileList & { saved: string };

/** The file already exists in the data folder (HTTP 409). */
export class UploadConflictError extends Error {}

export async function parseError(res: Response): Promise<string> {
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
  const res = await runtimeFetch(`/data-folder`);
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<DataFolder>;
}

export async function setDataFolder(path: string): Promise<DataFolder> {
  const res = await runtimeFetch(`/data-folder`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<DataFolder>;
}

export async function listDataFiles(): Promise<DataFileList> {
  const res = await runtimeFetch(`/data-folder/files`);
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<DataFileList>;
}

export async function previewFile(entity: string, limit = 20): Promise<FilePreview> {
  const qs = new URLSearchParams({ entity, limit: String(limit) });
  const res = await runtimeFetch(`/data-folder/preview?${qs}`);
  if (!res.ok) throw new Error(await parseError(res));
  return res.json() as Promise<FilePreview>;
}

/** Uploads a file into the data folder (raw body PUT, with progress). */
export function uploadFile(
  file: File,
  opts: { overwrite?: boolean; onProgress?: (percent: number) => void } = {},
): Promise<UploadResult> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const qs = opts.overwrite ? "?overwrite=true" : "";
    xhr.open("PUT", `${RUNTIME_URL}/data-folder/files/${encodeURIComponent(file.name)}${qs}`);

    const auth = runtimeHeaders().get("Authorization");
    if (auth) xhr.setRequestHeader("Authorization", auth);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) opts.onProgress?.(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText) as UploadResult);
        return;
      }
      let detail = `Upload failed (${xhr.status})`;
      try {
        const body = JSON.parse(xhr.responseText);
        if (typeof body?.detail === "string") detail = body.detail;
      } catch {
        /* keep generic message */
      }
      reject(xhr.status === 409 ? new UploadConflictError(detail) : new Error(detail));
    };
    // A TypeError is what describeError reports as "can't reach the runtime".
    xhr.onerror = () => reject(new TypeError("network error"));
    xhr.send(file);
  });
}

/** Last segment of a Windows or POSIX path. */
export function baseName(path: string): string {
  const parts = path.split(/[\\/]/).filter(Boolean);
  return parts[parts.length - 1] ?? path;
}

export function askAboutFilePrompt(name: string): string {
  return `Load "${name}" and give me an overview: columns, types, missing values and anything unusual.`;
}
