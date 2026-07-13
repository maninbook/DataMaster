const BASE = "/api";

export function getToken() {
  return localStorage.getItem("dm_token");
}
export function setToken(token) {
  if (token) localStorage.setItem("dm_token", token);
  else localStorage.removeItem("dm_token");
}

async function request(path, { method = "GET", body, form, headers = {} } = {}) {
  const opts = { method, headers: { ...headers } };
  const token = getToken();
  if (token) opts.headers.Authorization = `Bearer ${token}`;

  if (form) {
    opts.body = form; // FormData/URLSearchParams — content-type 자동 설정
  } else if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }

  const res = await fetch(`${BASE}${path}`, opts);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail ?? data);
    const err = new Error(detail || `요청 실패 (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  health: () => request("/health"),
  signup: (email, password, name) =>
    request("/auth/signup", { method: "POST", body: { email, password, name } }),
  login: (email, password) =>
    request("/auth/login", {
      method: "POST",
      form: new URLSearchParams({ username: email, password }),
    }),
  me: () => request("/auth/me"),

  listDocuments: () => request("/documents"),
  uploadDocument: (file, minRankLevel) => {
    const form = new FormData();
    form.append("file", file);
    form.append("min_rank_level", String(minRankLevel));
    return request("/documents", { method: "POST", form });
  },
  deleteDocument: (id) => request(`/documents/${id}`, { method: "DELETE" }),
  reindexDocument: (id) => request(`/documents/${id}/reindex`, { method: "POST" }),

  chat: (message, threadId) =>
    request("/chat", { method: "POST", body: { message, thread_id: threadId || null } }),

  graphStats: () => request("/graph/stats"),
  graphSearch: (q) => request(`/graph/search?q=${encodeURIComponent(q)}`),
  graphNetwork: (q = "") => request(`/graph/network?q=${encodeURIComponent(q)}`),

  listUsers: () => request("/admin/users"),
  updateUser: (id, rankLevel, isAdmin) =>
    request(`/admin/users/${id}`, {
      method: "PATCH",
      body: { rank_level: rankLevel, ...(isAdmin !== undefined ? { is_admin: isAdmin } : {}) },
    }),
};

export const FALLBACK_RANKS = { 1: "사원", 2: "대리", 3: "과장", 4: "차장", 5: "부장", 6: "임원" };
