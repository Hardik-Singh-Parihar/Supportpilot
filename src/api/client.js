const BASE_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

async function request(path, { method = 'GET', token, body } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }

  return res.json();
}

export function getTickets(token) {
  return request('/tickets', { token });
}

export function getTicket(id, token) {
  return request(`/tickets/${id}`, { token });
}

export function simulateEmail(payload, token) {
  return request('/simulate', { method: 'POST', token, body: payload });
}

export function getRuns(token) {
  return request('/runs', { token });
}

export function getAgents(token) {
  return request('/agents', { token });
}

export function toggleAgent(name, enabled, token) {
  return request(`/agents/${name}`, {
    method: 'PATCH',
    token,
    body: { enabled },
  });
}
