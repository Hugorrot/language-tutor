// Every call to the backend lives here. Matches API.md.
// USE_MOCK = true -> fake responses, so the UI works without the backend.

// Preview is explicit and isolated from the real learner profile.
export const USE_MOCK = new URLSearchParams(location.search).get("preview") === "1";
import { authHeaders, showAccessGate } from "./auth.js";

// Served by FastAPI -> same origin. Opened from VS Code Live Server (:5500) -> call the backend on :8000.
const API_BASE = location.port === "5500" ? "http://localhost:8000/api" : "/api";
const KEY_STORAGE = "yapper:personal-api";
function credentialHeaders() {
  try {
    const { provider, key } = JSON.parse(sessionStorage.getItem(KEY_STORAGE) || "null") || {};
    if (["openai", "openrouter"].includes(provider) && key)
      return { "X-Tutor-Provider": provider, "X-Tutor-Api-Key": key };
  } catch { /* ignore an invalid session entry */ }
  return {};
}

async function request(method, path, body, isForm = false) {
  if (USE_MOCK) return mock(method, path, body);
  const options = { method, headers: { ...credentialHeaders(), ...await authHeaders() } };
  if (body !== undefined) {
    options.body = isForm ? body : JSON.stringify(body);
    if (!isForm) options.headers["Content-Type"] = "application/json";
  }
  const res = await fetch(API_BASE + path, options);
  if (!res.ok) {
    if (res.status === 403 && path !== "/auth/access") showAccessGate();
    const text = await res.text();
    let detail = text;
    try { detail = JSON.parse(text).detail ?? text; } catch { /* not JSON */ }
    const err = new Error(res.status === 422 ? detail : `${method} ${path} failed (${res.status}): ${detail}`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export const api = {
  personalProvider: () => credentialHeaders()["X-Tutor-Provider"] || "",
  setPersonalKey: (provider, key) => {
    if (!["openai", "openrouter"].includes(provider) || !key || key.length > 512) throw new Error("Choose a valid provider and API key.");
    sessionStorage.setItem(KEY_STORAGE, JSON.stringify({ provider, key }));
  },
  clearPersonalKey: () => sessionStorage.removeItem(KEY_STORAGE),
  createLearner: (data) => request("POST", "/learner", data),
  getLearner: (id) => request("GET", `/learner/${id}`),
  listLearners: () => request("GET", "/learners"),
  adminAccounts: (offset = 0) => request("GET", `/admin/accounts?offset=${offset}`),
  adminDecision: (userId, action) => request("POST", `/admin/accounts/${encodeURIComponent(userId)}/decision`, { action }),
  updateLearner: (id, changes) => request("PATCH", `/learner/${id}`, changes),

  startSession: (learnerId, scenario, targetLanguage) =>
    request("POST", "/session/start", { learner_id: learnerId, scenario, target_language: targetLanguage }),
  activeSession: (learnerId) => request("GET", `/session/active?learner_id=${learnerId}`),
  discardSession: (sessionId, learnerId) => request("DELETE", `/session/${sessionId}?learner_id=${learnerId}`),

  // Pass either an audio Blob or a text string.
  sendTurn: (sessionId, { audioBlob, text }) => {
    const form = new FormData();
    form.append("session_id", sessionId);
    if (audioBlob) form.append("audio", audioBlob, "speech.webm");
    if (text) form.append("text", text);
    return request("POST", "/session/turn", form, true);
  },

  // Read each NDJSON event as it arrives; playback of the first sentence can start while
  // the server synthesizes the remaining sentences. The original JSON endpoint stays for tests.
  sendTurnStream: async (sessionId, { audioBlob, text }, onEvent) => {
    const form = new FormData();
    form.append("session_id", sessionId);
    if (audioBlob) form.append("audio", audioBlob, "speech.webm");
    if (text) form.append("text", text);
    if (USE_MOCK) {
      const result = await mock("POST", "/session/turn", form);
      await onEvent({ type: "reply", user_text: result.user_text, tutor_text: result.tutor_text });
      await onEvent({ type: "audio", audio_b64: result.audio_b64 });
      await onEvent({ type: "done", timings_ms: result.timings_ms });
      return;
    }
    const response = await fetch(API_BASE + "/session/turn/stream", { method: "POST", body: form,
      headers: { ...credentialHeaders(), ...await authHeaders() } });
    if (!response.ok) {
      if (response.status === 403) showAccessGate();
      let detail = await response.text();
      try { detail = JSON.parse(detail).detail ?? detail; } catch { /* plain text */ }
      const error = new Error(detail);
      error.status = response.status;
      throw error;
    }
    if (!response.body) throw new Error("Streaming responses are not supported by this browser.");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let completed = false;
    try {
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
        let newline;
        while ((newline = buffer.indexOf("\n")) !== -1) {
          const line = buffer.slice(0, newline).trim();
          buffer = buffer.slice(newline + 1);
          if (line) {
            const event = JSON.parse(line);
            if (event.type === "done") completed = true;
            await onEvent(event);
          }
        }
        if (done) break;
      }
      if (buffer.trim()) {
        const event = JSON.parse(buffer);
        if (event.type === "done") completed = true;
        await onEvent(event);
      }
      if (!completed) throw new Error("The tutor response was interrupted. Please check the conversation before retrying.");
    } finally {
      reader.releaseLock();
    }
  },

  endSession: (sessionId) => request("POST", "/session/end", { session_id: sessionId }),
  deleteCard: (cardId) => request("DELETE", `/cards/${cardId}`),
  updateCard: (cardId, changes) => request("PATCH", `/cards/${cardId}`, changes),

  dueCards: (learnerId, language) =>
    request("GET", `/review/due?learner_id=${learnerId}${language ? `&language=${encodeURIComponent(language)}` : ""}`),
  cardAudio: (cardId) => request("GET", `/cards/${cardId}/audio`),
  answerCard: (cardId, rating) => request("POST", "/review/answer", { card_id: cardId, rating }),

  progress: (learnerId, language) =>
    request("GET", `/progress?learner_id=${learnerId}${language ? `&language=${encodeURIComponent(language)}` : ""}`),
  mistakeOccurrences: (learnerId, conceptId) => request("GET", `/mistakes/${conceptId}?learner_id=${learnerId}`),
  searchMemory: (learnerId, q, language) =>
    request("GET", `/memory/search?learner_id=${learnerId}&q=${encodeURIComponent(q)}` +
                   (language ? `&language=${encodeURIComponent(language)}` : "")),
};

// ---------------- Mock responses ----------------

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function mock(method, path, body) {
  await sleep(400);
  if (path === "/learner") return { learner_id: 1 };
  if (path === "/learners") return { learners: [{ learner_id: 1, name: "Test", languages: ["Italian"] }] };
  if (method === "PATCH" && path.startsWith("/learner/"))
    return { learner_id: 1, name: "Test", target_language: "Italian", explanation_language: "English",
             goal: "", level: "A2", languages: ["Italian"], supported_languages: ["Italian", "Spanish", "French", "English", "German", "Portuguese"],
             ...body };
  if (path.startsWith("/learner/"))
    return { learner_id: 1, name: "Test", target_language: "Italian", explanation_language: "English", goal: "", level: "A2",
             languages: ["Italian"], supported_languages: ["Italian", "Spanish", "French", "English", "German", "Portuguese"] };
  if (path === "/session/start")
    return { session_id: 1, tutor_text: "Ciao! Benvenuto al ristorante. Cosa vuoi ordinare?", audio_b64: null, targets: ["prenotare"],
             target_language: body?.target_language || "Italian", level: "A2" };
  if (path.startsWith("/session/active")) return { session: null };
  if (method === "DELETE" && path.startsWith("/session/")) return { ok: true };
  if (path === "/session/turn")
    return { user_text: "Io voglio una pizza margherita", tutor_text: "Ottimo, vuoi una pizza margherita! E da bere?",
             audio_b64: null, timings_ms: { asr: 300, llm: 500, tts: 300, total: 1100 } };
  if (path === "/session/end")
    return {
      summary: "You ordered food confidently. Next time, focus on possessives with articles.",
      errors: [{ type: "grammar", original: "con mia amica", correction: "con la mia amica",
                 rule: "Possessives take an article in Italian", target_word: "amica" }],
      cards: [{ card_id: 1, kind: "cloze", front: "Sono andato al cinema con ___ mia amica.", back: "la",
                explanation: "Possessives take an article in Italian." }],
      level_suggestion: null,
    };
  if (path.startsWith("/cards/") && path.endsWith("/audio")) return { audio_b64: null };
  if (method === "PATCH" && path.startsWith("/cards/")) return { card_id: Number(path.split("/")[2]), ...body };
  if (path.startsWith("/cards/")) return { ok: true };
  if (path.startsWith("/review/due"))
    return { cards: [{ card_id: 1, kind: "cloze", front: "Sono andato al cinema con ___ mia amica.", back: "la",
                       explanation: "Possessives take an article in Italian.", language: "Italian" }], due_count: 1,
             due_by_language: { Italian: 1 } };
  if (path === "/review/answer") return { next_due: new Date(Date.now() + 864e5).toISOString() };
  if (path.startsWith("/progress"))
    return { language: "Italian", languages: ["Italian"], sessions: 3, minutes_spoken: 24, level: "A2", cards_total: 18, cards_due: 4, review_accuracy: 0.75,
             top_errors: [{ rule: "Possessives take an article in Italian", count: 4, sessions: 3, fixed: false, concept_id: 1 }] };
  if (path.startsWith("/mistakes/"))
    return { concept_id: 1, count: 2, occurrences: [
      { original: "con mia amica", correction: "con la mia amica", rule: "Possessives take an article",
        you_said: "Sabato sono andato al cinema con mia amica", date: "2026-11-23 14:15:25" },
      { original: "mio libro", correction: "il mio libro", rule: "Use the article before possessives",
        you_said: "Mio libro è sul tavolo", date: "2026-11-20 10:02:11" }] };
  if (path.startsWith("/memory/search"))
    return { query: "amica", exact_count: 3,
             similar: [{ text: "Sono andato al cinema con mia amica Giulia", similarity: 0.71, session_id: 1 },
                       { text: "Il weekend ho visto una mia amica", similarity: 0.58, session_id: 2 }] };
  throw new Error("No mock for " + path);
}
