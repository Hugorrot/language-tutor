import { createClient } from "@supabase/supabase-js";
import { t } from "./i18n.js";

let client = null;
let admin = false;
export const isAdmin = () => admin;

export function showAccessGate() {
  document.querySelector("main").classList.add("hidden");
  document.getElementById("onboarding").classList.add("hidden");
  document.getElementById("app-loading").classList.add("hidden");
  document.body.classList.add("onboarding-mode");
  document.getElementById("access-gate").classList.remove("hidden");
}

export async function authHeaders() {
  if (!client) return {};
  const { data: { session } } = await client.auth.getSession();
  return session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {};
}

export async function initializeAuth() {
  if (new URLSearchParams(location.search).get("preview") === "1") return true;
  const base = location.port === "5500" ? "http://localhost:8000/api" : "/api";
  const response = await fetch(base + "/auth/config");
  if (!response.ok) throw new Error("Could not load sign-in settings.");
  const config = await response.json();
  if (!config.enabled) return true;
  client = createClient(config.url, config.key);
  const { data: { session } } = await client.auth.getSession();
  const signOut = async () => {
    await client.auth.signOut();
    sessionStorage.removeItem("yapper:personal-api");
    location.reload();
  };
  document.getElementById("auth-signout").classList.remove("hidden");
  document.getElementById("auth-signout").addEventListener("click", signOut);
  document.getElementById("access-signout").addEventListener("click", signOut);
  if (session) {
    if (config.approval_required) {
      const access = await fetch(base + "/auth/access", {
        headers: { Authorization: `Bearer ${session.access_token}` },
      });
      if (!access.ok) throw new Error("Could not check premium access. Try again.");
      const { approved, admin: accountAdmin } = await access.json();
      admin = !!accountAdmin;
      if (!approved) {
        showAccessGate();
        return false;
      }
    }
    return true;
  }

  document.querySelector("main").classList.add("hidden");
  document.getElementById("onboarding").classList.add("hidden");
  document.body.classList.add("onboarding-mode");
  const panel = document.getElementById("auth-gate");
  panel.classList.remove("hidden");
  const form = document.getElementById("auth-form");
  const status = document.getElementById("auth-status");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    status.textContent = "";
    const email = form.elements.email.value.trim();
    const password = form.elements.password.value;
    const signingUp = event.submitter?.value === "signup";
    try {
      const { data, error } = signingUp
        ? await client.auth.signUp({ email, password, options: { emailRedirectTo: location.origin } })
        : await client.auth.signInWithPassword({ email, password });
      if (error) { status.textContent = error.message; return; }
      if (data.session) location.reload();
      else status.textContent = t("auth_check_email");
    } catch {
      status.textContent = "Sign-in service is temporarily unavailable.";
    }
  });
  return false;
}
