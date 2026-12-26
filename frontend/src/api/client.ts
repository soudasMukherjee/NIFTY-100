async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getAuthConfig: () => request<{ google_enabled: boolean; google_client_id: string | null }>('/api/auth/config'),
  getMe: () => request<{ user: any }>('/api/auth/me'),
  login: (email: string, password: string) =>
    request<{ user: any }>('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email: string, full_name: string, password: string) =>
    request<{ user: any }>('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, full_name, password }) }),
  googleLogin: (credential: string) =>
    request<{ user: any }>('/api/auth/google', { method: 'POST', body: JSON.stringify({ credential }) }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),

  getOverview: () => request<any>('/api/overview'),
  getIndices: () => request<any>('/api/indices'),
  getCompanies: () => request<any>('/api/companies'),
  getCompanyFull: (ticker: string) => request<any>(`/api/companies/${encodeURIComponent(ticker)}/full`),
  getOhlcv: (ticker: string, tf: string) => request<any>(`/api/companies/${encodeURIComponent(ticker)}/ohlcv?tf=${tf}`),
  getPeers: (ticker: string) => request<any>(`/api/peers/${encodeURIComponent(ticker)}`),
  getSectors: () => request<any>('/api/sectors'),
  getCompare: (tickers: string[]) => request<any>(`/api/compare?tickers=${encodeURIComponent(tickers.join(','))}`),
  getScreener: (preset?: string) => request<any>(preset ? `/api/screener?preset=${encodeURIComponent(preset)}` : '/api/screener'),
  refreshMarket: () => request<any>('/api/market/refresh', { method: 'POST' }),

  getHistory: () => request<{ count: number; items: any[] }>('/api/history'),
  recordHistory: (company_id: string, last_section = 'overview') =>
    request('/api/history', { method: 'POST', body: JSON.stringify({ company_id, last_section }) }),
  removeHistoryItem: (ticker: string) => request(`/api/history/${encodeURIComponent(ticker)}`, { method: 'DELETE' }),
  clearHistory: () => request('/api/history', { method: 'DELETE' }),

  getSaved: () => request<{ count: number; items: any[] }>('/api/saved'),
  saveStock: (ticker: string, notes = '') =>
    request(`/api/saved/${encodeURIComponent(ticker)}`, { method: 'POST', body: JSON.stringify({ notes }) }),
  removeSaved: (ticker: string) => request(`/api/saved/${encodeURIComponent(ticker)}`, { method: 'DELETE' }),

  getBasket: () => request<{ count: number; items: any[] }>('/api/basket'),
  addToBasket: (ticker: string) => request<{ count: number }>(`/api/basket/${encodeURIComponent(ticker)}`, { method: 'POST' }),
  removeFromBasket: (ticker: string) => request<{ count: number }>(`/api/basket/${encodeURIComponent(ticker)}`, { method: 'DELETE' }),
  clearBasket: () => request('/api/basket', { method: 'DELETE' }),

  getScreens: () => request<{ count: number; items: any[] }>('/api/screens'),
  saveScreen: (name: string, filters: Record<string, any>) =>
    request('/api/screens', { method: 'POST', body: JSON.stringify({ name, filters }) }),
  deleteScreen: (id: number) => request(`/api/screens/${id}`, { method: 'DELETE' }),
};
