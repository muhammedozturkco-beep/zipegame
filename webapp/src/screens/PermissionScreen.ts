import { tr } from "../i18n/tr";
import { store } from "../state/store";
import { svgIcon } from "../utils/icons";

export function renderPermissionScreen(
  container: HTMLElement,
  onRequestLiveGps: () => Promise<boolean>,
  onUseMockGps: () => void,
  onLeave: () => void
): void {
  let denied = false;
  let busy = false;

  function render(): void {
    const { clientConfig } = store.get();
    container.innerHTML = `
      <div class="screen" style="justify-content:center;padding:20px;">
        <div class="card-elevated" style="max-width:440px;width:100%;margin:0 auto;display:flex;flex-direction:column;gap:14px;">
          <div style="display:flex;align-items:center;gap:10px;color:${denied ? "var(--accent-seeker)" : "var(--accent-primary)"};">
            ${svgIcon(denied ? "shieldAlert" : "navigation", 28)}
            <h2 style="margin:0;font-size:18px;">${denied ? tr.permission.deniedTitle : tr.permission.title}</h2>
          </div>

          ${
            denied
              ? `<p style="margin:0;color:var(--text-secondary);font-size:13px;">${tr.permission.deniedDesc}</p>`
              : `<p style="margin:0;color:var(--text-secondary);font-size:13px;">${tr.permission.subtitle}</p>
                 <ul style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:8px;font-size:13px;color:var(--text-primary);">
                   <li>${tr.permission.point1}</li>
                   <li>${tr.permission.point2}</li>
                   <li>${tr.permission.point3}</li>
                   <li>${tr.permission.point4}</li>
                 </ul>`
          }

          <button class="btn btn-primary btn-block" id="grant-gps-btn" ${busy ? "disabled" : ""}>
            ${svgIcon("mapPin", 16)} ${denied ? tr.retry : tr.permission.grantBtn}
          </button>

          ${
            clientConfig.debug_mode
              ? `<button class="btn btn-hider btn-block" id="mock-gps-btn">
                   ${svgIcon("crosshair", 16)} ${tr.permission.mockBtn}
                 </button>`
              : ""
          }

          <button class="btn btn-ghost btn-block" id="perm-leave-btn">
            ${svgIcon("logout", 16)} ${tr.leave}
          </button>
        </div>
      </div>
    `;

    container.querySelector("#grant-gps-btn")?.addEventListener("click", async () => {
      busy = true;
      render();
      const ok = await onRequestLiveGps();
      busy = false;
      if (!ok) {
        denied = true;
        render();
      }
    });

    container.querySelector("#mock-gps-btn")?.addEventListener("click", onUseMockGps);
    container.querySelector("#perm-leave-btn")?.addEventListener("click", onLeave);
  }

  render();
}
