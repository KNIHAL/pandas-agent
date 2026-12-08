import { runtimeFetch, runtimeUrl } from "./runtime";
import { chartUrlFromPath } from "./toolSteps";

/** Summary row from GET /artifacts (a finalized chart, export or report). */
export interface Artifact {
  id: number;
  artifact_type: string;
  title: string;
  file_path: string;
  created_at: string;
}

export async function listArtifacts(): Promise<Artifact[]> {
  const res = await runtimeFetch(`/artifacts`);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `Request failed (${res.status})`);
  }
  const data = (await res.json()) as { artifacts: Artifact[] };
  return data.artifacts;
}

export function downloadUrl(id: number): string {
  return runtimeUrl(`/artifacts/${id}/download`);
}

/** Charts are viewable in an iframe; other types are download-only. */
export function viewUrl(a: Artifact): string | null {
  return a.artifact_type === "chart" ? chartUrlFromPath(a.file_path) : null;
}

/** The runtime stores naive UTC timestamps (no "Z"), so mark them as UTC. */
export function formatCreated(iso: string): string {
  const hasZone = /[zZ]$|[+-]\d{2}:?\d{2}$/.test(iso);
  const d = new Date(hasZone ? iso : `${iso}Z`);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
