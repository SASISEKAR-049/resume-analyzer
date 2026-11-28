const BASE = import.meta.env.VITE_API_URL || '';

async function handle(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d[0]?.msg : `Request failed (${res.status})`);
  }
  return data;
}

export const getHealth = () => fetch(`${BASE}/api/health`).then(handle);

export function analyzeResume(file, jobDescription) {
  const form = new FormData();
  form.append('resume', file);
  form.append('job_description', jobDescription);
  return fetch(`${BASE}/api/analyze`, { method: 'POST', body: form }).then(handle);
}

export const askResume = (sessionId, question) =>
  fetch(`${BASE}/api/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, question }),
  }).then(handle);
