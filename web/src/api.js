async function request(baseUrl, path, options = {}) {
  const cleanBase = (baseUrl || '').replace(/\/+$/, '')
  const url = `${cleanBase}${path}`
  const resp = await fetch(url, {
    headers: {
      Accept: 'application/json',
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    },
    ...options,
  })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const errJson = await resp.json()
      if (errJson?.detail) detail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail)
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail)
  }
  return resp.json()
}

export const apiClient = {
  health: (baseUrl) => request(baseUrl, '/api/v1/health'),
  categories: (baseUrl) => request(baseUrl, '/api/v1/categories'),
  categoryDetail: (baseUrl, id) => request(baseUrl, `/api/v1/categories/${encodeURIComponent(id)}`),
  ticketDetail: (baseUrl, id) => request(baseUrl, `/api/v1/tickets/${encodeURIComponent(id)}`),
  search: (baseUrl, { q, limit = 10, category = '' }) => {
    const params = new URLSearchParams({ q, limit: String(limit) })
    if (category) params.set('category', category)
    return request(baseUrl, `/api/v1/search?${params.toString()}`)
  },
  classify: (baseUrl, { title, description }) =>
    request(baseUrl, '/api/v1/classify', {
      method: 'POST',
      body: JSON.stringify({ title, description }),
    }),
}
