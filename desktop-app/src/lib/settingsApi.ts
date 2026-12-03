import { RUNTIME_URL } from "./api";

export interface ProviderConfig {
  id: number;
  provider_name: string;
  api_key: string; // masked by the backend unless explicitly revealed
  model_name: string;
  display_label: string;
  is_default: boolean;
}

export interface ProviderInput {
  provider_name: string;
  api_key: string;
  model_name: string;
  display_label: string;
  is_default?: boolean;
}

export interface DataSourceMapping {
  id: number;
  source: string;
  display_name: string;
  data_type_label: string;
  description: string | null;
}

export interface DataSourceMappingInput {
  source: string;
  display_name: string;
  data_type_label: string;
  description?: string | null;
}

async function unwrap<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(detail || `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// -- providers ---------------------------------------------------------

export async function listProviders(): Promise<ProviderConfig[]> {
  const res = await fetch(`${RUNTIME_URL}/settings/providers`);
  const data = await unwrap<{ providers: ProviderConfig[] }>(res);
  return data.providers;
}

export async function createProvider(input: ProviderInput): Promise<ProviderConfig> {
  const res = await fetch(`${RUNTIME_URL}/settings/providers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return unwrap<ProviderConfig>(res);
}

export async function updateProvider(
  id: number,
  input: Partial<ProviderInput>,
): Promise<ProviderConfig> {
  const res = await fetch(`${RUNTIME_URL}/settings/providers/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return unwrap<ProviderConfig>(res);
}

export async function deleteProvider(id: number): Promise<void> {
  const res = await fetch(`${RUNTIME_URL}/settings/providers/${id}`, { method: "DELETE" });
  await unwrap<void>(res);
}

// -- system prompt -------------------------------------------------------

export async function getSystemPrompt(): Promise<{ custom_instructions: string; resolved_preview: string }> {
  const res = await fetch(`${RUNTIME_URL}/settings/system-prompt`);
  return unwrap(res);
}

export async function updateSystemPrompt(
  customInstructions: string,
): Promise<{ custom_instructions: string; resolved_preview: string }> {
  const res = await fetch(`${RUNTIME_URL}/settings/system-prompt`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ custom_instructions: customInstructions }),
  });
  return unwrap(res);
}

// -- data source mapping ---------------------------------------------------

export async function listDataSources(): Promise<DataSourceMapping[]> {
  const res = await fetch(`${RUNTIME_URL}/settings/data-sources`);
  const data = await unwrap<{ data_sources: DataSourceMapping[] }>(res);
  return data.data_sources;
}

export async function createDataSource(input: DataSourceMappingInput): Promise<DataSourceMapping> {
  const res = await fetch(`${RUNTIME_URL}/settings/data-sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return unwrap<DataSourceMapping>(res);
}

export async function updateDataSource(
  id: number,
  input: Partial<DataSourceMappingInput>,
): Promise<DataSourceMapping> {
  const res = await fetch(`${RUNTIME_URL}/settings/data-sources/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return unwrap<DataSourceMapping>(res);
}

export async function deleteDataSource(id: number): Promise<void> {
  const res = await fetch(`${RUNTIME_URL}/settings/data-sources/${id}`, { method: "DELETE" });
  await unwrap<void>(res);
}
