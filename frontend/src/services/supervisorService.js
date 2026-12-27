/**
 * supervisorService.js
 * Frontend API client for Module 7: Supervisor Agent & Multi-Agent Orchestration.
 * Integrates existing authenticated /api/supervisor endpoints using HTTP-only cookies.
 */

const SUPERVISOR_API_BASE = '/api/supervisor';

async function supervisorFetch(url, { method = 'GET', body = null, signal } = {}) {
  const options = {
    method,
    headers: {
      Accept: 'application/json',
      ...(body !== null ? { 'Content-Type': 'application/json' } : {}),
    },
    credentials: 'include',
    signal,
  };
  if (body !== null) {
    options.body = JSON.stringify(body);
  }

  const res = await fetch(url, options);
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const err = new Error(errBody.detail || `Supervisor API request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }

  return await res.json();
}

/**
 * Submit a new supervised multi-agent research request.
 * Endpoint: POST /api/supervisor/research
 */
export async function submitSupervisorResearch(payload, signal) {
  return await supervisorFetch(`${SUPERVISOR_API_BASE}/research`, {
    method: 'POST',
    body: payload,
    signal,
  });
}

/**
 * Retrieve authenticated user's previous supervisor research tasks.
 * Endpoint: GET /api/supervisor/tasks
 */
export async function listSupervisorTasks(signal) {
  return await supervisorFetch(`${SUPERVISOR_API_BASE}/tasks`, {
    method: 'GET',
    signal,
  });
}

/**
 * Retrieve live progress and per-agent statuses for a specific task.
 * Endpoint: GET /api/supervisor/tasks/{task_id}
 */
export async function getSupervisorTaskProgress(taskId, signal) {
  return await supervisorFetch(`${SUPERVISOR_API_BASE}/tasks/${encodeURIComponent(taskId)}`, {
    method: 'GET',
    signal,
  });
}

/**
 * Retrieve full persisted supervisor research report for a specific task.
 * Endpoint: GET /api/supervisor/tasks/{task_id}/report
 */
export async function getSupervisorTaskReport(taskId, signal) {
  return await supervisorFetch(`${SUPERVISOR_API_BASE}/tasks/${encodeURIComponent(taskId)}/report`, {
    method: 'GET',
    signal,
  });
}
