export const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/+$/,
  ""
);

const CLIENT_ID_KEY = "ecolens_client_id";

export function getClientId() {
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
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new ApiError(
      "Could not reach the EcoLens backend server. Make sure FastAPI is running on localhost:8000.",
      0,
      "NETWORK_ERROR"
    );
  }

  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code = null;
    if (contentType.includes("application/json")) {
      const errBody = await response.json().catch(() => null);
      if (errBody) {
        detail = errBody.detail || errBody.message || detail;
        code = errBody.code || null;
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
  getGuide: (material) => request(`/api/guides/${encodeURIComponent(material)}`),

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
