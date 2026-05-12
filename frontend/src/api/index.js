import client from './client';

export const api = {
  connections: {
    list: () => client.get('/api/v1/connections/').then(r => r.data),
    get: (id) => client.get(`/api/v1/connections/${id}`).then(r => r.data),
    create: (data) => client.post('/api/v1/connections/', data).then(r => r.data),
    delete: (id) => client.delete(`/api/v1/connections/${id}`),
    verify: (id) => client.post(`/api/v1/connections/${id}/verify`).then(r => r.data),
  },
  scans: {
    run: (connection_id) => client.post('/api/v1/scans/', { connection_id }).then(r => r.data),
  },
  schedules: {
    list: () => client.get('/api/v1/schedules/').then(r => r.data),
    presets: () => client.get('/api/v1/schedules/presets').then(r => r.data),
    create: (data) => client.post('/api/v1/schedules/', data).then(r => r.data),
    toggle: (id) => client.patch(`/api/v1/schedules/${id}/toggle`).then(r => r.data),
    delete: (id) => client.delete(`/api/v1/schedules/${id}`),
  },
  reports: {
    list: (connection_id) => {
      const params = connection_id ? { connection_id } : {};
      return client.get('/api/v1/reports/', { params }).then(r => r.data);
    },
    get: (scan_id) => client.get(`/api/v1/reports/${scan_id}`).then(r => r.data),
    markdown: (scan_id) => client.get(`/api/v1/reports/${scan_id}/markdown`).then(r => r.data),
    trends: (params) => client.get('/api/v1/reports/trends', { params }).then(r => r.data),
  },
  rules: {
    listPacks: () => client.get('/api/v1/rules/packs').then(r => r.data),
    installPack: (pack) => client.post('/api/v1/rules/packs/install', pack).then(r => r.data),
    installPackFromUrl: (url) => client.post('/api/v1/rules/packs/install-from-url', { url }).then(r => r.data),
    list: (analyzer) => {
      const params = analyzer ? { analyzer } : {};
      return client.get('/api/v1/rules/', { params }).then(r => r.data);
    },
    get: (id) => client.get(`/api/v1/rules/${id}`).then(r => r.data),
    getOverrides: (id) => client.get(`/api/v1/rules/${id}/overrides`).then(r => r.data),
    setOverride: (id, data) => client.put(`/api/v1/rules/${id}/override`, data).then(r => r.data),
    deleteOverride: (id) => client.delete(`/api/v1/rules/${id}/override`).then(r => r.data),
  },
  keys: {
    list: () => client.get('/api/v1/keys/').then(r => r.data),
    create: (data) => client.post('/api/v1/keys/', data).then(r => r.data),
    revoke: (id) => client.delete(`/api/v1/keys/${id}`),
  },
  notes: {
    list: (scanId, includeHistory = true) =>
      client.get(`/api/v1/reports/${scanId}/notes`, { params: { include_history: includeHistory } }).then(r => r.data),
    create: (scanId, data) =>
      client.post(`/api/v1/reports/${scanId}/notes`, data).then(r => r.data),
    edit: (scanId, threadId, data) =>
      client.patch(`/api/v1/reports/${scanId}/notes/${threadId}`, data).then(r => r.data),
    history: (scanId, threadId) =>
      client.get(`/api/v1/reports/${scanId}/notes/${threadId}/history`).then(r => r.data),
  },
};
