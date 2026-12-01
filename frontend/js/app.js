// Entry point: profiles, onboarding, interface language and tab switching. Each tab lives in its own file.
import { api, USE_MOCK } from "./api.js";
import { initTalk, leaveConversation, loadActiveConversation, renderLanguagePicker } from "./talk.js";
import { initReview, loadReview } from "./review.js";
import { loadProgress } from "./progress.js";
import { initProfile, loadProfile } from "./profile.js";
import { loadHome } from "./home.js";
import { browserLanguage, getUiLanguage, langName, LANGUAGES, onUiLanguageChange, setUiLanguage, t } from "./i18n.js";
import { renderChips } from "./ui.js";
import { notify } from "./preferences.js";
import { initializeAuth, isAdmin } from "./auth.js";
import { initAdmin, loadAdmin } from "./admin.js";

const storage = USE_MOCK ? sessionStorage : localStorage;
const learnerKey = USE_MOCK ? "preview_learner_id" : "learner_id";
if (USE_MOCK) document.getElementById("preview-notice").classList.remove("hidden");
const $ = (id) => document.getElementById(id);

export function getLearnerId() {
  return Number(storage.getItem(learnerKey)) || null;
}

// The learner's profile, loaded once. target_language = the language they practise right now.
// Choosing a language anywhere (Talk settings, Review, Progress) changes it for every section, and it is
// remembered on this computer until the learner picks another one. The backend also stores it at each session.
let learner = null;
let newProfile = false;          // created in this visit: Home says "Welcome", not "Welcome back"
export const getLearner = () => learner;
export const isNewProfile = () => newProfile;
export const getLanguage = () => learner?.target_language || "Italian";
const languageKey = () => `study_language_${getLearnerId()}`;
export function setLanguage(language) {
  if (!learner || !language) return;
  learner.target_language = language;
  storage.setItem(languageKey(), language);
}
export const getExplanationLanguage = () => learner?.explanation_language || "English";

// Interface language is a local display preference, independent of the language used for explanations.
const interfaceKey = () => `interface_language_${getLearnerId()}`;
export const getInterfaceLanguage = () => storage.getItem(interfaceKey()) || getExplanationLanguage();
export function setInterfaceLanguage(language) {
  if (!LANGUAGES.includes(language)) return;
  storage.setItem(interfaceKey(), language);
  setUiLanguage(language);
}

// Change profile fields (name, goal, explanation_language).
export async function updateProfile(changes) {
  learner = { ...learner, ...(await api.updateLearner(getLearnerId(), changes)) };
  if (changes.explanation_language && !storage.getItem(interfaceKey())) setUiLanguage(learner.explanation_language);
  return learner;
}
export const setExplanationLanguage = (language) => updateProfile({ explanation_language: language });

export async function loadLearner() {
  // Browser storage is tied to the exact origin. The account's profiles live in
  // the database and can be restored after a new browser, host, or server restart.
  const { learners } = await api.listLearners();
  const selected = learners.find((item) => item.learner_id === getLearnerId()) || learners[0];
  if (!selected) {
    learner = null;
    storage.removeItem(learnerKey);
    return null;
  }
  storage.setItem(learnerKey, selected.learner_id);
  learner = await api.getLearner(selected.learner_id);
  const chosen = storage.getItem(languageKey());
  if (chosen && learner.supported_languages.includes(chosen)) learner.target_language = chosen;
  return learner;
}

// Use another profile: everything (cards, progress, interface language) follows it.
export async function switchProfile(learnerId) {
  if (!(await leaveConversation())) return false;          // a conversation is open and the learner chose to stay
  storage.setItem(learnerKey, learnerId);
  newProfile = false;
  await loadLearner();
  setUiLanguage(getInterfaceLanguage());
  renderLanguagePicker();
  refreshDueBadge();
  notify(t("t_switched"), t("t_switched_d", { name: learner?.name || "" }));
  if (location.hash === "#home") route(); else location.hash = "#home";
  return true;
}

export async function refreshDueBadge() {
  const id = getLearnerId();
  if (!id) return;
  try {
    const { due_count } = await api.dueCards(id);
    const badge = $("due-badge");
    badge.textContent = due_count;
    window.dispatchEvent(new CustomEvent("tutor:due", { detail: due_count }));
    badge.classList.toggle("hidden", due_count === 0);
  } catch (e) { console.warn(e); }
}

const TABS = ["home", "talk", "review", "progress", "profile", "admin"];

function showTab(name) {
  window.scrollTo({ top: 0, behavior: "instant" });
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  TABS.forEach((t) => $(`tab-${t}`).classList.toggle("hidden", t !== name));
  window.dispatchEvent(new CustomEvent("tutor:view", { detail: name }));
  if (name === "admin") return loadAdmin();
  if (!getLearnerId()) return;
  if (name === "home") loadHome();
  if (name === "talk" && !$("talk-setup").classList.contains("hidden")) {
    renderLanguagePicker();
    loadActiveConversation();
  }
  if (name === "review") loadReview();
  if (name === "progress") loadProgress();
  if (name === "profile") loadProfile();
}

// Each tab has its own address (#home, #talk, #review, #progress, #profile). Clicking a tab is a normal link,
// so the browser keeps the history and the back/forward buttons work.
function route() {
  const name = location.hash.slice(1);
  if (!TABS.includes(name) || (name === "admin" && !isAdmin())) {
    history.replaceState(null, "", "#home");
    return showTab("home");
  }
  showTab(name);
}

// ---------------- Onboarding (first profile, or a new one) ----------------

let onboardingChoices = { target_language: "Italian", explanation_language: "English" };

function renderOnboardingChoices() {
  const form = $("onboarding-form");
  const items = LANGUAGES.map((l) => ({ value: l, label: langName(l) }));
  renderChips($("onboarding-target"), items, onboardingChoices.target_language, (v) => {
    onboardingChoices.target_language = v;
    form.elements.target_language.value = v;
  });
  renderChips($("onboarding-explanation"), items, onboardingChoices.explanation_language, (v) => {
    onboardingChoices.explanation_language = v;
    form.elements.explanation_language.value = v;
    setUiLanguage(v);            // the interface follows the choice right away
  });
  form.elements.target_language.value = onboardingChoices.target_language;
  form.elements.explanation_language.value = onboardingChoices.explanation_language;
}

// asNewProfile: opened from the Profile tab while another profile exists (can be cancelled).
export function showOnboarding(asNewProfile = false) {
  onboardingChoices = { target_language: "Italian", explanation_language: getUiLanguage() };
  $("onboarding-form").reset();
  renderOnboardingChoices();
  $("onboarding-eyebrow").classList.toggle("hidden", !asNewProfile);
  $("onboarding-cancel").classList.toggle("hidden", !asNewProfile);
  $("onboarding").classList.remove("hidden");
  document.querySelector("main").classList.add("hidden");
  document.body.classList.add("onboarding-mode");
  window.dispatchEvent(new CustomEvent("tutor:view", { detail: "onboarding" }));
}

function hideOnboarding() {
  $("onboarding").classList.add("hidden");
  document.querySelector("main").classList.remove("hidden");
  document.body.classList.remove("onboarding-mode");
}

function initOnboarding() {
  if (!getLearnerId()) showOnboarding(false);
  else hideOnboarding();

  $("onboarding-cancel").onclick = () => {
    hideOnboarding();
    setUiLanguage(getInterfaceLanguage());     // undo a language picked in the form
    route();
  };

  $("onboarding-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    const switching = !!getLearnerId();
    if (switching && !(await leaveConversation())) return;
    const { learner_id } = await api.createLearner(data);
    storage.setItem(learnerKey, learner_id);
    newProfile = true;
    await loadLearner();
    setUiLanguage(getInterfaceLanguage());
    renderLanguagePicker();
    hideOnboarding();
    if (location.hash === "#home") route(); else location.hash = "#home";
    refreshDueBadge();
  });

  onUiLanguageChange(() => { if (!$("onboarding").classList.contains("hidden")) renderOnboardingChoices(); });
}

async function boot() {
  setUiLanguage(browserLanguage());
  if (!(await initializeAuth())) {
    $("app-loading").classList.add("hidden");
    return;
  }
  await loadLearner();
  // Before a profile exists the interface uses the browser's language
  setUiLanguage(learner ? getInterfaceLanguage() : browserLanguage());
  initOnboarding();
  if (isAdmin()) {
    $("admin-link").classList.remove("hidden");
    if (!learner) {
      hideOnboarding();
      history.replaceState(null, "", "#admin");
    }
  }
  initTalk();
  initReview();
  initProfile();
  initAdmin();
  window.addEventListener("hashchange", route);
  route();
  refreshDueBadge();
  $("app-loading").classList.add("hidden");
}

boot().catch((error) => {
  document.body.classList.add("onboarding-mode");
  document.querySelector("main").classList.add("hidden");
  document.getElementById("onboarding").classList.add("hidden");
  $("app-loading-spinner").classList.add("hidden");
  $("app-loading-status").textContent = error.message;
  $("app-loading-retry").classList.remove("hidden");
});
