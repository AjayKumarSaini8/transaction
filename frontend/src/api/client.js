const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const error = new Error(
      (data && data.detail) || `Request failed with status ${response.status}`
    );
    error.status = response.status;
    error.payload = data;
    throw error;
  }
  return data;
}

export function getApiDocsUrl() {
  return `${API_BASE_URL}/docs`;
}

export async function uploadCsv(file, uploadedBy = "Maker") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("uploaded_by", uploadedBy || "Maker");

  return request("/upload", {
    method: "POST",
    body: formData,
  });
}

export async function fetchBatches() {
  return request("/batches");
}

export async function fetchBatchDetail(batchId) {
  return request(`/batches/${batchId}`);
}

export async function approveBatch(batchId, approvedBy = "Checker") {
  return request(`/batches/${batchId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved_by: approvedBy || "Checker" }),
  });
}

export async function fetchAuditLogs() {
  return request("/audit-logs");
}
