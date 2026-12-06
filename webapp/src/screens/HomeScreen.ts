import { api } from "../api/client";
import { tr } from "../i18n/tr";
import { escapeHtml } from "../map/markers";
import { store } from "../state/store";
import type { GameArea, GameConfigProfile, RoomSnapshot } from "../types/models";
import { svgIcon } from "../utils/icons";

export function renderHomeScreen(
  container: HTMLElement,
  onEnterRoom: (snapshot: RoomSnapshot) => void,
  onLogout: () => void
): void {
  const { user, recentRooms } = store.get();
  if (!user) return;

  let activeNav: "HOME" | "RULES" = "HOME";
  let showCreateModal = false;
  let areas: GameArea[] = [];
  let configs: GameConfigProfile[] = [];
  let errorMsg = "";

  async function openCreateModal(): Promise<void> {
    errorMsg = "";
    try {
      const [aRes, cRes] = await Promise.all([api.getAreas(), api.getConfigs()]);
      areas = aRes.areas;
      configs = cRes.configs;
      showCreateModal = true;
      render();
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : "Alanlar yuklenemedi";
      render();
    }
  }

  function render(): void {
    container.innerHTML = `
      <div class="screen">
        <div class="scroll-area">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;">
            <div>
              <h1 style="margin:0;font-size:20px;">${tr.appName}</h1>
              <div style="font-size:12px;color:var(--text-secondary);">
                ${escapeHtml(user!.display_name)} ${user!.username ? `@${escapeHtml(user!.username)}` : ""}
              </div>
            </div>
            <button class="btn btn-ghost btn-sm" id="logout-btn" title="Cikis">${svgIcon("logout", 16)}</button>
          </div>

          ${
            errorMsg
              ? `<div class="card" style="border-color:rgba(239,68,68,0.45);color:#FCA5A5;">${svgIcon("alert", 15)} ${escapeHtml(errorMsg)}</div>`
              : ""
          }

          ${
            activeNav === "HOME"
              ? `
                ${
                  !user!.privacy_accepted_at
                    ? `<div class="card-elevated" style="border-color:rgba(56,189,248,0.45);">
                         <div style="display:flex;align-items:center;gap:8px;font-weight:700;margin-bottom:6px;">
                           ${svgIcon("shield", 16)} ${tr.home.privacyTitle}
                         </div>
                         <p style="margin:0 0 10px;font-size:12px;color:var(--text-secondary);">${tr.home.privacySummary}</p>
                         <button class="btn btn-primary btn-sm btn-block" id="accept-privacy-btn">
                           ${svgIcon("check", 15)} ${tr.home.acceptPrivacy}
                         </button>
                       </div>`
                    : ""
                }

                <div style="display:grid;grid-template-columns:1fr;gap:10px;">
                  <button class="btn btn-primary btn-block" id="open-create-btn" style="min-height:54px;font-size:15px;">
                    ${svgIcon("plus", 18)} ${tr.home.createRoom}
                  </button>
                </div>

                <div class="card">
                  <div class="label">${tr.home.joinByCode}</div>
                  <form id="join-code-form" style="display:flex;gap:8px;">
                    <input class="input" id="join-code-input" maxlength="12" style="text-transform:uppercase;font-family:var(--font-mono);" placeholder="${tr.home.codePlaceholder}" required />
                    <button class="btn btn-hider" type="submit">${tr.home.joinBtn}</button>
                  </form>
                </div>

                <div class="card">
                  <div class="label">${tr.home.recentGames}</div>
                  ${
                    recentRooms.length === 0
                      ? `<div style="color:var(--text-secondary);font-size:13px;padding:8px 0;">${tr.home.noRecentGames}</div>`
                      : recentRooms
                          .map(
                            (r) => `
                            <div class="player-row" style="margin-top:8px;">
                              <div>
                                <div style="font-weight:600;">${escapeHtml(String(r.title || r.code))}</div>
                                <div style="font-size:12px;color:var(--text-secondary);">${escapeHtml(String(r.code))} - ${escapeHtml(String(r.game_mode))} (${escapeHtml(String(r.status))})</div>
                              </div>
                              ${
                                ["LOBBY", "COUNTDOWN", "HIDING", "ACTIVE", "PAUSED"].includes(String(r.status))
                                  ? `<button class="btn btn-primary btn-sm" data-rejoin="${escapeHtml(String(r.room_id))}">Gir</button>`
                                  : `<span class="pill">${escapeHtml(String(r.role))}</span>`
                              }
                            </div>
                          `
                          )
                          .join("")
                  }
                </div>
              `
              : `
                <div class="card">
                  <div style="display:flex;align-items:center;gap:8px;font-weight:700;margin-bottom:8px;">
                    ${svgIcon("help", 17)} ${tr.home.rulesTitle}
                  </div>
                  <p style="margin:0;color:var(--text-secondary);font-size:13px;">${tr.home.rulesBody}</p>
                </div>
                <div class="card">
                  <div style="display:flex;align-items:center;gap:8px;font-weight:700;margin-bottom:8px;">
                    ${svgIcon("shield", 17)} ${tr.home.privacyTitle}
                  </div>
                  <p style="margin:0 0 10px;color:var(--text-secondary);font-size:13px;">${tr.home.privacySummary}</p>
                  <div style="display:flex;gap:8px;">
                    <button class="btn btn-ghost btn-sm" id="export-data-btn">Verilerimi Talep Et</button>
                    <button class="btn btn-ghost btn-sm" id="delete-data-btn">Silme Talebi</button>
                  </div>
                </div>
              `
          }
        </div>

        <nav class="bottom-nav">
          <button class="nav-item ${activeNav === "HOME" ? "active" : ""}" id="nav-home">
            ${svgIcon("home", 18)}
            <span>${tr.home.title}</span>
          </button>
          <button class="nav-item ${activeNav === "RULES" ? "active" : ""}" id="nav-rules">
            ${svgIcon("help", 18)}
            <span>${tr.home.rulesTitle}</span>
          </button>
        </nav>
      </div>

      ${
        showCreateModal
          ? `
            <div class="modal-overlay" id="create-modal-bg">
              <div class="modal-card">
                <div style="display:flex;align-items:center;justify-content:space-between;">
                  <strong style="font-size:16px;">${tr.home.createModalTitle}</strong>
                  <button class="btn btn-ghost btn-sm" id="close-create-btn">${svgIcon("close", 16)}</button>
                </div>
                ${
                  areas.length === 0
                    ? `<div class="card" style="color:var(--text-secondary);">Aktif oyun alani bulunamadi. Yonetici panelinden alan eklenmelidir.</div>`
                    : `<form id="create-room-form" style="display:flex;flex-direction:column;gap:12px;">
                         <div>
                           <label class="label" for="room-title">${tr.home.roomTitleLabel}</label>
                           <input class="input" id="room-title" value="${escapeHtml(user!.display_name)} Odasi" minlength="2" maxlength="120" required />
                         </div>
                         <div>
                           <label class="label" for="room-area">${tr.home.areaLabel}</label>
                           <select class="select" id="room-area">
                             ${areas.map((a) => `<option value="${a.id}">${escapeHtml(a.name)}</option>`).join("")}
                           </select>
                         </div>
                         <div>
                           <label class="label" for="room-config">${tr.home.profileLabel}</label>
                           <select class="select" id="room-config">
                             ${configs.map((c) => `<option value="${c.id}" ${c.is_default ? "selected" : ""}>${escapeHtml(c.name)}</option>`).join("")}
                           </select>
                         </div>
                         <div>
                           <label class="label" for="room-mode">${tr.home.modeLabel}</label>
                           <select class="select" id="room-mode">
                             <option value="SOLO">Tekli Mod (SOLO)</option>
                             <option value="TEAM">Takimli Mod (TEAM)</option>
                             <option value="INFECTION">Enfeksiyon Modu (INFECTION)</option>
                           </select>
                         </div>
                         <button class="btn btn-primary btn-block" type="submit" id="submit-create-btn">
                           ${svgIcon("check", 16)} ${tr.home.createConfirm}
                         </button>
                       </form>`
                }
              </div>
            </div>
          `
          : ""
      }
    `;

    container.querySelector("#nav-home")?.addEventListener("click", () => {
      activeNav = "HOME";
      render();
    });
    container.querySelector("#nav-rules")?.addEventListener("click", () => {
      activeNav = "RULES";
      render();
    });
    container.querySelector("#logout-btn")?.addEventListener("click", onLogout);
    container.querySelector("#open-create-btn")?.addEventListener("click", openCreateModal);

    container.querySelector("#accept-privacy-btn")?.addEventListener("click", async () => {
      try {
        const res = await api.acceptPrivacy();
        store.set({ user: { ...user!, privacy_accepted_at: res.privacy_accepted_at } });
        render();
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Onay kaydedilemedi";
        render();
      }
    });

    container.querySelector("#join-code-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const code = (container.querySelector("#join-code-input") as HTMLInputElement).value.trim().toUpperCase();
      if (!code) return;
      try {
        const snap = await api.joinByCode(code);
        onEnterRoom(snap);
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Odaya katilinamadi";
        render();
      }
    });

    container.querySelectorAll<HTMLButtonElement>("[data-rejoin]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const snap = await api.getRoom(btn.dataset.rejoin!);
          onEnterRoom(snap);
        } catch (err) {
          errorMsg = err instanceof Error ? err.message : "Oda yuklenemedi";
          render();
        }
      });
    });

    container.querySelector("#export-data-btn")?.addEventListener("click", async () => {
      await api.requestDataExport("EXPORT");
      errorMsg = "Veri disari aktarma talebiniz olusturuldu.";
      render();
    });

    container.querySelector("#delete-data-btn")?.addEventListener("click", async () => {
      await api.requestDataExport("DELETE");
      errorMsg = "Veri silme talebiniz alindi.";
      render();
    });

    container.querySelector("#close-create-btn")?.addEventListener("click", () => {
      showCreateModal = false;
      render();
    });

    container.querySelector("#create-room-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const title = (container.querySelector("#room-title") as HTMLInputElement).value.trim();
      const areaId = Number((container.querySelector("#room-area") as HTMLSelectElement).value);
      const configId = Number((container.querySelector("#room-config") as HTMLSelectElement).value);
      const gameMode = (container.querySelector("#room-mode") as HTMLSelectElement).value;
      const btn = container.querySelector("#submit-create-btn") as HTMLButtonElement;
      btn.disabled = true;
      try {
        const snap = await api.createRoom({
          title,
          area_id: areaId,
          config_id: configId,
          game_mode: gameMode,
        });
        showCreateModal = false;
        onEnterRoom(snap);
      } catch (err) {
        errorMsg = err instanceof Error ? err.message : "Oda olusturulamadi";
        showCreateModal = false;
        render();
      } finally {
        btn.disabled = false;
      }
    });
  }

  render();
}
