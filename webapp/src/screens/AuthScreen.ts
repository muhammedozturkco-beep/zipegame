import { api } from "../api/client";
import { tr } from "../i18n/tr";
import { store } from "../state/store";
import { svgIcon } from "../utils/icons";

export function renderAuthScreen(container: HTMLElement, onAuthenticated: () => void): void {
  const { authError } = store.get();

  container.innerHTML = `
    <div class="screen" style="justify-content:center;align-items:center;padding:24px;">
      <div class="card-elevated" style="width:100%;max-width:400px;display:flex;flex-direction:column;gap:14px;text-align:center;">
        <div style="display:flex;justify-content:center;color:var(--accent-primary);">
          ${svgIcon("compass", 42)}
        </div>
        <div>
          <h1 style="margin:0;font-size:22px;letter-spacing:-0.02em;">${tr.appName}</h1>
          <p style="margin:4px 0 0;color:var(--text-secondary);font-size:13px;">${tr.appSubtitle}</p>
        </div>
        ${
          authError
            ? `
              <div class="card" style="border-color:rgba(239,68,68,0.45);background:rgba(239,68,68,0.1);text-align:left;">
                <div style="display:flex;align-items:center;gap:8px;font-weight:700;color:#FCA5A5;">
                  ${svgIcon("alert", 16)} ${tr.auth.failedTitle}
                </div>
                <p style="margin:6px 0 0;font-size:12px;color:var(--text-secondary);">${authError}</p>
              </div>
              <div style="border-top:1px solid var(--border-subtle);padding-top:12px;text-align:left;">
                <div style="font-weight:700;font-size:13px;margin-bottom:4px;">${tr.auth.devModeTitle}</div>
                <p style="margin:0 0 10px;font-size:12px;color:var(--text-secondary);">${tr.auth.devModeDesc}</p>
                <form id="dev-login-form" style="display:flex;flex-direction:column;gap:10px;">
                  <div>
                    <label class="label" for="dev-tg-id">${tr.auth.telegramIdLabel}</label>
                    <input class="input" id="dev-tg-id" type="number" value="1001" min="1" required />
                  </div>
                  <div>
                    <label class="label" for="dev-name">${tr.auth.displayNameLabel}</label>
                    <input class="input" id="dev-name" type="text" value="Test Oyuncu" minlength="2" required />
                  </div>
                  <button class="btn btn-primary btn-block" type="submit" id="dev-login-btn">
                    ${svgIcon("play", 16)} ${tr.auth.loginBtn}
                  </button>
                </form>
              </div>
            `
            : `
              <div style="display:flex;align-items:center;justify-content:center;gap:8px;color:var(--text-secondary);padding:12px 0;">
                ${svgIcon("refresh", 18)}
                <span>${tr.auth.verifying}</span>
              </div>
            `
        }
      </div>
    </div>
  `;

  const form = container.querySelector("#dev-login-form") as HTMLFormElement | null;
  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const idInput = container.querySelector("#dev-tg-id") as HTMLInputElement;
    const nameInput = container.querySelector("#dev-name") as HTMLInputElement;
    const btn = container.querySelector("#dev-login-btn") as HTMLButtonElement;
    btn.disabled = true;
    try {
      const res = await api.devLogin(Number(idInput.value), nameInput.value.trim());
      api.setToken(res.access_token);
      onAuthenticated();
    } catch (err) {
      store.set({ authError: err instanceof Error ? err.message : "Giris hatasi" });
    } finally {
      btn.disabled = false;
    }
  });
}
