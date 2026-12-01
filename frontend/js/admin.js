import { api } from "./api.js";
import { getLocale, t } from "./i18n.js";

const $ = (id) => document.getElementById(id);
let offset = 0;
let total = 0;
let requestNumber = 0;

function decisionButton(account, action, label) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn ghost";
  button.textContent = t(label);
  button.addEventListener("click", async () => {
    if (action === "deny" && !confirm(t("admin_confirm_deny", { email: account.email || account.user_id }))) return;
    $("admin-error").classList.add("hidden");
    $("admin-list").inert = true;
    button.disabled = true;
    try {
      await api.adminDecision(account.user_id, action);
      await loadAdmin();
    } catch (error) {
      $("admin-error").textContent = error.message;
      $("admin-error").classList.remove("hidden");
      $("admin-list").inert = false;
      button.disabled = false;
    }
  });
  return button;
}

function renderAccount(account) {
  const row = document.createElement("article");
  row.className = "admin-account glass";
  const summary = document.createElement("div");
  const email = document.createElement("strong");
  email.textContent = account.email || account.user_id;
  const date = document.createElement("small");
  date.textContent = new Date(account.created_at).toLocaleDateString(getLocale());
  summary.append(email, date);
  const status = document.createElement("span");
  status.className = "admin-status";
  status.textContent = t(account.admin ? "admin_role" : account.expired ? "admin_expired" : `admin_${account.status}`);
  const actions = document.createElement("div");
  actions.className = "admin-actions";
  if (!account.admin) {
    if (account.status !== "active" || account.expired)
      actions.appendChild(decisionButton(account, "approve", "admin_approve"));
    if (account.status !== "revoked")
      actions.appendChild(decisionButton(account, "deny", "admin_deny"));
  }
  row.append(summary, status, actions);
  return row;
}

export async function loadAdmin() {
  const request = ++requestNumber;
  $("admin-loading").classList.remove("hidden");
  $("admin-list").inert = true;
  $("admin-list").setAttribute("aria-busy", "true");
  $("admin-error").classList.add("hidden");
  try {
    const result = await api.adminAccounts(offset);
    if (request !== requestNumber) return;
    total = result.total;
    $("admin-list").replaceChildren(...result.accounts.map(renderAccount));
    $("admin-page").textContent = t("admin_page", { start: total ? offset + 1 : 0,
      end: Math.min(offset + result.accounts.length, total), total });
    $("admin-prev").disabled = offset === 0;
    $("admin-next").disabled = offset + result.accounts.length >= total;
  } catch (error) {
    if (request !== requestNumber) return;
    $("admin-error").textContent = error.message;
    $("admin-error").classList.remove("hidden");
  } finally {
    if (request === requestNumber) {
      $("admin-loading").classList.add("hidden");
      $("admin-list").inert = false;
      $("admin-list").setAttribute("aria-busy", "false");
    }
  }
}

export function initAdmin() {
  $("admin-prev").onclick = () => { offset = Math.max(0, offset - 50); loadAdmin(); };
  $("admin-next").onclick = () => { if (offset + 50 < total) { offset += 50; loadAdmin(); } };
}
