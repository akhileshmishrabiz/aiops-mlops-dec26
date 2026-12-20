// All calls to the FastAPI backend. "/api" is proxied to the backend.
const API = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API}${path}`, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const getConfig = () => request("/config");
export const getModels = (provider) => request(`/models/${provider}`);
export const getDocuments = () => request("/documents");
export const deleteDocument = (id) => request(`/documents/${id}`, { method: "DELETE" });
export const reindex = () => request("/reindex", { method: "POST" });

export function uploadDocuments(files) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return request("/documents", { method: "POST", body: form });
}

// Streams the answer. Calls onEvent for each {type: "sources" | "token" | "done" | "error"}.
export async function askQuestion(body, onEvent) {
  const res = await fetch(`${API}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `${res.status} ${res.statusText}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep the unfinished line
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line));
  }
}
