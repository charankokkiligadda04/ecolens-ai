export const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/+$/,
  ""
);

const CLIENT_ID_KEY = "ecolens_client_id";
const AUTH_TOKEN_KEY = "ecolens_auth_token";
const AUTH_USER_KEY = "ecolens_user";

export function getAuthToken() {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setAuthSession(token, user) {
  try {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
  } catch {
    // ignore storage errors
  }
}

export function clearAuthToken() {
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
  } catch {
    // ignore storage errors
  }
}

export function getDeviceId() {
  try {
    let id = localStorage.getItem(CLIENT_ID_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `eco-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
      localStorage.setItem(CLIENT_ID_KEY, id);
    }
    return id;
  } catch {
    return "default-device";
  }
}

export function getClientId() {
  try {
    const rawUser = localStorage.getItem(AUTH_USER_KEY);
    if (rawUser) {
      const parsed = JSON.parse(rawUser);
      if (parsed?.id) return `user-${parsed.id}`;
    }
    let id = localStorage.getItem(CLIENT_ID_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `eco-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
      localStorage.setItem(CLIENT_ID_KEY, id);
    }
    return id;
  } catch {
    return "default-client";
  }
}

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!headers.has("X-Client-Id")) {
    headers.set("X-Client-Id", getDeviceId());
  }

  let response;
  const doFetch = () => fetch(url, { ...options, headers });
  try {
    response = await doFetch();
  } catch {
    const isLocal = /localhost|127\.0\.0\.1/.test(API_BASE);
    if (!isLocal) {
      // Single quiet retry for transient mobile/cloud/wake-up hiccups
      await new Promise((resolve) => setTimeout(resolve, 2000));
      try {
        response = await doFetch();
      } catch {
        throw new ApiError(
          "Could not reach the live AI server (connection timed out or server is busy/waking up). Please wait a few seconds and tap Try again.",
          0,
          "NETWORK_ERROR"
        );
      }
    } else {
      throw new ApiError(
        "Could not reach the EcoLens backend server. Make sure FastAPI is running on localhost:8000.",
        0,
        "NETWORK_ERROR"
      );
    }
  }

  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code = response.status === 401 ? "AUTH_REQUIRED" : null;
    if (contentType.includes("application/json")) {
      const errBody = await response.json().catch(() => null);
      if (errBody) {
        detail = errBody.detail || errBody.message || detail;
        code = errBody.code || code;
      }
    }
    throw new ApiError(detail, response.status, code);
  }

  if (contentType.includes("application/json")) {
    return response.json();
  }
  return response;
}

export const api = {
  health: () => request("/health"),
  visit: () => request("/api/visit", { method: "POST" }),

  signup: ({ name, email, password, preferred_language }) =>
    request("/api/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password, preferred_language }),
    }),

  login: ({ email, password }) =>
    request("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),

  changePassword: ({ current_password, new_password }) =>
    request("/api/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_password, new_password }),
    }),

  me: (token) =>
    request("/api/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    }),

  classifyImage: ({ file, language }) => {
    const form = new FormData();
    form.append("file", file);
    form.append("language", language);
    form.append("client_id", getClientId());
    return request("/api/classify/image", { method: "POST", body: form });
  },

  classifyText: ({ text, language }) =>
    request("/api/classify/text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language, client_id: getClientId() }),
    }),

  listGuides: () => request("/api/guides"),
  getGuide: (material, lang = "en") =>
    request(`/api/guides/${encodeURIComponent(material)}?lang=${encodeURIComponent(lang)}`),

  generateComposting: ({ waste_types, living_space, language }) =>
    request("/api/composting", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ waste_types, living_space, language, client_id: getClientId() }),
    }),

  generateReuse: ({ item, skill_level, language }) =>
    request("/api/reuse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item, skill_level, language, client_id: getClientId() }),
    }),

  createHouseholdPlan: (payload) =>
    request("/api/plans/household", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, client_id: getClientId() }),
    }),

  listPlans: () =>
    request(`/api/plans?client_id=${encodeURIComponent(getClientId())}`),

  getHistory: ({ category = "", search = "", limit = 50 } = {}) => {
    const params = new URLSearchParams({ client_id: getClientId(), limit: String(limit) });
    if (category) params.set("category", category);
    if (search) params.set("search", search);
    return request(`/api/history?${params.toString()}`);
  },

  deleteHistoryItem: (id) =>
    request(`/api/history/${encodeURIComponent(id)}?client_id=${encodeURIComponent(getClientId())}`, {
      method: "DELETE",
    }),

  getSummary: ({ period = "weekly", language = "en" } = {}) =>
    request(
      `/api/summary?client_id=${encodeURIComponent(getClientId())}&period=${encodeURIComponent(
        period
      )}&language=${encodeURIComponent(language)}`
    ),

  generatePoster: ({ topic, audience, language }) =>
    request("/api/posters/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, audience, language, client_id: getClientId() }),
    }),

  generateQuiz: ({ topic, difficulty, num_questions, language }) =>
    request("/api/quiz/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, difficulty, num_questions, language, client_id: getClientId() }),
    }),

  submitQuiz: ({ quiz_id, answers }) =>
    request("/api/quiz/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quiz_id, answers, client_id: getClientId() }),
    }),

  getQuizHistory: () =>
    request(`/api/quiz/history?client_id=${encodeURIComponent(getClientId())}`),

  sendChat: ({ message, session_id, language, classification_id, input_mode = "text" }) =>
    request("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        session_id: session_id || null,
        language,
        client_id: getClientId(),
        classification_id: classification_id || null,
        input_mode,
      }),
    }),

  listChatSessions: () =>
    request(`/api/chat/sessions?client_id=${encodeURIComponent(getClientId())}`),

  getChatSession: (id) =>
    request(`/api/chat/sessions/${encodeURIComponent(id)}?client_id=${encodeURIComponent(getClientId())}`),

  deleteChatSession: (id) =>
    request(
      `/api/chat/sessions/${encodeURIComponent(id)}?client_id=${encodeURIComponent(getClientId())}`,
      { method: "DELETE" }
    ),

  transcribeVoice: ({ blob, filename = "voice.webm", language }) => {
    const form = new FormData();
    form.append("file", blob, filename);
    if (language) form.append("language", language);
    return request("/api/voice/transcribe", { method: "POST", body: form });
  },

  speakVoiceBlob: async ({ text, language }) => {
    const res = await request("/api/voice/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language }),
    });
    return res.blob();
  },
};
