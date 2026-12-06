
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Request failed: ${response.status}`);
  }

  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  getStats: () => apiRequest("/jobs/stats"),
  getMonitoring: () => apiRequest("/monitoring"),
  getJobs: (params = "") => apiRequest(`/jobs${params}`),
  getJob: (id) => apiRequest(`/jobs/${id}`),
  createJob: (data) => apiRequest("/jobs", {
    method: "POST",
    body: JSON.stringify(data),
  }),
  retryJob: (id) => apiRequest(`/jobs/${id}/retry`, {
    method: "POST",
  }),
  cancelJob: (id) => apiRequest(`/jobs/${id}/cancel`, {
    method: "POST",
  }),
  getDeadLetterQueue: () => apiRequest("/jobs/dlq"),
};
