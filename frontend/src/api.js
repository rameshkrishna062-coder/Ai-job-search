export const API_BASE = `${(import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')}/api`;

let _memoryToken = '';

export function setAuthToken(tok) {
  _memoryToken = tok || '';
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (_memoryToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${_memoryToken}`);
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });
  const contentType = res.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await res.json() : await res.text();
  if (!res.ok) {
    const msg = typeof data === 'object' && data?.detail ? data.detail : String(data || res.statusText);
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  getAuthStatus: () => request('/auth/status'),
  login: async (email, password) => {
    const res = await request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (res?.token) setAuthToken(res.token);
    return res;
  },
  logout: async () => {
    setAuthToken('');
    return request('/auth/logout', { method: 'POST' });
  },
  getExcelDownloadUrl: () => `${API_BASE}/excel/download`,
  downloadExcel: async (filename = 'Ramesh_AI_Job_Tracker.xlsx') => {
    const headers = new Headers();
    if (_memoryToken) {
      headers.set('Authorization', `Bearer ${_memoryToken}`);
    }
    const res = await fetch(`${API_BASE}/excel/download`, {
      method: 'GET',
      headers,
      credentials: 'include',
    });
    if (!res.ok) {
      throw new Error(`Excel download failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
  getDuplicates: () => request('/duplicates'),
  getHealth: () => request('/health'),
  getMasterControl: () => request('/system/master-control'),
  prepareSystem: () => request('/system/prepare', { method: 'POST' }),
  activateSystem: (confirmationPhrase) =>
    request('/system/activate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmation_phrase: confirmationPhrase }),
    }),
  pauseSystem: () => request('/system/pause', { method: 'POST' }),
  resumeSystem: () => request('/system/resume', { method: 'POST' }),
  stopAllAutomation: () => request('/system/stop', { method: 'POST' }),
  getOverview: () => request('/overview'),
  getMonitoringStatus: () => request('/monitoring/status'),
  controlMonitoring: (action) => request(`/monitoring/control?action=${action}`, { method: 'POST' }),
  getMonitoringLogs: () => request('/monitoring/logs'),
  runDiscovery: (sources = null) =>
    request('/discovery/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(sources ? { sources } : {}),
    }),
  getJobs: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 'All') qs.set(k, v);
    });
    return request(`/jobs?${qs.toString()}`);
  },
  getJob: (jobId) => request(`/jobs/${jobId}`),
  analyzeJob: (jobId) => request(`/jobs/${jobId}/analyze`, { method: 'POST' }),
  prepareApplication: (jobId) => request(`/jobs/${jobId}/prepare`, { method: 'POST' }),
  updateJobStatus: (jobId, status, notes = null) =>
    request(`/jobs/${jobId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status, notes }),
    }),
  importManualJob: (payload) =>
    request('/jobs/import-manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  importAlertEmail: (payload) =>
    request('/jobs/import-alert-email', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  decideApplication: (jobId, payload) =>
    request(`/applications/${jobId}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getProfiles: () => request('/profiles'),
  uploadResume: async (profileCode, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request(`/profiles/${profileCode}/resume`, { method: 'POST', body: fd });
  },
  getRecruiters: () => request('/recruiters'),
  createRecruiter: (payload) =>
    request('/recruiters', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getLinkedInDMs: () => request('/linkedin-dms'),
  updateLinkedInDM: (jobId, payload) =>
    request(`/linkedin-dms/${jobId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getGmailStatus: () => request('/gmail/status'),
  startGmailOAuth: () => request('/gmail/oauth/start'),
  getGmailDrafts: () => request('/gmail/drafts'),
  updateGmailDraft: (jobId, payload) =>
    request(`/gmail/drafts/${jobId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  saveToGmailDraft: (jobId) => request(`/gmail/drafts/${jobId}/save-to-gmail`, { method: 'POST' }),
  approveAndSendGmail: (jobId) => request(`/gmail/drafts/${jobId}/approve-and-send`, { method: 'POST' }),
  getExcelInfo: () => request('/excel/info'),
  getFirecrawlStatus: () => request('/firecrawl/status'),
  runFirecrawlMonitor: () => request('/firecrawl/monitor', { method: 'POST' }),
  getExcelPreview: (sheet = 'Dashboard', limit = 25) =>
    request(`/excel/preview?sheet=${encodeURIComponent(sheet)}&limit=${limit}`),
  syncExcel: () => request('/excel/sync', { method: 'POST' }),
  getNotifications: () => request('/notifications'),
  getSavedJobIds: () => request('/jobs/saved/list'),
  toggleSaveJob: (jobId) => request(`/jobs/${jobId}/toggle-save`, { method: 'POST' }),
  getConnections: () => request('/connections'),
  startLinkedInOAuth: () => request('/connections/linkedin/oauth/start'),
  disconnectLinkedIn: () => request('/connections/linkedin/disconnect', { method: 'POST' }),
  startNaukriHandoff: () => request('/connections/naukri/handoff', { method: 'POST' }),
  connectNaukri: (payload) =>
    request('/connections/naukri', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  disconnectNaukri: () => request('/connections/naukri/disconnect', { method: 'POST' }),
  getLinkedInPosts: () => request('/linkedin-posts'),
  importLinkedInPost: (payload) =>
    request('/linkedin-posts/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  approveLinkedInDM: (jobId) => request(`/linkedin-dms/${jobId}/approve`, { method: 'POST' }),
  sendLinkedInDM: (jobId) => request(`/linkedin-dms/${jobId}/send`, { method: 'POST' }),
  getApplicationsByPortal: (portalType) =>
    request(`/applications${portalType ? `?portal_type=${encodeURIComponent(portalType)}` : ''}`),
  executeApplication: (jobId, dryRun = false) =>
    request(`/applications/${jobId}/execute?dry_run=${dryRun}`, { method: 'POST' }),
  confirmApplicationSubmission: (jobId, confirmationRef, notes = '') =>
    request(`/applications/${jobId}/confirm-submission`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirmation_ref: confirmationRef, notes }),
    }),
  getSettings: () => request('/settings'),
  updateSettings: (payload) =>
    request('/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
};
