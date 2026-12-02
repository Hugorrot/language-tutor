// Talk tab: pick a scenario, voice/text turns around the orb, end-of-session summary.
import { api } from "./api.js";
import { playBase64, readLevels, startRecording, stopPlayback, stopRecording, unlockAudio } from "./audio.js";
import { browserRecognitionAvailable, browserSpeechAvailable, listenInBrowser, speakInBrowser, stopBrowserSpeech } from "./browserVoice.js";
import { getExplanationLanguage, getLanguage, getLearner, getLearnerId, refreshDueBadge, setExplanationLanguage, updateProfile,
         setLanguage } from "./app.js";
import { createOrb } from "./orb.js";        // sphere of glowing particles on a <canvas>
import { mountSessionWidgets, renderSummaryCards } from "../src/widgets.jsx";
import { getAudioPreferences, notify } from "./preferences.js";
import { confirmDialog, renderChips } from "./ui.js";
import { langName, onUiLanguageChange, t } from "./i18n.js";

const $ = (id) => document.getElementById(id);
let sessionId = null;
let busy = false;
let recording = false;
let recordingTask = null;
let browserTask = null;
let browserFallback = false;
let scenario = "free conversation";
let language = null;          // chosen in the setup screen
let pendingSession = null;
let interrupted = false;      // the learner typed or ended the session while the tutor was still speaking
let placementAnswers = 0;     // learner answers so far in a "Find my level" conversation

// Title above the orb: "Speak Italian", or the placement progress so the level check looks different
// from a normal session ("Find my level · question 2 of 4", then a prompt to finish).
function renderLiveTitle() {
  const tag = $("live-language");
  if (!tag.dataset.lang) return;
  if (scenario === "placement conversation") {
    tag.textContent = placementAnswers >= PLACEMENT_QUESTIONS ? t("placement_ready")
      : t("placement_step", { n: placementAnswers + 1, total: PLACEMENT_QUESTIONS });
  } else {
    tag.textContent = t("speak_lang", { lang: langName(tag.dataset.lang, { inSentence: true }) });
  }
}
const PLACEMENT_QUESTIONS = 4;   // backend/analysis/placement.py MIN_PLACEMENT_TURNS

// Stop the tutor's voice and wait for the current turn to finish, so a message typed (or "Finish & save")
// while the tutor is speaking is not silently dropped.
async function interruptTutor() {
  if (!busy) return;
  interrupted = true;
  stopPlayback();
  stopBrowserSpeech();
  while (busy) await new Promise((resolve) => setTimeout(resolve, 50));
}

const ALL_LANGUAGES = ["Italian", "Spanish", "French", "German", "Portuguese", "English"];

// keepSelection: redraw (e.g. after an interface language change) without resetting the chosen language
export function renderLanguagePicker(keepSelection = false) {
  const learner = getLearner();
  if (!keepSelection || !language) language = getLanguage();
  const langs = learner?.supported_languages || ALL_LANGUAGES;
  renderChips($("language-picker"), langs.map((l) => ({ value: l, label: langName(l) })), language,
    (v) => { language = v; setLanguage(v); });       // the other sections follow this choice

  // Explanation language: the interface, summaries, grammar rules and card explanations use it.
  renderChips($("explanation-picker"), langs.map((l) => ({ value: l, label: langName(l) })), getExplanationLanguage(),
    changeExplanationLanguage);
}

async function changeExplanationLanguage(value) {
  try {
    await setExplanationLanguage(value);          // redraws the interface in the new language
    notify(t("t_profile_saved"), t("expl_changed", { lang: langName(value, { inSentence: true }) }));
  } catch (e) {
    notify(t("t_profile_fail"), e.message, "failed");
    renderLanguagePicker(true);         // back to the saved choice
  }
}

const SCENARIOS = [
  ["free conversation", "sc_free"],
  ["ordering at a restaurant", "sc_rest"],
  ["renting a flat", "sc_flat"],
  ["telling a friend about your weekend", "sc_weekend"],
  ["asking for directions", "sc_dir"],
  ["placement conversation", "sc_placement"],
];
function renderScenarios() {
  renderChips($("scenarios"), SCENARIOS.map(([value, key]) => ({ value, label: t(key) })), scenario,
    (value) => { scenario = value; });
}
let orb = null;

function setOrb(state) {
  orb?.setState(state);
  $("orb-state").textContent = t(`vs_${state}`);
  $("orb-state").dataset.state = state;
  window.dispatchEvent(new CustomEvent("tutor:voice-state", { detail: state }));
  $("text-input").disabled = state === "thinking" || state === "listening";
  document.querySelector("#text-form button").disabled = state === "thinking" || state === "listening";
}

function addMessage(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  const label = document.createElement("span");
  label.className = "msg-label";
  label.textContent = t(role === "user" ? "chat_you" : "chat_tutor");
  const content = document.createElement("span");
  content.className = "msg-text";
  content.textContent = text;
  div.append(label, content);
  $("chat").appendChild(div);
  $("chat").scrollTop = $("chat").scrollHeight;
}

// The latest lines appear under the orb, like subtitles.
function caption(id, text) {
  const el = $(id);
  el.classList.remove("show");
  void el.offsetWidth;              // restart the fade-in animation
  el.textContent = text || "";
  if (text) el.classList.add("show");
}

function setStatus(text, status) {
  $("talk-status").textContent = text;
  if (status) window.dispatchEvent(new CustomEvent("tutor:session-status", { detail: {status, label:text} }));
}

function showView(view) {
  window.scrollTo({ top: 0, behavior: "instant" });
  window.dispatchEvent(new CustomEvent("tutor:conversation", { detail: view }));
  ["talk-setup", "talk-live", "talk-summary"].forEach((v) => $(v).classList.toggle("hidden", v !== view));
  window.dispatchEvent(new CustomEvent("tutor:view"));
}

export async function loadActiveConversation() {
  if (sessionId || !getLearnerId()) return;
  try {
    pendingSession = (await api.activeSession(getLearnerId())).session;
    if (sessionId) return;
    $("resume-session").classList.toggle("hidden", !pendingSession);
    if (pendingSession) $("resume-description").textContent =
      t("resume_description", { scenario: pendingSession.scenario, lang: langName(pendingSession.language) });
  } catch (err) { $("setup-status").textContent = t("err_prefix") + err.message; }
}

function resumeConversation() {
  if (!pendingSession) return;
  sessionId = pendingSession.session_id;
  scenario = pendingSession.scenario;
  language = pendingSession.language;
  setLanguage(language);
  placementAnswers = pendingSession.messages.filter((m) => m.role === "user").length;
  $("live-language").dataset.lang = language;
  renderLiveTitle();
  $("chat").innerHTML = "";
  for (const message of pendingSession.messages) addMessage(message.role, message.text);
  caption("caption-tutor", pendingSession.messages.filter((m) => m.role === "tutor").at(-1)?.text || "");
  caption("caption-user", pendingSession.messages.filter((m) => m.role === "user").at(-1)?.text || "");
  pendingSession = null;
  $("resume-session").classList.add("hidden");
  showView("talk-live");
}

async function discardPending() {
  if (!pendingSession) return;
  try {
    await api.discardSession(pendingSession.session_id, getLearnerId());
    pendingSession = null;
    $("resume-session").classList.add("hidden");
    await loadActiveConversation();
  } catch (err) { notify(t("t_end_fail"), err.message, "failed"); }
}

async function speak(b64) {
  if (!getAudioPreferences().autoPlay) { setOrb("idle"); return; }
  setOrb("speaking");
  if (b64) await playBase64(b64);
  else if (browserSpeechAvailable())
    await speakInBrowser($("caption-tutor").textContent, getLanguage(), getAudioPreferences().playbackRate);
  if (orb?.state === "speaking") setOrb("idle");
}

async function startSession() {
  if (pendingSession) {
    const replace = await confirmDialog({ title: t("leave_title"), body: t("replace_session"),
                                          ok: t("discard_session"), cancel: t("btn_cancel") });
    if (!replace) return;
    await discardPending();
    if (pendingSession) return;
  }
  $("setup-status").textContent = "";
  $("start-session").disabled = true;
  $("start-placement").disabled = true;
  $("start-session").textContent = t("starting");
  unlockAudio();
  try {
    const res = await api.startSession(getLearnerId(), scenario, language);
    sessionId = res.session_id;
    pendingSession = null;
    $("resume-session").classList.add("hidden");
    setLanguage(res.target_language);
    placementAnswers = 0;
    $("live-language").dataset.lang = res.target_language;
    renderLiveTitle();
    $("chat").innerHTML = "";
    caption("caption-user", "");
    caption("caption-tutor", res.tutor_text);
    setStatus("");
    showView("talk-live");
    addMessage("tutor", res.tutor_text);
    if (res.audio_error) {
      if (res.audio_error.includes("credits")) browserFallback = true;
      notify(t("t_audio_fail"), res.audio_error, "failed");
    }
    await speak(res.audio_b64);
  } catch (e) {
    $("setup-status").textContent = t("err_prefix") + e.message;
    notify(t("t_start_fail"), e.message, "failed");
  } finally {
    $("start-session").disabled = false;
    $("start-placement").disabled = false;
    $("start-session").textContent = t("start_session");
  }
}

async function sendTurn(payload) {
  if (busy || recording || !sessionId) return;
  busy = true;
  interrupted = false;
  let playedAudioChunk = false;
  setOrb("thinking");
  setStatus("");
  if (payload.text) caption("caption-user", payload.text);
  try {
    await api.sendTurnStream(sessionId, payload, async (event) => {
      if (event.type === "reply") {
        addMessage("user", event.user_text);
        addMessage("tutor", event.tutor_text);
        placementAnswers += 1;
        renderLiveTitle();
        caption("caption-user", event.user_text);
        caption("caption-tutor", event.tutor_text);
        if (!interrupted && (browserFallback || getLearner()?.tts_enabled === false) && getAudioPreferences().autoPlay && browserSpeechAvailable()) {
          setOrb("speaking");
          await speakInBrowser(event.tutor_text, getLanguage(), getAudioPreferences().playbackRate);
          setOrb("thinking");
        }
      } else if (event.type === "audio" && event.audio_b64 && !interrupted && !browserFallback && getAudioPreferences().autoPlay) {
        setOrb("speaking");
        await playBase64(event.audio_b64);
        playedAudioChunk = true;
        setOrb("thinking");
      } else if (event.type === "speech_text" && !interrupted && !browserFallback && getAudioPreferences().autoPlay
                 && browserSpeechAvailable()) {
        // The server's voice was too slow for this sentence: the browser reads it, the next ones stay natural.
        setOrb("speaking");
        await speakInBrowser(event.text, getLanguage(), getAudioPreferences().playbackRate);
        playedAudioChunk = true;
        setOrb("thinking");
      } else if (event.type === "done") {
        setStatus(`${(event.timings_ms.total / 1000).toFixed(1)} s`);
      } else if (event.type === "audio_error") {
        const canSwitch = !browserFallback && browserSpeechAvailable();
        if (canSwitch) {
          browserFallback = true;
          if (!playedAudioChunk && !interrupted && getAudioPreferences().autoPlay)
            await speakInBrowser($("caption-tutor").textContent, getLanguage(), getAudioPreferences().playbackRate);
        }
        notify(t("t_audio_fail"), event.message || t("voice_fallback"), "failed");
      }
    });
    setOrb("idle");
  } catch (e) {
    setOrb("idle");
    const message = e.status === 422 ? t("cant_hear") : e.message;
    setStatus(message, "failed");
    notify(t("t_send_fail"), message, "failed");
  } finally {
    busy = false;
  }
}

async function beginTalking() {
  if (busy || recording || !sessionId) return false;
  const browserMode = browserFallback || getLearner()?.voice_enabled === false;
  if (browserMode && !browserRecognitionAvailable()) {
    setStatus(t("text_only_hint"), "pending");
    notify(t("text_only_hint"));
    return false;
  }
  stopPlayback();
  stopBrowserSpeech();
  recording = true;
  setStatus("");
  setOrb("listening");
  if (browserMode) {
    try {
      browserTask = listenInBrowser(getLanguage());
      const task = browserTask;
      task.result.then(() => {
        if (recording && browserTask === task) endTalking({ reason: "tap" });
      }).catch((err) => {
        if (recording && browserTask === task) {
          recording = false;
          browserTask = null;
          setOrb("idle");
          setStatus(err.message, "failed");
        }
      });
      return true;
    } catch (err) {
      recording = false;
      setOrb("idle");
      setStatus(err.message, "failed");
      return false;
    }
  }
  recordingTask = startRecording();
  try {
    await recordingTask;
    return recording;
  } catch (err) {
    recording = false;
    setOrb("idle");
    setStatus(t("mic_unavailable") + err.message, "failed");
    notify(t("t_mic_fail"), t("t_mic_fail_d"), "failed");
    return false;
  }
}
async function endTalking({ reason = 'release' } = {}) {
  if (!recording) return;
  recording = false;
  const shouldSend = ['release', 'tap', 'key'].includes(reason);
  setOrb("thinking");
  if (browserTask) {
    const task = browserTask;
    browserTask = null;
    if (shouldSend) task.stop(); else task.cancel();
    try {
      const text = await task.result;
      if (shouldSend && text) await sendTurn({ text });
      else { setOrb("idle"); if (shouldSend) setStatus(t("too_short"), "pending"); }
    } catch (err) { setOrb("idle"); setStatus(err.message, "failed"); }
    return;
  }
  try {
    await recordingTask;
    const blob = await stopRecording();
    if (shouldSend && blob && blob.size > 1000) await sendTurn({ audioBlob: blob });
    else {
      setOrb("idle");
      if (shouldSend) setStatus(t("too_short"), "pending");
      else if (reason !== 'mic-denied') setStatus(t("rec_cancelled"), "cancelled");
    }
  } catch { /* beginTalking reports microphone failures. */ }
}

async function endSession() {
  await interruptTutor();
  if (busy || !sessionId) return;
  await endTalking({ reason: "cancel" });
  stopPlayback();
  stopBrowserSpeech();
  busy = true;
  setOrb("thinking");
  setStatus(t("analysing"), "running");
  try {
    const res = await api.endSession(sessionId);
    sessionId = null;
    renderSummary(res);
    if (scenario === "placement conversation") {
      scenario = "free conversation";
      renderScenarios();
    }
    notify(t("session_complete"), t(res.cards.length === 1 ? "t_cards_one" : "t_cards_other", { n: res.cards.length }));
    showView("talk-summary");
    toggleTranscript(false);
    refreshDueBadge();
    if (res.level_suggestion) offerLevelUp(res.level_suggestion);
  } catch (e) {
    setStatus(t("err_prefix") + e.message, "failed");
    notify(t("t_end_fail"), e.message, "failed");
  } finally {
    busy = false;
    setOrb("idle");
  }
}

// The backend only suggests a level up (rules + the model's estimate); the learner decides here.
async function offerLevelUp(s) {
  const vars = { level: s.suggested, current: s.current, estimate: s.estimate, n: s.sessions,
                 acc: Math.round((s.review_accuracy ?? 0) * 100) };
  const yes = await confirmDialog({ title: t("level_up_title", vars), body: t("level_up_body", vars),
                                    ok: t("level_up_ok", vars), cancel: t("not_now") });
  if (!yes) return;
  try {
    await updateProfile({ level: s.suggested, language: getLanguage() });
    notify(t("t_level_up", vars), t("t_level_up_body", vars));
  } catch (e) {
    notify(t("t_profile_fail"), e.message, "failed");
  }
}

function renderSummary({ summary, errors, cards, placement_result }) {
  $("summary-text").textContent = placement_result
    ? t("placement_done", { level: placement_result.level })
    : scenario === "placement conversation" ? t("placement_incomplete")
      : summary || t("no_learner_msgs");

  $("summary-errors").innerHTML = "";
  if (!errors.length) {
    const li = document.createElement("li");
    li.className = "muted";
    li.textContent = t("no_mistakes");
    $("summary-errors").appendChild(li);
  }
  for (const e of errors) {
    const li = document.createElement("li");
    li.innerHTML = `<div><span class="original"></span><span class="arrow">→</span><span class="correction"></span></div><div class="rule"></div>`;
    li.querySelector(".original").textContent = e.original;
    li.querySelector(".correction").textContent = e.correction;
    li.querySelector(".rule").textContent = e.rule;
    $("summary-errors").appendChild(li);
  }

  renderSummaryCards(cards, refreshDueBadge);
}

// Close the Talk tab back to its start screen ("Your next conversation"), e.g. before switching profile.
// In the middle of a conversation, ask first: leaving drops the session without analysing it.
export async function leaveConversation() {
  const live = !$("talk-live").classList.contains("hidden") && sessionId;
  if (live && !(await confirmDialog({ title: t("leave_title"), body: t("leave_body"),
                                      ok: t("btn_leave"), cancel: t("btn_cancel") }))) return false;
  if (live) {
    await endTalking({ reason: "cancel" });
    stopPlayback();
    stopBrowserSpeech();
    try { await api.discardSession(sessionId, getLearnerId()); }
    catch (err) { notify(t("t_end_fail"), err.message, "failed"); return false; }
    sessionId = null;
    busy = false;
    setOrb("idle");
  }
  toggleTranscript(false);
  setStatus("");
  $("setup-status").textContent = "";
  renderLanguagePicker();
  showView("talk-setup");
  return true;
}

function toggleTranscript(open) {
  const panel = $("transcript");
  const show = open ?? !panel.classList.contains("open");
  panel.classList.toggle("open", show);
  panel.setAttribute("aria-hidden", String(!show));
}

export function initTalk() {
  mountSessionWidgets(beginTalking, endTalking);
  orb = createOrb($("orb"), readLevels);


  renderScenarios();

  $("start-session").onclick = startSession;
  $("start-placement").onclick = () => { scenario = "placement conversation"; renderScenarios(); startSession(); };
  $("end-session").onclick = endSession;
  $("new-session").onclick = () => { renderLanguagePicker(); showView("talk-setup"); };
  $("resume-button").onclick = resumeConversation;
  $("discard-button").onclick = discardPending;
  $("toggle-transcript").onclick = () => toggleTranscript();
  $("close-transcript").onclick = () => toggleTranscript(false);

  $("text-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = $("text-input").value.trim();
    if (!text) return;
    $("text-input").value = "";
    unlockAudio();
    await interruptTutor();
    sendTurn({ text });
  });

  renderLanguagePicker();
  setOrb("idle");
  loadActiveConversation();

  // Interface language changed: redraw the parts written by JS
  onUiLanguageChange(() => {
    renderLanguagePicker(true);
    renderScenarios();
    setOrb(orb?.state || "idle");
    renderLiveTitle();
    if (!$("start-session").disabled) $("start-session").textContent = t("start_session");
  });
}
